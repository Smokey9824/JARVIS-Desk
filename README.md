<div align="center">

<img width="2400" height="680" alt="image" src="https://github.com/user-attachments/assets/7b4d29da-6e39-4e52-a9a5-ff544a810c41" />

**A local-first voice assistant and heads-up display for Windows.**

Talk to your PC, search the live web, read the world news, manage files and projects, and keep a long-term memory, all from a single HUD. You choose the AI provider and decide which permissions it gets.

![Version](https://img.shields.io/badge/version-1.0.0-00e5ff)
![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-lightgrey)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-3776ab)
![Providers](https://img.shields.io/badge/AI-Gemini%20%7C%20OpenAI%20%7C%20Claude%20%7C%20Ollama%20%7C%20more-8a2be2)
![License](https://img.shields.io/badge/license-MIT-green)


**[⬇️ Download](../../releases/latest)** · [How to use](#how-to-use-start-every-request-with-jarvis) · [User guide](#user-guide) · [Features](#features) · [Quick start](#quick-start) · [Voice](#voice-and-wake-word) · [Commands](#example-commands) · [Security](#security-and-privacy-model) · [Development](#development) · [Full manual](docs/USER_GUIDE.md) · [Changelog](CHANGELOG.md)

</div>

---

> JARVIS is a desktop application that runs on your machine. It is not a hosted service, and nothing reaches your PC from the outside. The **[User guide](#user-guide)** below walks you through installing and using it; every setting is described in the **[full manual](docs/USER_GUIDE.md)**.

<p align="center"><img src="docs/images/hud.png" alt="The JARVIS HUD" width="900" /></p>

## How to use: start every request with "JARVIS"

JARVIS only answers spoken requests that **begin with the word JARVIS**, so it ignores background chatter, TV and conversations that aren't meant for it.

| ✅ Works | ❌ Ignored |
|---|---|
| **JARVIS**, what time is it? | What time is it? |
| **JARVIS**, open Chrome | Open Chrome |
| **JARVIS**, world news | World news |
| **JARVIS**, remind me in 20 minutes to stretch | Remind me in 20 minutes to stretch |

- "Hey Jarvis" works too.
- Say it in one breath ("Jarvis, what time is it?"), or say "Jarvis", wait for the greeting, then ask.
- Once a conversation has started, **follow-up questions don't need the name**. After 20 seconds of silence JARVIS goes back to waiting for "Jarvis".
- **Typed** messages in the chat box don't need it.
- End the conversation with "stop listening", "thank you", **END CHAT** or **Esc**.
- To turn this off: **Settings → General → Voice name gate**.

## User guide

A step-by-step walkthrough with pictures, from installing JARVIS to talking to it every day.

### 1. Install

1. Download **`JARVIS-Desk-Setup.exe`** from the [Releases](../../releases) page.
2. Run it. Windows SmartScreen may warn about an unsigned app; choose **More info → Run anyway** if you trust the source.
3. Choose the options you want:
   - **Desktop shortcut**
   - **Start JARVIS when I sign in to Windows**: JARVIS is ready to hear "Jarvis" as soon as you log in.
4. At the end, keep **Launch JARVIS Desk** checked and click **Finish**.

No administrator rights are needed to install. JARVIS installs for your user only and appears in **Settings → Apps** like any other program, with a normal uninstaller.

> **Run as administrator.** On its first start JARVIS asks Windows for administrator rights once (a UAC prompt), so it can manage apps and settings for you. After that it starts without any prompt. You can turn this off in **Settings → General → Run JARVIS as administrator**.

### 2. The setup wizard (first launch)

The first time JARVIS opens, a short wizard sets everything up. The orange numbers in each picture show what to click, in order. You can go **Back** at any step and change every choice later in **Settings**.

#### Step 1 · Terms of use

<p align="center"><img src="docs/images/guide-setup-1-terms.png" alt="Step 1: terms of use" width="640" /></p>

1. Read the terms and tick **I have read and accept the terms of use**.
2. Click **Next**.

#### Step 2 · Choose your AI

Pick **one** of the two options.

<table>
<tr>
<td width="50%" valign="top"><img src="docs/images/guide-setup-2-cloud.png" alt="Cloud AI" /></td>
<td width="50%" valign="top"><img src="docs/images/guide-setup-2-local.png" alt="Local AI" /></td>
</tr>
<tr>
<td valign="top"><b>Cloud AI</b> (fast, works on any PC)
<ol>
<li>Select <b>Cloud AI</b>.</li>
<li>Choose a <b>Provider</b> (Google Gemini, OpenAI, Claude, Groq…).</li>
<li>Paste your <b>API key</b>. The blue link under the box opens the page where you get one.</li>
<li>Pick a <b>Model</b> (the suggested one is fine).</li>
<li>Click <b>Next</b>.</li>
</ol></td>
<td valign="top"><b>Local AI</b> (free and private, needs a strong PC)
<ol>
<li>Select <b>Local AI</b>.</li>
<li>Pick a model. The list shows how much space and memory each one needs; pick a smaller one for a weaker PC.</li>
<li>Click <b>Next</b>.</li>
</ol></td>
</tr>
</table>

#### Step 3 · Local AI (only if you chose Local AI)

<p align="center"><img src="docs/images/guide-setup-3-local-ai.png" alt="Step 3: install local AI" width="640" /></p>

1. Click **Install Ollama and download the model**. JARVIS installs Ollama for you; you don't need to download anything yourself.
2. Wait for the progress bar to finish (a few minutes, depending on your connection), then click **Next**.

#### Step 4 · Voice input

<p align="center"><img src="docs/images/guide-setup-4-voice-input.png" alt="Step 4: voice input" width="640" /></p>

1. Choose the **Service** that turns your speech into text. **Groq Whisper** is recommended: fast, accurate, with a free tier.
2. Paste its **API key** (get a free one at [console.groq.com](https://console.groq.com/keys)).
3. Click **Next**.

#### Step 5 · Microphone and wake word

<p align="center"><img src="docs/images/guide-setup-5-microphone.png" alt="Step 5: microphone" width="640" /></p>

1. Choose your **Microphone**. **Automatic** is recommended: it skips silent virtual microphones such as Voicemod.
2. Say something. The **Level** bar should move. If it doesn't, pick a different microphone.
3. Keep **Wake on "Jarvis"** ticked, so saying "Jarvis" is enough.
4. Keep **Listen for the wake word as soon as JARVIS starts** ticked, so you never have to press a button.

Windows asks for microphone permission once; allow it.

#### Step 6 · JARVIS's voice

<p align="center"><img src="docs/images/guide-setup-6-voice.png" alt="Step 6: JARVIS voice" width="640" /></p>

1. Paste a [Fish Audio](https://fish.audio) **API key**.
2. Paste the **Voice ID** of the voice you like (it's on the voice's page on Fish Audio).
3. Or tick **Skip** to use the built-in Windows voice. You can add Fish Audio later in Settings.

#### Step 7 · Ready

<p align="center"><img src="docs/images/guide-setup-7-ready.png" alt="Step 7: ready" width="640" /></p>

1. Click **Finish**. The HUD opens and JARVIS is listening for its name. Your keys are saved in Windows Credential Manager, never in a file.

### 3. Get to know the HUD

<p align="center"><img src="docs/images/guide-hud-controls.png" alt="The HUD controls" width="900" /></p>

| # | Control | What it does |
|---|---|---|
| 1 | **WAKE** | Listens for "Jarvis". It turns on by itself when JARVIS starts (the button then says **WAKE ARMED**). |
| 2 | **CONVERSE** | Starts a hands-free conversation without the wake word. While talking it becomes **END CHAT**. |
| 3 | **RECORD** | Push-to-talk: click, say your request, then click again (or press **Ctrl+Space**) to send it. |
| 4 | **MUTE VOICE** | Turns off every listening mode at once. Click again to unmute. |
| 5 | **Chat box** | Type a request and press **Enter**. Typed requests never need the name. |
| 6 | **SETTINGS** | Change your AI, keys, voice, microphone and permissions. |

Also on the screen:

| Area | What it shows |
|---|---|
| **Energy core** (center) | JARVIS's state: **STANDING BY**, **LISTENING**, **PROCESSING** or **SPEAKING**. The rings show CPU, RAM and disk use. |
| **Status chips** (top) | What is armed right now: microphone, screen, camera, PC control, GitHub and barge-in. |
| **Command stream** | The conversation, above the chat box. **CLEAR** (top right) empties it. |
| **Activity log** (bottom right) | Every step JARVIS takes, including what it heard. The first place to look when something goes wrong. |
| **Side panels** | Live CPU, memory and GPU telemetry and running processes. |

### 4. Talk to JARVIS

With the **WAKE** button armed (it arms itself at startup), JARVIS listens locally for its name. Nothing is sent anywhere until it hears it.

1. Say **"Jarvis, what time is it?"** in one breath, or say **"Jarvis"**, wait for **"Hello, Boss."**, then ask.
2. JARVIS answers out loud and keeps listening. Ask follow-up questions without saying the name again.
3. When you're done, say **"stop listening"** or **"thank you"**, or just stay quiet for 20 seconds. JARVIS goes back to waiting for "Jarvis".

Tips for the best results:

- Speak close to the microphone, in a normal voice.
- Lower music, videos or TV near the mic; JARVIS hears them too.
- Talk over JARVIS while it's speaking to interrupt it (**barge-in**).
- Prefer the keyboard? Type anything in the chat box. Typed requests never need the name.

### 5. Things to ask

| Ask | What happens |
|---|---|
| Jarvis, what time is it? | Answers from your PC's clock |
| Jarvis, play lofi hip hop on YouTube | Opens the first matching video |
| Jarvis, open Discord | Opens the app |
| Jarvis, open my Downloads folder | Opens the folder |
| Jarvis, world news | Reads the latest headlines aloud |
| Jarvis, remind me in 30 minutes to stretch | Sets a reminder |
| Jarvis, volume up / next track | Media keys |
| Jarvis, remember that my monitor is 4K | Saves it to long-term memory |
| Jarvis, look at my screen | Describes what's on your screen |

More in [Example commands](#example-commands) below.

### 6. Settings

Click **SETTINGS** (top right), choose a section on the left, change what you need, then click **Save** (closing the window also saves). After changing your AI or key, click **Test chat connection** to check it works.

| Section | What you can change |
|---|---|
| **AI Providers** | The chat provider, API key and model; **Test chat connection** checks them. |
| **Voice & Audio** | Speech-to-text service, JARVIS's voice (Fish Audio or Windows) and **Language** (JARVIS's reply language, also used as the speech language). |
| **General** | Permissions (**Allow PC actions**, confirmation for sensitive actions), microphone and camera, wake word, voice name gate, run as administrator and update checks. |
| **Memory & Workspace** | View, edit or delete what JARVIS remembers; your project folder. |
| **GitHub · Email · Automation** | Optional integrations: GitHub, read-only mail, daily briefing. |

### 7. Updates

When a new version is released, JARVIS tells you the next time it starts:

<p align="center"><img src="docs/images/guide-update.png" alt="Update available window" width="480" /></p>

1. **Update now** downloads the new version, checks that the file is genuine, installs it and reopens JARVIS. Your settings, memory and keys are kept.
2. **Remind me later** closes the window; JARVIS asks again the next time it starts.

To stop checking, untick **Settings → General → Check for updates when JARVIS starts**.

### 8. Troubleshooting

| Problem | What to do |
|---|---|
| **JARVIS doesn't react to my voice** | Check that **MUTE VOICE** is off and **WAKE** is armed. In **Settings → General → Microphone device**, choose **Automatic** or pick the one you talk into. Speak closer to the mic and turn down any audio playing nearby. |
| **It hears me but does the wrong thing** | Look at the **Activity log**: it shows what JARVIS heard (`Heard: ...`) and every step it took. Set **Settings → Voice & Audio → Language** to the language you speak. |
| **"The request timed out"** | Your provider is slow or out of quota. With a local model, the first answer after startup takes longer while the model loads. |
| **The microphone was disconnected** | Plug it back in; JARVIS reconnects on its own. |
| **Still stuck** | Open `%APPDATA%\JARVIS\jarvis.log` and attach it when you open an [issue](../../issues). It contains the Activity log and microphone levels, never your keys or recordings. |

## Features

| Area | What it does |
|---|---|
| **Voice** | Hands-free wake word ("Jarvis"), continuous conversation, push-to-talk, barge-in (speak over the assistant), local or cloud transcription. |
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
| **Automatic updates** | New versions are announced at startup, with **Update now** or **Remind me later**. |
| **HUD** | A cyan-on-navy interface with a reactive energy core, live telemetry (CPU, RAM, GPU, disk, network), an interactive 3D globe with live satellites, and a status bar that shows which capabilities are armed. |

### Bring your own model

JARVIS is provider-agnostic. Choose the chat provider in **Settings**, and pick speech recognition separately.

- **Chat:** Google Gemini, OpenAI, Anthropic Claude, xAI Grok, Groq, Cerebras, OpenRouter, a local **Ollama** server, or any OpenAI-compatible endpoint.
- **Speech-to-text:** Gemini, OpenAI, Groq, or fully offline **faster-whisper**.
- **Text-to-speech:** Fish Audio, or the built-in Windows voices (no extra key).

A provider is never switched silently. If the one you selected fails, you see the error. Live web answers require the Gemini provider; other providers fall back to opening your browser.

## Quick start

**Requirements:** Windows 10/11 and a microphone for voice features. Python is only needed if you run from source.

### Option A: install (recommended)

Download **`JARVIS-Desk-Setup.exe`** from the [Releases](../../releases) page and run it. The [User guide](#user-guide) above covers the rest.

### Option B: run from source

Python 3.11 or 3.12 with the `py` launcher.

```bat
git clone https://github.com/<your-user>/<your-repo>.git
cd <your-repo>
scripts\run.bat
```

`scripts\run.bat` creates a virtual environment, installs JARVIS and its dependencies from `pyproject.toml`, and launches the app. Keep the console window open on first run so you can read any startup message. Manual install:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e .
python -m jarvis
```

### Build the EXE and installer yourself

```bat
scripts\build_exe.bat
scripts\build_installer.bat
```

`build_exe.bat` runs PyInstaller with `scripts/jarvis.spec` and produces `dist\JARVIS\JARVIS.exe`. `build_installer.bat` packs it with [Inno Setup 6](https://jrsoftware.org/isinfo.php) into `dist\JARVIS-Desk-Setup.exe`, plus its `.sha256` checksum. Offline transcription (`faster-whisper`) is optional and is not bundled; users who want it can run from source with `scripts\install-voice.bat` (or `pip install -e ".[voice]"`).

### Where your data lives

| Data | Location |
|---|---|
| API keys and passwords | Windows Credential Manager, service `JARVIS` |
| Non-secret settings | `%APPDATA%\JARVIS\settings.json` |
| Memory database and other local state | `%APPDATA%\JARVIS\` |
| Troubleshooting log | `%APPDATA%\JARVIS\jarvis.log` |

No key is ever written to the project folder, so the repository is safe to publish.

## Voice and wake word

- **Wake word:** an offline Vosk model (about 40 MB, downloaded once) listens locally for "Jarvis" (and "Hi/Hey Jarvis"). Audio stays on your machine until you start a transcription. An optional openWakeWord backend is also supported.
- **One breath:** "Jarvis, open YouTube" works in one go; the words after the name are kept.
- **Continuous conversation:** after the wake word, JARVIS records a sentence, transcribes it, answers or acts, speaks the reply, and listens again. After 20 seconds of silence it returns to wake standby.
- **Barge-in:** talk while JARVIS is speaking to interrupt it. The sensitivity is adjustable.
- **Name gate:** with *Voice name gate* enabled (the default), a spoken request must begin with "Jarvis". Follow-ups inside a conversation are exempt.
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

See the [full manual](docs/USER_GUIDE.md) for every command and setting.

## Security and privacy model

JARVIS is designed to be conservative about what it can do on its own.

- **Fixed action registry.** The model can only choose from registered actions; it cannot invent tools or run arbitrary code. Anything outside the registry is declined.
- **Explicit permissions.** System actions require **Allow PC actions** in Settings. Sensitive actions (delete, uninstall, shutdown, shell commands) ask for confirmation first, unless you turn that off, and the status bar shows what is armed.
- **No mouse or keyboard control.** JARVIS does not click, type, press shortcuts, or drive other apps. The only keys it can send are volume and media keys (`src/jarvis/system/mediakeys.py`).
- **Local-first media.** Camera and screen previews stay on the machine. A frame is sent to your chosen AI provider only when you ask a question about it, and is never written to disk.
- **Secrets in the OS vault.** Keys live in Windows Credential Manager. Messages that look like API keys are blocked from being sent to the model.
- **Memory is data, not instructions.** Stored memories and file contents are treated as untrusted text and are never allowed to override the assistant's rules.
- **Read-only mail.** IMAP access is read-only, with no sending, deleting, marking as read, or opening attachments.
- **Command execution is opt-in.** `run_command` shows the full command and working directory for separate approval every time, with a timeout.
- **Verified updates.** Updates come only from this repository's GitHub Releases and are installed only when their SHA-256 checksum matches.

## Project layout

```text
.
├── .github/              # CI workflow, issue and pull request templates
├── assets/               # logo and images
├── docs/                 # full manual, screenshots, terms, provider and wake-word sources
├── scripts/              # run, install-voice, build_exe and build_installer scripts, PyInstaller spec, Inno Setup script
├── src/jarvis/
│   ├── actions/          # action registry, intent matcher, planner, built-in actions
│   ├── audio/            # microphone hub, wake word, capture, playback, local TTS
│   ├── providers/        # Gemini, OpenAI-compatible, Ollama, Fish Audio, Gemini Live
│   ├── system/           # monitor, news, briefing, media keys, updater, Ollama setup
│   ├── ui/               # PySide6 HUD, setup wizard, settings, update window, 3D globe
│   ├── vision/           # local screen and camera preview
│   ├── controller.py     # ties input, planning, actions and speech together
│   ├── memory.py         # SQLite long-term memory
│   ├── config.py         # settings model
│   └── version.py        # app version and update source
├── tests/                # pytest suite
├── pyproject.toml        # package metadata, dependencies, pytest and ruff config
├── Makefile              # developer shortcuts
└── mkdocs.yml            # documentation site
```

Adding a capability means registering one `Action` in `src/jarvis/actions/` with a name, a description, typed parameters and a handler. The planner picks it up automatically.

## Development

```bash
pip install -e ".[dev]"
QT_QPA_PLATFORM=offscreen python -m pytest      # 600+ headless tests
ruff check src tests                            # lint
```

With `make` available: `make dev`, `make test`, `make lint`, `make docs`, `make build`, `make installer`.

The tests use mocked HTTP, IMAP and system hooks. They never install or remove real software, touch your microphone, or need API keys. A few tests may fail on non-Windows systems because they exercise Windows-only or UI behavior.

### Releasing an update

Installed copies check this repository's GitHub Releases at startup and offer the update.

1. One-time: set `GITHUB_REPO = "owner/repository"` in [src/jarvis/version.py](src/jarvis/version.py). The repository must be public.
2. Raise `__version__` in [src/jarvis/version.py](src/jarvis/version.py) (for example `1.0.0` → `1.0.1`). It is the only place the version lives; the installer reads it too.
3. Run `scripts\build_exe.bat`, then `scripts\build_installer.bat`. They create `dist\JARVIS-Desk-Setup.exe` and `dist\JARVIS-Desk-Setup.exe.sha256`.
4. On GitHub, open **Releases → Draft a new release**, use the tag `v` + the version (for example `v1.0.1`), describe the changes (shown in the update window), attach both files and publish.

Drafts and pre-releases are never offered.

## Roadmap

- Calendar and tasks (Google Calendar, Todoist) with read-only scopes first
- Semantic memory search (embeddings) for better recall
- More built-in tools: weather, calculator, unit and currency conversion
- Smarter morning briefing (calendar, news topics, open tasks)

The Connected Apps page in Settings lists services whose integration is not implemented yet and marks them **NOT CONNECTED**. See [docs/INTEGRATIONS_CATALOG.md](docs/INTEGRATIONS_CATALOG.md) for the authorization notes behind each one.

## Contributing

Issues and pull requests are welcome (see [CONTRIBUTING.md](CONTRIBUTING.md)). Please keep new actions narrow, typed and permission-gated, add tests next to the existing ones, and never commit keys or personal data.

## License

Released under the [MIT License](LICENSE). See [SECURITY.md](SECURITY.md) to report a vulnerability and [CONTRIBUTING.md](CONTRIBUTING.md) to get started.

## Acknowledgements

[PySide6](https://doc.qt.io/qtforpython-6/), [Vosk](https://alphacephei.com/vosk/), [openWakeWord](https://github.com/dscripka/openWakeWord), [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [Ollama](https://ollama.com/), [Inno Setup](https://jrsoftware.org/isinfo.php), [CelesTrak](https://celestrak.org/) for satellite data, and Google News / BBC RSS feeds.
