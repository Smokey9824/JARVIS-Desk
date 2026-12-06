"""Small controller-owned services for external media controls."""
from __future__ import annotations

import threading
from collections.abc import Callable


class TimerService:
    """Own exactly one cancellable timer; the callback is supplied by the controller."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._timer: threading.Timer | None = None

    def schedule(self, minutes: int, callback: Callable[[], None]) -> None:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None
            timer = threading.Timer(minutes * 60, self._fire, args=(callback,))
            timer.daemon = True
            self._timer = timer
            timer.start()

    def _fire(self, callback: Callable[[], None]) -> None:
        try:
            callback()
        finally:
            with self._lock:
                self._timer = None

    def cancel(self) -> None:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None

    def active(self) -> bool:
        with self._lock:
            return self._timer is not None and self._timer.is_alive()
