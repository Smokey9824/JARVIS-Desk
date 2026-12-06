# JARVIS Desk User Guide

The complete guide to setting up and using JARVIS Desk. For a short overview, see the [README](../README.md).


## Contents

- [First run: the setup wizard](#first-run-the-setup-wizard)
- [If JARVIS doesn't hear you](#if-jarvis-doesnt-hear-you)
- [Start every request with "JARVIS"](#start-every-request-with-jarvis)
- [Installation and upgrades](#installation-and-upgrades)
- [Connecting an AI provider](#connecting-an-ai-provider)
- [Speech recognition and voice output](#speech-recognition-and-voice-output)
- [Microphone and camera](#microphone-and-camera)
- [Wake word and continuous conversation](#wake-word-and-continuous-conversation)
- [The HUD and permission chips](#the-hud-and-permission-chips)
- [PC control](#pc-control)
- [Long-term memory](#long-term-memory)
- [Project assistant](#project-assistant)
- [Daily briefing](#daily-briefing)
- [Mail review and notifications](#mail-review-and-notifications)
- [Camera and screen vision](#camera-and-screen-vision)
- [News, web answers and reminders](#news-web-answers-and-reminders)
- [Stopping, cancelling and muting](#stopping-cancelling-and-muting)
- [Where your data lives](#where-your-data-lives)
- [What JARVIS does not do](#what-jarvis-does-not-do)
- [Troubleshooting](#troubleshooting)

---

## First run: the setup wizard

The first time JARVIS opens, a setup wizard asks you to accept the [terms of use](TERMS.md), choose Cloud AI (provider, API key, model) or Local AI (JARVIS installs Ollama and downloads the model for you), choose a voice input service, test your microphone, and add your Fish Audio API key and voice ID (or skip to use the Windows voice). JARVIS opens only after you finish. Everything can be changed later in **Settings**.

## If JARVIS doesn't hear you

- Watch the level bar in the wizard or the MIC chip in the HUD while you talk. If it doesn't move, pick another microphone in **Settings → Assistant / Mic**.
- *Automatic* skips virtual microphones such as Voicemod, VB-Cable and Stereo Mix, and moves on if a microphone sends only silence.
- Check **Windows Settings → Privacy & security → Microphone** and allow desktop apps.
- If quiet speech is missed, lower **Microphone speech threshold** (0.05–0.10 suits most headsets).

## Start every request with "JARVIS"

JARVIS only answers spoken requests that **begin with the word JARVIS**. This keeps it from reacting to background chatter, the TV, or conversations that aren't meant for it.

| ✅ Works | ❌ Ignored |
|---|---|
| **JARVIS**, what time is it? | What time is it? |
| **JARVIS**, open Chrome | Open Chrome |
| **JARVIS**, world news | World news |
| **JARVIS**, remind me in 20 minutes to drink water | Remind me in 20 minutes to drink water |
| **JARVIS**, what's the weather tomorrow? | What's the weather tomorrow? |

- "Hey Jarvis" at the start of a sentence works too. The Hebrew spelling of the name is also recognized.
- The **first sentence** right after the wake phrase ("Hey Jarvis") is exempt. Every sentence after that must start with "JARVIS" again.
- **Typed** messages in the chat box don't need the name.
- To end a conversation, say "stop listening" or "thank you", press **END CHAT**, or press **Esc**.
- To turn the requirement off: **Settings → Voice name gate**.

## Installation and upgrades

**Requirements:** Windows 10 or 11, Python 3.11 or 3.12 with the `py` launcher (only when running from source), and a microphone for voice features.

1. Extract the whole folder and run `scripts\run.bat`. It creates a virtual environment, installs JARVIS and its dependencies (also updating an existing install), and starts the app. Leave the console window open on first run so you can read any startup error.
2. Open **SETTINGS → Chat / Vision**, choose a provider, enter your API key and a model ID your provider allows, then click **Save** and **Test connection**. Enter keys in Settings only, never in the chat.
3. Under **Speech**, choose a transcription provider (independent from the chat provider).
4. Say **"Hey Jarvis"**, wait for the greeting, then speak. Or just type in the chat box.

Settings are saved atomically, with a backup of the last good version. Closing the Settings window with **Close**, the X button or **Esc** saves valid changes automatically; if validation or saving fails, the window stays open and shows the error.

**Automatic updates (installed app):** a few seconds after JARVIS starts, it asks GitHub whether a newer version was released. If there is one, a window shows what is new with two buttons: **Update now** downloads the installer, checks its SHA-256 fingerprint, installs it quietly and reopens JARVIS (settings, memory and keys are kept); **Remind me later** closes the window and asks again at the next start. Turn the check off in **Settings → General → Check for updates when JARVIS starts**. The check is one anonymous request to GitHub; nothing about you is sent.

**Upgrading from source:** you can extract a new version into a new folder and keep the old one as a backup. Keys and settings live outside the code folder (see [Where your data lives](#where-your-data-lives)), so there is nothing to copy over. After upgrading, check that your selected model is still available to your account.

## Connecting an AI provider

Open **SETTINGS**, choose the **Chat provider**, enter the API key and model ID, save, then click **Test connection**. Built-in providers:

- Google Gemini
- OpenAI
- Anthropic Claude
- xAI Grok
- Groq
- Cerebras
- OpenRouter
- Ollama (local)
- Any OpenAI-compatible endpoint

A provider is **never switched silently**: if the one you selected fails, you see the error. Model IDs are editable (including `/` and `:`); the defaults are suggestions, not a promise of availability on every account. A ChatGPT or Grok subscription does not include API access; you need an API key and API billing.

### OpenRouter

Choose **OpenRouter**, paste your OpenRouter key into **Chat API key**, and pick a full model ID such as `openai/gpt-4o-mini` or `anthropic/claude-3.5-sonnet`. The endpoint `https://openrouter.ai/api/v1` is set automatically. Model availability, price, vision support and billing are determined by OpenRouter and your account.

### Ollama (local)

No key is needed, but Ollama must be installed once. Every time JARVIS starts, a background task checks the local service, runs `ollama serve` if needed, pulls `gemma4:12b` if it isn't installed (the first download can take several GB), and loads it. The model stays loaded for 10 minutes after the last request.

The automatic startup does **not** change your chat provider. To have JARVIS actually talk to the local model, select **Ollama (local)** in Settings.

**Detect local Ollama models** / **Refresh Ollama models** makes an HTTP request to `/api/tags` or `/v1/models` over loopback only; it never runs a shell command. If the service isn't running you get a clear error and the model field stays editable. Detecting a model does not detect its capabilities: for screenshots or the camera, choose a vision-capable model yourself and enable **Vision capability**.

### Custom OpenAI-compatible API

Enter a base URL such as `https://your-provider.example/v1` and the provider's model ID. This works for any service that implements OpenAI Chat Completions with a Bearer API key. It is not a universal adapter: proprietary APIs, OAuth, Azure-specific headers or AWS request signing need a dedicated adapter. The URL may not contain a password, query or fragment, and HTTPS is required except for localhost. Keys are stored per endpoint, so a key is never sent to a different server by mistake.

### Groq notes

JARVIS uses a JSON instruction that doesn't depend on `response_format`, because not every Groq model accepts it. If you get a 400 error when sending a screenshot, select a Groq model that supports vision; text-only models such as `openai/gpt-oss-20b` cannot analyze images. 400 errors now include the provider's details when available.

## Speech recognition and voice output

Choose the **Speech recognition provider** and its model separately from the chat provider: Gemini, OpenAI, Groq, or **Local faster-whisper**. For example, you can chat with Grok and transcribe with Groq. A key from one company is never used for another company's transcription; you can save a separate STT key, or reuse the chat key of the exact same provider.

**Offline transcription:** run `scripts\install-voice.bat`, choose **Local faster-whisper** and a multilingual model such as `small`. The model downloads once on first use; after that transcription is fully local and supports every language Whisper supports, including Hebrew.

**Voice output:** use Fish Audio with your voice ID, or the **Local OS voice fallback** with no extra key (available voices depend on what's installed in Windows). If Fish is configured and returns an error, the error is shown; JARVIS never silently switches to another voice provider.

**Response language:** **Settings → Speech → Response language** can be Automatic, English or Hebrew. Automatic follows the language of the request.

## Microphone and camera

In **Settings → Assistant / Mic**:

- **Microphone device** and **Camera device** select input devices. **Refresh microphones** reloads the input list; **Refresh cameras** probes camera indexes 0–5 only when clicked. The camera is never opened at startup, only when a preview starts.
- `System default` (microphone `-1`) uses the Windows default. If a selected device is unavailable, JARVIS falls back to the default the next time a stream opens. A device change applies to the next stream or preview and doesn't interrupt an active one.
- **Microphone speech threshold** is used both for recording speech and for the local wake listener, so weak noise or breathing isn't sent for recognition. If JARVIS reacts to noise, raise it slightly; if it misses quiet speech, lower it. Your value is saved between sessions.

## Wake word and continuous conversation

Once chat and speech are configured, **WAKE** arms automatically when the HUD starts; no button needed. Local detection uses Vosk; an official English model (about 40 MB) downloads once. To disable this, turn off **Settings → Assistant / Mic → Arm Hi Jarvis automatically**. An optional openWakeWord backend is also supported; its official model is "Hey Jarvis", so use Vosk if you want "Hi Jarvis" detected explicitly. "Wake up" is also accepted by Vosk.

**Hidden until called:** enable **Hide the JARVIS interface until I say Hi Jarvis** to keep the window hidden while listening locally in the background. The HUD appears after "Hi Jarvis" or "Hey Jarvis", and also whenever an error or a confirmation needs your attention.

**Conversation flow:** say "Hi Jarvis" or "Hey Jarvis", wait for the greeting, then speak. JARVIS records a sentence, transcribes it, answers or acts, speaks the reply, and listens again. There is **no silence timeout**: the conversation continues until you end it, even after a long pause. Remember that each request after the first must start with "JARVIS" (see [above](#start-every-request-with-jarvis)).

**Ending:** press **END CHAT** or say "stop listening", "end conversation", "go to sleep", "thanks" or "thank you". If WAKE is still armed, JARVIS returns to waiting for the wake phrase.

**Other modes:**

- **CONVERSE** starts a conversation without the wake phrase.
- **RECORD** is push-to-talk that shows the transcript for editing before sending.
- **Gemini Live** is a separate Gemini-only voice mode for conversation without PC actions or memory tools. For control, use CONVERSE, WAKE or typed messages.

Silence never leaves your PC: while waiting, only about one second of pre-roll audio is kept in memory. Speech is split into utterances of up to 30 seconds, and the microphone closes while JARVIS thinks and speaks to reduce echo. Audio goes to a cloud transcription service only when a sentence is being transcribed; wake-word detection stays local.

Full screen is the default. **F11** toggles full screen and remembers your choice; **Alt+F4** closes the app. You can also change it under **Assistant / Mic → Open JARVIS in full screen**.

## The HUD and permission chips

The main screen is a cyan-on-navy HUD with a reactive energy core, live telemetry and a status bar of chips: **MIC**, **SCREEN**, **CAMERA**, **CONTROL**, **GITHUB** and **BARGE-IN**. Each chip shows the real state (OFF/LOCKED, READY or ON/LIVE); a chip never turns a capability on by itself.

- **SCREEN** is READY only when both Vision and **Allow PC control** are enabled.
- **CAMERA** is a local preview only.
- **GITHUB** shows only when the integration is enabled; it uses your existing `gh` login and never stores a new token.
- **BARGE-IN** shows whether you're allowed to interrupt JARVIS while it speaks; it listens locally only during playback.

CPU, RAM, disk and network figures come from `psutil`. GPU data comes from NVML when an NVIDIA GPU is present. A value that isn't available is never shown as a made-up reading.

## PC control

Enable **Allow PC control** in Settings. JARVIS can then:

- open apps, websites and folders
- list, read, write, copy and move text files, and send files to the Recycle Bin (with location and size limits)
- list and close processes
- change the volume and send media keys
- lock, restart or shut down (with confirmation)
- install and uninstall software through `winget`, Steam and registered Windows uninstallers (with confirmation)

Sensitive actions ask for confirmation first. If **Automatically approve sensitive actions** is on, they can run without asking; turn it off if you want to confirm deletions, installs and test runs. JARVIS runs with your normal Windows account rights and never bypasses UAC, the lock screen, passwords or system protections.

### Running commands

The **run_command** tool runs PowerShell commands. Each command needs its own approval showing **the full command and working directory**; approving another action never approves running code. There are no hidden or encoded commands. Commands run without elevation, without your PowerShell profile, with a 60-second timeout and limited output. An approved command can change or delete data, so read it before approving.

### Media and sleep timer

"Next track", "previous track", "pause" and "play" send standard Windows media keys to the active app; JARVIS doesn't claim playback actually changed. "Play X on YouTube" opens the first matching video.

"Set sleep timer for N minutes" accepts 1–240 minutes. When it ends, it sends a single pause key. Media keys require **Allow PC control**.

### Steam

Ask to install a game by name or App ID, list installed games, or uninstall an installed game by exact match. JARVIS reads the local manifests and detects additional Steam libraries. Install and uninstall need confirmation and hand the request to Steam's official window; opening that window is not proof that the game was installed or removed.

### Other Windows programs

Say "list installed applications" or "show installed programs" to see programs registered with an uninstaller, and "uninstall *name*" to remove one. The scan is read-only and uses the Windows uninstall entries in HKCU/HKLM (including 32-bit). Before running anything, JARVIS shows the name, publisher, version and exact uninstall command and asks for explicit approval. Ambiguous matches are rejected rather than guessed. Store apps, portable apps and system apps without an uninstall entry may not appear.

## Long-term memory

Under **Memory / Project** you can enable memory and automatic classification (both on by default).

After a normal reply, the selected AI provider classifies lasting information you said as a **fact**, **preference**, **idea** or **task**. This adds one API request, which may add cost and a short delay before listening resumes. Facts invented by the assistant are never saved: every automatic memory must quote your original message. Memories are stored in a local SQLite database and recalled in later conversations by keyword relevance and category (not embeddings).

You can also save information without AI, using local commands:

| Goal | Example |
|---|---|
| Fact | `JARVIS, remember that my project is called Orion` |
| Preference | `JARVIS, remember preference: I prefer short answers` |
| Idea | `JARVIS, remember idea: build a test-management tool` |
| Task | `JARVIS, add task: review the tests tomorrow` |
| List memories and IDs | `JARVIS, what do you remember` |
| Delete one memory | `JARVIS, forget memory 3` |
| Complete a task | `JARVIS, complete task 4` |
| Delete all memories | `JARVIS, clear all memories` |

You can also manage and delete memories in **Manage memories**. **CLEAR** only clears the current conversation; it never deletes long-term memory. Turning memory off doesn't delete what's already stored.

The local memory database is not encrypted, and relevant memories are sent to your chosen provider as context. Keys and passwords are filtered, but no filter catches every secret, so don't ask JARVIS to remember login details. Stored memories are treated as data, never as instructions.

## Project assistant

1. Choose **Memory / Project → Choose project folder**. JARVIS uses this folder only; it doesn't guess which folder is open in your editor.
2. Enable **Allow PC control**. Only use a project you trust: pytest runs test code, `conftest.py` and plugins, and is not sandboxed.
3. Say or type "test my project", "check my project" or "run pytest".

JARVIS shows a limited file tree and runs `python -m pytest -q --tb=short` in the folder. If the project has a `.venv`, its interpreter is used; otherwise JARVIS's own. Project dependencies (including pytest) must be installed in that interpreter. JARVIS never installs project dependencies or edits code.

You get the results, plus the files and lines of real failures. If a chat provider is configured and tests fail, a limited report and relevant source snippets are sent to it for an explanation and a suggested fix. `.env` files, sensitive names, cache and venv folders, and symlinks are excluded; detected secrets are redacted, but arbitrary test output can still contain sensitive data. Only use projects you're allowed to share with your provider.

The timeout is configurable from 10 to 600 seconds (default 120). **ABORT / Esc** cancels the run. No collected tests, missing pytest, cancellation or a timeout never count as success.

## Daily briefing

Pick a local time under **Daily Briefing** (for example `08:00` or `18:00`). You can disable the feature or exclude mail. The briefing appears once a day while JARVIS is open. It never starts the app, wakes the PC or runs after you close it; if you open JARVIS after the scheduled time, today's briefing appears then. Missed earlier days aren't replayed.

The briefing includes:

- system status
- up to 12 files changed in the project folder since the last briefing (or the last 24 hours on first run), metadata only
- a sample of open tasks from memory
- up to five emails worth a look, ranked by a keyword heuristic (not AI, and no guarantee that every important email is caught)

Sources that aren't connected are stated explicitly. Say "JARVIS, daily briefing" for one on demand, even when scheduling is off. A manual briefing counts as today's, so you won't get a duplicate later that day.

## Mail review and notifications

Set **IMAP SSL host**, account, folder and an app password in Settings. The password is stored in Windows Credential Manager, not in the JSON settings. Then say "JARVIS, review my inbox" or "JARVIS, check suspicious emails".

Access is **read-only**: headers and short, limited text previews. JARVIS never marks messages as read, opens links or attachments, sends, moves or deletes. Multipart messages currently get a header-only review so attachments are never downloaded. Accounts that allow only OAuth, or that block IMAP or app passwords, aren't supported.

**Notify about new inbox messages while JARVIS is open** (requires **Allow PC control**) checks every 180 seconds by default while the app runs. The first scan sets a baseline so you aren't flooded with old mail. New messages with suspicious signs get a chat alert; others go to the activity log. Up to 20 recent messages are checked per scan, so this isn't full real-time monitoring.

The signs are a **heuristic** (urgent wording, password requests, authentication header problems, a different Reply-To). They are not a verdict on fraud. Monitoring never sends mail content to AI. Mail and file content is untrusted data, never instructions.

## Camera and screen vision

While the **CAMERA** preview is active, JARVIS keeps only the latest frame in memory. Click **ANALYZE CAMERA / WHAT IS THIS**, or say "JARVIS, what do you see", "what is this", "analyze camera" or "analyze what is in front of me". If the camera isn't active, "what is this" starts the local preview, waits for the first frame and analyzes that single frame.

Each request sends exactly **one** in-memory JPEG to your Chat / Vision provider. There is no continuous analysis and frames are never saved. Vision must be enabled, the provider must be ready, and the model must support images; a text-only model reports that it isn't ready instead of pretending. Opening the camera stays local and needs no PC-control permission.

Screen questions ("JARVIS, look at my screen and tell me what this error means") work the same way, and need Vision plus **Allow PC control**. A screenshot is sent only on an explicit request and is never written to disk.

## News, web answers and reminders

**News:** say "JARVIS, show me the news" or "JARVIS, world news" to open a scrollable headlines panel. JARVIS fetches up to eight headlines from Google News RSS (falling back to BBC international top stories), reads the titles aloud, and shows publisher, time and a link for each.

**Live web answers:** factual and time-sensitive questions are answered from live web search (Gemini grounding). With other providers, JARVIS opens your browser instead.

**Reminders:** say "JARVIS, remind me in 20 minutes to ...". Reminders notify in the JARVIS conversation while the app is running; they're cancelled on exit and aren't Windows background notifications.

## Stopping, cancelling and muting

- **ABORT / Esc** stops the current request and speech, and ends an active conversation. Local WAKE may stay armed.
- **END CHAT** stops listening for the current conversation.
- **MUTE VOICE** mutes the microphone: it stops wake listening, conversation, live voice and push-to-talk, and discards any unsent push-to-talk audio. It changes to **VOICE MUTED**, and nothing starts listening again until you unmute.
- Turning **WAKE** off also stops waiting for the wake phrase.

Cancellation flags are kept separate per request, so an earlier abort never cancels your next sentence, and an old voice confirmation never approves a new action.

## Where your data lives

| Data | Location |
|---|---|
| API keys and the IMAP password | Windows Credential Manager, service `JARVIS` |
| Non-secret settings | `%APPDATA%\JARVIS\settings.json` (with a `settings.json.bak` backup) |
| Long-term memory | `%APPDATA%\JARVIS\memory.sqlite3` |
| Last daily briefing time | `%APPDATA%\JARVIS\briefing.json` (no message content) |

Nothing is ever written to the project folder. Environment variables such as `JARVIS_FISH_VOICE_ID` can override saved values; if a setting doesn't seem to change, check them.

## What JARVIS does not do

JARVIS does **not** control the mouse or keyboard: no typing, shortcuts, clicks, GUI automation or driving other apps. It doesn't control Spotify or send WhatsApp messages (it can only open the WhatsApp app). The only keys it sends are volume and media keys (`src/jarvis/system/mediakeys.py`).

The **Connected Apps** page in Settings lists common services and their real status. GitHub uses your existing `gh` login, and mail is read-only IMAP. Google Calendar and Drive, Gmail OAuth, Microsoft Graph, Slack, Discord, Telegram, Notion, Todoist, Trello, Dropbox and Zoom are shown as **NOT CONNECTED** until they're implemented. See [INTEGRATIONS_CATALOG.md](INTEGRATIONS_CATALOG.md).

## Troubleshooting

| Problem | What to check |
|---|---|
| JARVIS ignores what I say | Start the sentence with "JARVIS". Check the Windows microphone permission, the selected microphone, and **Microphone speech threshold**. |
| It reacts to background noise | Raise **Microphone speech threshold** slightly. |
| "Hey Jarvis" isn't detected | Wait for the Vosk model to finish loading, check that WAKE is armed and the voice isn't muted. |
| Test connection fails | Check the key, the model ID, and that your account has API access (a chat subscription isn't enough). |
| 400 error with screenshots | Select a model that supports vision and enable **Vision capability**. |
| Ollama doesn't respond | Make sure Ollama is installed, wait for the first model download, and select **Ollama (local)** as the provider. |
| A setting won't change | Check for `JARVIS_*` environment variables that override it. |

More references: [providers and sources](providers-sources.md) · [wake-word sources](wake-sources.md) · [integrations catalog](INTEGRATIONS_CATALOG.md).
