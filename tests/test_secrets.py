"""Saving, closing and relaunching keeps the key. A file-backed keyring stands in for Credential Manager."""
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent / "src"

BACKEND = textwrap.dedent('''
    import json, os, sys
    sys.path.insert(0, %r)
    import keyring
    from keyring.backend import KeyringBackend
    class FileKR(KeyringBackend):
        priority = 99
        path = os.environ["KR_FILE"]
        def _load(self):
            try: return json.load(open(self.path))
            except Exception: return {}
        def get_password(self, s, u): return self._load().get(s + "/" + u)
        def set_password(self, s, u, p):
            d = self._load(); d[s + "/" + u] = p; json.dump(d, open(self.path, "w"))
        def delete_password(self, s, u):
            d = self._load(); d.pop(s + "/" + u, None); json.dump(d, open(self.path, "w"))
    keyring.set_keyring(FileKR())
''') % str(ROOT)


def py(code, env):
    r = subprocess.run([sys.executable, "-I", "-c", BACKEND + textwrap.dedent(code)], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def test_key_survives_relaunch(tmp_path):
    env = {"KR_FILE": str(tmp_path / "kr.json"), "PATH": "", "APPDATA": str(tmp_path)}
    py('from jarvis import secrets_store as s; s.set_secret(s.GEMINI, "AIzaFAKEKEY123")', env)
    assert py('from jarvis import secrets_store as s; print(s.get_secret(s.GEMINI))', env) == "AIzaFAKEKEY123"
    py('from jarvis import secrets_store as s; s.delete_secret(s.GEMINI)', env)
    assert py('from jarvis import secrets_store as s; print(s.has_secret(s.GEMINI))', env) == "False"


def test_failed_storage_is_reported_not_claimed(monkeypatch):
    from jarvis import secrets_store as s

    class Broken:
        def set_password(self, *a): raise RuntimeError("denied")
        def get_password(self, *a): return None

    monkeypatch.setattr(s, "_kr", lambda: Broken())
    with pytest.raises(s.SecretStoreError):
        s.set_secret(s.GEMINI, "k")

    class Lossy:
        def set_password(self, *a): pass
        def get_password(self, *a): return None

    monkeypatch.setattr(s, "_kr", lambda: Lossy())
    with pytest.raises(s.SecretStoreError) as e:
        s.set_secret(s.GEMINI, "k")
    assert "NOT saved" in str(e.value)


def test_empty_key_rejected():
    from jarvis import secrets_store as s
    with pytest.raises(s.SecretStoreError):
        s.set_secret(s.GEMINI, "   ")
