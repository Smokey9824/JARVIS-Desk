<div align="center">

<img width="2400" height="680" alt="JARVIS Desk" src="https://github.com/user-attachments/assets/7b4d29da-6e39-4e52-a9a5-ff544a810c41" />

### Your PC, voice-controlled. Local-first, private, and yours to configure.

![Version](https://img.shields.io/badge/version-1.0.0-00e5ff)
![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-lightgrey)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-3776ab)
![AI](https://img.shields.io/badge/AI-Gemini%20%7C%20OpenAI%20%7C%20Claude%20%7C%20Ollama%20%7C%20more-8a2be2)
![License](https://img.shields.io/badge/license-MIT-green)

**[⬇️ Download](../../releases/latest)** &nbsp;·&nbsp; **[📖 User guide](#-user-guide)** &nbsp;·&nbsp; **[✨ Features](#-features)** &nbsp;·&nbsp; **[🛡️ Security](#%EF%B8%8F-security-and-privacy)** &nbsp;·&nbsp; **[🐞 Report a bug](../../issues)**

<br />

<img src="docs/images/hud.png" alt="The JARVIS HUD" width="920" />

</div>

---

## 👋 What is JARVIS?

JARVIS Desk is a voice assistant with a heads-up display that runs **on your own Windows PC**. Say *"Jarvis, open YouTube"* and it does it. Ask what time it is, read the world news, open apps and folders, look at your screen, remember things for you, and much more.

- 🎙️ **Hands-free.** Say "Jarvis" and talk. It listens locally and ignores TV and background chatter.
- 🧠 **Any AI you like.** Gemini, OpenAI, Claude, Groq, OpenRouter… or **fully local and free** with Ollama.
- 🔒 **Private by design.** Keys stay in Windows Credential Manager. Nothing reaches your PC from the outside.
- ⚡ **Ready in minutes.** One installer, a short setup wizard, and automatic updates.

## 📑 Contents

- [Quick start](#-quick-start)
- [How to talk to JARVIS](#%EF%B8%8F-how-to-talk-to-jarvis)
- [User guide](#-user-guide)
- [Features](#-features)
- [Bring your own model](#-bring-your-own-model)
- [Security and privacy](#%EF%B8%8F-security-and-privacy)
- [For developers](#%EF%B8%8F-for-developers)
- [Roadmap](#%EF%B8%8F-roadmap) · [Contributing](#-contributing) · [License](#-license)

## 🚀 Quick start

> **You need:** Windows 10 or 11 and a microphone. Nothing else; the installer brings everything.

1. **Download** `JARVIS-Desk-Setup.exe` from the [latest release](../../releases/latest).
2. **Run it.** If SmartScreen warns about an unsigned app, choose **More info → Run anyway**.
3. **Follow the setup wizard**, then say **"Jarvis, what time is it?"** 🎉

<details>
<summary><b>Run from source instead</b></summary>

<br />

Requires Python 3.11 or 3.12 with the `py` launcher.

```bat
git clone https://github.com/<your-user>/<your-repo>.git
cd <your-repo>
scripts\run.bat
```

`scripts\run.bat` creates a virtual environment, installs JARVIS from `pyproject.toml` and starts it. Or manually:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e .
python -m jarvis
```

</details>

## 🗣️ How to talk to JARVIS

Start with **"Jarvis"**. Requests that don't begin with the name are ignored, so the TV and other people in the room can't trigger it.

| ✅ Works | ❌ Ignored |
|---|---|
| **Jarvis**, what time is it? | What time is it? |
| **Jarvis**, open Chrome | Open Chrome |
| **Jarvis**, world news | World news |

- Say it **in one breath**, or say "Jarvis", wait for *"Hello, Boss."*, then ask.
- Inside a conversation, **follow-ups don't need the name**. After 20 seconds of silence JARVIS goes back to waiting.
- End with **"stop listening"**, **"thank you"**, **END CHAT** or **Esc**.
- **Typing** in the chat box always works, no name needed.

## 📖 User guide

### 1 · Install

Run `JARVIS-Desk-Setup.exe`. No administrator rights are needed: JARVIS installs for your user and gets a normal uninstaller in **Settings → Apps**. Optional extras in the installer: a **desktop shortcut** and **start with Windows** (so "Jarvis" works right after you sign in).

> 💡 On its first start JARVIS asks Windows for administrator rights **once**, so it can manage apps and settings for you. After that it opens with no prompts. You can turn this off in **Settings → General**.

### 2 · The setup wizard

The first launch walks you through everything. You can go **Back** at any step and change any choice later in **Settings**.

<table>
<tr>
<td width="50%" valign="top"><img src="docs/images/setup-step1-terms.png" alt="Terms of use" /><br /><b>① Terms of use.</b> Read and accept.</td>
<td width="50%" valign="top"><img src="docs/images/setup-step2-provider.png" alt="Choose your AI" /><br /><b>② Choose your AI.</b> A <b>cloud</b> provider with an API key (fast, any PC), or <b>local AI</b> with Ollama (free and private, needs a strong PC).</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/images/setup-step4-voice-input.png" alt="Voice input" /><br /><b>③–④ Local AI and voice input.</b> If you chose local, JARVIS installs Ollama and the model for you. Then pick a speech-to-text service; <b>Groq Whisper</b> is fast and has a free tier.</td>
<td width="50%" valign="top"><img src="docs/images/setup-step6-voice.png" alt="JARVIS voice" /><br /><b>⑤–⑥ Microphone and voice.</b> Pick your mic (<b>Automatic</b> is recommended) and watch the level bar. Then add a <a href="https://fish.audio">Fish Audio</a> voice, or <b>Skip</b> to use the Windows voice.</td>
</tr>
</table>

<p align="center"><img src="docs/images/setup-step7-ready.png" alt="Ready" width="520" /><br /><b>⑦ Ready.</b> Click <b>Finish</b> and the HUD opens.</p>

### 3 · The HUD at a glance

| Area | What it's for |
|---|---|
| **Energy core** | JARVIS's state: *Standing by*, *Listening*, *Processing* or *Speaking*. The rings show CPU, RAM and disk. |
| **Voice buttons** | **RECORD** (push-to-talk) · **CONVERSE** (hands-free) · **WAKE** (wait for "Jarvis") · **LIVE SCREEN** · **CAMERA** · **MUTE VOICE** |
| **Command stream** | The conversation. Type in the box below and press **Enter**. |
| **Status chips** | What is armed right now: mic, screen, camera, PC control, GitHub, barge-in. |
| **Side panels** | Live CPU, memory and GPU telemetry, plus the **Activity log** showing every step JARVIS takes. |

### 4 · Things to ask

| Say | What happens |
|---|---|
| *Jarvis, what time is it?* | Answers from your PC's clock |
| *Jarvis, play lofi hip hop on YouTube* | Opens the first matching video |
| *Jarvis, open Discord* · *open my Downloads folder* | Opens the app or folder |
| *Jarvis, world news* | Reads the latest headlines aloud |
| *Jarvis, remind me in 30 minutes to stretch* | Sets a reminder |
| *Jarvis, volume up* · *next track* | Media keys |
| *Jarvis, remember that my monitor is 4K* | Saves it to long-term memory |
| *Jarvis, look at my screen* | Describes what's on screen |
| *Jarvis, what's the weather in Tel Aviv tomorrow?* | Live web answer (Gemini) |
| *Jarvis, check my project* | Runs your tests and summarizes failures |

### 5 · Settings

Click **SETTINGS** (top right). Changes save when you click **Save** or close the window.

| Section | What's inside |
|---|---|
| **AI Providers** | Chat provider, API key and model, with **Test chat connection** |
| **Voice & Audio** | Speech-to-text, JARVIS's voice and **Language** |
| **General** | PC permissions, microphone and camera, wake word, voice name gate, run as administrator, update checks |
| **Memory & Workspace** | See, edit or delete what JARVIS remembers |
| **GitHub · Email · Automation** | Optional integrations and the daily briefing |

### 6 · Updates

When a new version comes out, JARVIS tells you the next time it starts:

<p align="center"><img src="docs/images/update-available.png" alt="Update available" width="460" /></p>

**Update now** downloads it, verifies the file, installs it and reopens JARVIS. Settings, memory and keys are kept. **Remind me later** asks again on the next start.

### 7 · Troubleshooting

<details>
<summary><b>JARVIS doesn't react to my voice</b></summary>

<br />

Make sure **MUTE VOICE** is off and **WAKE** is armed. In **Settings → General → Microphone device**, choose **Automatic** or the mic you talk into. Speak close to it and turn down music or videos playing nearby.
</details>

<details>
<summary><b>It hears me but does the wrong thing</b></summary>

<br />

The **Activity log** shows exactly what JARVIS heard (`Heard: …`) and each step it took. Set **Settings → Voice & Audio → Language** to the language you speak.
</details>

<details>
<summary><b>"The request timed out"</b></summary>

<br />

Your provider is slow or out of quota. With a local model, the first answer after startup takes longer while the model loads.
</details>

<details>
<summary><b>Still stuck?</b></summary>

<br />

Attach `%APPDATA%\JARVIS\jarvis.log` to an [issue](../../issues). It contains the Activity log and microphone levels, never your keys or recordings.
</details>

📚 Every setting and command is covered in the **[full manual](docs/USER_GUIDE.md)**.

## ✨ Features

| | Feature | What it does |
|---|---|---|
| 🎙️ | **Voice** | Offline wake word, continuous conversation, push-to-talk, barge-in, local or cloud transcription |
| 🌐 | **Live web answers** | Current facts from live web search (Gemini grounding), short and speakable |
| 📰 | **World news** | Headlines from RSS feeds, read aloud and shown in a HUD panel |
| ▶️ | **YouTube** | "Play X on YouTube" opens the first matching video |
| 🖥️ | **PC actions** | Apps, websites, folders and files; processes; volume and media; lock, restart, shut down; install apps via `winget` and Steam |
| 👁️ | **Screen and camera** | Ask about what's on screen or in front of the camera; frames are never saved |
| 🧠 | **Long-term memory** | Local SQLite memory for facts, preferences and tasks; fully editable |
| 🧪 | **Project assistant** | Scan a project, run `pytest`, summarize failures; GitHub through `gh` |
| ⏰ | **Briefing and reminders** | Daily summary, timers and reminders |
| 📬 | **Mail review** | Read-only IMAP review and new-mail alerts |
| 🔄 | **Automatic updates** | New versions announced at startup, verified before install |
| 🛰️ | **HUD** | Reactive energy core, live telemetry, a 3D globe with live satellites |

## 🧩 Bring your own model

| | Options |
|---|---|
| **Chat** | Google Gemini, OpenAI, Anthropic Claude, xAI Grok, Groq, Cerebras, OpenRouter, local **Ollama**, or any OpenAI-compatible endpoint |
| **Speech-to-text** | Gemini, OpenAI, Groq, or fully offline **faster-whisper** |
| **Voice** | Fish Audio, or the built-in Windows voices (no key needed) |

A provider is never switched silently: if the one you chose fails, you see the error.

## 🛡️ Security and privacy

- **Fixed actions only.** The AI chooses from a registry of actions; it can't invent tools or run arbitrary code.
- **You hold the switches.** PC actions need **Allow PC actions**; sensitive ones (delete, uninstall, shutdown) ask first.
- **No mouse or keyboard control.** JARVIS never clicks or types in other apps; it only sends volume and media keys.
- **Keys in the Windows vault.** Stored in Credential Manager, never in files. Messages that look like keys are blocked.
- **Local-first media.** Camera and screen frames leave your PC only when you ask about them, and are never saved.
- **Read-only mail.** No sending, deleting or opening attachments.
- **Verified updates.** Installed only from this repository's releases, and only when the SHA-256 matches.

| Your data | Where it lives |
|---|---|
| API keys and passwords | Windows Credential Manager (service `JARVIS`) |
| Settings, memory, log | `%APPDATA%\JARVIS\` |

## 🛠️ For developers

```bash
pip install -e ".[dev]"
QT_QPA_PLATFORM=offscreen python -m pytest      # 600+ headless tests
ruff check src tests                            # lint
```

With `make`: `make dev` · `make test` · `make lint` · `make docs` · `make build` · `make installer`

<details>
<summary><b>Project layout</b></summary>

```text
.
├── .github/              # CI workflow, issue and pull request templates
├── assets/               # logo, banner, icon
├── docs/                 # full manual, screenshots, terms, sources
├── scripts/              # run, install-voice, build_exe and build_installer scripts, PyInstaller spec, Inno Setup script
├── src/jarvis/
│   ├── actions/          # action registry, intent matcher, planner, built-in actions
│   ├── audio/            # microphone hub, wake word, capture, playback, local TTS
│   ├── providers/        # Gemini, OpenAI-compatible, Ollama, Fish Audio, Gemini Live
│   ├── system/           # telemetry, news, briefing, media keys, updater, Ollama setup
│   ├── ui/               # HUD, setup wizard, settings, update window, 3D globe
│   ├── vision/           # local screen and camera preview
│   ├── controller.py     # ties input, planning, actions and speech together
│   ├── memory.py         # SQLite long-term memory
│   ├── config.py         # settings model
│   └── version.py        # app version and update source
├── tests/                # pytest suite
├── pyproject.toml        # package, dependencies, pytest and ruff config
├── Makefile              # developer shortcuts
└── mkdocs.yml            # documentation site
```

Adding a capability means registering one `Action` in `src/jarvis/actions/`. The planner picks it up automatically.
</details>

<details>
<summary><b>Build the EXE and installer</b></summary>

<br />

```bat
scripts\build_exe.bat
scripts\build_installer.bat
```

This creates `dist\JARVIS\JARVIS.exe`, then packs it with [Inno Setup 6](https://jrsoftware.org/isinfo.php) into `dist\JARVIS-Desk-Setup.exe` plus a `.sha256` checksum.
</details>

<details>
<summary><b>Release an update</b></summary>

<br />

1. One time: set `GITHUB_REPO = "owner/repository"` in [`src/jarvis/version.py`](src/jarvis/version.py) (the repository must be public).
2. Raise `__version__` in the same file, e.g. `1.0.0` → `1.0.1`. The installer reads it too.
3. Run `scripts\build_exe.bat`, then `scripts\build_installer.bat`.
4. On GitHub: **Releases → Draft a new release**, tag `v1.0.1`, describe the changes, attach `JARVIS-Desk-Setup.exe` and its `.sha256`, and publish.

Everyone running JARVIS gets the update window on their next start. Drafts and pre-releases are never offered.
</details>

## 🗺️ Roadmap

- 📅 Calendar and tasks (Google Calendar, Todoist), read-only first
- 🔎 Semantic memory search for better recall
- 🧮 More built-in tools: weather, calculator, unit and currency conversion
- ☀️ A smarter morning briefing

## 🤝 Contributing

Issues and pull requests are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md). Keep new actions narrow, typed and permission-gated, add tests, and never commit keys or personal data.

## 📄 License

[MIT](LICENSE). Report vulnerabilities via [SECURITY.md](SECURITY.md).

<div align="center">

<sub>Built with <a href="https://doc.qt.io/qtforpython-6/">PySide6</a>, <a href="https://alphacephei.com/vosk/">Vosk</a>, <a href="https://github.com/SYSTRAN/faster-whisper">faster-whisper</a>, <a href="https://ollama.com/">Ollama</a> and <a href="https://jrsoftware.org/isinfo.php">Inno Setup</a>. Satellite data from <a href="https://celestrak.org/">CelesTrak</a>.</sub>

</div>
