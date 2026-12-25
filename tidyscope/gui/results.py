"""Yesterday's lists, shown the moment the window opens (Memento pattern).

After every complete scan a tab's list is saved here; at the next start it is shown at once, with its date, while the
new scan runs. What comes back is only a picture: these rows can't be selected, so nothing is ever deleted on the
strength of old information. The file stays on this computer, next to the settings.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from .. import i18n
from ..utils.safe_file import write_text

VERSION = 1          # of the file's layout – an older file is simply ignored
MAX_AGE = 60 * 86400  # after two months the picture says nothing any more


class ResultStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.Lock()
        self._tabs = self._load()

    def _load(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        # the texts are already translated, so after a language change they are of no use
        if not isinstance(data, dict) or data.get("version") != VERSION or data.get("lang") != i18n.LANG:
            return {}
        tabs = data.get("tabs")
        return tabs if isinstance(tabs, dict) else {}

    def get(self, key: str) -> tuple[float, list] | None:
        """(when, rows for ListModel.load) or None."""
        entry = self._tabs.get(key)
        if not isinstance(entry, dict) or not isinstance(entry.get("rows"), list):
            return None
        when = entry.get("when")
        if not isinstance(when, (int, float)) or time.time() - when > MAX_AGE:
            return None
        return when, entry["rows"]

    def put(self, key: str, rows: list) -> None:
        with self._lock:
            self._tabs[key] = {"when": time.time(), "rows": rows}
            try:
                write_text(self.path, json.dumps({"version": VERSION, "lang": i18n.LANG, "tabs": self._tabs},
                                                 ensure_ascii=False))
            except (OSError, TypeError, ValueError):
                pass  # only a convenience – the next start just waits for the scan
