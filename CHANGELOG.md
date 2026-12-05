# Changelog

All notable changes to JARVIS are listed here, newest first.

## v34 — Removed keyboard/mouse control and Spotify (prepared for GitHub)

### Removed
- The GUI agent (`gui_task`), `type_text`, `press_keys`, `show_desktop`, Air Mouse / Holo-Desk, WhatsApp sending and scheduling (opening the app is still supported), and all Spotify support (button, commands, search).
- The `pyautogui`, `pywinauto` and `mediapipe` dependencies, and the old `TEST_RESULTS.md`.

### Kept
- Only volume and media keys remain, through `src/jarvis/system/mediakeys.py` (six fixed key codes, no typing or clicking).

### Added
- English user guide, changelog, license, code of conduct, contribution and security docs, CI workflow, and issue/PR templates.
- Standard project layout: package in `src/jarvis`, launchers in `scripts/`, dependencies in `pyproject.toml` (replaces `requirements.txt`), plus a Makefile, pre-commit hooks and an MkDocs site.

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
