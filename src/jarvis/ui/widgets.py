"""Custom-painted HUD widgets: animated orb, live graphs, gauges, framed panels, grid background."""
from __future__ import annotations

import math
import time
from collections import deque
from typing import Callable, Sequence

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QFont, QLinearGradient, QPainter, QPainterPath,
                           QPen, QRadialGradient)
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from . import theme

STATE_COLORS = {
    "idle": theme.CYAN, "listening": theme.OK, "thinking": theme.AMBER,
    "speaking": theme.CYAN, "error": theme.ERR, "sleeping": theme.TEAL,
}
STATE_LABELS = {
    "idle": "STANDING BY", "listening": "LISTENING", "thinking": "PROCESSING",
    "speaking": "SPEAKING", "error": "NEEDS ATTENTION", "sleeping": "WAKE STANDBY",
}


def _alpha(color: str | QColor, a: int) -> QColor:
    c = QColor(color)
    c.setAlpha(a)
    return c


class HudBackground(QWidget):
    """Deep-space HUD backdrop with a central reactor horizon and circuit traces."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("hudbg")
        self._t = 0.0
        self.reduced = False
        self._timer = QTimer(self, interval=70, timeout=self._tick)
        self._timer.start()

    def set_reduced_motion(self, v: bool) -> None:
        self.reduced = v
        self._timer.setInterval(250 if v else 70)
        self.update()

    def _tick(self):
        if not self.reduced:
            self._t += 0.07
        if self.isVisible():
            self.update()

    def paintEvent(self, _):
        if hasattr(self, "_live_globe"):
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor(theme.BG))
        glow = QRadialGradient(QPointF(w * 0.50, h * 0.32), max(w, h) * 0.63)
        glow.setColorAt(0, _alpha("#1a4953", 115))
        glow.setColorAt(0.52, _alpha("#122d39", 45))
        glow.setColorAt(1, _alpha(theme.BG, 0))
        p.fillRect(self.rect(), QBrush(glow))
        # The grid recedes into the surface, leaving text and controls dominant.
        p.setPen(QPen(_alpha(theme.CYAN, 7), 1))
        for x in range(0, w, 40):
            p.drawLine(x, 0, x, h)
        for y in range(0, h, 40):
            p.drawLine(0, y, w, y)
        p.setPen(QPen(_alpha(theme.CYAN, 19), 1))
        for x in range(20, w, 160):
            for y in range(20, h, 160):
                p.drawLine(x - 3, y, x + 3, y)
                p.drawLine(x, y - 3, x, y + 3)
        # A low-contrast scanline pass gives the surface a HUD readout feel
        # while staying quiet enough for long sessions and reduced motion.
        scan_y = int((self._t * 42) % 12) if not self.reduced else 0
        p.setPen(QPen(_alpha(theme.CYAN, 10), 1))
        for y in range(scan_y, h, 12):
            p.drawLine(0, y, w, y)
        horizon = int((self._t * 18) % max(1, h)) if not self.reduced else int(h * 0.32)
        p.setPen(QPen(_alpha(theme.BLUE, 24), 1))
        p.drawLine(0, horizon, w, horizon)
        p.setPen(QPen(_alpha(theme.CYAN, 48), 1))
        p.drawLine(16, 1, max(16, w - 16), 1)
        p.drawLine(16, h - 2, max(16, w - 16), h - 2)
        for x in range(16, max(16, w - 16), 16):
            p.setPen(QPen(_alpha(theme.CYAN, 70 if x % 80 == 16 else 25), 1))
            p.drawLine(x, h - 2, x, h - (7 if x % 80 == 16 else 4))
        # Reference-style central targeting reticle and symmetric circuit traces.
        cx, cy = w * 0.5, h * 0.48
        radius = min(w, h) * 0.16
        p.setBrush(Qt.NoBrush)
        for scale, alpha in ((1.0, 44), (0.72, 27), (0.43, 48)):
            p.setPen(QPen(_alpha(theme.CYAN, alpha), 1))
            p.drawEllipse(QPointF(cx, cy), radius * scale, radius * scale)
        p.setPen(QPen(_alpha(theme.CYAN, 36), 1))
        p.drawLine(QPointF(cx - radius * 1.7, cy), QPointF(cx + radius * 1.7, cy))
        p.drawLine(QPointF(cx, cy - radius * 1.7), QPointF(cx, cy + radius * 1.7))
        for side in (-1, 1):
            p.setPen(QPen(_alpha(theme.CYAN, 34), 1))
            path = QPainterPath(QPointF(cx + side * radius * 1.0, cy))
            path.lineTo(cx + side * radius * 2.0, cy)
            path.lineTo(cx + side * radius * 2.45, cy - radius * 0.45)
            path.lineTo(cx + side * radius * 3.55, cy - radius * 0.45)
            path.lineTo(cx + side * radius * 3.85, cy - radius * 0.72)
            p.drawPath(path)
            path2 = QPainterPath(QPointF(cx + side * radius * 1.0, cy))
            path2.lineTo(cx + side * radius * 2.0, cy)
            path2.lineTo(cx + side * radius * 2.45, cy + radius * 0.45)
            path2.lineTo(cx + side * radius * 3.55, cy + radius * 0.45)
            p.drawPath(path2)
        p.end()


class Reactor(QWidget):
    """Circular plasma core with telemetry arcs, subtle glows and orbiting particles.

    Geometry is exclusively circles, ellipses, open curves and radial ticks. The
    core deliberately contains no polygons or symbolic emblems. All animation is
    phase-based, so a fixed state/phase renders identically across frames.
    """

    TRACKS = (("CPU", theme.CYAN), ("RAM", theme.TEAL), ("GPU", theme.BLUE), ("DISK", theme.AMBER))

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(140, 140)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAccessibleName("Assistant reactor: status and system load")
        self._state, self._phase, self._level = "idle", 0.0, 0.0
        self.reduced = False
        self._vals: dict[str, float | None] = {k: None for k, _ in self.TRACKS}
        self._shown: dict[str, float] = {k: 0.0 for k, _ in self.TRACKS}
        self._pulses: list[float] = []
        self._status: list[tuple[str, str, bool]] = []
        self._timer = QTimer(self, interval=40, timeout=self._tick)
        self._timer.start()

    def sizeHint(self) -> QSize:
        return QSize(420, 300)

    def set_reduced_motion(self, v: bool) -> None:
        self.reduced = v
        self._timer.setInterval(200 if v else 40)
        if v:
            self._pulses.clear()
        self.update()

    def set_state(self, state: str):
        state = state if state in STATE_COLORS else "idle"
        if state != self._state and not self.reduced:
            self._pulses = (self._pulses + [self._phase])[-2:]
        self._state = state
        self.setAccessibleDescription(f"State: {STATE_LABELS[state].lower()}")
        self.update()

    def state(self) -> str:
        return self._state

    def set_level(self, level: float):
        level = float(level)
        self._level = max(self._level * 0.6, max(0.0, min(1.0, level))) if math.isfinite(level) else 0.0
        self.update()

    def set_metrics(self, cpu, ram, gpu, disk) -> None:
        self._vals = {name: (max(0.0, min(100.0, float(v))) if v is not None and math.isfinite(float(v)) else None)
                      for (name, _), v in zip(self.TRACKS, (cpu, ram, gpu, disk))}
        if self.reduced:
            self._shown = {name: v or 0.0 for name, v in self._vals.items()}
        self.update()

    def set_status_lines(self, lines: list[tuple[str, str, bool]]) -> None:
        self._status = list(lines)
        self.setToolTip("\n".join(f"{label}: {value}" for label, value, _ in lines))
        self.update()

    def _tick(self):
        speed = {"idle": 0.012, "listening": 0.035, "thinking": 0.07, "speaking": 0.04,
                 "error": 0.012, "sleeping": 0.006}
        if not self.reduced:
            self._phase += speed.get(self._state, 0.012)
            self._level *= 0.90
            for k in self._shown:
                self._shown[k] += ((self._vals.get(k) or 0.0) - self._shown[k]) * 0.16
            self._pulses = [start for start in self._pulses if self._phase - start < 0.6]
        if self.isVisible() and not self.reduced:
            self.update()

    @staticmethod
    def _arc(p: QPainter, c: QPointF, radius: float, start: float, span: float,
             color: str | QColor, width: float, alpha: int = 255):
        pen = QPen(_alpha(color, alpha), width, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(c.x() - radius, c.y() - radius, radius * 2, radius * 2),
                  int(start * 16), int(span * 16))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h, ph = self.width(), self.height(), self._phase
        c = QPointF(w / 2, h / 2)
        R = max(1.0, min(w, h) * 0.46)
        col = QColor(STATE_COLORS[self._state])
        beat = 0.5 + 0.5 * math.sin(ph * 2)
        g = QRadialGradient(c, R * 1.14)
        g.setColorAt(0, _alpha(col, 37))
        g.setColorAt(0.60, _alpha(theme.TEAL, 17))
        g.setColorAt(1, _alpha(col, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(c, R * 1.14, R * 1.14)

        # Outer instrument ticks: restrained, fixed orientation for easy reading.
        for i in range(120):
            a = math.tau * i / 120
            major = i % 10 == 0
            r1, r2 = R, R * (0.966 if major else 0.984)
            p.setPen(QPen(_alpha(theme.CYAN, 135 if major else 46), 1.2 if major else 0.7))
            p.drawLine(QPointF(c.x() + math.cos(a) * r1, c.y() + math.sin(a) * r1),
                       QPointF(c.x() + math.cos(a) * r2, c.y() + math.sin(a) * r2))
        self._arc(p, c, R * 0.944, 0, 360, theme.EDGE_HI, 0.7, 115)
        for rad, start, span, color, speed in ((0.919, 24, 80, theme.CYAN, 1),
                                             (0.919, 203, 52, theme.TEAL, 1),
                                             (0.889, 123, 30, theme.AMBER, -0.7),
                                             (0.889, 286, 57, theme.CYAN, -0.7)):
            angle = start + math.degrees(ph) * speed
            self._arc(p, c, R * rad, angle, span, color, R * 0.011, 210)

        # Each outer quarter is a real sensor track. Unknown sensors stay dim.
        for i, (name, tcol) in enumerate(self.TRACKS):
            start, radius = 80 - i * 90, R * 0.819
            self._arc(p, c, radius, start, -64, theme.EDGE_HI, R * 0.022, 70)
            value = self._vals[name]
            if value is not None:
                fraction = self._shown[name] / 100
                track_color = theme.ERR if value >= 90 else tcol
                self._arc(p, c, radius, start, -64 * fraction, track_color, R * 0.022, 235)
                a = math.radians(start - 64 * fraction)
                head = QPointF(c.x() + radius * math.cos(a), c.y() - radius * math.sin(a))
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(track_color))
                p.drawEllipse(head, R * 0.014, R * 0.014)
            if R >= 96:
                a = math.radians(start - 32)
                point = QPointF(c.x() + R * 0.718 * math.cos(a), c.y() - R * 0.718 * math.sin(a))
                f = QFont(theme.FONT_MONO.split(",")[0].strip("'"))
                f.setPixelSize(max(8, min(10, int(R * 0.059))))
                p.setFont(f)
                p.setPen(QColor(tcol if value is not None else theme.MUTED))
                text = f"{name} {value:.0f}%" if value is not None else f"{name} —"
                p.drawText(QRectF(point.x() - 40, point.y() - 8, 80, 16), Qt.AlignCenter, text)

        # Open elliptical orbital traces. No connecting particle edges or polygons.
        p.save()
        p.translate(c)
        p.rotate(-24)
        for index, (ratio, flatten, color) in enumerate(((0.65, 0.71, theme.TEAL), (0.60, 0.94, theme.CYAN))):
            rr = R * ratio
            orbit = QRectF(-rr, -rr * flatten, rr * 2, rr * flatten * 2)
            p.setPen(QPen(_alpha(color, 60), 0.9))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(orbit)
            angle = ph * (1.5 if index == 0 else -1.0) + index * 2.3
            point = QPointF(rr * math.cos(angle), rr * flatten * math.sin(angle))
            bloom = QRadialGradient(point, R * 0.055)
            bloom.setColorAt(0, _alpha(color, 200))
            bloom.setColorAt(1, _alpha(color, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(bloom)
            p.drawEllipse(point, R * 0.055, R * 0.055)
            p.setBrush(QColor("#e5ffff"))
            p.drawEllipse(point, max(1.5, R * 0.013), max(1.5, R * 0.013))
        p.restore()

        # Layered, dark glass sphere. Its highlights follow the spherical contour.
        core = R * 0.44
        sphere = QRadialGradient(QPointF(c.x() - core * 0.34, c.y() - core * 0.42), core * 1.5)
        sphere.setColorAt(0, QColor("#264e59"))
        sphere.setColorAt(0.25, QColor("#11333e"))
        sphere.setColorAt(0.56, QColor("#0a202c"))
        sphere.setColorAt(1, QColor("#040d17"))
        p.setPen(QPen(_alpha(col, 160), 1.2))
        p.setBrush(sphere)
        p.drawEllipse(c, core, core)
        self._arc(p, c, core * 1.07, 12 + math.degrees(ph), 148, col, R * 0.007, 160)
        self._arc(p, c, core * 1.10, 192 - math.degrees(ph) * 0.5, 44, theme.AMBER, R * 0.011, 215)
        self._arc(p, c, core * 0.91, 26, 122, theme.CYAN, 1.2, 88)
        self._arc(p, c, core * 0.84, 219, 77, theme.TEAL, 0.8, 82)
        # Soft crescent at the lower pole makes the sphere feel volumetric.
        self._arc(p, c, core * 0.98, 222, 96, col, R * 0.025, int(45 + beat * 25))

        # Audio energy is represented by short bars beneath the core wordmark.
        for i in range(17):
            x = c.x() + (i - 8) * core * 0.066
            activity = self._level * (0.3 + 0.7 * abs(math.sin(i * 1.7 + ph * 3)))
            if self._state in ("speaking", "listening", "thinking"):
                activity += 0.12 * (1 + math.sin(ph * 4 + i * 0.8))
            length = core * (0.025 + min(1, activity) * 0.19)
            p.setPen(QPen(_alpha(col, 180 if activity > 0.1 else 78), max(1, R * 0.008), Qt.SolidLine, Qt.RoundCap))
            y = c.y() + core * 0.40
            p.drawLine(QPointF(x, y - length / 2), QPointF(x, y + length / 2))

        display = QFont(theme.FONT_DISPLAY.split(",")[0].strip("'"))
        display.setPixelSize(max(12, int(core * 0.31)))
        display.setLetterSpacing(QFont.AbsoluteSpacing, max(1, core * 0.055))
        display.setWeight(QFont.DemiBold)
        p.setFont(display)
        p.setPen(QColor(theme.TEXT))
        p.drawText(QRectF(c.x() - core, c.y() - core * 0.27, core * 2, core * 0.40), Qt.AlignCenter, "JARVIS")
        if R >= 90:
            detail = QFont(theme.FONT_MONO.split(",")[0].strip("'"))
            detail.setPixelSize(max(7, min(9, int(R * 0.054))))
            detail.setLetterSpacing(QFont.AbsoluteSpacing, 1.0)
            p.setFont(detail)
            p.setPen(_alpha(col, 220))
            core_label = {"idle": "STANDBY", "sleeping": "WAKE ARMED", "error": "ATTENTION",
                          "thinking": "PROCESSING", "listening": "LISTENING", "speaking": "SPEAKING"}[self._state]
            p.drawText(QRectF(c.x() - core, c.y() + core * 0.12, core * 2, core * 0.18), Qt.AlignCenter, core_label)
        for start in self._pulses:
            age = (ph - start) / 0.6
            if 0 <= age < 1:
                self._arc(p, c, R * (0.48 + 0.39 * age), 0, 360, col, 1, int(60 * (1 - age)))
        p.end()


class EarthGlobe(QWidget):
    """Interactive 3D Earth with country boundaries and live satellite positions."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(260, 260)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.reduced = False
        self.satellite_mode = False
        from .globe_view import LiveGlobe
        self._live_globe = LiveGlobe(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._live_globe)
    def set_reduced_motion(self, value: bool) -> None:
        self.reduced = value
        self._live_globe.set_reduced_motion(value)
    def set_satellite_mode(self, value: bool) -> None:
        self.satellite_mode = bool(value)
        self._live_globe.set_satellite_mode(value)
    def _tick(self) -> None:
        pass
    @staticmethod
    def _shape(points: tuple[tuple[float, float], ...], cx: float, cy: float, radius: float) -> QPainterPath:
        path = QPainterPath()
        for i, (x, y) in enumerate(points):
            point = QPointF(cx + x * radius, cy + y * radius)
            path.moveTo(point) if i == 0 else path.lineTo(point)
        path.closeSubpath()
        return path

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w * 0.5, h * 0.48
        radius = max(70.0, min(w, h) * 0.43)
        globe = QRadialGradient(QPointF(cx - radius * 0.28, cy - radius * 0.35), radius * 1.45)
        globe.setColorAt(0.0, _alpha("#167fc8", 235))
        globe.setColorAt(0.48, _alpha("#073e79", 235))
        globe.setColorAt(1.0, _alpha("#020d25", 250))
        p.setPen(QPen(_alpha(theme.CYAN, 235), 3))
        p.setBrush(globe)
        p.drawEllipse(QPointF(cx, cy), radius, radius)
        p.setClipRect(int(cx - radius), int(cy - radius), int(radius * 2), int(radius * 2))
        # Longitude and latitude rings create a spherical, satellite-map effect.
        p.setBrush(Qt.NoBrush)
        for factor in (0.28, 0.56, 0.82):
            p.setPen(QPen(_alpha("#59dfff", 95), 1))
            p.drawEllipse(QPointF(cx, cy), radius * factor, radius * 0.98)
            p.drawEllipse(QRectF(cx - radius * factor, cy - radius * 0.98,
                                 radius * factor * 2, radius * 1.96))
        for factor in (-0.58, -0.28, 0.0, 0.28, 0.58):
            p.setPen(QPen(_alpha("#45c9ff", 85), 1))
            p.drawArc(QRectF(cx - radius, cy + factor * radius * 0.55 - radius * 0.18,
                             radius * 2, radius * 0.36), 0, 180 * 16)
        # Simplified illuminated landmasses, deliberately schematic rather than GIS data.
        land = _alpha("#20b8dd", 220)
        for points in (
            ((-.70,-.48),(-.48,-.62),(-.35,-.46),(-.39,-.20),(-.54,-.06),(-.66,-.18)),
            ((-.47,.02),(-.28,.10),(-.20,.28),(-.31,.57),(-.45,.47),(-.53,.22)),
            ((-.08,-.58),(.13,-.68),(.35,-.52),(.45,-.25),(.24,-.12),(.02,-.26)),
            ((.14,-.03),(.40,-.12),(.58,.09),(.46,.28),(.22,.24),(.05,.10)),
            ((.32,.34),(.56,.37),(.67,.58),(.42,.68),(.22,.52)),
        ):
            p.setPen(QPen(_alpha("#83f0ff", 135), 1))
            p.setBrush(land)
            p.drawPath(self._shape(points, cx, cy, radius))
        p.setClipping(False)
        # Orbiting route, nodes and a luminous terminator arc.
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(_alpha("#e9ffff", 230), 1.5))
        p.drawArc(QRectF(cx - radius * 1.25, cy - radius * .38, radius * 2.5, radius * .76), 12 * 16, 155 * 16)
        p.setPen(QPen(_alpha(theme.CYAN, 160), 1))
        p.drawArc(QRectF(cx - radius * 1.18, cy - radius * .22, radius * 2.36, radius * .44), 196 * 16, 130 * 16)
        if self.satellite_mode:
            for tilt, span in ((-.32, .86), (.42, .64), (.08, 1.08)):
                p.setPen(QPen(_alpha("#9befff", 155), 1))
                p.drawArc(QRectF(cx - radius * 1.34, cy - radius * tilt,
                                 radius * 2.68, radius * (0.34 + span * .16)),
                          int((self._phase * 80 + tilt * 120) * 16), int(span * 360 * 16))
        nodes = ((-.56, -.10), (.10, -.24), (.47, .16), (-.08, .48))
        if self.satellite_mode:
            nodes += ((-.18, -.56), (.60, -.32), (-.62, .40), (.28, .58))
        for i, (x, y) in enumerate(nodes):
            a = self._phase * (1 if i % 2 else -1) + i
            nx, ny = x + math.cos(a) * .018, y + math.sin(a) * .018
            p.setPen(Qt.NoPen)
            p.setBrush(_alpha("#ffd14d", 240))
            p.drawEllipse(QPointF(cx + nx * radius, cy + ny * radius), 4, 4)
            p.setPen(QPen(_alpha("#ffdf67", 120), 1))
            p.drawEllipse(QPointF(cx + nx * radius, cy + ny * radius), 8, 8)
        p.setPen(QPen(_alpha(theme.CYAN, 220), 1))
        p.setFont(QFont(theme.FONT_MONO, 9))
        title = "LIVE SATELLITE MAP // ORBITAL TRACKING" if self.satellite_mode else "EARTH // SATELLITE VIEW"
        p.drawText(QRectF(8, 8, w - 16, 18), Qt.AlignLeft, title)
        p.setPen(QPen(_alpha(theme.MUTED, 190), 1))
        footer = "LOCAL ORBITAL SIMULATION · TRACKING 08 OBJECTS" if self.satellite_mode else "LOCAL SIMULATION · ORBITAL HUD"
        p.drawText(QRectF(8, h - 24, w - 16, 18), Qt.AlignLeft, footer)
        p.end()


class Panel(QFrame):
    """Chamfered translucent HUD panel with a light-runner racing around its border and a pulsing header pip."""

    CUT = 14

    def __init__(self, title: str, parent=None, accent: str = theme.CYAN):
        super().__init__(parent)
        self.setObjectName("panelframe")
        self.accent = QColor(accent)
        self._t = 0.0
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(14, 13, 14, 13)
        self.lay.setSpacing(6)
        head = QWidget()
        head.setObjectName("transparent")
        hl = QHBoxLayout(head)
        hl.setContentsMargins(14, 0, 0, 0)
        self.title_lbl = QLabel(title.upper())
        self.title_lbl.setObjectName("title")
        self.tag = QLabel("")
        self.tag.setObjectName("muted")
        hl.addWidget(self.title_lbl)
        hl.addStretch(1)
        hl.addWidget(self.tag)
        self.lay.addWidget(head)
        self.setAccessibleName(title)
        self._timer = QTimer(self, interval=60, timeout=self._tick)
        self._timer.start()
        self.reduced = False

    def _tick(self):
        if not self.reduced:
            self._t = (self._t + 0.008) % 1.0
            if self.isVisible():
                self.update()

    def _outline(self) -> QPainterPath:
        r, k = self.rect().adjusted(1, 1, -1, -1), self.CUT
        path = QPainterPath(QPointF(r.left() + k, r.top()))
        path.lineTo(r.right(), r.top())
        path.lineTo(r.right(), r.bottom() - k)
        path.lineTo(r.right() - k, r.bottom())
        path.lineTo(r.left(), r.bottom())
        path.lineTo(r.left(), r.top() + k)
        path.closeSubpath()
        return path

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = self._outline()
        fill = QLinearGradient(0, 0, 0, self.height())
        fill.setColorAt(0, _alpha(theme.PANEL_SOLID, 238))
        fill.setColorAt(1, _alpha("#08131c", 225))
        p.fillPath(path, QBrush(fill))
        p.setPen(QPen(_alpha(theme.EDGE, 190), 1))
        p.drawPath(path)
        # corner accents
        p.setPen(QPen(_alpha(self.accent, 180), 1.5))
        r, k = self.rect().adjusted(1, 1, -1, -1), self.CUT
        p.drawLine(r.left() + k, r.top(), r.left() + k + 26, r.top())
        p.drawLine(r.left(), r.top() + k, r.left(), r.top() + k + 20)
        p.drawLine(r.right() - k, r.bottom(), r.right() - k - 26, r.bottom())
        p.drawLine(r.right(), r.bottom() - k, r.right(), r.bottom() - k - 20)
        p.drawLine(r.right() - 24, r.top(), r.right(), r.top())
        p.drawLine(r.right(), r.top(), r.right(), r.top() + 14)
        # light runner
        if not self.reduced:
            pts = [path.pointAtPercent((self._t - i * 0.004) % 1.0) for i in range(10)]
            for i in range(9):
                p.setPen(QPen(_alpha(self.accent, int(235 * (1 - i / 9))), 2))
                p.drawLine(pts[i], pts[i + 1])
        # header pip
        pulse = 0.5 + 0.5 * math.sin(self._t * math.tau * 6)
        p.setPen(Qt.NoPen)
        p.setBrush(_alpha(self.accent, int(120 + 135 * pulse)))
        p.drawRect(QRectF(16, 19, 6, 6))
        p.end()


class RingButton(QPushButton):
    """Responsive dock card with a circular instrument icon; a real focusable button."""

    def __init__(self, kind: str, caption: str, parent=None, size: int = 66):
        super().__init__(caption, parent)
        self.kind = kind
        self._size = size
        self._spin = 0.0
        self._hover = False
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(64, 72)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.setFocusPolicy(Qt.StrongFocus)
        self._timer = QTimer(self, interval=33, timeout=self._tick)
        self._timer.start()
        self.reduced = False

    def enterEvent(self, e):
        self._hover = True
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        super().leaveEvent(e)

    def _tick(self):
        active = self.isChecked() or self._hover or self.hasFocus()
        if active and not self.reduced:
            self._spin = (self._spin + (3.2 if self.isChecked() else 1.4)) % 360
            self.update()

    def sizeHint(self) -> QSize:
        return QSize(self._size + 18, self._size + 14)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on, enabled = self.isChecked(), self.isEnabled()
        active = self._hover or on or self.hasFocus()
        base = QColor(theme.TEAL if on else theme.CYAN)
        if self.objectName() == "danger":
            base = QColor(theme.ERR)
        if not enabled:
            base = QColor("#637d87")
        surface = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        fill = QLinearGradient(0, 0, 0, self.height())
        fill.setColorAt(0, _alpha("#1b3944" if active else "#102430", 240))
        fill.setColorAt(1, _alpha("#0a1823", 235))
        p.setPen(QPen(_alpha(base if active else theme.EDGE, 210), 1.3 if active else 1))
        p.setBrush(fill)
        p.drawRoundedRect(surface, 7, 7)
        r = max(10.0, min(20.0, self.height() * 0.24, self.width() * 0.25))
        c = QPointF(self.width() / 2, 8 + r)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(_alpha(base, 65), 0.8))
        p.drawEllipse(c, r, r)
        for start, span in ((12, 120), (180, 86)):
            p.setPen(QPen(_alpha(base, 220 if active else 115), 1.5, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(QRectF(c.x() - r, c.y() - r, r * 2, r * 2),
                      int((start + self._spin) * 16), span * 16)
        self._icon(p, c, r * 0.44, QColor(theme.TEXT) if on else base)
        if on:
            p.setPen(Qt.NoPen)
            p.setBrush(base)
            p.drawEllipse(QPointF(self.width() - 8, 8), 2.2, 2.2)
        if self.hasFocus():
            p.setPen(QPen(QColor(theme.TEXT), 1.2, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(surface.adjusted(3, 3, -3, -3), 4, 4)
        font = QFont(theme.FONT_DISPLAY.split(",")[0].strip("'"))
        font.setPixelSize(9)
        font.setLetterSpacing(QFont.AbsoluteSpacing, 0.6)
        p.setFont(font)
        p.setPen(QColor(theme.TEXT if enabled else theme.MUTED))
        caption = p.fontMetrics().elidedText(self.text(), Qt.ElideRight, max(1, self.width() - 6))
        p.drawText(QRectF(3, self.height() - 23, self.width() - 6, 18), Qt.AlignCenter, caption)
        p.end()

    def _icon(self, p: QPainter, c: QPointF, s: float, col: QColor) -> None:
        pen = QPen(col, 2.2)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        k = self.kind
        if k == "mic":
            p.drawRoundedRect(QRectF(c.x() - s * 0.35, c.y() - s, s * 0.7, s * 1.35), s * 0.35, s * 0.35)
            p.drawArc(QRectF(c.x() - s * 0.7, c.y() - s * 0.55, s * 1.4, s * 1.3), 180 * 16, 180 * 16)
            p.drawLine(QPointF(c.x(), c.y() + s * 0.75), QPointF(c.x(), c.y() + s * 1.05))
        elif k == "voice":
            for i, hgt in enumerate((0.35, 0.8, 1.15, 0.8, 0.35)):
                x = c.x() + (i - 2) * s * 0.42
                p.drawLine(QPointF(x, c.y() - s * hgt), QPointF(x, c.y() + s * hgt))
        elif k == "wake":
            p.drawEllipse(c, s * 0.18, s * 0.18)
            for scale in (0.65, 1.05):
                rr = s * scale
                rect = QRectF(c.x() - rr, c.y() - rr, rr * 2, rr * 2)
                p.drawArc(rect, -45 * 16, 90 * 16)
                p.drawArc(rect, 135 * 16, 90 * 16)
        elif k == "stop":
            p.drawRect(QRectF(c.x() - s * 0.7, c.y() - s * 0.7, s * 1.4, s * 1.4))
        elif k == "cancel":
            p.drawLine(QPointF(c.x() - s * 0.75, c.y() - s * 0.75), QPointF(c.x() + s * 0.75, c.y() + s * 0.75))
            p.drawLine(QPointF(c.x() + s * 0.75, c.y() - s * 0.75), QPointF(c.x() - s * 0.75, c.y() + s * 0.75))
        elif k == "screen":
            p.drawEllipse(QRectF(c.x() - s * 1.1, c.y() - s * 0.6, s * 2.2, s * 1.2))
            p.drawEllipse(c, s * 0.38, s * 0.38)
        else:
            p.drawEllipse(c, s * 0.8, s * 0.8)


class SpeechWave(QWidget):
    """Low-profile cyan waveform shown only while speech output is active."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._phase = 0.0
        self._active = False
        self._reduced = False
        self.setFixedSize(180, 34)
        self.setAccessibleName("JARVIS speech waveform")
        self._timer = QTimer(self, interval=42)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self.hide()

    def set_active(self, active: bool) -> None:
        self._active = bool(active)
        self.setVisible(self._active)
        self.update()

    def set_reduced_motion(self, reduced: bool) -> None:
        self._reduced = bool(reduced)
        self._timer.setInterval(200 if reduced else 42)
        self.update()

    def _tick(self) -> None:
        if self._active and not self._reduced:
            self._phase += 0.19
            self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(_alpha(theme.CYAN, 205), 2.4, Qt.SolidLine, Qt.RoundCap))
        mid = self.height() / 2
        count = 25
        for i in range(count):
            x = 7 + i * (self.width() - 14) / (count - 1)
            envelope = 0.22 + 0.78 * math.sin(math.pi * i / (count - 1))
            if self._reduced:
                amplitude = 4.0 * envelope
            else:
                amplitude = (3.0 + 10.5 * abs(math.sin(self._phase + i * 0.51))) * envelope
            p.drawLine(QPointF(x, mid - amplitude), QPointF(x, mid + amplitude))
        p.end()


class BootOverlay(QWidget):
    """Short start-up sequence. Every line is a REAL status check passed in by the window."""

    def __init__(self, lines: list[tuple[str, str, bool]], parent=None):
        super().__init__(parent)
        self.lines = lines
        self._t0 = time.monotonic()
        self._t = 0.0
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("Start-up sequence. Press any key or click to skip.")
        self._timer = QTimer(self, interval=33, timeout=self._tick)
        self._timer.start()

    DURATION = 3.0

    def _tick(self):
        self._t = time.monotonic() - self._t0  # wall-clock, so slow frames can't prolong it
        if self._t >= self.DURATION:
            self._timer.stop()
            self.hide()
            self.deleteLater()
        else:
            self.update()

    def _skip(self):
        self._t0 = min(self._t0, time.monotonic() - (self.DURATION - 0.3))

    def mousePressEvent(self, e):
        self._skip()

    def keyPressEvent(self, e):
        self._skip()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        fade = 1.0 if self._t < self.DURATION - 0.5 else max(0.0, (self.DURATION - self._t) / 0.5)
        p.fillRect(self.rect(), _alpha("#02060d", int(250 * fade)))
        c = QPointF(self.width() / 2, self.height() * 0.40)
        R = min(self.width(), self.height()) * 0.22
        grow = min(1.0, self._t / 1.2)
        for i in range(4):
            rr = R * (0.45 + 0.18 * i) * (0.3 + 0.7 * grow)
            pen = QPen(_alpha(theme.CYAN, int((220 - i * 40) * fade)), 2)
            p.setPen(pen)
            for k in range(3):
                p.drawArc(QRectF(c.x() - rr, c.y() - rr, 2 * rr, 2 * rr),
                          int((self._t * (60 + i * 40) * (-1) ** i + k * 120) * 16), int(80 * 16))
        title = QFont(theme.FONT_DISPLAY.split(",")[0].strip("'"))
        title.setPixelSize(int(R * 0.34))
        title.setLetterSpacing(QFont.AbsoluteSpacing, R * 0.12)
        p.setFont(title)
        p.setPen(_alpha(theme.CYAN, int(255 * fade)))
        p.drawText(QRectF(0, c.y() - R * 0.2, self.width(), R * 0.4), Qt.AlignCenter, "J.A.R.V.I.S")
        f = QFont(theme.FONT_MONO.split(",")[0].strip("'"))
        f.setPixelSize(13)
        p.setFont(f)
        y = c.y() + R * 1.35
        shown = int(max(0, (self._t - 0.5) / 0.35))
        for label, value, ok in self.lines[:shown]:
            p.setPen(_alpha(theme.MUTED, int(255 * fade)))
            p.drawText(QRectF(self.width() / 2 - 230, y, 330, 18), Qt.AlignLeft, label)
            p.setPen(_alpha(theme.OK if ok else theme.WARN, int(255 * fade)))
            p.drawText(QRectF(self.width() / 2 + 110, y, 200, 18), Qt.AlignLeft, value)
            y += 20
        p.end()


class KV(QWidget):
    """Compact aligned key/value rows. Values are always real or the literal text 'Unavailable'."""

    def __init__(self, keys: Sequence[str], parent=None):
        super().__init__(parent)
        self.setObjectName("transparent")
        g = QGridLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(10)
        g.setVerticalSpacing(2)
        self._vals: dict[str, QLabel] = {}
        for i, k in enumerate(keys):
            kl, vl = QLabel(k), QLabel("—")
            kl.setObjectName("key")
            vl.setObjectName("value")
            vl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            vl.setAccessibleName(k)
            g.addWidget(kl, i, 0)
            g.addWidget(vl, i, 1)
            self._vals[k] = vl
        g.setColumnStretch(1, 1)

    def set(self, key: str, text: str, available: bool = True) -> None:
        lb = self._vals[key]
        lb.setText(text)
        lb.setStyleSheet("" if available else f"color: {theme.MUTED}; font-style: italic;")


class Gauge(QWidget):
    """Circular gauge 0..100. value=None draws a dim 'N/A' ring (metric not exposed by the system)."""

    def __init__(self, label: str, color: str = theme.CYAN, parent=None):
        super().__init__(parent)
        self.label, self.color = label, QColor(color)
        self.value: float | None = None
        self.shown = 0.0
        self.setMinimumSize(70, 70)
        self.setMaximumSize(120, 120)
        self.setAccessibleName(f"{label} usage gauge")
        self._timer = QTimer(self, interval=33, timeout=self._anim)
        self._timer.start()

    def set_value(self, v: float | None) -> None:
        self.value = v
        self.setAccessibleDescription("Unavailable" if v is None else f"{v:.0f} percent")

    def _anim(self):
        target = self.value or 0.0
        if abs(target - self.shown) > 0.2:
            self.shown += (target - self.shown) * 0.25
            if self.isVisible():
                self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        side = min(self.width(), self.height()) - 10
        rect = QRectF((self.width() - side) / 2, (self.height() - side) / 2, side, side)
        segs = 36
        lit = 0 if self.value is None else int(round(min(max(self.shown, 0), 100) / 100 * segs))
        warm = self.value is not None and self.value >= 90
        for i in range(segs):
            a0 = 225 - i * (270 / segs)
            col = (QColor(theme.ERR) if warm else self.color) if i < lit else _alpha(theme.EDGE, 130)
            p.setPen(QPen(col, 6, Qt.SolidLine, Qt.FlatCap))
            p.drawArc(rect, int(a0 * 16), int(-(270 / segs - 2.2) * 16))
        p.setPen(QColor(theme.TEXT if self.value is not None else theme.MUTED))
        f = QFont()
        f.setPointSizeF(max(9.0, side / 6.2))
        f.setBold(True)
        p.setFont(f)
        txt = "N/A" if self.value is None else f"{self.value:.0f}%"
        p.drawText(rect, Qt.AlignCenter, txt)
        f2 = QFont()
        f2.setPointSizeF(7.5)
        p.setFont(f2)
        p.setPen(QColor(theme.MUTED))
        p.drawText(QRectF(rect.left(), rect.bottom() - 16, rect.width(), 16), Qt.AlignCenter, self.label)
        p.end()


class CoreBars(QWidget):
    """Tiny per-core utilisation bars."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.vals: list[float] = []
        self.setMinimumHeight(26)
        self.setMaximumHeight(34)
        self.setAccessibleName("CPU per-core utilisation")

    def set_values(self, vals: list[float]) -> None:
        self.vals = vals
        self.update()

    def paintEvent(self, _):
        if not self.vals:
            return
        p = QPainter(self)
        n, w, h = len(self.vals), self.width(), self.height()
        gap = 2
        bw = max(2.0, (w - gap * (n - 1)) / n)
        for i, v in enumerate(self.vals):
            x = i * (bw + gap)
            bh = max(1.0, (h - 2) * min(v, 100) / 100)
            p.fillRect(QRectF(x, 0, bw, h), _alpha(theme.EDGE, 70))
            p.fillRect(QRectF(x, h - bh, bw, bh), QColor(theme.CYAN))
        p.end()


class Graph(QWidget):
    """Live line graph, one or more series. fixed_max=None auto-scales (rates)."""

    def __init__(self, title: str, series: Sequence[str] = ("",), colors: Sequence[str] = (theme.CYAN,),
                 fixed_max: float | None = 100.0, fmt: Callable[[float], str] | None = None,
                 maxlen: int = 90, parent=None):
        super().__init__(parent)
        self.title = title
        self.names = list(series)
        self.colors = [QColor(c) for c in colors]
        self.fixed_max = fixed_max
        self.fmt = fmt or (lambda v: f"{v:.0f}%")
        self.data = [deque([0.0] * maxlen, maxlen=maxlen) for _ in self.names]
        self.unavailable = False
        self._smooth_max = 1.0
        self.setMinimumHeight(74)
        self.setAccessibleName(f"{title} graph")

    def set_unavailable(self, v: bool) -> None:
        self.unavailable = v
        self.update()

    def push(self, *values: float) -> None:
        for d, v in zip(self.data, values):
            d.append(float(v))
        self.setAccessibleDescription(", ".join(f"{n or self.title} {self.fmt(d[-1])}" for n, d in zip(self.names, self.data)))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), _alpha("#06121b", 235))
        p.setPen(QPen(_alpha(theme.EDGE, 120), 1))
        for i in range(1, 4):
            y = int(h * i / 4)
            p.drawLine(0, y, w, y)
        for i in range(1, 8):
            x = int(w * i / 8)
            p.drawLine(x, 0, x, h)
        small = QFont()
        small.setPointSizeF(8)
        p.setFont(small)
        if self.unavailable:
            p.setPen(QColor(theme.MUTED))
            p.drawText(self.rect(), Qt.AlignCenter, "Unavailable")
            p.setPen(QColor(theme.MUTED))
            p.drawText(8, 14, self.title)
            p.end()
            return
        mx = self.fixed_max
        if mx is None:
            peak = max((max(d) for d in self.data), default=1.0)
            self._smooth_max = max(1.0, self._smooth_max * 0.95, peak)
            mx = self._smooth_max * 1.15
        for d, col in zip(self.data, self.colors):
            n = len(d)
            pts = [QPointF(i * w / (n - 1), h - 4 - (min(v, mx) / mx) * (h - 22)) for i, v in enumerate(d)]
            grad = QLinearGradient(0, 0, 0, h)
            grad.setColorAt(0, _alpha(col, 80))
            grad.setColorAt(1, _alpha(col, 0))
            path = QPainterPath(QPointF(0, h))
            for pt in pts:
                path.lineTo(pt)
            path.lineTo(QPointF(w, h))
            p.fillPath(path, QBrush(grad))
            line = QPainterPath(pts[0])
            for pt in pts[1:]:
                line.lineTo(pt)
            p.setPen(QPen(_alpha(col, 55), 5))
            p.drawPath(line)
            p.setPen(QPen(col, 1.8))
            p.drawPath(line)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(pts[-1], 2.6, 2.6)
            p.setBrush(Qt.NoBrush)
        p.setPen(QColor(theme.MUTED))
        p.drawText(8, 14, self.title)
        x = w - 8
        for d, col, name in reversed(list(zip(self.data, self.colors, self.names))):
            txt = f"{name} {self.fmt(d[-1])}".strip()
            tw = p.fontMetrics().horizontalAdvance(txt)
            p.setPen(col)
            p.drawText(x - tw, 14, txt)
            x -= tw + 14
        p.end()
