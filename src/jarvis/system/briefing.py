"""Local, factual daily briefings; no AI, network access, or background scheduler.

The desktop controller checks ``due`` only while the app is open, and may catch
up on the current day's briefing at the next opening (not replay missed days).
It calls ``build`` with already-collected sources, delivers the result, then calls
``mark_delivered`` only after successful delivery. Building never consumes a day.
The controller must serialize this sequence: ``due`` is not a delivery claim.

Naive ``now`` values mean local wall time; aware values are converted to the
computer's local timezone. State stores both that calendar date and an ISO time.
Mail uses the actual actions.mail.fetch_messages fields, including ``indicators``
(heuristic warnings, NOT verified threats or IMAP read flags). None means the
source is not connected; an empty list means no supplied messages/tasks.
Tasks must have category='task'; content/text/title/value supply their text.
Explicit completed/done flags, completed_at, or closed status exclude a task.
No task store, mailbox, file contents, links, or attachments are accessed here.
File scan budgets are best-effort: an OS filesystem call cannot be preempted.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
import re
import tempfile
import threading
import time

from jarvis.config import config_dir

MAX_REPORT_CHARS = 6000
MAX_SCAN_ENTRIES = 4000
MAX_SCAN_DIRS = 500
MAX_SCAN_DEPTH = 10
MAX_SCAN_SECONDS = 0.35
MAX_FILES = 12
MAX_MESSAGES = 100
MAX_MAIL_ITEMS = 5
MAX_TASKS = 500
MAX_TASK_ITEMS = 5
MAX_STATE_BYTES = 4096

_EXCLUDED_DIRS = frozenset({
    '.git', '.hg', '.svn', 'venv', '.venv', 'env', '.env', 'virtualenv',
    'node_modules', '__pycache__', 'cache', '.cache', '.pytest_cache',
    '.mypy_cache', '.ruff_cache', '.tox', '.nox', '.npm', '.yarn',
    '.ssh', '.aws', '.azure', '.gnupg', '.docker', 'secrets', '.secrets',
    'credentials', '.credentials',
})
_SECRET_SUFFIXES = ('.pem', '.key', '.p12', '.pfx', '.keystore', '.kdbx')
_SECRET_NAMES = frozenset({
    'id_rsa', 'id_dsa', 'id_ecdsa', 'id_ed25519', '.netrc', '.npmrc',
    '.pypirc', '.git-credentials', 'authorized_keys', '.htpasswd',
    'service_account.json', 'service-account.json', 'serviceaccount.json',
    'api_key.json', 'api_keys.json',
})
_SECRET_WORD = re.compile(r'(?:^|[._-])(?:secrets?|credentials?|passwords?|tokens?)(?:$|[._-])', re.I)
_PRIORITY_WORDS = re.compile(
    r'\b(?:urgent|urgency|deadline|overdue|action required|important|invoice|meeting)\b'
    r'|דחוף|דחיפות|מועד אחרון|נדרשת פעולה|חשבונית|פגישה', re.I)
_CLOSED = frozenset({'done', 'completed', 'complete', 'closed', 'cancelled',
                     'canceled', 'archived', 'הושלם', 'בוצע', 'סגור', 'מבוטל'})


def _text(value, limit: int) -> str:
    """Bound text before cleaning; remove control and bidi spoofing characters."""
    if value is None:
        return ''
    value = str(value)[:limit * 4]
    value = re.sub(r'[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]', ' ', value)
    return re.sub(r'\s+', ' ', value).strip()[:limit]


def _local(now: datetime | None) -> datetime:
    return (now if now is not None else datetime.now()).astimezone()


def _excluded(name: str) -> bool:
    name = name.casefold()
    return (name in _EXCLUDED_DIRS or name in _SECRET_NAMES
            or name.startswith('.env')
            or name.endswith(_SECRET_SUFFIXES) or bool(_SECRET_WORD.search(name)))


class BriefingService:
    """Read-only report builder plus atomic, per-user delivery bookkeeping."""

    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path is not None else config_dir() / 'briefing.json'
        self._lock = threading.RLock()

    def _state(self) -> dict:
        # Reload for reconnects / other service instances. Ignore corrupt or huge
        # state; no source text or credentials are ever persisted in this file.
        try:
            with self.path.open('rb') as stream:
                raw = stream.read(MAX_STATE_BYTES + 1)
            if len(raw) > MAX_STATE_BYTES:
                return {}
            state = json.loads(raw)
            return state if isinstance(state, dict) else {}
        except (OSError, ValueError, UnicodeError):
            return {}

    def due(self, time_hhmm: str, now: datetime | None = None) -> bool:
        """Due on/after strict HH:MM, unless this local date was delivered.

        Invalid/unconfigured times are disabled. A future saved date also blocks
        delivery during a clock rollback; build and due never write state.
        """
        if not isinstance(time_hhmm, str) or not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]', time_hhmm):
            return False
        current = _local(now)
        hour, minute = map(int, time_hhmm.split(':'))
        if (current.hour, current.minute) < (hour, minute):
            return False
        with self._lock:
            last = self._state().get('last_delivered_date')
            try:
                if isinstance(last, str) and date.fromisoformat(last) >= current.date():
                    return False
            except ValueError:
                pass
        return True

    def mark_delivered(self, now: datetime | None = None) -> None:
        """Atomically persist delivery AFTER the controller delivers the report.

        Write errors propagate, rather than falsely marking delivery in memory.
        A failed replace leaves the previous state intact and removes the temp.
        """
        current = _local(now)
        state = {'last_delivered_date': current.date().isoformat(),
                 'last_delivered_at': current.isoformat()}
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8',
                                                 dir=self.path.parent,
                                                 prefix='.' + self.path.name + '.',
                                                 suffix='.tmp', delete=False) as stream:
                    temporary = Path(stream.name)
                    json.dump(state, stream, ensure_ascii=False)
                    stream.write('\n')
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, self.path)
            finally:
                if temporary is not None:
                    try:
                        temporary.unlink(missing_ok=True)
                    except OSError:
                        pass

    def build(self, snapshot_text: str, project_path: str = '',
              messages: list[dict] | None = None, tasks: list[dict] | None = None,
              now: datetime | None = None) -> str:
        """Build a short Hebrew report from bounded, supplied sources only."""
        current = _local(now)
        with self._lock:
            state = self._state()
        since = current - timedelta(hours=24)
        saved = state.get('last_delivered_at')
        if isinstance(saved, str):
            try:
                since = _local(datetime.fromisoformat(saved))
            except (ValueError, OverflowError):
                pass

        def section(lines: list[str], budget: int) -> str:
            text = '\n'.join(lines)
            marker = '\n… (התצוגה קוצרה)'
            if len(text) <= budget:
                return text
            # Preserve trailing sample/partial-scan notices and privacy caveats.
            tail = '\n'.join(lines[-2:])[-500:]
            head = '\n'.join(lines[:-2])
            return head[:budget - len(marker) - len(tail) - 1] + marker + '\n' + tail

        # Independent budgets keep long mail from hiding the file/task sections.
        lines = [f'תדריך יומי (Daily Briefing) — {current:%Y-%m-%d %H:%M}',
                 'מצב מערכת: ' + (_text(snapshot_text, 900) or 'לא התקבל מידע על מצב המערכת.'),
                 '', section(self._mail(messages), 2200), '',
                 section(self._files(project_path, since, current), 1700), '',
                 section(self._tasks(tasks), 1000)]
        return '\n'.join(lines)[:MAX_REPORT_CHARS]

    @staticmethod
    def _mail(messages: list[dict] | None) -> list[str]:
        lines = ['דואר — דירוג לפי סימנים ומילות מפתח: היוריסטיקה בלבד, לא AI ולא אימות איום.']
        if messages is None:
            return lines + ['הדואר לא מחובר או מושבת; לא נבדקה תיבה.']
        if not messages:
            return lines + ['אין הודעות דואר במידע שסופק.']
        ranked = []
        for message in messages[:MAX_MESSAGES]:
            if not isinstance(message, dict):
                continue
            subject = _text(message.get('subject'), 150) or '(ללא נושא)'
            sender = _text(message.get('from'), 100) or '(שולח לא ידוע)'
            preview = _text(message.get('preview'), 180)
            flags = message.get('indicators')
            flags = [_text(flag, 100) for flag in flags[:6]] if isinstance(flags, (list, tuple)) else []
            flags = sorted(flag for flag in flags if flag)
            keywords = len(_PRIORITY_WORDS.findall(subject + ' ' + preview))
            score = (100 if flags else 0) + len(flags) * 10 + min(keywords, 9)
            dated = _text(message.get('date'), 60)
            key = (-score, subject.casefold(), sender.casefold(),
                   _text(message.get('id'), 150), dated, preview, tuple(flags))
            ranked.append((key, subject, sender, dated, preview, flags, score))
        ranked.sort(key=lambda item: item[0])
        if not ranked:
            lines.append('אין הודעות דואר קריאות במידע שסופק.')
        for _, subject, sender, dated, preview, flags, score in ranked[:MAX_MAIL_ITEMS]:
            lines.append(f'- {subject} — מאת {sender}' + (f' | {dated}' if dated else '')
                         + (' | עדיפות לבדיקה' if score else ' | דירוג רגיל'))
            if preview:
                lines.append('  תקציר שסופק: ' + preview)
            if flags:
                lines.append('  סימנים לבדיקה (לא הוכחה): ' + '; '.join(flags[:2]))
        if len(ranked) > MAX_MAIL_ITEMS or len(messages) > MAX_MESSAGES:
            lines.append('מוצג מדגם מוגבל של ההודעות שסופקו, לא סקירה מלאה של התיבה.')
        return lines

    @staticmethod
    def _tasks(tasks: list[dict] | None) -> list[str]:
        lines = ['משימות פתוחות מהזיכרון שסופק:']
        if tasks is None:
            return lines + ['מקור המשימות לא מחובר; לא נבדקו משימות.']
        opened = []
        for task in tasks[:MAX_TASKS]:
            if not isinstance(task, dict) or task.get('category') != 'task':
                continue
            metadata = task.get('metadata')
            metadata = metadata if isinstance(metadata, dict) else {}
            if any(_text(record.get('status'), 40).casefold() in _CLOSED
                   or record.get('completed') is True or record.get('done') is True
                   or bool(record.get('completed_at')) for record in (task, metadata)):
                continue
            text = next((_text(task.get(field), 200) for field in ('content', 'text', 'title', 'value')
                         if _text(task.get(field), 200)), '')
            if text:
                opened.append(text)
        for text in sorted(opened, key=lambda value: (value.casefold(), value))[:MAX_TASK_ITEMS]:
            lines.append('- ' + text)
        limited = len(tasks) > MAX_TASKS
        if not opened:
            lines.append('לא נמצאו משימות פתוחות במידע ' + ('שנבדק.' if limited else 'שסופק.'))
        if len(opened) > MAX_TASK_ITEMS or limited:
            lines.append('מוצג מדגם מוגבל של המשימות שסופקו.')
        return lines

    @staticmethod
    def _files(project_path: str, since: datetime, now: datetime) -> list[str]:
        lines = [f'קבצים ששונו בפרויקט — מאז {since:%Y-%m-%d %H:%M}:']
        if not project_path or not str(project_path).strip():
            return lines + ['לא נבחרה תיקיית פרויקט; לא נסרקו קבצים.']
        try:
            root = Path(os.path.abspath(Path(project_path).expanduser()))
            # Reject a selected symlink, symlinked ancestor, or explicitly chosen
            # excluded subtree; never broaden a missing folder to its parent.
            if any(path.is_symlink() or _excluded(path.name) for path in (root, *root.parents)):
                return lines + ['תיקיית הפרויקט הוחרגה (קישור סמלי, מטמון או מידע רגיש); לא נסרקה.']
            if not root.is_dir():
                return lines + ['תיקיית הפרויקט אינה קיימת או אינה נגישה; לא נסרקו קבצים.']
            root = root.resolve(strict=True)
        except (OSError, ValueError, RuntimeError):
            return lines + ['תיקיית הפרויקט אינה נגישה; לא נסרקו קבצים.']
        deadline = time.monotonic() + MAX_SCAN_SECONDS
        stack = [(root, 0)]
        entries_seen = directories = found = 0
        limited = incomplete = False
        changed: list[tuple[float, str]] = []
        start, end = since.timestamp(), now.timestamp()
        while stack:
            if entries_seen >= MAX_SCAN_ENTRIES or directories >= MAX_SCAN_DIRS or time.monotonic() >= deadline:
                limited = True
                break
            directory, depth = stack.pop()
            directories += 1
            try:
                if directory.is_symlink() or directory.resolve(strict=True) != directory:
                    incomplete = True
                    continue
                with os.scandir(directory) as iterator:
                    for entry in iterator:
                        if entries_seen >= MAX_SCAN_ENTRIES or time.monotonic() >= deadline:
                            limited = True
                            break
                        entries_seen += 1
                        if _excluded(entry.name) or entry.is_symlink():
                            continue
                        path = Path(entry.path)
                        try:
                            resolved = path.resolve(strict=True)
                            if resolved != path or not resolved.is_relative_to(root):
                                continue
                            if entry.is_dir(follow_symlinks=False):
                                if depth >= MAX_SCAN_DEPTH or len(stack) + directories >= MAX_SCAN_DIRS:
                                    limited = True
                                else:
                                    stack.append((path, depth + 1))
                            elif entry.is_file(follow_symlinks=False):
                                modified = entry.stat(follow_symlinks=False).st_mtime
                                if start < modified <= end:
                                    found += 1
                                    changed.append((modified, path.relative_to(root).as_posix()))
                                    changed.sort(key=lambda item: (-item[0], item[1]))
                                    del changed[MAX_FILES:]
                        except (OSError, ValueError, RuntimeError):
                            incomplete = True
            except (OSError, ValueError, RuntimeError):
                incomplete = True
        for modified, name in changed:
            local_time = datetime.fromtimestamp(modified).astimezone()
            lines.append(f'- {_text(name, 160)} ({local_time:%m-%d %H:%M})')
        if not changed:
            lines.append('לא נמצאו קבצים ששונו בטווח הזמן ' +
                         ('בחלק שנבדק.' if limited or incomplete else 'בפרויקט שנבדק.'))
        if found > len(changed):
            lines.append(f'נמצאו {found} קבצים; מוצגים לכל היותר {MAX_FILES}.')
        if limited or incomplete:
            lines.append('הסריקה חלקית: מגבלת זמן/כמות/עומק או קבצים שאינם נגישים.')
        lines.append('מטא־נתונים בלבד; ללא תוכן קבצים, קישורים סמליים, סודות, venv, מטמון או node_modules.')
        return lines
