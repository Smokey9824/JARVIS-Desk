import threading
import time
import numpy as np
import pytest
from PySide6.QtWidgets import QApplication
from jarvis.controller import Assistant
from jarvis.config import Settings
from jarvis.providers import errors
from jarvis.audio.capture import UtteranceRecorder
from jarvis.audio.wake import matches_wake
from jarvis.audio.mic import BLOCK, SAMPLE_RATE


@pytest.fixture
def assistant(monkeypatch):
    app = QApplication.instance() or QApplication([])
    a = Assistant(Settings(local_tts=False, speak_replies=False))
    monkeypatch.setattr(a.ai, 'api_key', lambda: 'K')
    monkeypatch.setattr(a.ai, 'ready', lambda: True)
    monkeypatch.setattr(a.ai, 'stt_ready', lambda: True)
    yield a
    a.shutdown()


def test_cancel_does_not_poison_next_transcription(assistant, monkeypatch):
    a=assistant
    a.cancel()
    old_request=a._cancel
    seen=[]
    monkeypatch.setattr(a.ai, 'transcribe_wav', lambda *args, **kw: seen.append(kw['cancel']) or 'open youtube')
    assert a._transcribe_text(b'\x00\x00'*1000) == 'open youtube'
    assert old_request.is_set() and not seen[0].is_set()
    assert seen[0] is not old_request
    assert not a._tx_failed


def test_transcription_cancellation_not_error(assistant, monkeypatch):
    def stopped(*args, **kwargs):
        raise errors.Cancelled('Stopped')
    monkeypatch.setattr(assistant.ai, 'transcribe_wav', stopped)
    assert assistant._transcribe_text(b'\x00'*1000) == ''
    assert not assistant._tx_failed


def test_new_request_gets_new_cancel_event(assistant, monkeypatch):
    a=assistant
    a.cancel()
    old=a._cancel
    monkeypatch.setattr(a, '_request', lambda *args: None)
    assert a.submit_text('hello')
    assert old.is_set() and a._cancel is not old and not a._cancel.is_set()
    a._finish_request()


def test_wake_starts_persistent_conversation(assistant, monkeypatch):
    a=assistant
    class Detector:
        paused=False
        def pause(self,value): self.paused=value
        def stop(self): pass
    a._wake_det=Detector()
    a._wake_on=True
    calls=[]
    monkeypatch.setattr(a,'_speak',lambda *args:None)
    def start(on):
        calls.append(on)
        a._converse_on=on
        return on
    monkeypatch.setattr(a,'toggle_converse',start)
    a._wake_flow()
    assert calls == [True] and a._wake_det.paused
    assert a._conversation_from_wake


def test_confirmation_ignores_stale_answer(assistant):
    a=assistant
    a.settings.auto_approve_sensitive = False
    a.answer_confirm(True)
    assert not a._confirm_answer
    result=[]
    t=threading.Thread(target=lambda:result.append(a._ask_confirm('Delete selected file?')))
    t.start()
    end=time.monotonic()+1
    while not a._confirm_pending and time.monotonic()<end: time.sleep(.005)
    a.answer_confirm(False)
    t.join(2)
    assert result == [False] and not a._confirm_pending
    a.answer_confirm(True)
    assert not a._confirm_answer


def test_literal_hi_and_hey_wake():
    assert matches_wake('hi jarvis') and matches_wake('hey jarvis')
    assert matches_wake('Hello Jarvis')
    assert matches_wake('WAKE UP') and matches_wake('please wake up')
    assert not matches_wake('hi john') and not matches_wake('jarvis')


@pytest.mark.parametrize('text', ['thanks', 'thank you', 'Thanks.', 'thank you!',
                                  'thank you, Jarvis', 'thank you very much'])
def test_thanks_ends_voice_only(text):
    assert Assistant._ends_voice_conversation(text)


def test_voice_thanks_rearms_wake_even_when_startup_auto_arm_is_off(assistant, monkeypatch):
    assistant._converse_on = True
    assistant._wake_on = False
    assistant._wake_loading = False
    assistant.settings.auto_arm_wake = False
    calls = []
    monkeypatch.setattr(assistant, '_converse_off', lambda: setattr(assistant, '_converse_on', False))
    monkeypatch.setattr(assistant, 'toggle_wake', lambda on: calls.append(on) or True)
    assistant._sleep_after_voice_thanks()
    assert not assistant._converse_on and calls == [True]


def test_voice_thanks_announces_sleep_until_wake_phrase(assistant, monkeypatch):
    assistant._converse_on = True
    assistant._wake_on = True
    notices = []
    logs = []
    monkeypatch.setattr(assistant, '_converse_off', lambda: setattr(assistant, '_converse_on', False))
    assistant.notice.connect(notices.append)
    assistant.log.connect(lambda level, text: logs.append((level, text)))
    assistant._sleep_after_voice_thanks()
    assert not assistant._converse_on
    assert any("HEY JARVIS" in text and "WAKE UP" in text for text in notices)
    assert any("THANK YOU detected" in text for _, text in logs)


def test_typed_thanks_is_not_conversation_sleep(assistant, monkeypatch):
    assistant._converse_on = False
    monkeypatch.setattr(assistant, '_request', lambda *args: None)
    assert assistant.submit_text('thanks', 'typed')
    assert not assistant._converse_on
    assistant._finish_request()


def test_silence_buffer_bounded_and_voice_can_start_later():
    r=UtteranceRecorder(no_speech_s=3600,max_s=20)
    quiet=np.zeros(BLOCK,dtype='int16').tobytes()
    loud=np.full(BLOCK,6000,dtype='int16').tobytes()
    for _ in range(1000): r.feed(quiet)
    assert not r.done.is_set() and len(r._buf)<=SAMPLE_RATE*2
    for _ in range(10):r.feed(loud)
    assert r.heard_speech and not r.done.is_set()


def test_hebrew_confirm_parsing():
    assert Assistant.is_yes('כן') and Assistant.is_yes('מאשר')
    assert not Assistant.is_yes('לא') and not Assistant.is_yes('כן אבל בטל')
