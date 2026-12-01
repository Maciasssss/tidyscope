"""Running external programs (e.g. the chosen Python)."""
from __future__ import annotations

import os
import subprocess

from ..config import NO_WINDOW


def run_python(py: str, args: list[str], timeout: int):
    # PYTHONSAFEPATH: don't load modules from the working directory (Python 3.11+, older ones ignore it)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONSAFEPATH="1")
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    return subprocess.run([py, *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, creationflags=NO_WINDOW, cwd=os.path.dirname(py), env=env)
