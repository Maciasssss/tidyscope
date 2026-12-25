"""Safety policy: what must not be deleted and which files belong to programs."""
from __future__ import annotations

import os
import tempfile
from functools import lru_cache
from pathlib import Path

from .config import (ALWAYS_SKIP, APP_DIR, DATA_DIR, DELETE_LOG, HOME, LAUNCHER, LOCAL, PACKAGE_DIR, PIP_RESTORE,
                     PROGRAMDATA, PROTECTED_FILES, ROAMING, ROOT_SKIP, SETTINGS_FILE, USER_FOLDERS, WINDIR)
from .settings import SETTINGS
from .utils.fs import file_hash, is_empty_tree, is_link_path
from .utils.shortcuts import broken_target
from .utils.winapi import known_folders
from .i18n import _


# Build output folders – skipped if a project file sits next to them (they are deleted as a whole in the Development tab)
BUILD_OUTPUTS = {
    "build": ("pubspec.yaml", "package.json", "build.gradle", "build.gradle.kts", "cmakelists.txt",
              "pyproject.toml", "setup.py"),
    "target": ("cargo.toml", "pom.xml"),
    "dist": ("package.json", "pyproject.toml", "setup.py"),
    "library": ("projectsettings",), "obj": ("projectsettings",), "temp": ("projectsettings",),
    ".godot": ("project.godot",),
}


def should_skip(parent: str, name: str) -> bool:
    n = name.lower()
    if n in ALWAYS_SKIP or (len(parent) <= 3 and n in ROOT_SKIP):
        return True
    if n.startswith(".") and os.path.normcase(parent) == os.path.normcase(str(HOME)):
        return True  # .android, .vscode, .gradle… – program data, not your files
    markers = BUILD_OUTPUTS.get(n)
    return bool(markers) and any(os.path.exists(os.path.join(parent, m)) for m in markers)


def looks_like_program_dir(path: str, entries: list, git: bool = True) -> bool:
    """A git repository or an installed program (SDK, Blender, a game…) – we don't touch individual files inside."""
    if os.path.normcase(path) in USER_FOLDERS:
        return False
    names = [e.name.lower() for e in entries]
    if git and ".git" in names:
        return True
    if "bin" in names and any(os.path.exists(os.path.join(path, "bin", x))
                              for x in ("flutter.bat", "dart.bat", "dart.exe")):
        return True  # Flutter / Dart SDK
    dlls = sum(n.endswith((".dll", ".pyd")) for n in names)
    exes = sum(n.endswith(".exe") for n in names)
    return dlls >= 3 or (dlls >= 1 and exes >= 1)


def _norm(path) -> str:
    return os.path.normcase(os.path.abspath(_plain(str(path)))).rstrip("\\")


def _plain(path: str) -> str:
    r"""Without the \\?\ prefix, which would hide where the path really leads."""
    if path.startswith("\\\\?\\UNC\\"):
        return "\\\\" + path[8:]
    return path[4:] if path.startswith("\\\\?\\") and path[5:6] == ":" else path


def real_location(path: str) -> str:
    """The path as it really is on the disk: junctions, symbolic links and short names (PROGRA~1) of the folders
    above resolved. The last part stays as it is – deleting a link removes the link, not its target."""
    p = os.path.abspath(_plain(str(path)))
    parent, name = os.path.split(p)
    if not name:
        return p
    parent = _plain(os.path.realpath(parent))
    if "~" in name and not is_link_path(p):
        name = os.path.basename(_plain(os.path.realpath(p))) or name
    return os.path.join(parent, name)


# Folders right on the system drive that belong to Windows – with everything inside
SYSTEM_DRIVE_TREES = ("recovery", "boot", "efi", "$winreagent", "config.msi")
# The same on every drive (the Recycle Bin is emptied only by Windows itself)
ANY_DRIVE_TREES = ("$recycle.bin", "system volume information", "windowsapps", "wpsystem")


def _user_folders() -> set:
    """Desktop, Documents, Pictures… – where they really are, also when moved to OneDrive or to another drive."""
    names = ("Desktop", "Documents", "Downloads", "Pictures", "Videos", "Music", "Saved Games", "Favorites",
             "Contacts", "Links", "Searches", "Pulpit", "Dokumenty", "Obrazy", "OneDrive")
    drives = {os.environ[v] for v in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial") if os.environ.get(v)}
    roots = {str(HOME), str(HOME / "OneDrive"), *drives}
    public = os.environ.get("PUBLIC") or str(HOME.parent / "Public")
    return (drives | {os.path.join(r, n) for r in roots for n in names} | set(known_folders())
            | {public} | {os.path.join(public, n) for n in (*names, "Libraries")})


@lru_cache(maxsize=1)
def _critical_paths() -> frozenset:
    """Folders that must not be deleted themselves (what is inside them may be)."""
    paths = {HOME, HOME.parent, HOME / "AppData", LOCAL, ROAMING, HOME / "AppData" / "LocalLow", PROGRAMDATA,
             LOCAL / "Microsoft", LOCAL / "Packages", LOCAL / "Programs", ROAMING / "Microsoft",
             PROGRAMDATA / "Microsoft", PROGRAMDATA / "Package Cache",
             APP_DIR, DATA_DIR, DELETE_LOG, PIP_RESTORE, SETTINGS_FILE, SETTINGS.backup}
    for v in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432"):
        if os.environ.get(v):
            paths |= {os.environ[v], os.path.join(os.environ[v], "Common Files")}
    paths |= {LAUNCHER, PACKAGE_DIR}  # TidyScope itself
    paths |= _user_folders() | USER_FOLDERS
    return frozenset({_norm(p) for p in paths} | {_norm(os.path.realpath(p)) for p in paths})


class SafetyPolicy:
    """Decides whether a path may be deleted. Deletion receives it from outside, so tests can pass
    a policy with different settings."""
    USER_PROTECTED = "user"   # on the user's protected list
    SYSTEM = "system"         # a place the program never deletes

    def __init__(self, settings=None):
        self.settings = settings or SETTINGS

    def verdict(self, path: str):
        if self.settings.is_protected_path(path) or self.settings.is_protected_path(real_location(path)):
            return self.USER_PROTECTED
        if is_critical_path(path):
            return self.SYSTEM
        return None


def is_critical_path(path: str, containing: bool = True) -> bool:
    """The last line of defence: the program will NEVER delete these places, whatever was selected – a drive,
    Windows (except the contents of its Temp), recovery and boot files, any account's folder, the main folders of your account
    (Desktop, Documents, OneDrive…), AppData, Program Files, TidyScope itself, or a folder that contains any of
    them. Checked twice: as written and where the path really leads (junctions, short names).
    containing=False – don't mind such a place inside the folder (used when only its old contents are cleaned)."""
    return any(_is_critical(p, containing) for p in {_norm(path), _norm(real_location(path))})


def _is_critical(p: str, containing: bool = True) -> bool:
    if len(p) <= 2 or p.startswith("\\\\?\\") or p.startswith("\\\\.\\"):  # a whole drive or a raw device
        return True
    drive, rest = os.path.splitdrive(p)
    parts = rest.strip("\\").split("\\")
    if not parts[0] or parts[0] in ANY_DRIVE_TREES or (len(parts) == 1 and parts[0] in PROTECTED_FILES):
        return True  # “not parts[0]” – the root of a network share
    if drive == _norm(WINDIR)[:2] and (parts[0] in SYSTEM_DRIVE_TREES or p in _boot_files(drive)):
        return True
    if any(part in ("windowsapps", "wpsystem") for part in parts[1:2]):  # Program Files\WindowsApps
        return True
    win = _norm(WINDIR)
    allowed = (win + "\\temp\\", win + "\\softwaredistribution\\download\\")  # only the contents of these folders
    if p == win or (p.startswith(win + "\\") and not p.startswith(allowed) and not is_crash_dump(p)):
        return True
    users = _norm(HOME.parent)
    if os.path.dirname(p) == users or p.startswith(users + "\\default\\"):  # any account, not only yours
        return True
    critical = _critical_paths()
    return p in critical or (containing and any(c.startswith(p + "\\") for c in critical))


def is_crash_dump(path: str) -> bool:
    r"""A memory dump Windows wrote after its own crash: *.dmp in LiveKernelReports and Minidump, or MEMORY.DMP –
    the only files in the Windows folder (besides its Temp and downloaded updates) that may be deleted."""
    p, win = os.path.normcase(path), _norm(WINDIR)
    return p == win + "\\memory.dmp" or (p.endswith(".dmp") and p.startswith(
        (win + "\\livekernelreports\\", win + "\\minidump\\")))


def _boot_files(drive: str) -> tuple:
    return (drive + "\\bootmgr", drive + "\\bootnxt")


def copy_survives(path: str, size: int, mtime: float | None, kept: list, identical: bool = True, cancel=None) -> bool:
    """Right before deleting a duplicate: is at least one of the copies that should stay really there?

    kept – [(path, size, mtime)] as they were when scanning. Files that haven't changed since then need no reading;
    when a size or date differs, both files are compared again. A second name of the same file (e.g. through
    a junction) is not a copy. identical=False (similar photos) – the other photo only has to exist.
    """
    try:
        own = os.stat(path)
    except OSError:
        return False
    here = os.path.normcase(os.path.realpath(path))
    own_same = own.st_size == size and mtime in (None, own.st_mtime)
    own_hash = None
    for other, other_size, other_mtime in kept:
        try:
            st = os.stat(other)
        except OSError:
            continue
        if os.path.normcase(os.path.realpath(other)) == here:
            continue
        if not identical:
            if st.st_size:
                return True
            continue
        if st.st_size != own.st_size:
            continue
        if own_same and (st.st_size, st.st_mtime) == (other_size, other_mtime):
            return True
        own_hash = own_hash or file_hash(path, cancel=cancel)
        if own_hash is not None and file_hash(other, cancel=cancel) == own_hash:
            return True
    return False


# Things listed only because of a condition that can change between the scan and the deletion (meta["only_if"])
EMPTY, NO_TARGET = "empty", "no target"


def still_unneeded(path: str, condition: str | None) -> bool:
    """Checked right before deleting: the folder is still empty / the shortcut still leads nowhere."""
    if condition == EMPTY:
        return is_empty_tree(path)
    if condition == NO_TARGET:
        return broken_target(path) is not None
    return condition is None


_PROGRAM_DIRS: dict = {}


def risky_location(path: str):
    """Description for a file in a system location or a program folder – such files are never deleted “in bulk”."""
    p = os.path.normcase(os.path.abspath(path))
    for root, label in ((WINDIR, _("folder systemu Windows")), (os.environ.get("ProgramFiles"), _("folder programów")),
                        (os.environ.get("ProgramFiles(x86)"), _("folder programów")), (PROGRAMDATA, _("dane programów")),
                        (HOME / "AppData", _("dane programów (AppData)"))):
        if root and p.startswith(_norm(root) + "\\"):
            return label
    if p.startswith(_norm(HOME) + "\\."):
        return _("ukryte dane programów w Twoim profilu")
    folder = os.path.dirname(path)
    for _level in range(4):  # a program's file can sit several folders below its .exe (e.g. game\data\x.pak)
        if folder not in _PROGRAM_DIRS:
            try:
                with os.scandir(folder) as it:
                    _PROGRAM_DIRS[folder] = looks_like_program_dir(folder, list(it))
            except OSError:
                _PROGRAM_DIRS[folder] = False
        if _PROGRAM_DIRS[folder]:
            return _("folder zainstalowanego programu albo repozytorium")
        parent = os.path.dirname(folder)
        if parent == folder:
            break
        folder = parent
    return None


def user_temp_dirs() -> list:
    """The TEMP folder – but only if it really is “Temp”/“tmp”. If the TEMP variable pointed e.g. at the home
    folder or the Desktop, cleaning “temporary files” would delete your files."""
    t = Path(tempfile.gettempdir())
    if t.name.lower() in ("temp", "tmp") and not is_critical_path(str(t), containing=False):
        return [t]
    return []


def can_delete_manually(path: str) -> tuple[bool, str]:
    """By hand (in the “Where's the space” tab) we only allow deleting things from your user folder."""
    p = _norm(real_location(path))
    if not p.startswith(_norm(HOME) + "\\"):
        return False, (_("Ręcznie usuwam tylko rzeczy z Twojego folderu użytkownika. Systemowe foldery czyść narzędziami "
                       "Windows (Ustawienia → System → Magazyn), a programy odinstaluj w Ustawienia → Aplikacje."))
    if is_critical_path(path):
        return False, _("To główny folder Twojego konta — usuń raczej coś w jego środku.")
    if SETTINGS.is_protected_path(path):
        return False, _("Jest na Twojej liście chronionych.")
    return True, ""
