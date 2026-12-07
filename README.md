<div align="center">

<img width="2400" height="680" alt="JARVIS Desk" src="https://github.com/user-attachments/assets/7b4d29da-6e39-4e52-a9a5-ff544a810c41" />

### Your own J.A.R.V.I.S. for Windows

Say **"Jarvis"** and talk to your PC. It opens apps, plays music, answers questions,<br />
reads the news and remembers what matters, all from a sci-fi heads-up display.

<br />

[![Version](https://img.shields.io/badge/version-1.0.0-00e5ff?style=for-the-badge)](../../releases/latest)
[![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078d4?style=for-the-badge&logo=windows&logoColor=white)](../../releases/latest)
[![License](https://img.shields.io/badge/License-MIT-22c55e?style=for-the-badge)](LICENSE)
[![Stars](https://img.shields.io/github/stars/Smokey9824/JARVIS-Desk?style=for-the-badge&color=f5c518&logo=github)](../../stargazers)

<br />

<a href="../../releases/latest"><img src="https://img.shields.io/badge/⬇️_Download_for_Windows-00e5ff?style=for-the-badge&labelColor=0b1520" height="44" alt="Download for Windows" /></a>

or in a terminal: `winget install jarvis-desk`

<br />

<img src="docs/images/hud.png" alt="The JARVIS HUD" width="900" />

<br />

**[Demo](#-see-it-in-action)** · **[Install](#-install)** · **[How to talk](#%EF%B8%8F-how-to-talk-to-jarvis)** · **[Features](#-features)** · **[Setup guide](#-setup-guide)** · **[FAQ](#-troubleshooting)** · **[Developers](#%EF%B8%8F-for-developers)**

</div>

---

## 🎬 See it in action

A 3-minute walkthrough, narrated by JARVIS itself: installing, the setup wizard, the HUD and how to talk to it.

https://github.com/user-attachments/assets/882d5a6e-55f5-4d64-9a41-912693d4c4db

<sub>Prefer to watch offline? [Download the video](https://github.com/Smokey9824/JARVIS-Desk/raw/main/docs/video/JARVIS-Desk-tutorial.mp4) (MP4, 13.5 MB).</sub>

---

## 🚀 Install

**Option 1: winget** (fastest). Open PowerShell or Windows Terminal and run:

```powershell
winget install jarvis-desk
```

**Option 2: installer.** Download **`JARVIS-Desk-Setup.exe`** from the [latest release](../../releases/latest) and run it.

> [!WARNING]
> **Seeing "Windows protected your PC"?** That's normal. Windows shows it for new apps that aren't code-signed yet. Click **More info → Run anyway**. JARVIS is open source, so you can read every line of code here. (Installing with `winget` usually skips this screen.)

<details>
<summary>Show me where to click</summary>
<br>
<img src="docs/images/smartscreen.png" width="420" alt="SmartScreen: click More info, then Run anyway">
</details>

> [!NOTE]
> - No administrator rights are needed; JARVIS installs for your user only and can be removed from **Settings → Apps**.
> - On first launch a short **setup wizard** opens. It takes about two minutes; see the [setup guide](#-setup-guide) below.

### What you need

| | Required | Notes |
|---|---|---|
| 💻 | Windows 10 or 11 (64-bit) and a microphone | Any microphone works |
| 🧠 | An AI to talk to | A free [Gemini](https://aistudio.google.com/apikey) or [Groq](https://console.groq.com/keys) key, or a **local model** (free, needs a strong PC) |
| 🎙️ | Speech-to-text | A free [Groq](https://console.groq.com/keys) key is recommended |
| 🔊 | JARVIS's voice *(optional)* | [Fish Audio](https://fish.audio), or the built-in Windows voice |

---

## 🗣️ How to talk to JARVIS

Start every spoken request with **"Jarvis"**. Anything that doesn't start with the name is ignored, so the TV and people in the room can't trigger it.

| Say | What happens |
|---|---|
| 🕐 *Jarvis, what time is it?* | Answers from your PC's clock |
| ▶️ *Jarvis, play lofi hip hop on YouTube* | Opens the first matching video |
| 📂 *Jarvis, open Discord* · *open my Downloads folder* | Opens the app or folder |
| 📰 *Jarvis, world news* | Reads the latest headlines aloud |
| ⏰ *Jarvis, remind me in 30 minutes to stretch* | Sets a reminder |
| 🔊 *Jarvis, volume up* · *next track* | Controls media |
| 🧠 *Jarvis, remember that my monitor is 4K* | Saves it to long-term memory |
| 👁️ *Jarvis, look at my screen* | Describes what's on screen |
| 🌦️ *Jarvis, what's the weather in Tel Aviv tomorrow?* | Live answer from the web |

> [!TIP]
> - Say it **in one breath**, or say "Jarvis", wait for *"Hello, Boss."*, then ask.
> - In a conversation, **follow-ups don't need the name**. After 20 seconds of silence JARVIS goes back to waiting.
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
Jarvis, check my project                                 # runs your tests
Jarvis, check my inbox                                   # read-only
```

</details>

---

## ✨ Features

<table>
<tr>
<td width="33%" valign="top">

### 🎙️ Just talk
An offline wake word listens for **"Jarvis"** and ignores background chatter. Continuous conversation, push-to-talk and barge-in.

</td>
<td width="33%" valign="top">

### 🧠 Any AI you like
Gemini, OpenAI, Claude, Grok, Groq, OpenRouter, or **fully local and free** with Ollama, installed for you.

</td>
<td width="33%" valign="top">

### 🖥️ Runs your PC
Opens apps, sites and folders, manages files, controls media, plays YouTube, installs software.

</td>
</tr>
<tr>
<td valign="top">

### 🌐 Knows what's new
Live web answers, world news read aloud, a daily briefing and reminders.

</td>
<td valign="top">

### 🔒 Private by design
Keys stay in Windows Credential Manager. Screen and camera are used only when you ask, and never saved.

</td>
<td valign="top">

### 🔄 Always up to date
New versions are announced at startup, verified and installed in one click.

</td>
</tr>
</table>

<details>
<summary><b>Full feature list and supported providers</b></summary>

<br />

| | Feature | What it does |
|:-:|---|---|
| 🎙️ | **Voice** | Offline wake word, continuous conversation, push-to-talk, barge-in, local or cloud transcription |
| 🌐 | **Live web answers** | Current facts from live web search, short and speakable |
| 📰 | **World news** | Headlines from RSS feeds, read aloud and shown in a HUD panel |
| ▶️ | **YouTube** | "Play X on YouTube" opens the first matching video |
| 🖥️ | **PC actions** | Apps, websites, folders and files; processes; volume and media; lock, restart, shut down; install apps with `winget` and Steam |
| 👁️ | **Screen and camera** | Ask about what's on screen or in front of the camera |
| 🧠 | **Long-term memory** | Local memory for facts, preferences and tasks; fully editable |
| 🧪 | **Project assistant** | Scan a project, run `pytest`, summarize failures; GitHub through `gh` |
| ⏰ | **Briefing and reminders** | Daily summary, timers and reminders |
| 📬 | **Mail review** | Read-only mail review and new-mail alerts |
| 🛰️ | **HUD** | Reactive energy core, live telemetry, a 3D globe with live satellites |

| | Supported |
|---|---|
| **Chat** | Google Gemini, OpenAI, Anthropic Claude, xAI Grok, Groq, Cerebras, OpenRouter, local **Ollama**, or any OpenAI-compatible endpoint |
| **Speech-to-text** | Gemini, OpenAI, Groq, or fully offline **faster-whisper** |
| **Voice** | Fish Audio, or the built-in Windows voices (no key needed) |

A provider is never switched silently: if the one you chose fails, you see the error.

</details>

---

## 📖 Setup guide

The first launch opens a 7-step wizard. **The orange numbers in each picture show what to click, in order.** You can go **Back** at any step and change everything later in **Settings**. Click a step to open it.

<details>
<summary><b>Step 1 · Terms of use</b></summary>

<br />
<p align="center"><img src="docs/images/guide-setup-1-terms.png" alt="Step 1: terms of use" width="640" /></p>

1. Read the terms and tick **I have read and accept the terms of use**.
2. Click **Next**.

</details>

<details>
<summary><b>Step 2 · Choose your AI</b></summary>

<br />

<table>
<tr>
<td width="50%" valign="top"><img src="docs/images/guide-setup-2-cloud.png" alt="Cloud AI" /></td>
<td width="50%" valign="top"><img src="docs/images/guide-setup-2-local.png" alt="Local AI" /></td>
</tr>
<tr>
<td valign="top"><b>☁️ Cloud AI</b>: fast, works on any PC
<ol>
<li>Select <b>Cloud AI</b>.</li>
<li>Choose a <b>Provider</b>.</li>
<li>Paste your <b>API key</b>. The blue link opens the page where you get one.</li>
<li>Pick a <b>Model</b>; the suggested one is a good start.</li>
<li>Click <b>Next</b>.</li>
</ol></td>
<td valign="top"><b>💻 Local AI</b>: free and private, needs a strong PC
<ol>
<li>Select <b>Local AI</b>.</li>
<li>Pick a model that fits your PC (the list shows what each needs).</li>
<li>Click <b>Next</b>.</li>
</ol></td>
</tr>
</table>

</details>

<details>
<summary><b>Step 3 · Install local AI</b> (only for Local AI)</summary>

<br />
<p align="center"><img src="docs/images/guide-setup-3-local-ai.png" alt="Step 3: install local AI" width="640" /></p>

1. Click **Install Ollama and download the model**. JARVIS installs everything for you.
2. Wait for the bar to finish, then click **Next**.

</details>

<details>
<summary><b>Step 4 · Voice input</b></summary>

<br />
<p align="center"><img src="docs/images/guide-setup-4-voice-input.png" alt="Step 4: voice input" width="640" /></p>

1. Choose the **Service** that turns your speech into text. **Groq Whisper** is recommended: fast, accurate, with a free tier.
2. Paste its **API key** (free at [console.groq.com](https://console.groq.com/keys)).
3. Click **Next**.

</details>

<details>
<summary><b>Step 5 · Microphone and wake word</b></summary>

<br />
<p align="center"><img src="docs/images/guide-setup-5-microphone.png" alt="Step 5: microphone" width="640" /></p>

1. Choose your **Microphone**. **Automatic** works for most people.
2. Say something. The **Level** bar should move; if it doesn't, pick another microphone.
3. Keep **Wake on "Jarvis"** ticked.
4. Keep **Listen for the wake word as soon as JARVIS starts** ticked.

</details>

<details>
<summary><b>Step 6 · JARVIS's voice</b></summary>

<br />
<p align="center"><img src="docs/images/guide-setup-6-voice.png" alt="Step 6: JARVIS voice" width="640" /></p>

1. Paste a [Fish Audio](https://fish.audio) **API key**.
2. Paste the **Voice ID** of the voice you like.
3. Or tick **Skip** to use the built-in Windows voice.

</details>

<details>
<summary><b>Step 7 · Ready</b></summary>

<br />
<p align="center"><img src="docs/images/guide-setup-7-ready.png" alt="Step 7: ready" width="640" /></p>

Click **Finish**. The HUD opens and JARVIS is listening for its name. 🎉

</details>

### The HUD

<p align="center"><img src="docs/images/guide-hud-controls.png" alt="The HUD controls" width="900" /></p>

| # | Control | What it does |
|:-:|---|---|
| **1** | **WAKE** | Listens for "Jarvis". Turns on by itself at startup. |
| **2** | **CONVERSE** | Hands-free conversation without the wake word. |
| **3** | **RECORD** | Push-to-talk: click, speak, click again (or **Ctrl+Space**). |
| **4** | **MUTE VOICE** | Turns off every listening mode at once. |
| **5** | **Chat box** | Type a request and press **Enter**. No name needed. |
| **6** | **SETTINGS** | Your AI, keys, voice, microphone and permissions. |

The **energy core** shows JARVIS's state (*Standing by*, *Listening*, *Processing*, *Speaking*), and the **Activity log** shows every step, including exactly what it heard.

### Settings and updates

<table>
<tr>
<td width="55%" valign="top">

Click **SETTINGS**, change what you need and click **Save**.

| Section | What's inside |
|---|---|
| **AI Providers** | Chat provider, key and model |
| **Voice & Audio** | Speech-to-text, voice, language |
| **General** | Permissions, microphone, wake word, updates |
| **Memory & Workspace** | What JARVIS remembers |

When a new version comes out, JARVIS asks at startup: **Update now** installs it and reopens JARVIS (settings and keys are kept), **Remind me later** asks next time.

</td>
<td width="45%" valign="top"><img src="docs/images/guide-update.png" alt="Update available" /></td>
</tr>
</table>

---

## 🆘 Troubleshooting

<details>
<summary><b>JARVIS doesn't react to my voice</b></summary>

<br />

Make sure **MUTE VOICE** is off and **WAKE** is armed. In **Settings → General → Microphone device**, choose **Automatic** or the mic you talk into. Speak close to it and turn down music nearby.

</details>

<details>
<summary><b>It hears me but does the wrong thing</b></summary>

<br />

The **Activity log** shows exactly what JARVIS heard (`Heard: …`). Set **Settings → Voice & Audio → Language** to the language you speak.

</details>

<details>
<summary><b>"The request timed out"</b></summary>

<br />

Your provider is slow or out of quota. With a local model, the first answer after startup takes longer while the model loads.

</details>

<details>
<summary><b>Still stuck?</b></summary>

<br />

Open an [issue](../../issues) and attach `%APPDATA%\JARVIS\jarvis.log`. It contains the Activity log and microphone levels, never your keys or recordings.

</details>

---

## 🛡️ Security and privacy

- 🧱 **Fixed actions only.** The AI picks from a list of built-in actions; it can't invent tools or run arbitrary code.
- 🎚️ **You hold the switches.** PC actions need **Allow PC actions**; sensitive ones (delete, uninstall, shut down) ask first.
- 🖱️ **No mouse or keyboard control.** JARVIS never clicks or types in other apps.
- 🔑 **Keys in the Windows vault.** Stored in Credential Manager, never in files.
- 📷 **Local-first media.** Screen and camera frames leave your PC only when you ask about them, and are never saved.
- ✅ **Verified updates.** Installed only from this repository's releases, and only when the SHA-256 matches.

Your settings, memory and log live in `%APPDATA%\JARVIS\`.

---

## 🛠️ For developers

```bash
git clone https://github.com/Smokey9824/JARVIS-Desk.git
cd JARVIS-Desk
pip install -e ".[dev]"
python -m jarvis                                # run from source
QT_QPA_PLATFORM=offscreen python -m pytest      # 600+ headless tests
```

<details>
<summary><b>📁 Project layout</b></summary>

```text
src/jarvis/
├── actions/          # action registry, intent matcher, planner, built-in actions
├── audio/            # microphone, wake word, capture, playback, local TTS
├── providers/        # Gemini, OpenAI-compatible, Ollama, Fish Audio, Gemini Live
├── system/           # telemetry, news, briefing, media keys, updater, Ollama setup
├── ui/               # HUD, setup wizard, settings, update window, 3D globe
├── vision/           # local screen and camera preview
├── controller.py     # ties input, planning, actions and speech together
├── memory.py         # long-term memory
├── config.py         # settings
└── version.py        # app version and update source
```

Adding a capability means registering one `Action` in `src/jarvis/actions/`. The planner picks it up automatically.

</details>

<details>
<summary><b>📦 Build and release</b></summary>

<br />

```bat
scripts\build_exe.bat
scripts\build_installer.bat
```

This creates `dist\JARVIS-Desk-Setup.exe` and its `.sha256` (needs [Inno Setup 6](https://jrsoftware.org/isinfo.php)).

To release an update: raise `__version__` in `src/jarvis/version.py`, build, then publish a GitHub release tagged `v<version>` with both files attached. Everyone running JARVIS is offered the update on their next start.

</details>

---

## 🗺️ Roadmap

- [ ] 📅 Calendar and tasks (Google Calendar, Todoist)
- [ ] 🔎 Smarter memory search
- [ ] 🧮 Built-in weather, calculator and unit conversion
- [ ] ☀️ A smarter morning briefing

## 🤝 Contributing

Ideas, bug reports and pull requests are welcome in [Issues](../../issues). Please keep new actions small and permission-gated, add tests, and never commit keys or personal data.

## 📄 License

[MIT](LICENSE). Free to use, change and share.

<br />

<div align="center">

### ⭐ If JARVIS is useful to you, a star helps others find it!

<sub>Built with <a href="https://doc.qt.io/qtforpython-6/">PySide6</a>, <a href="https://alphacephei.com/vosk/">Vosk</a>, <a href="https://github.com/SYSTRAN/faster-whisper">faster-whisper</a>, <a href="https://ollama.com/">Ollama</a> and <a href="https://jrsoftware.org/isinfo.php">Inno Setup</a>. Satellite data from <a href="https://celestrak.org/">CelesTrak</a>.</sub>

</div>
