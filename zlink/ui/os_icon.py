"""Compact, resolution-independent OS marks for device cards."""

from __future__ import annotations

import math

from . import themes
from .i18n import i18n
from .qt_bind import Antialiasing, NoPen, QColor, QPainterPath, QPen, QWidget, widget_painter


def _family(label: str) -> str:
    name = label.casefold()
    if name.startswith("windows"):
        return "windows"
    if name.startswith("ubuntu"):
        return "ubuntu"
    if name.startswith(("macos", "mac os", "darwin", "os x")):
        return "macos"
    if name.startswith((
        "linux", "debian", "fedora", "arch", "centos", "rhel", "opensuse",
        "kali", "raspberry pi", "pop!", "elementary", "manjaro",
    )):
        return "linux"
    return "unknown"


class DeviceOsIcon(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._family = "unknown"
        self.setFixedSize(23, 23)

    def set_system(self, os_name: str | None) -> None:
        label = (os_name or "").strip()
        self._family = _family(label)
        description = label or i18n.t("os_unknown")
        self.setToolTip(description)
        self.setAccessibleName(description)
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        colors = themes.CURRENT
        with widget_painter(self) as painter:
            painter.setRenderHint(Antialiasing, True)
            painter.setPen(NoPen)
            if self._family == "windows":
                painter.setBrush(QColor("#0968BC"))
                painter.drawRoundedRect(0, 0, 23, 23, 5, 5)
                painter.setBrush(QColor("#FFFFFF"))
                for x, y in ((5, 5), (12, 5), (5, 12), (12, 12)):
                    painter.drawRect(x, y, 6, 6)
                return

            if self._family == "ubuntu":
                painter.setBrush(QColor("#C94015"))
                painter.drawEllipse(0, 0, 23, 23)
                white = QColor("#FFFFFF")
                painter.setPen(QPen(white, 1.5))
                for angle in (20, 140, 260):
                    painter.drawArc(6, 6, 11, 11, angle * 16, 80 * 16)
                painter.setPen(NoPen)
                painter.setBrush(white)
                for angle in (0, 120, 240):
                    rad = math.radians(angle)
                    x = round(10 + math.cos(rad) * 7)
                    y = round(10 - math.sin(rad) * 7)
                    painter.drawEllipse(x, y, 3, 3)
                return

            painter.setBrush(QColor(colors.unknown_bg))
            painter.drawRoundedRect(0, 0, 23, 23, 5, 5)
            ink = QColor(colors.text)
            if self._family == "macos":
                apple = QPainterPath()
                apple.moveTo(12, 8)
                apple.cubicTo(13, 8, 15, 6, 18, 9)
                apple.cubicTo(15, 11, 16, 14, 19, 14.5)
                apple.cubicTo(18, 17, 16, 20, 14, 19)
                apple.cubicTo(12, 18, 12, 18, 10, 19)
                apple.cubicTo(7, 20, 4, 15, 5, 11)
                apple.cubicTo(6, 8, 8, 7, 12, 8)
                apple.closeSubpath()
                apple.moveTo(12, 7)
                apple.cubicTo(11.5, 5, 13.5, 3.5, 16, 3)
                apple.cubicTo(16, 5, 14, 7, 12, 7)
                apple.closeSubpath()
                painter.fillPath(apple, ink)
                return

            painter.setBrush(QColor(0, 0, 0, 0))
            painter.setPen(QPen(ink, 1.4))
            painter.drawRoundedRect(4, 5, 15, 11, 2, 2)
            if self._family == "linux":
                painter.drawLine(7, 8, 10, 10)
                painter.drawLine(10, 10, 7, 12)
                painter.drawLine(12, 12, 16, 12)
            else:
                painter.drawLine(11, 16, 11, 19)
                painter.drawLine(8, 19, 15, 19)
