from __future__ import annotations

import logging
import os
import sys

from .qt_bind import (
    NoSubpixelAntialias,
    QFont,
    QGuiApplication,
    SansSerif,
    font_db_families,
    set_font_families,
)

log = logging.getLogger(__name__)

CJK_FAMILIES = (
    "Noto Sans CJK SC",
    "Noto Sans SC",
    "Source Han Sans SC",
    "Droid Sans Fallback",
    "WenQuanYi Micro Hei",
    "WenQuanYi Zen Hei",
)

PLATFORM_CJK_FAMILIES = {
    "win32": ("Microsoft YaHei UI", "Microsoft YaHei", "DengXian"),
    "darwin": ("PingFang SC", "Hiragino Sans GB"),
}


def ensure_utf8_stdio() -> None:
    os.environ.setdefault("PYTHONUTF8", "1")
    os.environ.setdefault("LANG", os.environ.get("LANG") or "C.UTF-8")
    os.environ.setdefault("LC_ALL", os.environ.get("LC_ALL") or "C.UTF-8")
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def apply_app_font(app: QGuiApplication, point_size: int = 10) -> str:
    available = set(font_db_families())
    candidates = (*PLATFORM_CJK_FAMILIES.get(sys.platform, ()), *CJK_FAMILIES)
    installed = [name for name in candidates if name in available]

    font = QFont(app.font())
    if installed:
        set_font_families(font, installed)
    elif sys.platform.startswith("linux"):
        log.warning("No preferred CJK font found. Install fonts-noto-cjk or fonts-wqy-microhei.")

    font.setPointSize(point_size)
    # Grayscale coverage keeps glyph edges neutral on translucent windows.
    font.setStyleHint(SansSerif, NoSubpixelAntialias)
    app.setFont(font)
    log.info("UI font: %s", font.family())
    return font.family()
