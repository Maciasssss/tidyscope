"""Remembers slow measurements that rarely change between runs – e.g. Windows' component store analysis (DISM takes
about half a minute and its answer only changes after updates). A small JSON file next to the other data files.

get() returns nothing once an entry is older than the given age, so a stale answer is never shown; forget() drops an
entry right after the thing it measured was cleaned up.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Callable

from ..config import SCAN_CACHE
from ..errorlog import note
from .safe_file import write_text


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
        try:
            write_text(self.path, json.dumps(self._data, ensure_ascii=False))
        except OSError:
            pass  # only a speed-up – the next run measures again

    def get(self, key: str, max_age: float):
        with self._lock:
            entry = self._load().get(key)
        if isinstance(entry, dict) and time.time() - float(entry.get("t", 0)) < max_age:
            return entry.get("v")
        return None

    def entry(self, key: str):
        """(the answer, when it was measured) whatever its age, or None."""
        with self._lock:
            entry = self._load().get(key)
        return (entry.get("v"), float(entry.get("t") or 0)) if isinstance(entry, dict) and "v" in entry else None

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


class SlowMeasure:
    """A slow answer that is shown at once and renewed in the background (“stale while revalidate”).

    measure(cancel) → the answer, or None when there is none. last() is the remembered answer with its date;
    renew() measures again in its own thread, never twice at the same time, and then calls on_ready."""

    _all: list["SlowMeasure"] = []

    def __init__(self, key: str, max_age: float, measure: Callable, cache: ScanCache = CACHE):
        self.key, self.max_age, self.measure, self.cache = key, max_age, measure, cache
        self.on_ready: Callable[[], None] | None = None
        self._lock = threading.Lock()
        self._cancel: threading.Event | None = None
        self._all.append(self)

    def last(self):
        return self.cache.entry(self.key)

    def fresh(self) -> bool:
        return self.cache.get(self.key, self.max_age) is not None

    def renew(self) -> bool:
        """Starts measuring unless it is running already."""
        with self._lock:
            if self._cancel is not None:
                return False
            cancel = self._cancel = threading.Event()
        threading.Thread(target=self._run, args=(cancel,), name=f"measure-{self.key}", daemon=True).start()
        return True

    def _run(self, cancel: threading.Event) -> None:
        value = None
        try:
            value = self.measure(cancel)
        except Exception as exc:  # noqa: BLE001 – the old answer simply stays
            note(f"measuring {self.key} in the background", exc)
        finally:
            with self._lock:
                if self._cancel is cancel:
                    self._cancel = None
        if value is not None and not cancel.is_set():
            self.cache.put(self.key, value)
            if self.on_ready is not None:
                self.on_ready()

    def stop(self) -> None:
        """Before cleaning the measured thing and when the program closes."""
        with self._lock:
            if self._cancel is not None:
                self._cancel.set()
                self._cancel = None

    @classmethod
    def stop_all(cls) -> None:
        for one in cls._all:
            one.stop()
