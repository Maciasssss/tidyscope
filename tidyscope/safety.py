"""Safety policy: what must not be deleted and which files belong to programs."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

from .config import (ALWAYS_SKIP, APP_DIR, DATA_DIR, DELETE_LOG, HOME, LAUNCHER, LOCAL, PACKAGE_DIR, PIP_RESTORE,
                     PROGRAMDATA, ROAMING, ROOT_SKIP, SETTINGS_FILE, USER_FOLDERS, WINDIR)
from .settings import SETTINGS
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
    return os.path.normcase(os.path.abspath(str(path))).rstrip("\\")


def _critical_paths() -> set:
    paths = {HOME, HOME.parent, HOME / "AppData", LOCAL, ROAMING, HOME / "AppData" / "LocalLow", PROGRAMDATA,
             APP_DIR, DATA_DIR, DELETE_LOG, PIP_RESTORE, SETTINGS_FILE}
    paths |= {os.environ[v] for v in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432") if os.environ.get(v)}
    paths |= {LAUNCHER, PACKAGE_DIR}  # TidyScope itself
    return {_norm(p) for p in paths} | {p.rstrip("\\") for p in USER_FOLDERS}


class SafetyPolicy:
    """Decides whether a path may be deleted. Deletion receives it from outside, so tests can pass
    a policy with different settings."""
    USER_PROTECTED = "user"   # on the user's protected list
    SYSTEM = "system"         # a place the program never deletes

    def __init__(self, settings=None):
        self.settings = settings or SETTINGS

    def verdict(self, path: str):
        if self.settings.is_protected_path(path):
            return self.USER_PROTECTED
        if is_critical_path(path):
            return self.SYSTEM
        return None


def is_critical_path(path: str) -> bool:
    """The last line of defence: the program will NEVER delete these places, whatever was selected –
    a drive, Windows (except Windows\\Temp), the account folder, AppData, Program Files and TidyScope itself."""
    p = _norm(path)
    if len(p) <= 2:  # “c:” – the whole drive
        return True
    win = _norm(WINDIR)
    allowed = (win + "\\temp\\", win + "\\softwaredistribution\\download\\")  # only the contents of these folders
    if p == win or (p.startswith(win + "\\") and not p.startswith(allowed)):
        return True
    return p in _critical_paths()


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
    if t.name.lower() in ("temp", "tmp") and not is_critical_path(str(t)):
        return [t]
    return []


def can_delete_manually(path: str) -> tuple[bool, str]:
    """By hand (in the “Where's the space” tab) we only allow deleting things from your user folder."""
    p = os.path.normcase(os.path.abspath(path))
    home = os.path.normcase(str(HOME))
    if not p.startswith(home + "\\"):
        return False, (_("Ręcznie usuwam tylko rzeczy z Twojego folderu użytkownika. Systemowe foldery czyść narzędziami "
                       "Windows (Ustawienia → System → Magazyn), a programy odinstaluj w Ustawienia → Aplikacje."))
    rel = p[len(home) + 1:]
    if rel in ("appdata", r"appdata\local", r"appdata\roaming", r"appdata\locallow") or \
            rel in ("desktop", "documents", "downloads", "pictures", "videos", "music", "onedrive", "pulpit"):
        return False, _("To główny folder Twojego konta — usuń raczej coś w jego środku.")
    if SETTINGS.is_protected_path(path):
        return False, _("Jest na Twojej liście chronionych.")
    return True, ""
