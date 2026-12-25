"""Program paths, data folders and constants used across the package.

This module imports nothing from the package – it is the lowest layer, used by all the others.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

APP_NAME = "TidyScope"
VERSION = "1.4.0"
REPOSITORY = "Maciasssss/tidyscope"  # on GitHub
FROZEN = getattr(sys, "frozen", False)  # True when running as TidyScope.exe

# ── program location ───────────────────────────────────────────────────────────
PACKAGE_DIR = Path(__file__).resolve().parent              # …\tidyscope (code)
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else PACKAGE_DIR.parent
LAUNCHER = Path(sys.executable) if FROZEN else APP_DIR / "TidyScope.pyw"
RES_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))           # resources bundled into the .exe (icon)
ICON_FILE = RES_DIR / "icon.ico"

# ── Windows folders ────────────────────────────────────────────────────────────
HOME = Path.home()
LOCAL = Path(os.environ.get("LOCALAPPDATA") or HOME / "AppData" / "Local")
ROAMING = Path(os.environ.get("APPDATA") or HOME / "AppData" / "Roaming")
WINDIR = Path(os.environ.get("WINDIR") or r"C:\Windows")
PROGRAMDATA = Path(os.environ.get("PROGRAMDATA") or r"C:\ProgramData")
# your regular folders – never treated as a “program folder”
USER_FOLDERS = {os.path.normcase(str(HOME / n)) for n in
                ("Desktop", "Downloads", "Documents", "Pictures", "Videos", "Music", "OneDrive", "Pulpit")}


def _writable(folder: Path) -> bool:
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / ".tidyscope_write_test"
        with open(probe, "a", encoding="utf-8"):
            pass
        probe.unlink()
        return True
    except OSError:
        return False


# ── data files ─────────────────────────────────────────────────────────────────
# The log, settings and package list live next to the program (“portable”). If that folder isn't writable
# (e.g. Program Files), they go to AppData – without the log there would be no History or restore.
DATA_DIR = APP_DIR if _writable(APP_DIR) else LOCAL / "TidyScope"
DELETE_LOG = DATA_DIR / "dziennik_usuniec.txt"
PIP_RESTORE = DATA_DIR / "odinstalowane_pakiety.txt"
SETTINGS_FILE = DATA_DIR / "ustawienia.json"
ERROR_LOG = DATA_DIR / "bledy.log"                   # unexpected errors (see errorlog.py)
SUMMARY_CACHE = DATA_DIR / "ostatni_skan.json"
RESULTS_FILE = DATA_DIR / "poprzednie_wyniki.json"  # the last lists, shown at once at the next start
SCAN_CACHE = DATA_DIR / "pamiec_pomiarow.json"     # slow measurements kept for a while (e.g. DISM)
INSTANCE_LOCK = "Local\\TidyScope-single-instance"
REMINDER_TASK = "TidyScope - weekly reminder"

# ── constants ──────────────────────────────────────────────────────────────────
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# OneDrive “online-only” files – they take no disk space, and reading them would force a download
CLOUD_ONLY_ATTRS = 0x1000 | 0x40000 | 0x400000
PARTIAL = 64 * 1024  # how many bytes from the start and end of a file we compare first when looking for duplicates
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff"}
TEMP_MIN_AGE_DAYS = 2  # fresh temporary files may still be in use by running programs

# Folders skipped when looking for duplicates and large files
ALWAYS_SKIP = {"appdata", "$recycle.bin", "system volume information", "node_modules", ".git",
               "__pycache__", "site-packages", ".venv", "venv", ".dart_tool", ".gradle", "conda-meta"}
ROOT_SKIP = {"windows", "program files", "program files (x86)", "programdata", "recovery",
             "$windows.~bt", "$windows.~ws", "$winreagent", "msocache", "perflogs"}
PROTECTED_FILES = {"pagefile.sys", "hiberfil.sys", "swapfile.sys", "dumpstack.log", "dumpstack.log.tmp"}
PROTECTED_PACKAGES = {"pip", "setuptools", "wheel"}


def launch_args(*extra: str) -> list[str]:
    """Command that starts TidyScope: TidyScope.exe, or pythonw + TidyScope.pyw (no console window)."""
    if FROZEN:
        return [sys.executable, *extra]
    pyw = re.sub(r"python\.exe$", "pythonw.exe", sys.executable, flags=re.I)
    return [pyw if os.path.isfile(pyw) else sys.executable, str(LAUNCHER), *extra]
