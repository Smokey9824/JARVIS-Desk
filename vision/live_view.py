"""Local-only screen and camera preview worker.

This module deliberately has no network path and no input control. OpenCV is optional;
the import is lazy so the rest of JARVIS remains usable without it.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtGui import QImage


@dataclass(frozen=True)
class Frame:
    """A local preview frame. ``image`` is detached from the capture buffer."""

    image: QImage
    source: str


def _qimage_from_rgb(data: Any, width: int, height: int) -> QImage:
    """Copy an RGB byte/array buffer before the capture backend can reuse it."""
    raw = bytes(data)
    return QImage(raw, width, height, width * 3, QImage.Format_RGB888).copy()


def cv_frame_to_qimage(frame: Any) -> QImage:
    """Convert an OpenCV BGR ndarray to an owned Qt image without retaining it."""
    import cv2  # type: ignore
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    height, width = rgb.shape[:2]
    return _qimage_from_rgb(rgb.tobytes(), width, height)


class LiveViewWorker(QObject):
    """Capture loop intended to run in a dedicated QThread."""

    frame_ready = Signal(object)       # Frame
    status = Signal(str)
    error = Signal(str)
    finished = Signal()

    def __init__(self, mode: str, *, camera_device: int = 0, parent=None):
        super().__init__(parent)
        if mode not in {"screen", "camera"}:
            raise ValueError("Unknown live view mode")
        self.mode = mode
        self.camera_device = max(0, int(camera_device))
        self._stop = threading.Event()

    @Slot()
    def run(self) -> None:
        try:
            if self.mode == "screen":
                self._screen_loop()
            else:
                self._camera_loop()
        except Exception as exc:
            self.error.emit(str(exc))
        finally:
            self.finished.emit()

    def stop(self) -> None:
        self._stop.set()

    def _screen_loop(self) -> None:
        try:
            from PIL import ImageGrab
        except Exception:
            self.error.emit("Live screen preview needs Pillow, which is not installed.")
            return
        self.status.emit("LIVE SCREEN · local preview only")
        while not self._stop.wait(0.08):
            try:
                image = ImageGrab.grab().convert("RGB")
                self.frame_ready.emit(Frame(_qimage_from_rgb(image.tobytes(), image.width, image.height), "screen"))
            except Exception as exc:
                self.error.emit(f"Screen preview unavailable: {exc}")
                return

    def _camera_loop(self) -> None:
        try:
            import cv2  # type: ignore
        except Exception:
            self.error.emit("Camera preview needs optional opencv-python. Install it, then retry.")
            return
        cap = cv2.VideoCapture(self.camera_device)
        if not cap.isOpened():
            cap.release()
            self.error.emit("Camera could not be opened. Check that it is connected and permitted.")
            return
        self.status.emit("CAMERA · local preview only")
        try:
            while not self._stop.wait(0.025):
                ok, frame = cap.read()
                if not ok:
                    self.error.emit("Camera stopped returning frames.")
                    return
                self.frame_ready.emit(Frame(cv_frame_to_qimage(frame), "camera"))
        finally:
            cap.release()


__all__ = ["Frame", "LiveViewWorker", "cv_frame_to_qimage"]
