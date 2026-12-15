"""Running external programs (e.g. the chosen Python)."""
from __future__ import annotations

import os
import subprocess

from ..config import NO_WINDOW


def run_powershell(script: str, timeout: int = 120) -> str:
    """Runs a PowerShell script without a window and returns its output (UTF-8). Raises RuntimeError on failure."""
    script = "[Console]::OutputEncoding = [Text.Encoding]::UTF8; $ErrorActionPreference = 'Stop'; " + script
    try:
        res = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                              "-Command", script], capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=timeout, creationflags=NO_WINDOW)
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(str(exc)) from exc
    if res.returncode != 0:
        raise RuntimeError((res.stderr or res.stdout).strip().splitlines()[0] if (res.stderr or res.stdout).strip()
                           else f"PowerShell exit code {res.returncode}")
    return res.stdout


def run_python(py: str, args: list[str], timeout: int):
    # PYTHONSAFEPATH: don't load modules from the working directory (Python 3.11+, older ones ignore it)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONSAFEPATH="1")
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    return subprocess.run([py, *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, creationflags=NO_WINDOW, cwd=os.path.dirname(py), env=env)
