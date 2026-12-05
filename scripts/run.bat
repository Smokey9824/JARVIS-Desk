@echo off
rem Run JARVIS from source: creates .venv, installs the package, starts the app.
setlocal
cd /d "%~dp0.."
if not exist .venv\Scripts\python.exe (
  py -3 -m venv .venv
  if errorlevel 1 (
    echo Please install Python 3.11 or 3.12 for Windows, with the Python launcher.
    pause
    exit /b 1
  )
)
echo Checking JARVIS dependencies...
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -e .
if errorlevel 1 (
  echo Dependency installation failed. Read the error above and check your internet connection.
  pause
  exit /b 1
)
echo Starting JARVIS. Keep this window open for startup error messages.
.venv\Scripts\python.exe -m jarvis
if errorlevel 1 pause
endlocal
