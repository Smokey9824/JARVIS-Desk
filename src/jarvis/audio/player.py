"""Interruptible speech playback. Everything is in memory; nothing is written to temp files."""
from __future__ import annotations

import io
import queue
import threading
import wave


class Player:
    def __init__(self):
        self._q: queue.Queue = queue.Queue()
        self._gen = 0
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._playing = False
        self._stream = None
        self._rate = 0

    @property
    def playing(self) -> bool:
        return self._playing or not self._q.empty()

    def _ensure_thread(self):
        if self._thread is None or not self._thread.is_alive():
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def play_wav(self, wav_bytes: bytes) -> None:
        with wave.open(io.BytesIO(wav_bytes)) as w:
            rate, ch, pcm = w.getframerate(), w.getnchannels(), w.readframes(w.getnframes())
        if ch != 1:
            import numpy as np
            a = np.frombuffer(pcm, dtype=np.int16).reshape(-1, ch)[:, 0]
            pcm = a.tobytes()
        self.play_pcm(pcm, rate)

    def play_pcm(self, pcm: bytes, rate: int) -> None:
        if not pcm:
            return
        with self._lock:
            gen = self._gen
            self._q.put((gen, pcm, rate))
        self._ensure_thread()

    def stop(self) -> None:
        """Immediately silence playback and drop everything queued."""
        with self._lock:
            self._gen += 1
            self._playing = False
            while True:
                try:
                    self._q.get_nowait()
                except queue.Empty:
                    break
            s = self._stream
        if s is not None:
            try:
                s.abort()
            except Exception:
                pass

    def _open(self, rate: int):
        import sounddevice as sd

        if self._stream is not None and self._rate == rate:
            return
        self._close()
        self._stream = sd.RawOutputStream(samplerate=rate, channels=1, dtype="int16")
        self._stream.start()
        self._rate = rate

    def _close(self):
        s, self._stream = self._stream, None
        if s is not None:
            try:
                s.close()
            except Exception:
                pass

    def _run(self):
        while True:
            try:
                gen, pcm, rate = self._q.get(timeout=3)
            except queue.Empty:
                self._playing = False
                self._close()
                return
            if gen != self._gen:
                continue
            self._playing = True
            try:
                self._open(rate)
                step = rate // 20 * 2  # 50 ms slices so stop() takes effect quickly
                for i in range(0, len(pcm), step):
                    if gen != self._gen:
                        break
                    self._stream.write(pcm[i:i + step])
            except Exception:
                self._close()
            finally:
                if self._q.empty():
                    self._playing = False
