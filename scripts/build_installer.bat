@echo off
setlocal
cd /d "%~dp0.."
rem Builds dist\JARVIS-Desk-Setup.exe with Inno Setup 6 from the EXE in dist\JARVIS.
if not exist dist\JARVIS\JARVIS.exe (
  echo dist\JARVIS\JARVIS.exe was not found. Building the EXE first...
  call scripts\build_exe.bat
  if not exist dist\JARVIS\JARVIS.exe exit /b 1
)
set "ISCC="
for %%P in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe") do (
  if exist %%P set "ISCC=%%~P"
)
if not defined ISCC (
  echo Inno Setup 6 is not installed. Install it with:
  echo   winget install --id JRSoftware.InnoSetup -e
  echo or from https://jrsoftware.org/isdl.php, then run this file again.
  pause
  exit /b 1
)
set "APPVER="
for /f "usebackq delims=" %%V in (`.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'src'); from jarvis.version import __version__; print(__version__)"`) do set "APPVER=%%V"
if not defined APPVER (
  echo Could not read the version from src\jarvis\version.py.
  pause
  exit /b 1
)
"%ISCC%" /DAppVersion=%APPVER% scripts\JARVIS-Desk.iss
if errorlevel 1 (
  echo Installer build failed. Read the error above.
  pause
  exit /b 1
)
echo.
rem The checksum lets the in-app updater verify the download (GitHub also publishes one).
certutil -hashfile dist\JARVIS-Desk-Setup.exe SHA256 | findstr /r "^[0-9a-f]*$" > dist\JARVIS-Desk-Setup.exe.sha256
echo Done: dist\JARVIS-Desk-Setup.exe  (version %APPVER%)
echo To publish: create a GitHub Release with tag v%APPVER% and attach dist\JARVIS-Desk-Setup.exe
echo and dist\JARVIS-Desk-Setup.exe.sha256
pause
endlocal
