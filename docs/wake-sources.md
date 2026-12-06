# Wake implementation sources

- https://alphacephei.com/vosk/models — official small English model `vosk-model-small-en-us-0.15`, Apache 2.0, about 40 MB; recommended small models for desktop, supports dynamic grammar. Selected Vosk to recognise literal `hi jarvis`, `hey jarvis`, `hello jarvis`, and `wake up` offline on Windows.
- https://github.com/dscripka/openWakeWord — official pre-trained phrase is `hey jarvis` (not a dedicated `hi jarvis` model); Windows supports ONNX. Default threshold documented 0.5. Keep openWakeWord as optional backend; do not advertise guaranteed Hi support for it.

No recognition engine guarantees success for every microphone/accent. `WAKE UP` is included in the Vosk grammar; the optional openWakeWord backend remains compatible with its dedicated `hey jarvis` model only. Wake listening is explicitly enabled by the user. Model download is one-time; live audio stays local until speech transcription is requested.
