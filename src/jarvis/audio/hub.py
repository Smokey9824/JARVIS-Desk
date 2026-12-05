"""One explicitly enabled microphone stream, shared by named consumers."""
from __future__ import annotations

import threading
from typing import Callable
from .mic import MicError, MicStream


class MicHub:
    def __init__(self, on_error: Callable[[str], None] | None = None, device: int = -1):
        self._sinks: dict[str, Callable[[bytes], None]] = {}
        self._lock = threading.Lock()
        self._transition = threading.RLock()
        self._on_error = on_error
        self._device = int(device)
        self._stream = MicStream(self._dispatch, on_error, self._device)

    def set_device(self, device: int) -> None:
        """Use a new device on the next stream; never interrupts an active stream."""
        with self._transition:
            self._device = int(device)
            if not self._stream.active and self._stream.device != self._device:
                self._stream = MicStream(self._dispatch, self._on_error, self._device)

    def _dispatch(self, chunk: bytes) -> None:
        with self._lock:
            sinks = list(self._sinks.values())
        for fn in sinks:
            try:
                fn(chunk)
            except Exception:
                pass

    @property
    def active(self) -> bool:
        return self._stream.active

    @property
    def healthy(self) -> bool:
        return self._stream.healthy

    def consumers(self) -> list[str]:
        with self._lock:
            return sorted(self._sinks)

    def add(self, name: str, sink: Callable[[bytes], None]) -> None:
        # Serialize start/stop transitions, without holding the dispatch lock
        # while PortAudio starts or closes (which may wait for its callback).
        with self._transition:
            with self._lock:
                self._sinks[name] = sink
            try:
                self._stream.start()
            except MicError:
                with self._lock:
                    self._sinks.pop(name, None)
                raise

    def remove(self, name: str) -> None:
        with self._transition:
            with self._lock:
                self._sinks.pop(name, None)
                empty = not self._sinks
            if empty:
                self._stream.stop()
                self._stream = MicStream(self._dispatch, self._on_error, self._device)

    def stop_all(self) -> None:
        with self._transition:
            with self._lock:
                self._sinks.clear()
            self._stream.stop()
            self._stream = MicStream(self._dispatch, self._on_error, self._device)
