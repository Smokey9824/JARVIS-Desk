<div align="center">

<img src="assets/logo.svg" alt="JARVIS" width="120">

# JARVIS

**A local-first voice assistant and heads-up display for Windows.**

Talk to your PC, search the live web, read the world news, manage files and projects, and keep a long-term memory, all from a single HUD. You choose the AI provider and decide which permissions it gets.

![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue)
![Platform](https://img.shields.io/badge/platform-Windows-lightgrey)
![UI](https://img.shields.io/badge/UI-PySide6-41cd52)
![Providers](https://img.shields.io/badge/AI-Gemini%20%7C%20OpenAI%20%7C%20Claude%20%7C%20Ollama%20%7C%20more-8a2be2)
![Tests](https://img.shields.io/badge/tests-pytest-0a9edc)
![License](https://img.shields.io/badge/license-MIT-green)
<img width="2400" height="680" alt="image" src="https://github.com/user-attachments/assets/57e6b5a1-1bd7-4e43-83ca-3ae52d8984b5" />


[How to use](#how-to-use-start-every-request-with-jarvis) · [Features](#features) · [Quick start](#quick-start) · [Voice](#voice-and-wake-word) · [Commands](#example-commands) · [Security](#security-and-privacy-model) · [Development](#development) · [User Guide](docs/USER_GUIDE.md) · [Changelog](CHANGELOG.md)

</div>

---

> JARVIS is a desktop application that runs on your machine. It is not a hosted service, and nothing reaches your PC from the outside. It understands both English and Hebrew. The full manual is in the **[User Guide](docs/USER_GUIDE.md)**.

## How to use: start every request with "JARVIS"

JARVIS only answers spoken requests that **begin with the word JARVIS**, so it ignores background chatter, TV and conversations that aren't meant for it.

| ✅ Works | ❌ Ignored |
|---|---|
| **JARVIS**, what time is it? | What time is it? |
| **JARVIS**, open Chrome | Open Chrome |
| **JARVIS**, world news | World news |
| **JARVIS**, remind me in 20 minutes to stretch | Remind me in 20 minutes to stretch |

- "Hey Jarvis" works too, and so does the Hebrew spelling of the name.
- The **first sentence** right after the wake phrase is exempt; every sentence after that needs "JARVIS" again.
- **Typed** messages in the chat box don't need it.
- End the conversation with "stop listening", "thank you", **END CHAT** or **Esc**.
- To turn this off: **Settings → Voice name gate**.

## Features

| Area | What it does |
|---|---|
| **Voice** | Hands-free wake word ("Hey Jarvis"), continuous conversation, push-to-talk, barge-in (speak over the assistant), local or cloud transcription. |
| **Name gate** | Spoken requests are only answered when they start with "Jarvis", so background chatter and TV are ignored. Typed text is unaffected. |
| **Live web answers** | Factual and time-sensitive questions are answered from live web search (Gemini grounding), with a short spoken-friendly answer. |
| **World news** | "World news" reads current headlines from RSS feeds aloud and shows them in a HUD panel, with no Google search involved. |
| **YouTube** | "Play X on YouTube" opens the first matching video directly. |
| **PC actions** | Open apps, websites and folders; find, read, write, copy, move and recycle files; list and close processes; volume and media keys; lock, restart and shut down; install or uninstall software through `winget` and Steam. |
| **Screen and camera vision** | Ask what is on your screen or in front of your camera. Frames are analyzed only on explicit request and are never saved to disk. |
| **Long-term memory** | A local SQLite store for facts, preferences, ideas and tasks, with relevance search and automatic classification. You can inspect, edit and delete everything. |
| **Project assistant** | Scan a project, run its `pytest` suite and summarize failures. GitHub status, repo listing and cloning through your existing `gh` login. |
| **Daily briefing and reminders** | A local daily summary, plus timers and reminders ("remind me in 20 minutes to ..."). |
| **Mail review** | Read-only IMAP inbox review and optional new-mail notifications. It never sends, deletes or opens links. |
| **HUD** | A cyan-on-navy interface with a reactive energy core, live telemetry (CPU, RAM, GPU, disk, network), an interactive 3D globe with live satellites, and a status bar that shows which capabilities are armed. |

### Bring your own model

JARVIS is provider-agnostic. Choose the chat provider in **Settings**, and pick speech recognition separately.

- **Chat:** Google Gemini, OpenAI, Anthropic Claude, xAI Grok, Groq, Cerebras, OpenRouter, a local **Ollama** server, or any OpenAI-compatible endpoint.
- **Speech-to-text:** Gemini, OpenAI, Groq, or fully offline **faster-whisper**.
- **Text-to-speech:** Fish Audio, or the built-in Windows voices (no extra key).

A provider is never switched silently. If the one you selected fails, you see the error. Live web answers require the Gemini provider; other providers fall back to opening your browser.

## Quick start

**Requirements:** Windows 10/11 and a microphone for voice features. Python is only needed if you run from source.

### Option A: download the EXE (recommended)

1. Download `JARVIS-windows.zip` from the [Releases](../../releases) page.
2. Extract the **whole folder** (do not move `JARVIS.exe` out of it).
3. Run `JARVIS.exe`. Windows SmartScreen may warn about an unsigned app; choose *More info → Run anyway* if you trust the source.

### Option B: run from source

Python 3.11 or 3.12 with the `py` launcher.

```bat
git clone https://github.com/<your-user>/jarvis.git
cd jarvis
scripts\run.bat
```

`scripts\run.bat` creates a virtual environment, installs JARVIS and its dependencies from `pyproject.toml`, and launches the app. Keep the console window open on first run so you can read any startup message. Manual install:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e .
python -m jarvis
```

### Build the EXE yourself

```bat
scripts\build_exe.bat
```

This runs PyInstaller with `scripts/jarvis.spec` and produces `dist\JARVIS\JARVIS.exe`, plus a ready-to-upload `dist\JARVIS-windows.zip`. Offline transcription (`faster-whisper`) is optional and is not bundled; users who want it can run from source with `scripts\install-voice.bat` (or `pip install -e ".[voice]"`).

### First run

1. Open **SETTINGS → Chat / Vision**, choose a provider, paste your API key and model ID, **Save**, then **Test connection**.
2. Under **Speech**, choose a transcription provider.
3. Say **"Hey Jarvis"**, wait for the greeting, then speak. Or just type in the chat box.

### Where your data lives

| Data | Location |
|---|---|
| API keys and passwords | Windows Credential Manager, service `JARVIS` |
| Non-secret settings | `%APPDATA%\JARVIS\settings.json` |
| Memory database and other local state | `%APPDATA%\JARVIS\` |

No key is ever written to the project folder, so the repository is safe to publish.

## Voice and wake word

- **Wake word:** an offline Vosk model (about 40 MB, downloaded once) listens locally for "Hi/Hey Jarvis". Audio stays on your machine until you start a transcription. An optional openWakeWord backend is also supported.
- **Continuous conversation:** after the wake phrase, JARVIS records a sentence, transcribes it, answers or acts, speaks the reply, and listens again, with no timeout.
- **Barge-in:** talk while JARVIS is speaking to interrupt it. The sensitivity is adjustable.
- **Name gate:** with *Voice name gate* enabled (the default), each spoken request must begin with "Jarvis" (or "Hey Jarvis", or the Hebrew spelling). The first sentence after the wake phrase is exempt.
- **Ending a conversation:** say "stop listening" or "end conversation", press **END CHAT**, or press **Esc**.
- **Mute:** **MUTE VOICE** turns off every listening mode.

## Example commands

```text
Jarvis, what's the weather forecast for Tel Aviv tomorrow?     # live web answer
Jarvis, world news                                              # reads headlines aloud
Jarvis, play lofi hip hop on YouTube                            # opens the first video
Jarvis, open Discord / open my Downloads folder
Jarvis, find the file "invoice" / read the file notes.txt
Jarvis, volume up / next track / set sleep timer for 20 minutes
Jarvis, remember that my monitor is a 27 inch 4K
Jarvis, what do you remember?                                   # lists memories
Jarvis, check my project                                        # runs pytest and summarizes
Jarvis, daily summary
Jarvis, remind me in 30 minutes to stretch
Jarvis, look at my screen and tell me what this error means
Jarvis, check my inbox                                          # read-only
```

Most local commands also work in Hebrew. See the [User Guide](docs/USER_GUIDE.md) for every command and setting.

## Security and privacy model

JARVIS is designed to be conservative about what it can do on its own.

- **Fixed action registry.** The model can only choose from registered actions; it cannot invent tools or run arbitrary code. Anything outside the registry is declined.
- **Explicit permissions.** System actions require **Allow PC actions** in Settings. Sensitive actions (delete, uninstall, shutdown, shell commands) ask for confirmation first, and the status bar shows what is armed.
- **No mouse or keyboard control.** JARVIS does not click, type, press shortcuts, or drive other apps. The only keys it can send are volume and media keys (`src/jarvis/system/mediakeys.py`).
- **Local-first media.** Camera and screen previews stay on the machine. A frame is sent to your chosen AI provider only when you ask a question about it, and is never written to disk.
- **Secrets in the OS vault.** Keys live in Windows Credential Manager. Messages that look like API keys are blocked from being sent to the model.
- **Memory is data, not instructions.** Stored memories and file contents are treated as untrusted text and are never allowed to override the assistant's rules.
- **Read-only mail.** IMAP access is read-only, with no sending, deleting, marking as read, or opening attachments.
- **Command execution is opt-in.** `run_command` shows the full command and working directory for separate approval every time, with no elevation and a timeout.

## Project layout

```text
.
├── .github/              # CI workflow, issue and pull request templates
├── assets/               # logo and images
├── docs/                 # user guide, provider and wake-word sources, integrations catalog
├── scripts/              # run.bat, install-voice.bat, build_exe.bat, PyInstaller spec
├── src/jarvis/
│   ├── actions/          # action registry, intent matcher, planner, built-in actions
│   ├── audio/            # microphone hub, wake word, capture, playback, local TTS
│   ├── providers/        # Gemini, OpenAI-compatible, Ollama, Fish Audio, Gemini Live
│   ├── system/           # monitor, news, briefing, media keys, GitHub, project assistant
│   ├── ui/               # PySide6 HUD, settings, memory dialog, 3D globe
│   ├── vision/           # local screen and camera preview
│   ├── controller.py     # ties input, planning, actions and speech together
│   ├── memory.py         # SQLite long-term memory
│   └── config.py         # settings model
├── tests/                # pytest suite
├── pyproject.toml        # package metadata, dependencies, pytest and ruff config
├── Makefile              # developer shortcuts
└── mkdocs.yml            # documentation site
```

Adding a capability means registering one `Action` in `src/jarvis/actions/` with a name, a description, typed parameters and a handler. The planner picks it up automatically.

## Development

```bash
pip install -e ".[dev]"
QT_QPA_PLATFORM=offscreen python -m pytest      # headless test run
ruff check src tests                            # lint
pre-commit install                              # optional: lint before every commit
```

With `make` available: `make dev`, `make test`, `make lint`, `make docs`, `make build`.

The tests use mocked HTTP, IMAP and system hooks. They never install or remove real software, touch your microphone, or need API keys. A few tests may fail on non-Windows systems because they exercise Windows-only or UI behavior.

## Roadmap

- Calendar and tasks (Google Calendar, Todoist) with read-only scopes first
- Semantic memory search (embeddings) for better recall in Hebrew and English
- More built-in tools: weather, calculator, unit and currency conversion
- Smarter morning briefing (calendar, news topics, open tasks)

The Connected Apps page in Settings lists services whose integration is not implemented yet and marks them **NOT CONNECTED**. See [docs/INTEGRATIONS_CATALOG.md](docs/INTEGRATIONS_CATALOG.md) for the authorization notes behind each one.

## Contributing

Issues and pull requests are welcome (see [CONTRIBUTING.md](CONTRIBUTING.md)). Please keep new actions narrow, typed and permission-gated, add tests next to the existing ones, and never commit keys or personal data.

## License

Released under the [MIT License](LICENSE). See [SECURITY.md](SECURITY.md) to report a vulnerability and [CONTRIBUTING.md](CONTRIBUTING.md) to get started.

## Acknowledgements

[PySide6](https://doc.qt.io/qtforpython-6/), [Vosk](https://alphacephei.com/vosk/), [openWakeWord](https://github.com/dscripka/openWakeWord), [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [CelesTrak](https://celestrak.org/) for satellite data, and Google News / BBC RSS feeds.
