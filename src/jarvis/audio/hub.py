"""One explicitly enabled microphone stream, shared by named consumers."""
from __future__ import annotations

import threading
from typing import Callable
from .mic import MicError, MicStream, default_input_index

# About 2.5 s of exact digital silence (80 ms blocks). A real microphone always
# has some noise floor, so all-zero audio means a dead or virtual input.
SILENT_BLOCKS = 31


class MicHub:
    def __init__(self, on_error: Callable[[str], None] | None = None, device: int = -1):
        self._sinks: dict[str, Callable[[bytes], None]] = {}
        self._lock = threading.Lock()
        self._transition = threading.RLock()
        self._on_error = on_error
        self._device = int(device)
        self._silent: set[int] = set()     # auto mode only: inputs found to send pure zeros
        self._zero_run = 0
        self._switching = False
        self._starting = False             # a stream is opening: not "disconnected"
        self._stream = MicStream(self._dispatch, on_error, self._device)

    def set_device(self, device: int) -> None:
        """Use a new device on the next stream; never interrupts an active stream."""
        with self._transition:
            self._device = int(device)
            self._silent.clear()
            if not self._stream.active and self._stream.device != self._device:
                self._stream = self._new_stream()

    def _new_stream(self) -> MicStream:
        self._zero_run = 0
        return MicStream(self._dispatch, self._on_error, self._device, self._silent)

    def _watch_silence(self, chunk: bytes) -> None:
        if self._device >= 0 or self._switching:
            return
        if chunk.count(0) != len(chunk):
            self._zero_run = 0
            return
        self._zero_run += 1
        if self._zero_run >= SILENT_BLOCKS:
            self._switching = True
            threading.Thread(target=self._skip_silent_input, daemon=True, name="mic-switch").start()

    def _skip_silent_input(self) -> None:
        try:
            with self._transition:
                dead = self._stream.opened_device
                dead = default_input_index() if dead is None else dead
                if dead is None or dead in self._silent:
                    return
                self._silent.add(dead)
                self._stream.stop()
                self._stream = self._new_stream()
                with self._lock:
                    wanted = bool(self._sinks)
                if wanted:
                    try:
                        self._stream.start()
                    except MicError as exc:
                        if self._on_error:
                            self._on_error(str(exc))
        finally:
            self._switching = False

    def _dispatch(self, chunk: bytes) -> None:
        self._watch_silence(chunk)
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
        # Opening or switching a stream takes a moment; that is not a disconnect.
        return self._starting or self._switching or self._stream.healthy

    def consumers(self) -> list[str]:
        with self._lock:
            return sorted(self._sinks)

    def add(self, name: str, sink: Callable[[bytes], None]) -> None:
        # Serialize start/stop transitions, without holding the dispatch lock
        # while PortAudio starts or closes (which may wait for its callback).
        with self._transition:
            self._starting = True
            try:
                with self._lock:
                    self._sinks[name] = sink
                try:
                    self._stream.start()
                except MicError:
                    with self._lock:
                        self._sinks.pop(name, None)
                    raise
            finally:
                self._starting = False

    def remove(self, name: str) -> None:
        with self._transition:
            with self._lock:
                self._sinks.pop(name, None)
                empty = not self._sinks
            if empty:
                self._stream.stop()
                self._stream = self._new_stream()

    def stop_all(self) -> None:
        with self._transition:
            with self._lock:
                self._sinks.clear()
            self._stream.stop()
            self._stream = self._new_stream()
