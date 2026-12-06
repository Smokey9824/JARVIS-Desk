# PyInstaller spec: builds dist\JARVIS\JARVIS.exe. Run from the repo root via scripts\build_exe.bat.
import os

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
SRC = os.path.join(ROOT, "src")

datas = [(os.path.join(SRC, "jarvis", "ui", "ICON.ico"), "jarvis/ui")]
datas += collect_data_files("vosk")
hiddenimports = collect_submodules("jarvis") + ["pyttsx3.drivers", "pyttsx3.drivers.sapi5"]

a = Analysis(
    [os.path.join(SPECPATH, "run_jarvis.py")],
    pathex=[SRC],
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "pytest"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="JARVIS", console=False,
          icon=os.path.join(ROOT, "assets", "ICON.ico"))
coll = COLLECT(exe, a.binaries, a.datas, name="JARVIS")
