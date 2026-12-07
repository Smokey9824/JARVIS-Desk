<div align="center">

<img width="2400" height="680" alt="JARVIS Desk" src="https://github.com/user-attachments/assets/7b4d29da-6e39-4e52-a9a5-ff544a810c41" />


**A local-first voice assistant and heads-up display for Windows.**<br />
Talk to your PC, search the live web, read the world news, manage files and projects, and keep a long-term memory, all from a single HUD.

<br />

[![Version](https://img.shields.io/badge/version-1.0.0-00e5ff?style=for-the-badge)](../../releases/latest)
[![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078d4?style=for-the-badge&logo=windows&logoColor=white)](../../releases/latest)
[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776ab?style=for-the-badge&logo=python&logoColor=white)](#-for-developers)
[![License](https://img.shields.io/badge/License-MIT-22c55e?style=for-the-badge)](LICENSE)

![Gemini](https://img.shields.io/badge/Gemini-8e75b2?style=flat-square&logo=googlegemini&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-412991?style=flat-square&logo=openai&logoColor=white)
![Claude](https://img.shields.io/badge/Claude-d97757?style=flat-square&logo=anthropic&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-000000?style=flat-square&logo=ollama&logoColor=white)
![Groq](https://img.shields.io/badge/Groq-f55036?style=flat-square)
![OpenRouter](https://img.shields.io/badge/OpenRouter-6566f1?style=flat-square)

<br />

### [⬇️ Download for Windows](../../releases/latest) &nbsp;&nbsp;|&nbsp;&nbsp; [🎬 Watch the tutorial](#-watch-the-tutorial) &nbsp;&nbsp;|&nbsp;&nbsp; [📖 Step-by-step guide](#-step-by-step-guide)

**or install from the terminal:**

```powershell
winget install jarvis-desk
```

<br />

<img src="docs/images/hud.png" alt="The JARVIS HUD" width="920" />

</div>

<br />

## 🎬 Watch the tutorial

<div align="center">

**Everything you need in 3 minutes:** installing, the setup wizard step by step, the HUD controls, and how to talk to JARVIS. Narrated by JARVIS itself.

</div>

https://github.com/user-attachments/assets/882d5a6e-55f5-4d64-9a41-912693d4c4db

> [!TIP]
> **We recommend downloading the video and watching it before you start.** It shows every step of the setup and how to talk to JARVIS, so you'll understand how it all works much faster.

<div align="center">

### [⬇️ Download the tutorial video](https://github.com/Smokey9824/JARVIS-Desk/raw/main/docs/video/JARVIS-Desk-tutorial.mp4)

<sub>MP4 · 2:54 · 1080p · 13.5 MB</sub>

</div>

<br />

## ✨ Why JARVIS?

<table>
<tr>
<td width="33%" valign="top" align="center">
<h3>🎙️ Just talk</h3>
Say <b>"Jarvis"</b> and ask. An offline wake word listens on your PC and ignores TV and background chatter.
</td>
<td width="33%" valign="top" align="center">
<h3>🧠 Any AI you like</h3>
Gemini, OpenAI, Claude, Groq, OpenRouter… or <b>fully local and free</b> with Ollama, installed for you.
</td>
<td width="33%" valign="top" align="center">
<h3>🔒 Private by design</h3>
Keys live in Windows Credential Manager. Nothing reaches your PC from the outside. You hold every switch.
</td>
</tr>
<tr>
<td width="33%" valign="top" align="center">
<h3>🖥️ Runs your PC</h3>
Opens apps, sites and folders, manages files, controls media, plays YouTube, installs software.
</td>
<td width="33%" valign="top" align="center">
<h3>🌐 Knows what's new</h3>
Live web answers, world news read aloud, a daily briefing and reminders.
</td>
<td width="33%" valign="top" align="center">
<h3>⚡ Ready in minutes</h3>
One installer, a 7-step setup wizard, and automatic updates from GitHub.
</td>
</tr>
</table>

<br />

## 🗣️ How to talk to JARVIS

Start every spoken request with **"Jarvis"**. Requests that don't begin with the name are ignored, so the TV and other people in the room can't trigger it.

<div align="center">

| ✅ JARVIS answers | ❌ JARVIS ignores |
|:---|:---|
| **Jarvis**, what time is it? | What time is it? |
| **Jarvis**, open Chrome | Open Chrome |
| **Jarvis**, world news | World news |
| **Jarvis**, remind me in 20 minutes to stretch | Remind me in 20 minutes to stretch |

</div>

> [!TIP]
> - Say it **in one breath**, or say "Jarvis", wait for *"Hello, Boss."*, then ask.
> - Inside a conversation, **follow-ups don't need the name**. After 20 seconds of silence JARVIS goes back to waiting.
> - End with **"stop listening"**, **"thank you"**, **END CHAT** or **Esc**.
> - **Typing** in the chat box always works, no name needed.

<br />

## 📖 Step-by-step guide

### 1️⃣ Install

**Fastest way:** open PowerShell or Windows Terminal and run:

```powershell
winget install jarvis-desk
```

This downloads and installs JARVIS Desk for you. Prefer the classic way? Follow the steps below.

1. Download **`JARVIS-Desk-Setup.exe`** from the [latest release](../../releases/latest).
2. Run it. If SmartScreen warns about an unsigned app, choose **More info → Run anyway**.
3. Pick the extras you want: a **desktop shortcut**, and **start JARVIS when I sign in to Windows** (so "Jarvis" works right after you log in).
4. Keep **Launch JARVIS Desk** checked and click **Finish**.

> [!NOTE]
> No administrator rights are needed to install; JARVIS installs for your user only, with a normal uninstaller in **Settings → Apps**. On its first start it asks Windows for administrator rights **once**, so it can manage apps for you. After that it opens with no prompts. Turn this off in **Settings → General**.

### 2️⃣ The setup wizard

The first launch opens a short wizard. **The orange numbers in each picture show what to click, in order.** You can go **Back** at any step and change every choice later in **Settings**.

<details open>
<summary><b>Step 1 · Terms of use</b></summary>

<br />
<p align="center"><img src="docs/images/guide-setup-1-terms.png" alt="Step 1: terms of use" width="640" /></p>

1. Read the terms and tick **I have read and accept the terms of use**.
2. Click **Next**.

</details>

<details open>
<summary><b>Step 2 · Choose your AI</b></summary>

<br />

Pick **one** of the two options:

<table>
<tr>
<td width="50%" valign="top"><img src="docs/images/guide-setup-2-cloud.png" alt="Cloud AI" /></td>
<td width="50%" valign="top"><img src="docs/images/guide-setup-2-local.png" alt="Local AI" /></td>
</tr>
<tr>
<td valign="top"><b>☁️ Cloud AI</b>: fast, works on any PC
<ol>
<li>Select <b>Cloud AI</b>.</li>
<li>Choose a <b>Provider</b> (Gemini, OpenAI, Claude, Groq…).</li>
<li>Paste your <b>API key</b>. The blue link under the box opens the page where you get one.</li>
<li>Pick a <b>Model</b>; the suggested one is a good start.</li>
<li>Click <b>Next</b>.</li>
</ol></td>
<td valign="top"><b>💻 Local AI</b>: free and private, needs a strong PC
<ol>
<li>Select <b>Local AI</b>.</li>
<li>Pick a model. The list shows the space and memory each one needs; choose a smaller one for a weaker PC.</li>
<li>Click <b>Next</b>.</li>
</ol></td>
</tr>
</table>

</details>

<details open>
<summary><b>Step 3 · Local AI</b> (only if you chose Local AI)</summary>

<br />
<p align="center"><img src="docs/images/guide-setup-3-local-ai.png" alt="Step 3: install local AI" width="640" /></p>

1. Click **Install Ollama and download the model**. JARVIS installs everything for you.
2. Wait for the bar to finish (a few minutes, depending on your connection), then click **Next**.

</details>

<details open>
<summary><b>Step 4 · Voice input</b></summary>

<br />
<p align="center"><img src="docs/images/guide-setup-4-voice-input.png" alt="Step 4: voice input" width="640" /></p>

1. Choose the **Service** that turns your speech into text. **Groq Whisper** is recommended: fast, accurate, with a free tier.
2. Paste its **API key** (get a free one at [console.groq.com](https://console.groq.com/keys)).
3. Click **Next**.

</details>

<details open>
<summary><b>Step 5 · Microphone and wake word</b></summary>

<br />
<p align="center"><img src="docs/images/guide-setup-5-microphone.png" alt="Step 5: microphone" width="640" /></p>

1. Choose your **Microphone**. **Automatic** is recommended: it skips silent virtual microphones such as Voicemod.
2. Say something. The **Level** bar should move; if it doesn't, pick a different microphone.
3. Keep **Wake on "Jarvis"** ticked, so saying the name is enough.
4. Keep **Listen for the wake word as soon as JARVIS starts** ticked, so you never have to press a button.

Windows asks for microphone permission once. Allow it.

</details>

<details open>
<summary><b>Step 6 · JARVIS's voice</b></summary>

<br />
<p align="center"><img src="docs/images/guide-setup-6-voice.png" alt="Step 6: JARVIS voice" width="640" /></p>

1. Paste a [Fish Audio](https://fish.audio) **API key**.
2. Paste the **Voice ID** of the voice you like (it's on the voice's page on Fish Audio).
3. Or tick **Skip** to use the built-in Windows voice. You can add Fish Audio later in Settings.

</details>

<details open>
<summary><b>Step 7 · Ready</b></summary>

<br />
<p align="center"><img src="docs/images/guide-setup-7-ready.png" alt="Step 7: ready" width="640" /></p>

1. Click **Finish**. The HUD opens and JARVIS is listening for its name. 🎉

</details>

### 3️⃣ The HUD

<p align="center"><img src="docs/images/guide-hud-controls.png" alt="The HUD controls" width="920" /></p>

| # | Control | What it does |
|:-:|---|---|
| **1** | **WAKE** | Listens for "Jarvis". Turns on by itself at startup (it then says **WAKE ARMED**). |
| **2** | **CONVERSE** | Starts a hands-free conversation without the wake word. Becomes **END CHAT** while talking. |
| **3** | **RECORD** | Push-to-talk: click, say your request, click again (or press **Ctrl+Space**) to send it. |
| **4** | **MUTE VOICE** | Turns off every listening mode at once. |
| **5** | **Chat box** | Type a request and press **Enter**. Typed requests never need the name. |
| **6** | **SETTINGS** | Your AI, keys, voice, microphone and permissions. |

The **energy core** in the center shows JARVIS's state (*Standing by*, *Listening*, *Processing*, *Speaking*). The **status chips** along the top show what is armed, and the **Activity log** (bottom right) shows every step JARVIS takes, including exactly what it heard.

### 4️⃣ Things to ask

| Say | What happens |
|---|---|
| 🕐 *Jarvis, what time is it?* | Answers from your PC's clock |
| ▶️ *Jarvis, play lofi hip hop on YouTube* | Opens the first matching video |
| 📂 *Jarvis, open Discord* · *open my Downloads folder* | Opens the app or folder |
| 📰 *Jarvis, world news* | Reads the latest headlines aloud |
| ⏰ *Jarvis, remind me in 30 minutes to stretch* | Sets a reminder |
| 🔊 *Jarvis, volume up* · *next track* | Media keys |
| 🧠 *Jarvis, remember that my monitor is 4K* | Saves it to long-term memory |
| 👁️ *Jarvis, look at my screen* | Describes what's on screen |
| 🌦️ *Jarvis, what's the weather in Tel Aviv tomorrow?* | Live web answer (Gemini) |
| 🧪 *Jarvis, check my project* | Runs your tests and summarizes failures |

<details>
<summary><b>More commands</b></summary>

```text
Jarvis, find the file "invoice" / read the file notes.txt
Jarvis, set sleep timer for 20 minutes
Jarvis, what do you remember?
Jarvis, daily summary
Jarvis, look at my screen and tell me what this error means
Jarvis, check my inbox                                   # read-only
```

</details>

### 5️⃣ Settings

Click **SETTINGS** (top right), choose a section, change what you need and click **Save**. After changing your AI or key, click **Test chat connection** to check it.

| Section | What's inside |
|---|---|
| **AI Providers** | Chat provider, API key and model |
| **Voice & Audio** | Speech-to-text, JARVIS's voice and **Language** |
| **General** | PC permissions, microphone and camera, wake word, voice name gate, run as administrator, update checks |
| **Memory & Workspace** | See, edit or delete what JARVIS remembers |
| **GitHub · Email · Automation** | Optional integrations and the daily briefing |

### 6️⃣ Updates

<table>
<tr>
<td width="45%"><img src="docs/images/guide-update.png" alt="Update available" /></td>
<td valign="middle">

When a new version comes out, JARVIS tells you the next time it starts:

1. **Update now** downloads it, verifies the file, installs it and reopens JARVIS. Settings, memory and keys are kept.
2. **Remind me later** asks again on the next start.

To stop checking, untick **Settings → General → Check for updates**.

</td>
</tr>
</table>

### 7️⃣ Troubleshooting

<details>
<summary><b>🎙️ JARVIS doesn't react to my voice</b></summary>

<br />

Make sure **MUTE VOICE** is off and **WAKE** is armed. In **Settings → General → Microphone device**, choose **Automatic** or the mic you talk into. Speak close to it and turn down music or videos playing nearby.
</details>

<details>
<summary><b>🤔 It hears me but does the wrong thing</b></summary>

<br />

The **Activity log** shows exactly what JARVIS heard (`Heard: …`) and each step it took. Set **Settings → Voice & Audio → Language** to the language you speak.
</details>

<details>
<summary><b>⏳ "The request timed out"</b></summary>

<br />

Your provider is slow or out of quota. With a local model, the first answer after startup takes longer while the model loads.
</details>

<details>
<summary><b>🆘 Still stuck?</b></summary>

<br />

Attach `%APPDATA%\JARVIS\jarvis.log` to an [issue](../../issues). It contains the Activity log and microphone levels, never your keys or recordings.
</details>

📚 Every setting and command is covered in the **[full manual](docs/USER_GUIDE.md)**.

<br />

## 🧩 Features

| | Feature | What it does |
|:-:|---|---|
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
| 🔄 | **Automatic updates** | New versions announced at startup and verified before install |
| 🛰️ | **HUD** | Reactive energy core, live telemetry, a 3D globe with live satellites |

### Bring your own model

| | Options |
|---|---|
| **Chat** | Google Gemini, OpenAI, Anthropic Claude, xAI Grok, Groq, Cerebras, OpenRouter, local **Ollama**, or any OpenAI-compatible endpoint |
| **Speech-to-text** | Gemini, OpenAI, Groq, or fully offline **faster-whisper** |
| **Voice** | Fish Audio, or the built-in Windows voices (no key needed) |

A provider is never switched silently: if the one you chose fails, you see the error.

<br />

## 🛡️ Security and privacy

| | |
|:-:|---|
| 🧱 | **Fixed actions only.** The AI chooses from a registry of actions; it can't invent tools or run arbitrary code. |
| 🎚️ | **You hold the switches.** PC actions need **Allow PC actions**; sensitive ones (delete, uninstall, shutdown) ask first. |
| 🖱️ | **No mouse or keyboard control.** JARVIS never clicks or types in other apps; it only sends volume and media keys. |
| 🔑 | **Keys in the Windows vault.** Stored in Credential Manager, never in files. Messages that look like keys are blocked. |
| 📷 | **Local-first media.** Camera and screen frames leave your PC only when you ask about them, and are never saved. |
| 📬 | **Read-only mail.** No sending, deleting or opening attachments. |
| ✅ | **Verified updates.** Installed only from this repository's releases, and only when the SHA-256 matches. |

| Your data | Where it lives |
|---|---|
| API keys and passwords | Windows Credential Manager (service `JARVIS`) |
| Settings, memory and log | `%APPDATA%\JARVIS\` |

<br />

## 🛠️ For developers

```bash
git clone https://github.com/Smokey9824/JARVIS-Desk.git
cd JARVIS-Desk
pip install -e ".[dev]"
python -m jarvis                                # run from source (or scripts\run.bat)
QT_QPA_PLATFORM=offscreen python -m pytest      # 600+ headless tests
ruff check src tests                            # lint
```

With `make`: `make dev` · `make test` · `make lint` · `make docs` · `make build` · `make installer`

<details>
<summary><b>📁 Project layout</b></summary>

```text
.
├── .github/              # CI workflow, issue and pull request templates
├── assets/               # logo, banner, icon
├── docs/                 # full manual, screenshots, tutorial video, terms
├── scripts/              # run, install-voice, build_exe, build_installer, PyInstaller spec, Inno Setup script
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
<summary><b>📦 Build the EXE and installer</b></summary>

<br />

```bat
scripts\build_exe.bat
scripts\build_installer.bat
```

This creates `dist\JARVIS\JARVIS.exe`, then packs it with [Inno Setup 6](https://jrsoftware.org/isinfo.php) into `dist\JARVIS-Desk-Setup.exe` plus a `.sha256` checksum. Offline transcription is optional: `scripts\install-voice.bat` or `pip install -e ".[voice]"`.
</details>

<details>
<summary><b>🚀 Release an update</b></summary>

<br />

1. One time: set `GITHUB_REPO = "owner/repository"` in [`src/jarvis/version.py`](src/jarvis/version.py) (the repository must be public).
2. Raise `__version__` in the same file, e.g. `1.0.0` → `1.0.1`. The installer reads it too.
3. Run `scripts\build_exe.bat`, then `scripts\build_installer.bat`.
4. On GitHub: **Releases → Draft a new release**, tag `v1.0.1`, describe the changes, attach `JARVIS-Desk-Setup.exe` and its `.sha256`, and publish.

Everyone running JARVIS gets the update window on their next start. Drafts and pre-releases are never offered.
</details>

<br />

## 🗺️ Roadmap

- [ ] 📅 Calendar and tasks (Google Calendar, Todoist), read-only first
- [ ] 🔎 Semantic memory search for better recall
- [ ] 🧮 More built-in tools: weather, calculator, unit and currency conversion
- [ ] ☀️ A smarter morning briefing

## 🤝 Contributing

Issues and pull requests are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md). Keep new actions narrow, typed and permission-gated, add tests, and never commit keys or personal data.

## 📄 License

Released under the [MIT License](LICENSE). Report vulnerabilities via [SECURITY.md](SECURITY.md).

<br />

<div align="center">

**If JARVIS is useful to you, a ⭐ on the repo helps others find it.**

<sub>Built with <a href="https://doc.qt.io/qtforpython-6/">PySide6</a>, <a href="https://alphacephei.com/vosk/">Vosk</a>, <a href="https://github.com/SYSTRAN/faster-whisper">faster-whisper</a>, <a href="https://ollama.com/">Ollama</a> and <a href="https://jrsoftware.org/isinfo.php">Inno Setup</a>. Satellite data from <a href="https://celestrak.org/">CelesTrak</a>; news from Google News and BBC RSS.</sub>

</div>
