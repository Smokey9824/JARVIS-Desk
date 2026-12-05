# Provider protocols and editable defaults

Verified 2026-11-28. Defaults are documented suggestions, never silent replacements for the configured model at request time. Account access and model retirement dates vary. The settings screen allows organization-prefixed IDs and Ollama colon tags.

## Chat and vision

Gemini uses `POST /v1beta/models/{model}:generateContent`, `x-goog-api-key`, content parts, and inline base64 image/audio data. The official catalog now lists `gemini-3.8-flash` and `gemini-3.8-live`, despite the original issue describing them as invented. To replace the original defaults, this app chooses the catalog's explicitly documented stable example `gemini-3.6-flash` and the documented Live ID `gemini-2.5-flash-native-audio-preview-12-2025`. The latter is a preview and may require replacement as Google's lifecycle changes. Existing Gemini transport and errors remain unchanged for regression compatibility. [1] [2]

OpenAI uses bearer authentication and `POST https://api.openai.com/v1/chat/completions`. The chat default is `gpt-5.4-mini`, whose official page documents text/image input and Chat Completions support without a deprecation flag. Image input is a base64 JPEG data URL inside `image_url`; JSON mode is `response_format: {"type": "json_object"}` with an explicit JSON instruction. ChatGPT subscriptions do not replace an API key and API billing. [8] [9]

xAI uses the same chat wire format at `https://api.x.ai/v1/chat/completions`. Its current official quickstart documents `grok-4.7`, used as this app's editable default. This adapter does not assume Grok has audio support or route speech to xAI. [10] [11]

Groq uses `https://api.groq.com/openai/v1`. This app defaults to its production `openai/gpt-oss-20b`, avoiding the enterprise-only account restrictions currently shown beside Llama 3.3. Model capabilities still vary: this default is not a vision model. Users can choose an actual image-capable model and enable vision. [5]

Anthropic uses native `POST https://api.anthropic.com/v1/messages`, a top-level system prompt, required `max_tokens`, and `anthropic-version: 2026-10-21`. The legacy `x-api-key` authentication header remains supported. The editable default is the current low-latency `claude-haiku-5-5` from the official model catalog. Native base64 images use `type: image` plus `source: {type: base64, media_type: image/jpeg, data: ...}`. This adapter's JSON mode is prompt-based with a local JSON-object check, not a schema guarantee; invalid JSON fails explicitly. Audio is not inferred from Anthropic chat support. [3] [12] [13]

OpenRouter uses `https://openrouter.ai/api/v1` with its own bearer key and organization-prefixed model IDs. This app defaults to the confirmed slug `openai/gpt-5.4-mini`. An OpenAI key is never reused as an OpenRouter fallback. [6] [14]

Local Ollama exposes OpenAI-compatible endpoints at `http://localhost:11434/v1` and normally needs no API key. The editable default `qwen3:8b` is in its documentation and must be installed separately. Vision requires an installed vision model; the protocol supports inline image URLs. A remote endpoint must use HTTPS. Ollama readiness is configuration readiness, not server/model availability. [7]

A custom company API must implement OpenAI Chat Completions and accept bearer authentication, JSON messages and the configured model ID. The user must supply its actual base URL and model; no model is invented or substituted. No Azure-specific authentication, OAuth, AWS signing, or arbitrary proprietary protocols are implied. Built-in cloud endpoints are pinned; only Custom and Ollama allow endpoint editing. Custom/Ollama stored keys are endpoint-scoped. HTTPS is required except on loopback, URL credentials/query/fragment are rejected, and redirects are never followed with credentials.

## Independent speech recognition

Speech recognition uses only `stt_provider`, `stt_model`, and its provider's key. A dedicated STT key can override the same provider's saved chat key; a key from a different company is never used. Legacy positional chat key/model arguments to the router's transcription method are ignored intentionally.

OpenAI STT is multipart `POST /v1/audio/transcriptions` with `file` and `model`. Its current guide recommends `gpt-transcribe`, this app's default; older Whisper/GPT-4o transcription IDs are listed as deprecated with a 2027-02-26 shutdown. [4]

Groq STT uses the same multipart protocol at `/openai/v1/audio/transcriptions`, defaulting to documented multilingual `whisper-large-v3-turbo`. WAV request size is bounded to 25 MB for compatible STT adapters. [5] [15]

Local STT optionally uses `faster-whisper` with the multilingual `small` model, CPU `int8`, automatic language detection and VAD. Import and model loading are lazy, and the selected model is cached per router. First use can download weights; a configured local model directory can avoid that download. Missing package or failed recognition raises an explicit capability/provider error. Cancellation is checked before/after loading and between segments; a CTranslate2 inference or model download cannot be interrupted immediately. [16]

## References

[1]: https://aistudio.google.com/docs/models "Gemini model catalog"
[2]: https://aistudio.google.com/api-reference/generate-content "Gemini generateContent reference"
[3]: https://platform.claude.com/docs/en/api/overview "Anthropic API authentication and version overview"
[4]: https://developers.openai.com/api/docs/guides/speech-to-text "OpenAI file transcription guide"
[5]: https://console.groq.com/docs/models "Groq supported production models"
[6]: https://openrouter.ai/docs/guides/features/compatibility "OpenRouter OpenAI compatibility"
[7]: https://docs.ollama.com/api/openai-compatibility "Ollama OpenAI-compatible chat and vision"
[8]: https://developers.openai.com/api/docs/models/gpt-5.4-mini "OpenAI GPT-5.4 mini supported endpoints and modalities"
[9]: https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create "OpenAI Chat Completions reference"
[10]: https://docs.x.ai/developers/rest-api-reference/inference/chat-completions "xAI OpenAI-compatible Chat Completions"
[11]: https://x.ai/api "xAI API quickstart and current model IDs"
[12]: https://platform.claude.com/docs/en/api/messages/create "Anthropic native Messages and base64 image schema"
[13]: https://platform.claude.com/docs/en/models/overview "Anthropic supported model IDs"
[14]: https://openrouter.ai/openai/gpt-5.4-mini "OpenRouter confirmed GPT-5.4 mini API slug"
[15]: https://console.groq.com/docs/speech-to-text "Groq multilingual multipart transcription"
[16]: https://github.com/SYSTRAN/faster-whisper "faster-whisper installation, lazy inference and multilingual models"
