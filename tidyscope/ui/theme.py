"""Look: light/dark themes and the images in the lists."""
from __future__ import annotations

import tkinter as tk

from ..models import RISKS
from ..i18n import _


PALETTES = {
    "light": {"bg": None, "surface": None, "field": "#ffffff", "fg": "#111827", "muted": "#4b5563",
              "border": "#d1d5db", "select": "#cce4f7", "group": "#eef2f7", "details": "#f8fafc",
              "tip_bg": "#fffbe6", "tip_fg": "#111827", "accent": "#2563eb", "hover": "#e5e7eb"},
    "dark": {"bg": "#202124", "surface": "#2b2d31", "field": "#1a1b1e", "fg": "#e8eaed", "muted": "#9aa0a6",
             "border": "#3c4043", "select": "#2f4f7f", "group": "#2a3140", "details": "#26282c",
             "tip_bg": "#3c4043", "tip_fg": "#e8eaed", "accent": "#3b82f6", "hover": "#3a3d42"},
}


THEME_NAMES = {_("Systemowy"): "system", _("Jasny"): "light", _("Ciemny"): "dark"}


def system_prefers_dark() -> bool:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 0
    except OSError:
        return False


def make_row_images(size: int) -> dict:
    """Images for the first column: checkbox + coloured risk dot."""
    gap = max(5, size // 3)
    dot = max(8, int(size * 0.6)) | 1
    width = size + gap + dot
    b = max(1, size // 12)
    th = max(2, size // 7)
    images = {}
    for state in ("off", "on", "none"):
        for risk in (None, *RISKS):
            img = tk.PhotoImage(width=width, height=size)
            if state == "off":
                for box in ((0, 0, size, b), (0, size - b, size, size), (0, 0, b, size), (size - b, 0, size, size)):
                    img.put("#8a8f98", to=box)
            elif state == "on":
                img.put("#2563eb", to=(0, 0, size, size))
                for (x0, y0), (x1, y1) in (((0.22, 0.52), (0.42, 0.72)), ((0.42, 0.72), (0.78, 0.30))):
                    steps = int(size * 2)
                    for i in range(steps + 1):
                        t = i / steps
                        x = int((x0 + (x1 - x0) * t) * size) - th // 2
                        y = int((y0 + (y1 - y0) * t) * size) - th // 2
                        img.put("#ffffff", to=(max(0, x), max(0, y), min(size, x + th), min(size, y + th)))
            if risk:
                color = RISKS[risk][1]
                cx, cy, r = size + gap + dot / 2 - 0.5, size / 2 - 0.5, dot / 2
                for y in range(size):
                    for x in range(size + gap, width):
                        if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                            img.put(color, to=(x, y, x + 1, y + 1))
            images[(state, risk)] = img
    return images


def make_bar_images(width: int, height: int) -> list:
    """Mini bars for “what share of the parent folder this item takes” (0–100% in 5% steps)."""
    images = []
    for step in range(21):
        img = tk.PhotoImage(width=width, height=height)
        for box in ((0, 0, width, 1), (0, height - 1, width, height), (0, 0, 1, height), (width - 1, 0, width, height)):
            img.put("#9aa0a6", to=box)
        fill = int((width - 2) * step / 20)
        if fill > 0:
            img.put("#3b82f6", to=(1, 1, 1 + fill, height - 1))
        images.append(img)
    return images
