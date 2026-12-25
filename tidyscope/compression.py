"""Transparent Windows compression (compact.exe /EXE – the same technique Windows uses for itself).

Files stay where they are and keep working: Windows decompresses them on the fly when they are read. It suits
folders you rarely use (old games, big programs) and is fully reversible. Records of what was compressed (and how
much it saved) are kept in the settings, so the Programs & games tab can show it and undo it.
"""
from __future__ import annotations

import os
import subprocess
import time

from .config import NO_WINDOW
from .settings import SETTINGS
from .utils.fs import disk_free

ALGORITHM = "XPRESS16K"  # good ratio, fast to read; LZX packs a bit more but is slow to compress
MIN_SIZE = 200 * 1024 * 1024


def _run(args: list[str], cancel) -> int:
    proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
    while proc.poll() is None:
        if cancel.is_set():
            proc.kill()  # files are compressed one by one – stopping halfway leaves every file readable
            return -1
        time.sleep(0.3)
    return proc.returncode


def compress_command(folder: str) -> list[str]:
    return ["compact.exe", "/c", f"/s:{folder}", f"/exe:{ALGORITHM}", "/i", "/q"]


def uncompress_command(folder: str) -> list[str]:
    return ["compact.exe", "/u", f"/s:{folder}", "/exe", "/i", "/q"]


def records() -> dict:
    data = SETTINGS.data.get("compressed")
    return data if isinstance(data, dict) else {}


def record_for(folder: str) -> dict | None:
    return records().get(os.path.normcase(os.path.abspath(folder))) if folder else None


def compress(folder: str, name: str, cancel) -> int:
    """Compresses the folder; returns bytes saved (measured as free disk space gained)."""
    before = disk_free(folder) or 0
    code = _run(compress_command(folder), cancel)
    saved = max(0, (disk_free(folder) or 0) - before)
    if code != -1:
        recs = dict(records())
        recs[os.path.normcase(os.path.abspath(folder))] = {"name": name, "date": time.time(), "saved": saved}
        SETTINGS.data["compressed"] = recs
        SETTINGS.save()
    return saved


def uncompress(folder: str, cancel) -> bool:
    code = _run(uncompress_command(folder), cancel)
    if code == -1:
        return False
    recs = dict(records())
    recs.pop(os.path.normcase(os.path.abspath(folder)), None)
    SETTINGS.data["compressed"] = recs
    SETTINGS.save()
    return True
