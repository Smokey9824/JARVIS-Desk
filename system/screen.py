"""Screen capture for the explicit 'look at my screen' feature. Images stay in memory only."""
from __future__ import annotations

import io

MAX_W = 1920


def capture_jpeg(max_w: int = MAX_W, quality: int = 86) -> tuple[bytes, tuple[int, int]]:
    """Return (jpeg_bytes, (screen_w, screen_h)) of the primary screen. Raises RuntimeError (user-safe)."""
    try:
        from PIL import ImageGrab
    except Exception:
        raise RuntimeError("Screen capture needs the 'Pillow' package (see requirements.txt).")
    try:
        img = ImageGrab.grab().convert("RGB")
    except Exception:
        raise RuntimeError("Windows would not let me capture the screen.")
    size = img.size
    if img.width > max_w:
        img = img.resize((max_w, int(img.height * max_w / img.width)))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return buf.getvalue(), size
