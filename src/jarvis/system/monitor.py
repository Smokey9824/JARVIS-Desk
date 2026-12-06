"""Real hardware telemetry. Anything the OS does not expose reliably is None -> shown as 'Unavailable'.

Never invents values. CPU temperature / CPU & system power are not exposed by standard Windows APIs,
so they stay None unless LibreHardwareMonitor's WMI provider is running (see sensors.py).
"""
from __future__ import annotations

import platform
import subprocess
import threading
import time
from dataclasses import dataclass, field

import psutil

from .sensors import CpuSensorReader


@dataclass
class GpuInfo:
    name: str = ""
    util: float | None = None
    temp_c: float | None = None
    clock_mhz: float | None = None
    vram_used_mb: float | None = None
    vram_total_mb: float | None = None
    power_w: float | None = None


@dataclass
class Snapshot:
    ts: float = 0.0
    cpu_percent: float = 0.0
    cpu_per_core: list[float] = field(default_factory=list)
    cpu_freq_mhz: float | None = None
    cpu_temp_c: float | None = None
    cpu_power_w: float | None = None
    ram_percent: float = 0.0
    ram_used: int = 0
    ram_available: int = 0
    ram_total: int = 0
    gpu: GpuInfo | None = None
    system_power_w: float | None = None
    disk_percent: float | None = None
    disk_used: int = 0
    disk_total: int = 0
    disk_read_bps: float = 0.0
    disk_write_bps: float = 0.0
    disk_health: str | None = None
    net_up_bps: float = 0.0
    net_down_bps: float = 0.0


def fmt_bytes(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def fmt_rate(bps: float) -> str:
    return fmt_bytes(bps) + "/s"


class _Nvml:
    def __init__(self):
        self.ok = False
        self.h = None
        try:
            import pynvml  # type: ignore

            pynvml.nvmlInit()
            self.m = pynvml
            self.h = pynvml.nvmlDeviceGetHandleByIndex(0)
            self.ok = True
        except Exception:
            self.ok = False

    def read(self) -> GpuInfo | None:
        if not self.ok:
            return None
        m, h, g = self.m, self.h, GpuInfo()

        def safe(fn, *a):
            try:
                return fn(*a)
            except Exception:
                return None

        name = safe(m.nvmlDeviceGetName, h)
        g.name = name.decode() if isinstance(name, bytes) else (name or "NVIDIA GPU")
        u = safe(m.nvmlDeviceGetUtilizationRates, h)
        g.util = float(u.gpu) if u else None
        g.temp_c = safe(m.nvmlDeviceGetTemperature, h, m.NVML_TEMPERATURE_GPU)
        g.clock_mhz = safe(m.nvmlDeviceGetClockInfo, h, m.NVML_CLOCK_GRAPHICS)
        mem = safe(m.nvmlDeviceGetMemoryInfo, h)
        if mem:
            g.vram_used_mb, g.vram_total_mb = mem.used / 1048576, mem.total / 1048576
        p = safe(m.nvmlDeviceGetPowerUsage, h)
        g.power_w = p / 1000.0 if p is not None else None
        return g


def query_disk_health() -> str | None:
    """Fixed, read-only PowerShell query (no model-generated input)."""
    if platform.system() != "Windows":
        return None
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             "(Get-PhysicalDisk | Select-Object -ExpandProperty HealthStatus) -join ','"],
            capture_output=True, text=True, timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.strip()
        return out or None
    except Exception:
        return None


class Monitor:
    def __init__(self):
        self._nvml = _Nvml()
        self._cpu_sensors = CpuSensorReader()
        self._last_t = time.monotonic()
        self._dio = psutil.disk_io_counters()
        self._nio = psutil.net_io_counters()
        self._health: str | None = None
        self._health_t = 0.0
        self._health_lock = threading.Lock()
        psutil.cpu_percent(None)
        self._root = "C:\\" if platform.system() == "Windows" else "/"

    def _refresh_health(self):
        h = query_disk_health()
        with self._health_lock:
            self._health = h

    def sample(self) -> Snapshot:
        now = time.monotonic()
        dt = max(now - self._last_t, 1e-3)
        self._last_t = now
        s = Snapshot(ts=time.time())
        s.cpu_percent = psutil.cpu_percent(None)
        s.cpu_per_core = psutil.cpu_percent(None, percpu=True)
        try:
            f = psutil.cpu_freq()
            s.cpu_freq_mhz = f.current if f and f.current else None
        except Exception:
            pass
        vm = psutil.virtual_memory()
        s.ram_percent, s.ram_used, s.ram_available, s.ram_total = vm.percent, vm.used, vm.available, vm.total
        try:
            du = psutil.disk_usage(self._root)
            s.disk_percent, s.disk_used, s.disk_total = du.percent, du.used, du.total
        except Exception:
            pass
        dio, nio = psutil.disk_io_counters(), psutil.net_io_counters()
        if dio and self._dio:
            s.disk_read_bps = max(0, dio.read_bytes - self._dio.read_bytes) / dt
            s.disk_write_bps = max(0, dio.write_bytes - self._dio.write_bytes) / dt
        if nio and self._nio:
            s.net_up_bps = max(0, nio.bytes_sent - self._nio.bytes_sent) / dt
            s.net_down_bps = max(0, nio.bytes_recv - self._nio.bytes_recv) / dt
        self._dio, self._nio = dio, nio
        s.gpu = self._nvml.read()
        cs = self._cpu_sensors.read()
        s.cpu_temp_c, s.cpu_power_w = cs.temp_c, cs.power_w
        if now - self._health_t > 120:
            self._health_t = now
            threading.Thread(target=self._refresh_health, daemon=True).start()
        with self._health_lock:
            s.disk_health = self._health
        return s


def describe(s: Snapshot) -> str:
    """Plain-text report used by the 'check my PC performance' action."""
    na = "Unavailable"
    g = s.gpu
    lines = [
        f"CPU: {s.cpu_percent:.0f}%" + (f" @ {s.cpu_freq_mhz:.0f} MHz" if s.cpu_freq_mhz else ""),
        f"CPU temperature: {na if s.cpu_temp_c is None else f'{s.cpu_temp_c:.0f} C'}",
        f"RAM: {s.ram_percent:.0f}% ({fmt_bytes(s.ram_used)} used, {fmt_bytes(s.ram_available)} free of {fmt_bytes(s.ram_total)})",
        "GPU: " + (f"{g.name} {g.util:.0f}%" if g and g.util is not None else na),
        f"Disk: {na if s.disk_percent is None else f'{s.disk_percent:.0f}% used'}, "
        f"read {fmt_rate(s.disk_read_bps)}, write {fmt_rate(s.disk_write_bps)}",
        f"Network: up {fmt_rate(s.net_up_bps)}, down {fmt_rate(s.net_down_bps)}",
    ]
    return "\n".join(lines)
