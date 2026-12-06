# Security policy

JARVIS Desk runs locally and can act on your PC, so security reports are taken seriously.

## Reporting a vulnerability

Please **do not open a public issue** for security problems. Use GitHub's
[private vulnerability reporting](../../security/advisories/new) instead, and include:

- what you found and which file or action it affects
- steps to reproduce
- the impact (for example: an action running without confirmation, a key leaking into logs or prompts)

You will get a reply as soon as possible, and a fix will be released before details are made public.

## Scope

Especially relevant:

- bypassing the action registry or the confirmation prompt for sensitive actions
- API keys or passwords written to disk, logs, or sent to a model
- stored memory or file contents being able to override the assistant's rules (prompt injection)
- the mail integration doing anything other than reading
