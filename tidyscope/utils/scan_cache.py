"""Remembers slow measurements that rarely change between runs – e.g. Windows' component store analysis (DISM takes
about half a minute and its answer only changes after updates). A small JSON file next to the other data files.

get() returns nothing once an entry is older than the given age, so a stale answer is never shown; forget() drops an
entry right after the thing it measured was cleaned up.
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

from ..config import SCAN_CACHE


class ScanCache:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.Lock()
        self._data: dict | None = None

    def _load(self) -> dict:
        if self._data is None:
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                self._data = data if isinstance(data, dict) else {}
            except (OSError, ValueError):
                self._data = {}
        return self._data

    def _save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(self._data, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            pass  # only a speed-up – the next run measures again

    def get(self, key: str, max_age: float):
        with self._lock:
            entry = self._load().get(key)
        if isinstance(entry, dict) and time.time() - float(entry.get("t", 0)) < max_age:
            return entry.get("v")
        return None

    def put(self, key: str, value) -> None:
        with self._lock:
            self._load()[key] = {"t": time.time(), "v": value}
            self._save()

    def forget(self, *keys: str) -> None:
        with self._lock:
            data = self._load()
            if any(data.pop(k, None) is not None for k in keys):
                self._save()


CACHE = ScanCache(SCAN_CACHE)
