from __future__ import annotations

from PySide6.QtGui import QImage

from jarvis.vision.live_view import Frame, LiveViewWorker, _qimage_from_rgb


def test_owned_rgb_qimage_and_frame_are_local():
    image = _qimage_from_rgb(bytes([255, 0, 0] * 2), 2, 1)
    frame = Frame(image=image, source="fake")
    assert frame.source == "fake"
    assert frame.image.format() == QImage.Format_RGB888
    assert frame.image.size().width() == 2


def test_worker_only_supports_local_preview_modes():
    import pytest
    assert LiveViewWorker("camera").mode == "camera"
    with pytest.raises(ValueError):
        LiveViewWorker("air")
