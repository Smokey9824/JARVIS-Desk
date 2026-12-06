from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path

import pytest

from jarvis.system import briefing
from jarvis.system.briefing import BriefingService


NOW = datetime(2026, 11, 28, 10, 30)


def _service(tmp_path):
    return BriefingService(tmp_path / 'state' / 'briefing.json')


def _file(path, when, content='not read'):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8')
    stamp = when.timestamp()
    os.utime(path, (stamp, stamp))
    return path


def test_due_at_schedule_catchup_and_build_does_not_mark(tmp_path):
    service = _service(tmp_path)
    assert not service.due('10:30', NOW - timedelta(seconds=1))
    assert service.due('10:30', NOW)
    assert service.due('08:00', NOW)
    service.build('CPU 5%', now=NOW)
    service.build('CPU 5%', now=NOW)
    assert service.due('08:00', NOW)
    assert not service.path.exists()


@pytest.mark.parametrize('schedule', ['', '8:00', '08:0', '24:00', '12:60', 'aa:bb',
                                      ' 08:00', '08:00 ', '08:00:00', '０８:００', None, 800])
def test_invalid_schedule_is_disabled(tmp_path, schedule):
    assert not _service(tmp_path).due(schedule, NOW)


def test_delivery_persists_and_next_local_day_is_due(tmp_path):
    service = _service(tmp_path)
    service.mark_delivered(NOW)
    assert not service.due('08:00', NOW + timedelta(hours=10))
    reopened = BriefingService(service.path)
    assert not reopened.due('08:00', NOW)
    assert reopened.due('08:00', NOW + timedelta(days=1))
    state = json.loads(service.path.read_text(encoding='utf-8'))
    assert state['last_delivered_date'] == '2026-11-28'
    assert datetime.fromisoformat(state['last_delivered_at']).timestamp() == NOW.timestamp()
    assert set(state) == {'last_delivered_date', 'last_delivered_at'}
    assert list(service.path.parent.iterdir()) == [service.path]


def test_existing_instance_observes_another_instance_delivery(tmp_path):
    first = _service(tmp_path)
    second = BriefingService(first.path)
    assert first.due('08:00', NOW)
    second.mark_delivered(NOW)
    assert not first.due('08:00', NOW)


def test_midnight_exact_schedule_and_clock_rollback(tmp_path):
    service = _service(tmp_path)
    before = NOW.replace(hour=23, minute=59, second=59)
    service.mark_delivered(before)
    midnight = before + timedelta(seconds=1)
    assert service.due('00:00', midnight)
    assert not service.due('00:01', midnight)
    service.mark_delivered(midnight)
    assert not service.due('00:00', midnight)
    assert not service.due('00:00', before)  # do not repeat after clock rollback


def test_aware_dates_use_computer_local_timezone(tmp_path):
    service = _service(tmp_path)
    supplied = datetime(2026, 11, 28, 0, 15, tzinfo=timezone(timedelta(hours=9)))
    local = supplied.astimezone()
    assert service.due(local.strftime('%H:%M'), supplied)
    service.mark_delivered(supplied)
    state = json.loads(service.path.read_text())
    assert state['last_delivered_date'] == local.date().isoformat()
    assert not service.due('00:00', supplied)


@pytest.mark.parametrize('raw', ['broken', '[]', '{}', '{"last_delivered_date":"bad"}',
                                'x' * (briefing.MAX_STATE_BYTES + 1)])
def test_corrupt_or_missing_state_is_safe(tmp_path, raw):
    path = tmp_path / 'briefing.json'
    path.write_text(raw)
    service = BriefingService(path)
    assert service.due('08:00', NOW)
    assert 'תדריך יומי' in service.build('', now=NOW)


def test_default_path_is_config_dir(monkeypatch, tmp_path):
    monkeypatch.setattr(briefing, 'config_dir', lambda: tmp_path)
    assert BriefingService().path == tmp_path / 'briefing.json'


def test_failed_atomic_replace_keeps_previous_state_and_cleans_temp(monkeypatch, tmp_path):
    service = _service(tmp_path)
    service.mark_delivered(NOW)
    original = service.path.read_bytes()

    def fail_replace(*args):
        raise OSError('simulated write failure')

    monkeypatch.setattr(briefing.os, 'replace', fail_replace)
    with pytest.raises(OSError):
        service.mark_delivered(NOW + timedelta(days=1))
    assert service.path.read_bytes() == original
    assert list(service.path.parent.iterdir()) == [service.path]
    assert service.due('08:00', NOW + timedelta(days=1))


def test_missing_sources_distinguished_from_empty_sources(tmp_path):
    service = _service(tmp_path)
    report = service.build('', now=NOW)
    assert 'לא התקבל מידע על מצב המערכת' in report
    assert 'הדואר לא מחובר' in report
    assert 'מקור המשימות לא מחובר' in report
    assert 'לא נבחרה תיקיית פרויקט' in report
    empty = service.build('CPU 12%, RAM 40%', messages=[], tasks=[], now=NOW)
    assert 'CPU 12%, RAM 40%' in empty
    assert 'אין הודעות דואר במידע שסופק' in empty
    assert 'לא נמצאו משימות פתוחות במידע שסופק' in empty
    assert 'הדואר לא מחובר' not in empty
    assert 'מקור המשימות לא מחובר' not in empty


def test_missing_folder_or_file_is_not_scanned(tmp_path):
    service = _service(tmp_path)
    for folder in (tmp_path / 'missing', _file(tmp_path / 'plain.txt', NOW)):
        report = service.build('OK', project_path=str(folder), now=NOW)
        assert 'אינה קיימת או אינה נגישה' in report


def test_initial_file_window_is_24h_and_metadata_only(monkeypatch, tmp_path):
    project = tmp_path / 'project'
    _file(project / 'fresh.py', NOW - timedelta(hours=1), 'DO_NOT_DISCLOSE_CONTENT')
    _file(project / 'old.py', NOW - timedelta(hours=25))
    _file(project / 'boundary.py', NOW - timedelta(hours=24))
    _file(project / 'future.py', NOW + timedelta(hours=1))
    original = Path.open

    def prohibit_project_reads(path, *args, **kwargs):
        if path.is_relative_to(project):
            raise AssertionError('file contents must not be read')
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', prohibit_project_reads)
    report = _service(tmp_path).build('OK', str(project), now=NOW)
    assert 'fresh.py' in report
    assert 'old.py' not in report and 'boundary.py' not in report and 'future.py' not in report
    assert 'DO_NOT_DISCLOSE_CONTENT' not in report
    assert 'מטא־נתונים בלבד' in report


def test_file_window_uses_last_actual_delivery_across_restarts(tmp_path):
    project = tmp_path / 'project'
    delivered = NOW - timedelta(days=3)
    _file(project / 'two_days_ago.py', NOW - timedelta(days=2))
    _file(project / 'already_delivered.py', delivered)
    service = _service(tmp_path)
    service.mark_delivered(delivered)
    reopened = BriefingService(service.path)
    report = reopened.build('OK', str(project), now=NOW)
    assert 'two_days_ago.py' in report
    assert 'already_delivered.py' not in report
    assert reopened.due('08:00', NOW)  # report construction still never marks


def test_directory_and_filename_exclusions(tmp_path):
    project = tmp_path / 'project'
    excluded_dirs = ['.git', 'venv', '.venv', 'cache', '.cache', '__pycache__',
                     'node_modules', '.pytest_cache', '.ssh', 'secrets', 'credentials']
    for index, directory in enumerate(excluded_dirs):
        _file(project / directory / f'hidden_{index}.py', NOW)
    excluded_files = ['.env', '.env.production', 'secrets.json', 'credentials.json',
                      'my_password.txt', 'access_token.json', 'private.pem', 'key.key',
                      'id_rsa', '.npmrc', 'vault.kdbx', '.envrc',
                      'service-account.json', 'api_key.json']
    for name in excluded_files:
        _file(project / name, NOW)
    _file(project / 'src' / 'allowed.py', NOW)
    report = _service(tmp_path).build('OK', str(project), now=NOW)
    assert 'src/allowed.py' in report
    assert not any(f'hidden_{index}.py' in report for index in range(len(excluded_dirs)))
    assert not any(name in report for name in excluded_files)


def test_symlinks_and_symlinked_project_are_excluded(tmp_path):
    project = tmp_path / 'project'
    outside = tmp_path / 'outside'
    outside_file = _file(outside / 'private_data.txt', NOW)
    _file(project / 'normal.py', NOW)
    try:
        (project / 'link.txt').symlink_to(outside_file)
        (project / 'linked_dir').symlink_to(outside, target_is_directory=True)
        linked_root = tmp_path / 'alias'
        linked_root.symlink_to(project, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip('symlinks unavailable')
    service = _service(tmp_path)
    report = service.build('OK', str(project), now=NOW)
    assert 'normal.py' in report
    assert 'link.txt' not in report and 'private_data.txt' not in report
    assert 'linked_dir' not in report
    assert 'הוחרגה' in service.build('OK', str(linked_root), now=NOW)
    assert 'הוחרגה' in service.build('OK', str(linked_root / 'src'), now=NOW)


def test_chosen_excluded_subtree_is_not_scanned(tmp_path):
    folder = tmp_path / 'project' / 'node_modules'
    _file(folder / 'should_not_show.py', NOW)
    report = _service(tmp_path).build('OK', str(folder), now=NOW)
    assert 'הוחרגה' in report and 'should_not_show.py' not in report


def test_inaccessible_project_reports_partial_scan(monkeypatch, tmp_path):
    project = tmp_path / 'project'
    _file(project / 'not_visible.py', NOW)

    def inaccessible(*args, **kwargs):
        raise PermissionError('private details should not be reported')

    monkeypatch.setattr(briefing.os, 'scandir', inaccessible)
    report = _service(tmp_path).build('OK', str(project), now=NOW)
    assert 'הסריקה חלקית' in report and 'בחלק שנבדק' in report
    assert 'private details' not in report and 'not_visible.py' not in report


def test_file_entry_and_time_budgets_are_reported(monkeypatch, tmp_path):
    project = tmp_path / 'project'
    for index in range(10):
        _file(project / f'file{index}.py', NOW)
    service = _service(tmp_path)
    monkeypatch.setattr(briefing, 'MAX_SCAN_ENTRIES', 2)
    report = service.build('OK', str(project), now=NOW)
    assert report.count('.py (') <= 2
    assert 'הסריקה חלקית' in report
    ticks = iter([0, 100])
    monkeypatch.setattr(briefing.time, 'monotonic', lambda: next(ticks))
    report = service.build('OK', str(project), now=NOW)
    assert '.py (' not in report
    assert 'הסריקה חלקית' in report and 'בחלק שנבדק' in report


def test_depth_and_directory_budgets(monkeypatch, tmp_path):
    project = tmp_path / 'project'
    _file(project / 'nested' / 'deep.py', NOW)
    monkeypatch.setattr(briefing, 'MAX_SCAN_DEPTH', 0)
    report = _service(tmp_path).build('OK', str(project), now=NOW)
    assert 'deep.py' not in report and 'הסריקה חלקית' in report
    monkeypatch.setattr(briefing, 'MAX_SCAN_DEPTH', 10)
    monkeypatch.setattr(briefing, 'MAX_SCAN_DIRS', 1)
    report = _service(tmp_path).build('OK', str(project), now=NOW)
    assert 'deep.py' not in report and 'הסריקה חלקית' in report


def test_actual_mail_fields_flags_keywords_and_deterministic_ranking(tmp_path):
    messages = [
        {'id': '1', 'uid': '1', 'uidvalidity': '100', 'sequence': 1,
         'from': 'normal@example.com', 'subject': 'Ordinary note', 'date': 'Fri 27 Nov',
         'preview': 'ordinary body', 'indicators': []},
        {'id': '2', 'from': 'work@example.com', 'subject': 'Urgent deadline',
         'date': 'Sat 28 Nov', 'preview': 'meeting soon', 'indicators': []},
        {'id': '3', 'from': 'flagged@example.com', 'subject': 'Review account',
         'date': 'Sat 28 Nov', 'preview': 'supplied preview',
         'indicators': ['Authentication header reports a failure']},
    ]
    service = _service(tmp_path)
    report = service.build('OK', messages=messages, now=NOW)
    assert report.index('Review account') < report.index('Urgent deadline') < report.index('Ordinary note')
    assert 'flagged@example.com' in report and 'supplied preview' in report
    assert 'Authentication header reports a failure' in report
    assert 'Sat 28 Nov' in report
    assert 'היוריסטיקה בלבד, לא AI' in report and 'לא הוכחה' in report
    assert report == service.build('OK', messages=list(reversed(messages)), now=NOW)
    assert service.due('08:00', NOW)


def test_mail_ties_are_deterministic_and_missing_fields_safe(tmp_path):
    messages = [{'id': 'b', 'subject': 'Same', 'from': 'b@example.com', 'indicators': []},
                {'id': 'a', 'subject': 'Same', 'from': 'a@example.com', 'indicators': []},
                {}, {'subject': '\u202econtrol\ntext', 'indicators': None}]
    service = _service(tmp_path)
    report = service.build('OK', messages=messages, now=NOW)
    assert report == service.build('OK', messages=messages[::-1], now=NOW)
    assert '\u202e' not in report and '(ללא נושא)' in report


def test_tasks_only_provided_category_task_and_not_closed(tmp_path):
    tasks = [
        {'category': 'task', 'content': 'Open content'},
        {'category': 'task', 'text': 'Open text', 'status': 'in_progress'},
        {'category': 'note', 'content': 'Not a task'},
        {'content': 'No category'},
        {'category': 'task', 'content': 'Completed status', 'status': 'completed'},
        {'category': 'task', 'content': 'Done boolean', 'done': True},
        {'category': 'task', 'content': 'Completed boolean', 'completed': True},
        {'category': 'task', 'content': 'Completed date', 'completed_at': NOW.isoformat()},
        {'category': 'task', 'content': 'Metadata closed', 'metadata': {'status': 'closed'}},
        {'category': 'task', 'title': 'Open title'},
        {'category': 'task', 'value': 'Open value'},
    ]
    service = _service(tmp_path)
    report = service.build('OK', tasks=tasks, now=NOW)
    for text in ['Open content', 'Open text', 'Open title', 'Open value']:
        assert text in report
    for text in ['Not a task', 'No category', 'Completed status', 'Done boolean',
                 'Completed boolean', 'Completed date', 'Metadata closed']:
        assert text not in report
    assert report == service.build('OK', tasks=tasks[::-1], now=NOW)


def test_supplied_source_and_report_bounds(tmp_path):
    service = _service(tmp_path)
    messages = [{'id': str(i), 'subject': 'urgent ' * 1000, 'from': 'a' * 1000,
                 'preview': 'body ' * 1000, 'date': 'd' * 1000,
                 'indicators': ['flag ' * 1000] * 100} for i in range(150)]
    tasks = [{'category': 'task', 'content': 'task ' * 1000} for _ in range(600)]
    report = service.build('snapshot ' * 1000, messages=messages, tasks=tasks, now=NOW)
    assert len(report) <= briefing.MAX_REPORT_CHARS
    assert 'מדגם מוגבל' in report
    assert 'קבצים ששונו בפרויקט' in report
    assert 'משימות פתוחות' in report
    assert not service.path.exists()
