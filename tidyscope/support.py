"""The report for asking for help: versions and the latest errors, with your name taken out.

It is only copied to the clipboard – the user reads it and decides where to paste it.
"""
from __future__ import annotations

import os
import platform
import re
import sys
from pathlib import Path

from .config import APP_NAME, ERROR_LOG, FROZEN, HOME, VERSION

ENTRY = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d  ", re.M)  # how each entry of the error file begins
MAX_ERRORS, MAX_ENTRY = 5, 3000


def anonymous(text: str) -> str:
    """Without the names of accounts and of the computer, and without e-mail addresses."""
    text = re.sub(r"([A-Za-z]:(?:\\\\|\\|/)Users(?:\\\\|\\|/))(?!Public\b)[^\\/\"'<>|\r\n]+", r"\1you", text, flags=re.I)
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "<e-mail>", text)
    for name, instead in ((os.environ.get("USERNAME"), "you"), (HOME.name, "you"),
                          (os.environ.get("COMPUTERNAME"), "PC")):
        if name and len(name) > 2:
            text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", instead, text, flags=re.I)
    return text


def last_errors(path: Path = ERROR_LOG) -> list[str]:
    text = ""
    for part in (Path(str(path) + ".1"), Path(path)):  # the older half first
        try:
            text += part.read_text(encoding="utf-8", errors="replace")
        except OSError:
            pass
    starts = [m.start() for m in ENTRY.finditer(text)]
    entries = [text[a:b].strip() for a, b in zip(starts, [*starts[1:], len(text)])]
    return [e if len(e) <= MAX_ENTRY else e[:MAX_ENTRY // 2] + "\n…\n" + e[-MAX_ENTRY // 2:] for e in entries[-MAX_ERRORS:]]


def build_report(admin: bool, language: str, path: Path = ERROR_LOG) -> str:
    win = sys.getwindowsversion()
    errors = last_errors(path)
    head = [f"{APP_NAME} {VERSION} ({'exe' if FROZEN else 'source'}), language: {language}, administrator: {'yes' if admin else 'no'}",
            f"Windows {win.major}.{win.minor}.{win.build} {platform.machine()}, Python {platform.python_version()}",
            f"Errors recorded: {len(errors)} (latest {MAX_ERRORS} at most)"]
    return anonymous("\n".join(head) + "".join(f"\n\n---\n{e}" for e in errors)) + "\n"
