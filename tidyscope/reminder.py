"""Weekly reminder via Windows Task Scheduler."""
from __future__ import annotations

import ctypes
import subprocess
import threading

from .config import NO_WINDOW, REMINDER_TASK, launch_args
from .models import Risk
from .scanners.catalog import scan_caches
from .settings import SETTINGS
from .utils.format import human
from .utils.winapi import enable_dpi_awareness
from .i18n import _


def reminder_command() -> str:
    return subprocess.list2cmdline(launch_args("--przypomnienie"))


def reminder_enabled() -> bool:
    try:
        return subprocess.run(["schtasks", "/Query", "/TN", REMINDER_TASK], capture_output=True, timeout=20,
                              creationflags=NO_WINDOW).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def set_reminder(on: bool) -> tuple[bool, str]:
    """Turns the Windows Task Scheduler task on/off (Sunday 18:00, only while you are signed in)."""
    if on:
        args = ["schtasks", "/Create", "/TN", REMINDER_TASK, "/TR", reminder_command(), "/SC", "WEEKLY", "/D", "SUN",
                "/ST", "18:00", "/F"]
    else:
        args = ["schtasks", "/Delete", "/TN", REMINDER_TASK, "/F"]
    try:
        r = subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=30, creationflags=NO_WINDOW)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    return r.returncode == 0, (r.stderr or r.stdout).strip()


def reminder_safe_total() -> int:
    """How much space the safe (green) items in the “Caches & tools” tab take."""
    results = scan_caches(threading.Event(), lambda _m: None)
    return sum(item.size for item in results
               if item.risk == Risk.SAFE and not any(SETTINGS.is_protected_path(p) for p in item.paths))


def run_reminder():
    """Mode started by Task Scheduler: checks the drive in the background and only ASKS. It never deletes anything."""
    enable_dpi_awareness()
    safe = reminder_safe_total()
    if safe < float(SETTINGS.get("reminder_min_gb", 2)) * (1 << 30):
        return
    text = (_("Możesz bezpiecznie odzyskać {size} — to pliki tymczasowe i cache, które programy odtworzą "
          "same.\n\nOtworzyć teraz TidyScope? Nic nie zostanie usunięte bez Twojej zgody.").format(size=human(safe)))
    flags = 0x4 | 0x40 | 0x10000 | 0x40000  # Yes/No, information icon, always on top
    if ctypes.windll.user32.MessageBoxW(None, text, _("TidyScope — cotygodniowe przypomnienie"), flags) == 6:
        subprocess.Popen(launch_args())
