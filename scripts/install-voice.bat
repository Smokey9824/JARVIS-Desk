@echo off
rem Install optional offline transcription (faster-whisper).
setlocal
cd /d "%~dp0.."
if not exist .venv\Scripts\python.exe (
  py -3 -m venv .venv
  if errorlevel 1 (
    echo Install Python 3.11 or 3.12 first.
    pause
    exit /b 1
  )
)
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -e ".[voice]"
if errorlevel 1 (
  echo Voice installation failed. Read the error above.
  pause
  exit /b 1
)
echo Voice packages installed. In JARVIS Settings choose Local Whisper for offline transcription.
echo The Whisper and Vosk models download once on first use. Microphone audio stays local with Local Whisper.
pause
endlocal
