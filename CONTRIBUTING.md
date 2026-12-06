# Contributing to JARVIS Desk

Thanks for helping out. Issues and pull requests are welcome in English or Hebrew.

## Setup

```bash
git clone <this repository>
cd <folder>
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
python -m jarvis
```

## Running the tests

```bash
set QT_QPA_PLATFORM=offscreen
python -m pytest -q
```

The tests mock HTTP, IMAP and system hooks. They never touch your microphone, install software, or need API keys. CI runs them on Windows with Python 3.11 and 3.12.

## Adding a capability

1. Register one `Action` in `src/jarvis/actions/` with a name, a description, typed parameters and a handler.
2. Keep it narrow. If it changes the system, gate it behind **Allow PC actions**; if it is destructive, require confirmation.
3. Add tests next to the existing ones in `tests/`.

## Rules

- Never commit API keys, passwords, recordings or personal data. Secrets belong in Windows Credential Manager via `src/jarvis/secrets_store.py`.
- No mouse or keyboard automation of other apps; this was removed on purpose in development build 34.
- Keep pull requests focused, and describe what changed and how you tested it.
