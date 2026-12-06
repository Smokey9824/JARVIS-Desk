import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
SRC = str(Path(__file__).resolve().parent.parent / "src")
sys.path.insert(0, SRC)
# Child Python processes started by tests import jarvis from src/ too.
os.environ["PYTHONPATH"] = os.pathsep.join(p for p in (SRC, os.environ.get("PYTHONPATH", "")) if p)

import pytest

@pytest.fixture(autouse=True)
def isolated_user_data(monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))

@pytest.fixture(autouse=True)
def no_real_speech_in_tests(monkeypatch):
    from jarvis.audio import local_tts
    monkeypatch.setattr(local_tts, "speak", lambda *args, **kwargs: None)
