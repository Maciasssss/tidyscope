"""The error file (bledy.log next to the settings): what went wrong, with technical details.

TidyScope.exe has no console, so without this file an unexpected error would leave no trace. It stays on this
computer – nothing is ever sent anywhere – and never grows beyond about 1 MB (the older half is dropped).
"""
from __future__ import annotations

import itertools
import logging
import sys
import threading
from logging.handlers import RotatingFileHandler

from .config import ERROR_LOG

LOGGER = logging.getLogger("tidyscope")
MAX_BYTES = 512 * 1024
_COUNT = itertools.count(1)
_last = 0  # how many errors were recorded since the start


def setup(path=ERROR_LOG) -> None:
    """Called once, when the window starts. The file appears only with the first error (delay=True)."""
    handler = RotatingFileHandler(path, maxBytes=MAX_BYTES, backupCount=1, encoding="utf-8", delay=True)
    handler.setFormatter(logging.Formatter("%(asctime)s  %(message)s", "%Y-%m-%d %H:%M:%S"))
    LOGGER.addHandler(handler)
    if sys.stderr is not None:  # started from a terminal: show it there too
        LOGGER.addHandler(logging.StreamHandler())
    LOGGER.propagate = False
    sys.excepthook = lambda kind, exc, tb: LOGGER.error("uncaught error", exc_info=(kind, exc, tb))
    threading.excepthook = lambda args: LOGGER.error(
        "uncaught error in thread %s", args.thread.name if args.thread else "?",
        exc_info=(args.exc_type, args.exc_value, args.exc_traceback))


def report(where: str, exc: BaseException | None = None) -> None:
    """Records an error with its traceback; `where` says what the program was doing."""
    global _last
    _last = next(_COUNT)
    LOGGER.error(where, exc_info=exc if exc is not None else True)


def note(where: str, exc: BaseException) -> None:
    """Something didn't work, but the program did it another way – worth a line in the file, not worth telling the user."""
    LOGGER.warning("%s: %s: %s", where, type(exc).__name__, exc)


def count() -> int:
    """How many errors were recorded so far – compare before and after a task to know whether it had any."""
    return _last
