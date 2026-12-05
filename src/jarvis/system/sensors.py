"""Optional CPU temperature / CPU power via LibreHardwareMonitor's WMI provider.

Windows does not expose these through standard APIs. If the user runs LibreHardwareMonitor (or
OpenHardwareMonitor) with its WMI provider active, the real sensor values are used; otherwise every
value stays None and the UI shows "Unavailable". Nothing is estimated.
"""
from __future__ import annotations

import platform
from dataclasses import dataclass

NAMESPACES = ("root\\LibreHardwareMonitor", "root\\OpenHardwareMonitor")


@dataclass
class CpuSensors:
    temp_c: float | None = None
    power_w: float | None = None


def pick_cpu(rows: list[tuple[str, str, str, float | None]]) -> CpuSensors:
    """rows: (identifier, sensor_type, name, value). Prefer 'CPU Package' sensors on a /cpu/ hardware id."""
    out = CpuSensors()
    for ident, stype, name, value in rows:
        if value is None or "/cpu/" not in ident.lower():
            continue
        n = name.lower()
        if stype == "Temperature" and ("package" in n or out.temp_c is None and ("core" in n or "cpu" in n)):
            out.temp_c = float(value)
        elif stype == "Power" and "package" in n:
            out.power_w = float(value)
    return out


class CpuSensorReader:
    def __init__(self):
        self._conn = None
        self._tried = False

    def _connect(self):
        self._tried = True
        if platform.system() != "Windows":
            return
        try:
            import wmi  # type: ignore
        except Exception:
            return
        for ns in NAMESPACES:
            try:
                conn = wmi.WMI(namespace=ns)
                conn.Sensor()  # probe
                self._conn = conn
                return
            except Exception:
                continue

    def read(self) -> CpuSensors:
        if not self._tried:
            self._connect()
        if self._conn is None:
            return CpuSensors()
        try:
            rows = [(s.Identifier, s.SensorType, s.Name, s.Value) for s in self._conn.Sensor()]
            return pick_cpu(rows)
        except Exception:
            self._conn = None
            return CpuSensors()
