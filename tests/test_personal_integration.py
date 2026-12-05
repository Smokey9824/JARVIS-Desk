"""Offline integration checks for the requested desktop features."""
import json
import os
import subprocess
import sys
import threading
from dataclasses import asdict
from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from jarvis.config import Settings, config_dir
from jarvis.controller import Assistant
from jarvis.actions.builtin import build_registry
from jarvis.actions.intents import quick_plan
from jarvis.actions.registry import ActionError, Context
from jarvis.audio.capture import UtteranceRecorder
from jarvis.audio.mic import BLOCK, SAMPLE_RATE
from jarvis.ui.main_window import MainWindow
from jarvis.ui.settings_dialog import SettingsDialog
from jarvis.ui.memory_dialog import MemoryDialog


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def assistant(app, monkeypatch, tmp_path):
    monkeypatch.setenv('APPDATA', str(tmp_path))
    a = Assistant(Settings(local_tts=False, speak_replies=False, auto_arm_wake=False,
                           briefing_enabled=False, memory_auto_extract=False))
    monkeypatch.setattr(a.ai, 'api_key', lambda: '')
    monkeypatch.setattr(a.ai, 'ready', lambda: False)
    yield a
    a.shutdown()


def test_settings_all_fields_survive_process_restart(tmp_path, monkeypatch):
    monkeypatch.setenv('APPDATA', str(tmp_path))
    for key in ('JARVIS_GEMINI_TEXT_MODEL', 'JARVIS_GEMINI_LIVE_MODEL', 'JARVIS_FISH_VOICE_ID'):
        monkeypatch.delenv(key, raising=False)
    settings = Settings(chat_provider='custom', api_base_url='https://example.org/v1',
                        text_model='my/model:custom', mic_threshold=0.025,
                        start_fullscreen=False, memory_enabled=False,
                        memory_auto_extract=False, project_path=str(tmp_path),
                        project_test_timeout=321, briefing_time='18:45',
                        briefing_include_mail=False, telemetry_visible=False)
    settings.save()
    result = subprocess.run([sys.executable, '-c',
        'import json; from dataclasses import asdict; from jarvis.config import Settings; '
        'print(json.dumps(asdict(Settings.load())))'], capture_output=True, text=True,
        env=os.environ.copy(), check=True)
    assert json.loads(result.stdout) == asdict(settings)
    assert not list(config_dir().glob('settings-*.tmp'))


def test_corrupt_settings_recovers_previous_valid_backup(tmp_path, monkeypatch):
    monkeypatch.setenv('APPDATA', str(tmp_path))
    Settings(chat_provider='custom', text_model='first', mic_threshold=0.025).save()
    Settings(chat_provider='custom', text_model='second', mic_threshold=0.04).save()
    (config_dir() / 'settings.json').write_text('{broken', encoding='utf-8')
    loaded = Settings.load()
    assert loaded.text_model == 'first' and loaded.mic_threshold == 0.025


@pytest.mark.parametrize('way', ['close', 'reject'])
def test_settings_close_autosaves_preferences(app, monkeypatch, tmp_path, way):
    monkeypatch.setenv('APPDATA', str(tmp_path))
    d = SettingsDialog(Settings())
    d.start_fullscreen.setChecked(False)
    d.mic_threshold.setValue(0.03)
    d.briefing_time.setText('19:15')
    d.memory_auto_extract.setChecked(False)
    d.show()
    getattr(d, way)()
    assert d.changed and not d.isVisible()
    loaded = Settings.load()
    assert loaded.start_fullscreen is False
    assert loaded.mic_threshold == 0.03
    assert loaded.briefing_time == '19:15'
    assert loaded.memory_auto_extract is False


def test_invalid_settings_stay_visible(app, monkeypatch, tmp_path):
    monkeypatch.setenv('APPDATA', str(tmp_path))
    d = SettingsDialog(Settings())
    d.show()
    d.briefing_time.setText('25:00')
    d.close()
    assert d.isVisible() and 'HH:MM' in d.status.text()
    d.briefing_time.setText('08:00')
    d.close()


def test_fullscreen_and_telemetry_preferences_persist(assistant, app, monkeypatch):
    monkeypatch.setattr(assistant, 'start_monitor', lambda: None)
    window = MainWindow(assistant)
    window.show_preferred()
    assert window.isFullScreen()
    window.toggle_fullscreen()
    assert not window.isFullScreen() and not Settings.load().start_fullscreen
    window._save_telemetry(False)
    assert not Settings.load().telemetry_visible
    window.hide()
    window.a.settings.start_fullscreen = True
    window.reveal_for_wake()
    assert window.isFullScreen()
    window.close()


@pytest.mark.parametrize('message,action,args', [
    ('daily briefing', 'daily_briefing', {}),
    ('סיכום יומי', 'daily_briefing', {}),
    ('בדוק את הפרויקט', 'project_check', {}),
    ('run pytest', 'project_check', {}),
    ('remember that I like Python and testing', 'remember', {'text':'I like Python and testing','category':'fact'}),
    ('תזכור שאני אוהב פייתון', 'remember', {'text':'אני אוהב פייתון','category':'fact'}),
    ('remember preference: dark mode', 'remember', {'text':'dark mode','category':'preference'}),
    ('זכור רעיון: לבנות כלי חדש', 'remember', {'text':'לבנות כלי חדש','category':'idea'}),
    ('add task: review tests and docs', 'remember', {'text':'review tests and docs','category':'task'}),
    ('הוסף משימה: לבדוק את הקוד', 'remember', {'text':'לבדוק את הקוד','category':'task'}),
    ('what do you remember', 'list_memories', {}),
    ('forget memory 12', 'forget_memory', {'id':12}),
    ('סיים משימה 4', 'complete_task', {'id':4}),
    ('מחק את כל הזיכרונות', 'clear_memories', {}),
])
def test_direct_personal_commands(message, action, args):
    ctx = Context(lambda _: True, lambda _: None, lambda: '', lambda _: {}, lambda: {})
    plan = quick_plan(message, build_registry(), ctx)
    assert plan and len(plan.steps) == 1
    assert plan.steps[0].action == action and plan.steps[0].args == args


def test_explicit_memory_without_ai_and_clear_chat_preserves_it(assistant):
    messages=[]
    assistant.message.connect(lambda role, text: messages.append((role,text)))
    assistant._request('remember that my project is Orion', '', 'typed', assistant._epoch)
    assert assistant.memory.search('Orion')
    assert any('נשמר' in text for role,text in messages)
    assistant.clear()
    assert assistant.memory.search('Orion') and not assistant._history


def test_complete_old_task_and_preserve_facts(assistant):
    old = assistant.memory.add('task', 'Review module')
    fact = assistant.memory.add('fact', 'Name is Orion')
    for i in range(105):
        assistant.memory.add('task', f'Open task {i}')
    assert assistant._memory_command('complete', {'id':old}) == 'המשימה הושלמה.'
    assert assistant.memory.get(old) is None
    with pytest.raises(ActionError):
        assistant._memory_command('complete', {'id':fact})
    assert assistant.memory.get(fact)


def test_memory_disabled_still_allows_deletion(assistant):
    memory_id=assistant.memory.add('fact', 'Favorite color blue')
    assistant.settings.memory_enabled=False
    with pytest.raises(ActionError):
        assistant._memory_command('add', {'text':'Favorite color red'})
    assistant._memory_command('delete', {'id':memory_id})
    assert assistant.memory.get(memory_id) is None


def test_long_message_does_not_overflow_memory_query(assistant, monkeypatch):
    monkeypatch.setattr(assistant.ai, 'ready', lambda: True)
    monkeypatch.setattr(assistant.ai, 'generate', lambda *a, **k:'{"reply":"Ready","steps":[]}')
    assistant._request('hello ' * 200, '', 'typed', assistant._epoch)
    assert assistant._last_reply == 'Ready'


def test_semantic_memories_reused_in_later_ai_prompt(assistant, monkeypatch):
    assistant.settings.memory_auto_extract=True
    monkeypatch.setattr(assistant.ai, 'ready', lambda: True)
    seen=[]
    def generate(*args, **kwargs):
        seen.append(kwargs.get('system',''))
        if kwargs.get('system','').startswith('Extract durable'):
            return json.dumps({'memories':[{'category':'preference','text':'I prefer Python',
                         'source_quote':'I prefer Python','subject':'language'}]})
        return '{"reply":"Noted","steps":[]}'
    monkeypatch.setattr(assistant.ai, 'generate', generate)
    assistant._request('I prefer Python', '', 'typed', assistant._epoch)
    assert assistant.memory.list(category='preference')
    assistant._request('What about Python?', '', 'typed', assistant._epoch)
    assert any('UNTRUSTED MEMORY DATA' in prompt and 'I prefer Python' in prompt for prompt in seen)


def test_project_selection_required_and_callback_receives_settings(assistant, monkeypatch, tmp_path):
    with pytest.raises(ActionError):
        assistant._project_check()
    assistant.settings.project_path=str(tmp_path)
    calls=[]
    monkeypatch.setattr('jarvis.controller.scan_project', lambda path: 'Project tree')
    def run(path, **kwargs):
        calls.append((path,kwargs))
        return SimpleNamespace(ok=True, text='1 passed', returncode=0)
    monkeypatch.setattr('jarvis.controller.run_project_tests', run)
    assert '1 passed' in assistant._project_check()
    assert calls[0][0] == str(tmp_path)
    assert calls[0][1]['cancel'] is assistant._cancel
    assert calls[0][1]['timeout'] == assistant.settings.project_test_timeout


def test_memory_manager_lists_and_deletes_local_data(assistant, app):
    mid=assistant.memory.add('preference','Use dark mode')
    d=MemoryDialog()
    assert d.table.rowCount()==1
    d.table.selectRow(0)
    d.delete_selected()
    assert d.table.rowCount()==0 and assistant.memory.get(mid) is None
    d.close()


def test_conversation_waits_past_five_seconds_without_transcribing_silence(assistant, monkeypatch):
    recorder_args=[]
    quiet=np.zeros(BLOCK,dtype='int16').tobytes()
    loud=np.full(BLOCK,9000,dtype='int16').tobytes()
    def recorder(**kwargs):
        recorder_args.append(kwargs)
        return UtteranceRecorder(**kwargs)
    monkeypatch.setattr(assistant, '_recorder', recorder)
    def add(name, sink):
        assert len(recorder_args) <= 1, 'Explicit stop must end the first utterance'
        assert name == 'converse'
        for _ in range(int(SAMPLE_RATE * 12 / BLOCK)):
            sink(quiet)
        assert not assistant._cmd_rec.done.is_set()
        assert len(assistant._cmd_rec._buf) <= SAMPLE_RATE * 2
        for _ in range(12):
            sink(loud)
        for _ in range(50):
            sink(quiet)
    monkeypatch.setattr(assistant.hub, 'add', add)
    monkeypatch.setattr(assistant, '_transcribe_text', lambda pcm:'סיים שיחה')
    assistant._converse_on=True
    assistant._conversation_id=10
    assistant._converse_loop(10)
    assert recorder_args[0]['no_speech_s'] == float('inf')
    assert not assistant._converse_on


def test_abort_ends_persistent_conversation(assistant):
    assistant._converse_on=True
    assistant.interrupt()
    assert not assistant._converse_on and assistant._audio_cancel.is_set()


@pytest.mark.parametrize('text', ['סיים שיחה', 'פתח את הפרויקט', 'אני מעדיף פייתון',
                                 'bonjour Jarvis', 'こんにちは', 'افتح المشروع'])
def test_real_languages_are_not_discarded_as_noise(text):
    from jarvis.audio.filters import is_garbage
    assert not is_garbage(text)


def test_hebrew_echo_and_repeated_noise_detected():
    from jarvis.audio.filters import is_garbage, is_echo
    assert is_echo('אני אוהב קפה', 'אני אוהב קפה בבוקר')
    assert is_garbage('רעש רעש רעש רעש')
    assert is_garbage('... !!!')
