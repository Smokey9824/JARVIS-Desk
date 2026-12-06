# Changelog

All notable changes to JARVIS Desk are listed here, newest first.

## v1.0.0 — JARVIS Desk (first public release)

### Changed (repository layout)
- The code lives in `src/jarvis/` and the run/build scripts in `scripts/`. Dependencies are declared in `pyproject.toml` (`pip install -e .`, extras `voice`, `dev`, `docs`), with a `Makefile` and an `mkdocs.yml` documentation site.

### Added (automatic updates)
- At startup the installed app checks the project's GitHub Releases. When a newer version exists it shows **Update now** (download, SHA-256 check, silent install, reopen) or **Remind me later** (ask again next start). Setting: *Check for updates when JARVIS starts*.
- The version now lives only in `src/jarvis/version.py`; `scripts\build_installer.bat` passes it to the installer and writes a `.sha256` file for the release.

### Fixed (voice commands)
- "Jarvis, what time is it" said in one breath now works: the words after the name are kept (they used to be lost while JARVIS said its greeting). Saying only "Jarvis" still gets the greeting.
- In a conversation started by the wake word, follow-ups no longer need "Jarvis" in front. After 20 seconds of silence JARVIS goes back to wake standby.
- The speech-to-text hint no longer lists "thank you", which Whisper invented from background noise (and which ended the conversation). The Language setting is now also sent as the speech language.
- New troubleshooting log: `%APPDATA%\JARVIS\jarvis.log` (what the Activity panel shows, plus microphone levels while waiting for the wake word).

### Removed
- The Earth globe, live satellites, MISSION CONTROL and HIDE EARTH, and their voice commands ("show me world news" no longer opens the globe by mistake).

### Fixed
- Background tools (ollama, gh, shutdown, taskkill and any other console program) no longer open CMD windows.
- CONVERSE with Voice engine set to Gemini Live now uses Conversation mode when the chat provider isn't Gemini (for example Ollama), instead of showing an error.
- Tests run on Windows: 0 failures.

### Added
- Application icon (`ICON.ico`) for the EXE, the window and the taskbar.
- **Windows installer** (`JARVIS-Desk-Setup.exe`, Inno Setup): per-user install without admin, Start menu and desktop shortcuts, optional start at sign-in, and an uninstaller that can also remove local data.
- **First-run setup wizard:** terms of use, Cloud AI (provider, key, model) or Local AI, one-click Ollama install and model download with progress, voice input, microphone test with a level bar, and the Fish Audio key and voice ID. JARVIS opens only after setup is finished.
- **Wake on "Jarvis":** saying just the name wakes JARVIS (Hi/Hey Jarvis and Wake up still work). It can be turned off in Settings.

### Fixed (stuck on PROCESSING)
- With a local model, a long conversation overflowed Ollama's default 4096-token context and gemma4's hidden "thinking" could use up the whole answer. JARVIS now uses Ollama's native API with an 8192-token context, thinking off, a capped answer length and streaming, and keeps only recent history for the local model. Answers take about 2 seconds instead of 6.
- A watchdog stops any request that gets no answer for 90 seconds and says so, so the HUD never stays on PROCESSING.

### Changed (microphone permission)
- JARVIS asks to use the microphone once and remembers the answer (finishing the setup wizard counts). Take it back in **Settings → Assistant / Mic**.

### Fixed (time and date)
- "What time is it?", "מה השעה" or "what's the date" opened a Google search. JARVIS now answers instantly from the PC clock, in the language you asked in. The AI also gets the local time, and is told never to search the web for it.

### Changed (language)
- **Settings → Speech → Language** offers the five most widely spoken languages: English, 中文 (Mandarin), हिन्दी (Hindi), Español and Français, plus *Automatic* (answer in the language you use). The Hebrew option was removed; a saved Hebrew choice becomes Automatic. Hebrew voice commands still work.

### Fixed (YouTube)
- "Open YouTube and search SpongeBob", "open a SpongeBob video" or "תפתח סרטון של בובספוג" opened YouTube's home page **and** a Google search. A video request is now one job: search YouTube and play the first video. This works in English and Hebrew, and the AI planner is told which tool does which job. Plans that pair YouTube's home page with a Google search are turned into one YouTube search.

### Fixed (microphone)
- JARVIS didn't hear anything when the Windows default input was a silent virtual microphone (for example Voicemod that isn't running). *Automatic* now skips virtual inputs and switches to the next real microphone after about 2.5 seconds of pure digital silence.
- The wake detector reset itself on every quiet 80 ms frame, which cut words in half. It now waits for one second of quiet, and its gate is capped so a high speech threshold can't hide the wake word.
- Ollama starts only when the chat provider is Ollama, with the chosen model, instead of always loading `gemma4:12b`.

## Development build 34 — Removed keyboard/mouse control and Spotify (prepared for GitHub)

### Removed
- The GUI agent (`gui_task`), `type_text`, `press_keys`, `show_desktop`, Air Mouse / Holo-Desk, WhatsApp sending and scheduling (opening the app is still supported), and all Spotify support (button, commands, search).
- The `pyautogui`, `pywinauto` and `mediapipe` dependencies, and the old `TEST_RESULTS.md`.

### Kept
- Only volume and media keys remain, through `jarvis/system/mediakeys.py` (six fixed key codes, no typing or clicking).

### Added
- English user guide, changelog, license, code of conduct, contribution and security docs, CI workflow, and issue/PR templates.

## v33 — Smart search, YouTube and news

- `google_search` now answers on its own from live web search (Gemini grounding). Without Gemini or a key, it opens the browser as before.
- `youtube_search` and `media_search` on YouTube open the first matching video directly (or the results page if nothing is found). Hebrew search commands were added for YouTube and Google.
- "World news" / "headlines" (and the Hebrew equivalent) read headlines from RSS instead of searching Google.
- **Voice name gate:** spoken input is handled only if it starts with "Jarvis" ("Hey Jarvis" and the Hebrew spelling also work). The first sentence after the wake phrase is exempt. Turn off in **Settings → Voice name gate**. Typed input is unaffected.

## November 28, 2026

### Voice
- Local wake detection (Vosk) also accepts **"wake up"** alongside Hi/Hey/Hello Jarvis, with no new setting.
- During an active voice conversation, **"thanks"** or **"thank you"** ends the conversation and returns to WAKE. They don't end a typed chat.
- Removed the 5-second timeout. A conversation continues without another wake phrase until an end command, END CHAT or ABORT. Silence is never sent for transcription and the buffer stays bounded.
- Fixed a transcription filter that rejected Hebrew speech as noise because it only recognized English words. The echo and noise filter now supports Unicode words, and explicit end commands are checked before echo filtering.

### Vision
- "What is this" with the camera off starts a local camera preview, waits for the first frame and analyzes a single frame. Duplicate requests are blocked, camera or vision-provider errors are reported safely, and frames are never saved or analyzed continuously.
- Added explicit one-shot camera analysis: an **ANALYZE CAMERA / WHAT IS THIS** button and English/Hebrew voice commands. Only the latest `QImage` is kept in memory and converted to JPEG in memory. The provider call runs on a worker thread after checking that CAMERA, Vision and the provider are ready. No PC-control permission is needed; a text-only model reports that it doesn't support images.

### Settings and devices
- Microphone and camera selection in **Settings → Assistant / Mic**, with separate Refresh buttons, saved `mic_device` / `camera_device`, and a safe fallback to the default. `sounddevice` is loaded only to list inputs; OpenCV probes indexes 0–5 only on Refresh, never at startup. A device change applies to the next stream or preview.
- Atomic settings save with a valid backup, backup loading when the file is corrupt, and automatic save when closing Settings. A low but valid microphone threshold is no longer replaced by the default.
- Opens in full screen by default; F11 toggles and saves the preference, also when restoring from a hidden window. The TELEMETRY preference is saved.

### Providers
- OpenRouter is now a full chat provider under **Settings → Chat / Vision**: automatic endpoint, its own key in Windows Credential Manager, full model IDs and a connection test. The key is never stored in `settings.json`.
- Local Ollama completed: the Settings button that detects and refreshes models uses HTTPX against localhost/loopback only (`/api/tags` or `/v1/models`), with a clear readiness error and an editable fallback if the server is down. Detection doesn't assume vision support; choose an image model manually.

### HUD
- Conservative HUD upgrade: dark navy background with a subtle grid and scanlines, cyan glow around the core, glass panels, readable typography and clear keyboard focus. Added a responsive chip bar for MIC, SCREEN, CAMERA, CONTROL, GITHUB and BARGE-IN, reflecting real permission and activity state.
- Tightened privacy and safety in the display: SCREEN shows READY only with Vision and PC control, camera is shown as local-only, BARGE-IN is active only when enabled and while speaking, and GitHub never accepts new credentials from the HUD. Object names, the approval mechanism and data paths were not changed.

### Memory, projects and briefing
- Local SQLite memory: AI classification into facts, preferences, ideas and tasks; de-duplication, correction by topic, filtering of detected secrets, source quoting, and recall by keyword relevance. Added local commands and a UI to view and delete memories.
- Project assistant for a folder chosen in Settings: bounded scan, pytest in the project's interpreter, failure report by file and line, optional AI explanation, timeout and process-tree cancellation. No automatic code edits.
- Daily briefing at a local time: system status, important mail by heuristic, changed files and open tasks. No duplicates after a restart, and today's briefing is shown on a late start. Scheduling only runs while the app is open.
- Added unit and integration tests. The existing Gemini Live mode stays separate from classified memory and the new action tools.

Data and keys stay in the user profile and the OS credential store, never in the code folder. The package contains no user data, keys, Python environment or test caches.
