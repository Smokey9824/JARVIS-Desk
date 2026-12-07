<div align="center">

<img width="2400" height="680" alt="JARVIS Desk" src="https://github.com/user-attachments/assets/7b4d29da-6e39-4e52-a9a5-ff544a810c41" />

### Your own J.A.R.V.I.S. for Windows

Say **"Jarvis"** and talk to your PC. It opens apps, plays music, answers questions,<br />
reads the news and remembers what matters, all from a sci-fi heads-up display.

[![Version](https://img.shields.io/badge/version-1.0.0-00e5ff?style=for-the-badge)](../../releases/latest)
[![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078d4?style=for-the-badge&logo=windows&logoColor=white)](../../releases/latest)
[![License](https://img.shields.io/badge/License-MIT-22c55e?style=for-the-badge)](LICENSE)
[![Stars](https://img.shields.io/github/stars/Smokey9824/JARVIS-Desk?style=for-the-badge&color=f5c518&logo=github)](../../stargazers)

<a href="../../releases/latest"><img src="https://img.shields.io/badge/⬇️_Download_for_Windows-00e5ff?style=for-the-badge&labelColor=0b1520" height="44" alt="Download for Windows" /></a>

<img src="docs/images/hud.png" alt="The JARVIS HUD" width="900" />

[Install](#-install) · [How to talk](#%EF%B8%8F-how-to-talk-to-jarvis) · [Features](#-features) · [Setup](#-first-launch) · [Help](#-troubleshooting) · [Developers](#%EF%B8%8F-for-developers)

</div>

---

## 🎬 See it in action

A 3-minute walkthrough narrated by JARVIS: installing, the setup wizard, the HUD and how to talk to it.

https://github.com/user-attachments/assets/882d5a6e-55f5-4d64-9a41-912693d4c4db

<sub>[Download the video](https://github.com/Smokey9824/JARVIS-Desk/raw/main/docs/video/JARVIS-Desk-tutorial.mp4) (MP4, 13.5 MB)</sub>

## 🚀 Install

**Installer:** download **`JARVIS-Desk-Setup.exe`** from the [latest release](../../releases/latest) and run it.

**winget:** in PowerShell or Windows Terminal, run:

```powershell
winget install Smokey9824.JARVISDesk
```

No administrator rights are needed. JARVIS installs for your user only and can be removed from **Settings → Apps**.

> [!WARNING]
> The app is new and not code-signed, so Windows SmartScreen may warn you. Click **More info → Run anyway**.
>
> <img src="docs/images/smartscreen.png" width="320" alt="SmartScreen: click More info, then Run anyway">

### What you need

| | |
|---|---|
| 💻 **PC** | Windows 10 or 11 (64-bit) and any microphone |
| 🧠 **AI** | A free [Gemini](https://aistudio.google.com/apikey) or [Groq](https://console.groq.com/keys) key, or a free **local model** through Ollama (needs a strong PC) |
| 🎙️ **Speech-to-text** | A free [Groq](https://console.groq.com/keys) key is recommended |
| 🔊 **Voice** *(optional)* | A [Fish Audio](https://fish.audio) key, or the built-in Windows voice |

## 🗣️ How to talk to JARVIS

Start every spoken request with **"Jarvis"**. Anything else is ignored, so the TV and people in the room can't trigger it.

| Say | What happens |
|---|---|
| 🕐 *Jarvis, what time is it?* | Answers from your PC's clock |
| ▶️ *Jarvis, play lofi hip hop on YouTube* | Plays the first matching video |
| 📂 *Jarvis, open Discord* · *open my Downloads folder* | Opens the app or folder |
| 📰 *Jarvis, world news* | Reads the latest headlines aloud |
| ⏰ *Jarvis, remind me in 30 minutes to stretch* | Sets a reminder |
| 🔊 *Jarvis, volume up* · *next track* | Controls media |
| 🧠 *Jarvis, remember that my monitor is 4K* | Saves it to long-term memory |
| 👁️ *Jarvis, look at my screen* | Describes what's on screen |
| 🌦️ *Jarvis, what's the weather in New York tomorrow?* | Live answer from the web |

> [!TIP]
> - Say it **in one breath**, or say "Jarvis", wait for *"Hello, Boss."*, then ask.
> - Within a conversation, **follow-ups don't need the name**. After 20 seconds of silence JARVIS goes back to waiting.
> - End with **"thank you"**, **"stop listening"**, **END CHAT** or **Esc**.
> - **Typing** in the chat box always works, no name needed.

<details>
<summary><b>More commands</b></summary>

```text
Jarvis, find the file "invoice" / read the file notes.txt
Jarvis, set sleep timer for 20 minutes
Jarvis, what do you remember?
Jarvis, daily summary
Jarvis, look at my screen and tell me what this error means
Jarvis, check my project        # runs your tests
Jarvis, check my inbox          # read-only
```

</details>

## ✨ Features

| | |
|---|---|
| 🎙️ **Just talk** | Offline wake word that listens for "Jarvis", continuous conversation, push-to-talk, and barge-in (interrupt it mid-sentence) |
| 🧠 **Any AI you like** | Gemini, OpenAI, Claude, Grok, Groq, OpenRouter, or **fully local and free** with Ollama, which JARVIS installs for you |
| 🖥️ **Runs your PC** | Opens apps, sites and folders, finds and reads files, controls volume and media, installs apps with winget |
| 🌐 **Knows what's new** | Live web answers, world news read aloud, a daily briefing and reminders |
| 🧪 **Helps with code** | Scans a project, runs `pytest` and summarizes failures; GitHub through `gh` |
| 🔒 **Private by design** | Keys stay in Windows Credential Manager; screen and camera are used only when you ask, and never saved |
| 🔄 **Updates itself** | New versions are offered at startup, verified, and installed in one click |

<details>
<summary><b>Supported providers</b></summary>

| | |
|---|---|
| **Chat** | Google Gemini, OpenAI, Anthropic Claude, xAI Grok, Groq, Cerebras, OpenRouter, local **Ollama**, or any OpenAI-compatible endpoint |
| **Speech-to-text** | Gemini, OpenAI, Groq, or fully offline **faster-whisper** |
| **Voice** | Fish Audio, or the built-in Windows voices (no key needed) |

A provider is never switched silently: if the one you chose fails, you see the error.

</details>

## 🧭 First launch

On first launch a short setup wizard opens (about two minutes). You can go **Back** at any step and change everything later in **Settings**.

| Step | What you do |
|:-:|---|
| **1** | Accept the terms of use |
| **2** | Choose **Cloud AI** (pick a provider, paste a key, pick a model) or **Local AI** (pick a model that fits your PC) |
| **3** | *Local AI only:* click **Install Ollama and download the model** and wait for the bar |
| **4** | Choose a speech-to-text service (**Groq Whisper** is recommended) and paste its key |
| **5** | Pick your microphone (**Automatic** works for most) and check that the **Level** bar moves when you talk |
| **6** | Paste a Fish Audio key and voice ID, or tick **Skip** for the Windows voice |
| **7** | Click **Finish**. The HUD opens and JARVIS listens for its name 🎉 |

The [user guide](docs/USER_GUIDE.md) walks through every step with screenshots.

### The HUD

<p align="center"><img src="docs/images/guide-hud-controls.png" alt="The HUD controls" width="900" /></p>

| # | Control | What it does |
|:-:|---|---|
| **1** | **WAKE** | Listens for "Jarvis". On by default at startup |
| **2** | **CONVERSE** | Hands-free conversation without the wake word |
| **3** | **RECORD** | Push-to-talk: click, speak, click again (or **Ctrl+Space**) |
| **4** | **MUTE VOICE** | Turns off every listening mode at once |
| **5** | **Chat box** | Type a request and press **Enter** |
| **6** | **SETTINGS** | AI provider, keys, voice, microphone, permissions and updates |

The **energy core** in the middle shows what JARVIS is doing (*Standing by*, *Listening*, *Processing*, *Speaking*), and the **Activity log** shows every step, including exactly what it heard.

## 🆘 Troubleshooting

| Problem | What to try |
|---|---|
| **Doesn't react to my voice** | Make sure **MUTE VOICE** is off and **WAKE** is on. In **Settings → General → Microphone device**, choose **Automatic** or the mic you talk into |
| **Hears me but does the wrong thing** | The Activity log shows what it heard (`Heard: …`). Set **Settings → Voice & Audio → Language** to the language you speak |
| **"The request timed out"** | Your AI provider is slow or out of quota. With a local model, the first answer after startup is slower while the model loads |
| **Still stuck** | Open an [issue](../../issues) and attach `%APPDATA%\JARVIS\jarvis.log`. It never contains your keys or recordings |

## 🛡️ Security and privacy

- **Fixed actions only.** The AI picks from a list of built-in actions; it can't invent tools or run arbitrary code.
- **You hold the switches.** PC actions need **Allow PC actions**, and sensitive ones (delete, uninstall, shut down) ask first.
- **No mouse or keyboard control.** JARVIS never clicks or types in other apps.
- **Keys in the Windows vault.** Stored in Credential Manager, never in files.
- **Local-first media.** Screen and camera frames leave your PC only when you ask about them, and are never saved.
- **Verified updates.** Installed only from this repository's releases, and only when the SHA-256 matches.

Settings, memory and the log live in `%APPDATA%\JARVIS\`.

## 🛠️ For developers

Requires Python 3.11+.

```powershell
git clone https://github.com/Smokey9824/JARVIS-Desk.git
cd JARVIS-Desk
pip install -e ".[dev]"
python -m jarvis                 # run from source
python -m pytest                 # run the tests
```

To add a capability, register one `Action` in `src/jarvis/actions/`; the planner picks it up automatically.

<details>
<summary><b>Project layout</b></summary>

```text
src/jarvis/
├── actions/        # action registry, intent matcher, planner, built-in actions
├── audio/          # microphone, wake word, capture, playback, local TTS
├── providers/      # Gemini, OpenAI-compatible, Ollama, Fish Audio, Gemini Live
├── system/         # telemetry, news, briefing, media keys, updater, Ollama setup
├── ui/             # HUD, setup wizard, settings, update window
├── vision/         # local screen and camera preview
├── controller.py   # ties input, planning, actions and speech together
├── memory.py       # long-term memory
├── config.py       # settings
└── version.py      # app version and update source
```

</details>

<details>
<summary><b>Build and release</b></summary>

```bat
scripts\build_exe.bat
scripts\build_installer.bat
```

This creates `dist\JARVIS-Desk-Setup.exe` and its `.sha256` (needs [Inno Setup 6](https://jrsoftware.org/isinfo.php)).

To release an update: raise `__version__` in `src/jarvis/version.py`, build, then publish a GitHub release tagged `v<version>` with both files attached. Everyone running JARVIS is offered the update on their next start.

</details>

## 🗺️ Roadmap

- [ ] Calendar and tasks (Google Calendar, Todoist)
- [ ] Smarter memory search
- [ ] Built-in weather, calculator and unit conversion
- [ ] A smarter morning briefing

## 🤝 Contributing

Ideas, bug reports and pull requests are welcome in [Issues](../../issues). Keep new actions small and permission-gated, add tests, and never commit keys or personal data. See [CONTRIBUTING.md](CONTRIBUTING.md).

## 📄 License

[MIT](LICENSE). Free to use, change and share.

<div align="center">

**⭐ If JARVIS is useful to you, a star helps others find it.**

<sub>Built with <a href="https://doc.qt.io/qtforpython-6/">PySide6</a>, <a href="https://alphacephei.com/vosk/">Vosk</a>, <a href="https://github.com/SYSTRAN/faster-whisper">faster-whisper</a>, <a href="https://ollama.com/">Ollama</a> and <a href="https://jrsoftware.org/isinfo.php">Inno Setup</a>.</sub>

</div>
