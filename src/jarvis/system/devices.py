"""Optional local audio/video device discovery.

The helpers intentionally import optional backends lazily and never log device
metadata. Camera probing is explicit because opening a camera can trigger
permissions, LEDs, or contention with another application.
"""
from __future__ import annotations
from dataclasses import dataclass


@dataclass(frozen=True)
class DeviceInfo:
    index: int
    name: str


def enumerate_input_devices() -> tuple[list[DeviceInfo], int | None]:
    """Return input-capable sounddevice entries and the backend default index."""
    try:
        import sounddevice as sd
        raw = sd.query_devices()
        default = getattr(sd.default, "device", None)
        default_index = default[0] if isinstance(default, (tuple, list)) else default
        devices = [DeviceInfo(int(i), str(item.get("name", "Input device")))
                   for i, item in enumerate(raw)
                   if item.get("max_input_channels", 0) > 0]
        return devices, (int(default_index) if default_index is not None and int(default_index) >= 0 else None)
    except Exception:
        return [], None


def probe_camera_devices(max_index: int = 5) -> list[DeviceInfo]:
    """Probe camera indices 0..5 only when explicitly requested by the UI."""
    try:
        import cv2  # type: ignore
    except Exception:
        return []
    found: list[DeviceInfo] = []
    for index in range(max(0, min(5, int(max_index))) + 1):
        cap = None
        try:
            cap = cv2.VideoCapture(index)
            if cap.isOpened():
                found.append(DeviceInfo(index, f"Camera {index}"))
        except Exception:
            pass
        finally:
            if cap is not None:
                try:
                    cap.release()
                except Exception:
                    pass
    return found
