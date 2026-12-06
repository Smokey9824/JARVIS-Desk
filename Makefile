# Developer shortcuts. On Windows use them from Git Bash, or run the scripts\*.bat files directly.
PY ?= python

.PHONY: dev test lint docs build installer clean

dev:            ## install JARVIS in editable mode with the developer tools
	$(PY) -m pip install -e ".[dev,docs]"

test:           ## headless test run
	QT_QPA_PLATFORM=offscreen $(PY) -m pytest

lint:
	$(PY) -m ruff check src tests

docs:           ## serve the documentation site locally
	$(PY) -m mkdocs serve

build:          ## dist\JARVIS\JARVIS.exe
	$(PY) -m PyInstaller --noconfirm --clean scripts/jarvis.spec

installer: build ## dist\JARVIS-Desk-Setup.exe (needs Inno Setup 6)
	cmd //c scripts\build_installer.bat

clean:
	rm -rf build dist .pytest_cache .ruff_cache src/*.egg-info
