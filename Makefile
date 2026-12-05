# Developer shortcuts. On Windows, use them from Git Bash or WSL, or run the commands directly.
PYTHON ?= python

.PHONY: help install dev run test lint format docs build clean

help:
	@echo "install  install JARVIS into the current environment"
	@echo "dev      install with test, lint and docs tools"
	@echo "run      start JARVIS"
	@echo "test     run the test suite headless"
	@echo "lint     run ruff"
	@echo "format   format code with ruff"
	@echo "docs     serve the documentation site locally"
	@echo "build    build the Windows EXE with PyInstaller"
	@echo "clean    remove build output and caches"

install:
	$(PYTHON) -m pip install -e .

dev:
	$(PYTHON) -m pip install -e ".[dev,docs]"
	pre-commit install

run:
	$(PYTHON) -m jarvis

test:
	QT_QPA_PLATFORM=offscreen $(PYTHON) -m pytest

lint:
	ruff check src tests

format:
	ruff format src tests

docs:
	mkdocs serve

build:
	$(PYTHON) -m pip install pyinstaller
	$(PYTHON) -m PyInstaller --noconfirm --clean --distpath dist --workpath build scripts/jarvis.spec

clean:
	rm -rf build dist .pytest_cache .ruff_cache site src/*.egg-info
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
