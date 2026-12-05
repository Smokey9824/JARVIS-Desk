@echo off
rem Build dist\JARVIS\JARVIS.exe and dist\JARVIS-windows.zip with PyInstaller.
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
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -e . pyinstaller
if errorlevel 1 (
  echo Dependency installation failed.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --distpath dist --workpath build scripts\jarvis.spec
if errorlevel 1 (
  echo Build failed. Read the error above.
  pause
  exit /b 1
)
if exist dist\JARVIS-windows.zip del dist\JARVIS-windows.zip
powershell -NoProfile -Command "Compress-Archive -Path 'dist\JARVIS' -DestinationPath 'dist\JARVIS-windows.zip' -Force"
echo.
echo Done:
echo   EXE: dist\JARVIS\JARVIS.exe
echo   Zip for release: dist\JARVIS-windows.zip
pause
endlocal
