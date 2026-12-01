"""User settings saved in ustawienia.json."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from .config import PROTECTED_PACKAGES, SETTINGS_FILE


def norm_pkg(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


class Settings:
    """Settings saved in ustawienia.json next to the program."""

    def __init__(self, path: Path):
        self.path = path
        self.data = {"recycle": True, "theme": "system", "protected_paths": [], "protected_packages": [],
                     "options": {}}
        try:
            with open(path, encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                self.data.update(loaded)
        except (OSError, ValueError):
            pass
        # a damaged or hand-edited file must not crash the program
        for key, kind in (("protected_paths", list), ("protected_packages", list), ("options", dict)):
            if not isinstance(self.data.get(key), kind):
                self.data[key] = kind()
        self.data["protected_paths"] = [p for p in self.data["protected_paths"] if isinstance(p, str) and p.strip()]
        self.data["protected_packages"] = [p for p in self.data["protected_packages"] if isinstance(p, str) and p.strip()]
        self._refresh_cache()

    def _refresh_cache(self):
        self._paths = [os.path.normcase(os.path.abspath(p)).rstrip("\\") for p in self.data["protected_paths"]]
        self._pkgs = {norm_pkg(p) for p in self.data["protected_packages"]}

    def save(self):
        self._refresh_cache()
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
        except OSError:
            pass

    def get(self, key, default=None):
        return self.data["options"].get(key, default)

    def set(self, key, value):
        self.data["options"][key] = value

    def choice(self, key, allowed, default):
        """A remembered choice from a list – or the default when it's no longer on the list
        (e.g. after a language change the filter labels are different)."""
        value = self.get(key, default)
        return value if value in allowed else default

    def is_protected_path(self, path: str) -> bool:
        """Protected are the item itself, everything inside it and every folder that contains it."""
        if not self._paths:
            return False
        p = os.path.normcase(os.path.abspath(path)).rstrip("\\")
        return any(p == q or p.startswith(q + "\\") or q.startswith(p + "\\") for q in self._paths)

    def is_protected_package(self, name: str) -> bool:
        return norm_pkg(name) in PROTECTED_PACKAGES or norm_pkg(name) in self._pkgs


SETTINGS = Settings(SETTINGS_FILE)
