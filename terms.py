"""Terms of use shown in the first-run setup wizard (also published as docs/TERMS.md)."""

TERMS_VERSION = "1"

TERMS_TEXT = """\
# JARVIS Desk: Terms of Use

Version 1. Please read these terms before using JARVIS Desk.

## 1. The software
JARVIS Desk is free, open-source software released under the MIT License. It is provided "as is", without warranty of any kind. The authors are not liable for any damage, data loss or cost that comes from using it.

## 2. AI providers and your keys
JARVIS Desk connects to the AI services you choose (for example Google Gemini, OpenAI, Anthropic, Groq, xAI, OpenRouter, Cerebras or Fish Audio). Your use of each service is governed by that provider's own terms, privacy policy and pricing. You are responsible for any usage fees on your API keys.

API keys are stored only in Windows Credential Manager on this PC. They are never written to the settings file, logs or this program's folder, and never sent anywhere except to the provider they belong to.

## 3. Local AI (Ollama)
If you choose Local, JARVIS Desk can install Ollama (MIT License) and download an open model for you. Each model has its own license, which you accept by downloading it. Local models run fully on your PC.

## 4. Microphone, camera and screen
- The wake word ("Jarvis", "Hey Jarvis", "Wake up") is detected locally, on your PC. Audio is not sent anywhere while JARVIS waits for it.
- After the wake word, your speech is sent for transcription to the speech provider you chose (or transcribed locally if you chose local transcription).
- The camera and screen are used only when you ask for them, one frame at a time. Recordings and frames are kept in memory and never saved to disk.

## 5. PC actions
JARVIS Desk can open apps and websites, change the volume, control media, run safe system commands and manage files when you allow PC actions in Settings. You are responsible for the commands you give. Destructive actions ask for confirmation unless you turn that off.

## 6. Acceptable use
Do not use JARVIS Desk to break the law, to harm others, or to break the terms of the services it connects to.

## 7. Changes
If these terms change, JARVIS Desk will ask you to accept the new version.

By clicking "I accept" you confirm that you have read and agree to these terms.
"""
