"""Running external programs (e.g. the chosen Python)."""
from __future__ import annotations

import os
import subprocess
import threading
import time

from ..config import NO_WINDOW


class Cancelled(RuntimeError):
    """The user clicked “Stop” while a program was running, and it was stopped."""


def kill_tree(proc: subprocess.Popen) -> None:
    """Stops a program we started together with everything it started."""
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, creationflags=NO_WINDOW)
    if proc.poll() is None:
        proc.kill()


def run_command(command, timeout: float, cancel: threading.Event | None = None, on_wait=None,
                **popen) -> subprocess.CompletedProcess:
    """Like subprocess.run (output captured as UTF-8 text, no window), but “Stop” works while it is running:

    * normally the program is stopped at once and Cancelled is raised;
    * with on_wait the program must not be cut off halfway (e.g. DISM changing Windows): on_wait() is called once,
      so the user can be told, and we wait until it finishes by itself.
    """
    proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW, **popen)
    deadline, told = time.monotonic() + timeout, False
    while True:
        try:
            out, err = proc.communicate(timeout=0.2)
            return subprocess.CompletedProcess(command, proc.returncode, out, err)
        except subprocess.TimeoutExpired:
            stop = cancel is not None and cancel.is_set()
            if stop and on_wait is not None:
                if not told:
                    told = True
                    on_wait()
                stop = False
            late = time.monotonic() > deadline
            if not stop and not late:
                continue
            kill_tree(proc)
            try:
                proc.communicate(timeout=5)  # collect the rest, so no pipe or process is left behind
            except subprocess.TimeoutExpired:
                pass
            if stop:
                raise Cancelled("cancelled") from None
            raise subprocess.TimeoutExpired(command, timeout) from None


def run_powershell(script: str, timeout: int = 120, cancel: threading.Event | None = None) -> str:
    """Runs a PowerShell script without a window and returns its output (UTF-8). Raises RuntimeError on failure
    (Cancelled, which is one, when the user stopped it)."""
    script = "[Console]::OutputEncoding = [Text.Encoding]::UTF8; $ErrorActionPreference = 'Stop'; " + script
    try:
        res = run_command(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                           "-Command", script], timeout, cancel)
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(str(exc)) from exc
    if res.returncode != 0:
        raise RuntimeError((res.stderr or res.stdout).strip().splitlines()[0] if (res.stderr or res.stdout).strip()
                           else f"PowerShell exit code {res.returncode}")
    return res.stdout


def run_python(py: str, args: list[str], timeout: int, cancel: threading.Event | None = None, on_wait=None):
    # PYTHONSAFEPATH: don't load modules from the working directory (Python 3.11+, older ones ignore it)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONSAFEPATH="1")
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    return run_command([py, *args], timeout, cancel, on_wait, cwd=os.path.dirname(py) or None, env=env)
