"""Opt-in app-native IMAP notifications, active only while this desktop app is open.

No agent scheduling, AI calls, message sending, link following or mailbox changes.
"""
from __future__ import annotations

from collections import deque
import time


class MailWatcher:
    def __init__(self, settings_get, fetch, notify, log):
        self.settings_get=settings_get
        self.fetch=fetch
        self.notify=notify
        self.log=log
        self._account=None
        self._seen=set()
        self._order=deque()
        self._baseline=False
        self._had_error=False

    def reset(self):
        self._seen.clear()
        self._order.clear()
        self._baseline=False

    def check_once(self):
        s=self.settings_get()
        if not (s.email_watch and s.pc_control and s.imap_host and s.imap_user):
            self._account=None
            self.reset()
            return
        account=(s.imap_host,s.imap_user,s.imap_folder)
        if account != self._account:
            self._account=account
            self.reset()
        messages=self.fetch()
        self._had_error=False
        if not self._baseline:
            self._record(messages)
            self._baseline=True
            self.log('ok','Read-only inbox watch ready. Existing messages form a baseline; new suspicious messages will be highlighted.')
            return
        for m in reversed(messages):
            if m['id'] in self._seen:
                continue
            subject=m.get('subject','(no subject)')[:250]
            sender=m.get('from','(unknown)')[:250]
            flags=m.get('indicators') or []
            if flags:
                self.notify(f"New email worth reviewing (heuristic, not a verified threat): {subject}\nFrom: {sender}\nIndicators: {'; '.join(flags)}\nNothing was opened, downloaded or changed.")
            else:
                self.log('info',f'New inbox message: {subject} — {sender}')
        self._record(messages)

    def _record(self,messages):
        for m in messages:
            key=m['id']
            if key not in self._seen:
                self._seen.add(key)
                self._order.append(key)
        while len(self._order)>5000:
            self._seen.discard(self._order.popleft())

    def run(self, stop):
        next_check=0.0
        while not stop.wait(1):
            s=self.settings_get()
            if not s.email_watch:
                self._account=None
                self.reset()
                next_check=0.0
                continue
            if time.monotonic()<next_check:
                continue
            next_check=time.monotonic()+max(30,min(3600,s.email_poll_seconds))
            try:
                self.check_once()
            except Exception:
                if not self._had_error:
                    self.log('warn','Inbox watch could not connect. Check IMAP/app-password Settings; it will retry while the app is open.')
                    self._had_error=True
