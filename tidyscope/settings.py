"""User settings saved in ustawienia.json."""
from __future__ import annotations

import json
import os
import re
import shutil
import threading
from pathlib import Path

from .config import PROTECTED_PACKAGES, SETTINGS_FILE
from .errorlog import report
from .utils.safe_file import write_text


def norm_pkg(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


class Settings:
    """Settings saved in ustawienia.json next to the program.

    They hold things that must not get lost: the protected list and how to turn switched-off services back on. So the
    file is swapped in one step, the previous version is kept as a copy, and a damaged file is never quietly replaced
    with the defaults – `problem` says what happened, so the window can tell the user."""
    RESTORED, LOST = "restored", "lost"

    def __init__(self, path: Path):
        self.path = Path(path)
        self.backup = self.path.with_suffix(".kopia.json")
        self.damaged = self.path.with_suffix(".uszkodzone.json")
        self.problem: str | None = None
        self._lock = threading.RLock()  # background work saves too (services, compression)
        self.data = {"recycle": True, "theme": "system", "protected_paths": [], "protected_packages": [],
                     "options": {}}
        self.data.update(self._load())
        # a damaged or hand-edited file must not crash the program
        for key, kind in (("protected_paths", list), ("protected_packages", list), ("options", dict)):
            if not isinstance(self.data.get(key), kind):
                self.data[key] = kind()
        self.data["protected_paths"] = [p for p in self.data["protected_paths"] if isinstance(p, str) and p.strip()]
        self.data["protected_packages"] = [p for p in self.data["protected_packages"] if isinstance(p, str) and p.strip()]
        self._refresh_cache()

    @staticmethod
    def _read(path: Path) -> dict | None:
        """The file's content, or None when it is missing, unreadable or damaged."""
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return loaded if isinstance(loaded, dict) else None

    def _load(self) -> dict:
        self._file_ok = False  # whether the file on disk is good enough to become the backup copy
        if not self.path.exists():
            return {}  # the first start
        loaded = self._read(self.path)
        if loaded is not None:
            self._file_ok = True
            return loaded
        try:
            shutil.copy2(self.path, self.damaged)  # kept, so nothing is lost for good
        except OSError:
            pass
        loaded = self._read(self.backup)
        self.problem = self.LOST if loaded is None else self.RESTORED
        return loaded or {}

    def _refresh_cache(self):
        self._paths = [os.path.normcase(os.path.abspath(p)).rstrip("\\") for p in self.data["protected_paths"]]
        self._pkgs = {norm_pkg(p) for p in self.data["protected_packages"]}

    def save(self) -> bool:
        with self._lock:
            self._refresh_cache()
            # a copy first: another thread may add a key while the text is being made
            snapshot = {k: dict(v) if isinstance(v, dict) else list(v) if isinstance(v, list) else v
                        for k, v in dict(self.data).items()}
            try:
                if self._file_ok:
                    shutil.copy2(self.path, self.backup)
                write_text(self.path, json.dumps(snapshot, ensure_ascii=False, indent=2))
                self._file_ok = True
                return True
            except OSError as exc:
                report("saving the settings", exc)
                return False

    # ── a copy to keep or to take to another computer ──
    # Not in it: what belongs to this computer only (compressed programs, services switched off here).
    PORTABLE = {"recycle": bool, "detailed": bool, "check_updates": bool, "motion": str, "language": str,
                "protected_paths": list, "protected_packages": list, "options": dict}

    def export_to(self, path) -> None:
        with self._lock:
            content = {k: self.data[k] for k in self.PORTABLE if k in self.data}
            write_text(Path(path), json.dumps({"tidyscope_settings": 1, **content}, ensure_ascii=False, indent=2))

    def import_from(self, path) -> int:
        """Takes over the settings from an exported file; returns how many protected things it added. The protected lists
        are joined, never replaced – loading a file must not leave anything unprotected. ValueError = not such a file."""
        loaded = self._read(Path(path))
        if loaded is None or loaded.get("tidyscope_settings") != 1:
            raise ValueError("not a TidyScope settings file")
        with self._lock:
            added = 0
            for key, kind in self.PORTABLE.items():
                value = loaded.get(key)
                if not isinstance(value, kind):
                    continue
                if key.startswith("protected_"):
                    new = [v for v in value if isinstance(v, str) and v.strip() and v not in self.data[key]]
                    self.data[key] = [*self.data[key], *dict.fromkeys(new)]
                    added += len(set(new))
                elif key == "options":
                    self.data[key] = {**self.data[key], **value}
                else:
                    self.data[key] = value
            self.save()
            return added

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
