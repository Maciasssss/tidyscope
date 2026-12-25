"""Folders left behind by programs that are no longer installed (AppData, ProgramData, Program Files).

A folder is listed only when ALL of these hold:
* its name doesn't resemble any installed program, game, publisher, service, startup entry or Start-menu shortcut;
* no installed program, service, startup entry, shortcut, running program or PATH entry points inside it;
* nothing inside it has changed for UNCHANGED_DAYS days;
* it isn't a Windows folder, a folder shared by many programs, or one another tab already handles (caches).
The rules are deliberately cautious – a folder that might still be in use is left out. Every item is yellow (check)
or red (it contains programs) – never selected automatically – and goes to the Recycle Bin.
"""
from __future__ import annotations

import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..config import HOME, LOCAL, PROGRAMDATA, ROAMING, USER_FOLDERS
from ..errorlog import report
from ..i18n import _
from ..models import CleanupItem, Mode, Risk
from ..utils.fs import is_cloud_only, is_link
from ..utils.proc import run_powershell
from ..utils.winapi import running_exes
from . import startup

GROUP_LEFTOVER = "leftover"
UNCHANGED_DAYS = 60
MIN_SIZE = 1 << 20  # smaller leftovers aren't worth a row

# Windows folders, folders shared by many programs and caches handled in “Caches & tools” / “Development”
SKIP = {
    "microsoft", "windows", "packages", "temp", "tmp", "programs", "comms", "connecteddevicesplatform", "d3dscache",
    "crashdumps", "publishers", "package cache", "windowsapps", "modifiablewindowsapps", "common files",
    "internet explorer", "windows defender", "windows defender advanced threat protection", "windows mail",
    "windows media player", "windows nt", "windows photo viewer", "windows portable devices", "windows sidebar",
    "windows security", "windowspowershell", "uninstall information", "reference assemblies", "msbuild", "dotnet",
    "iis", "iis express", "microsoft.net", "microsoft sdks", "microsoft sql server", "microsoft visual studio",
    "microsoft analysis services", "application data", "regid.1991-06.com.microsoft", "ssh", "usoshared",
    "usoprivate", "softwaredistribution", "peernetworking", "identities", "history", "virtualstore", "desktop",
    "nvidia", "nvidia corporation", "intel", "amd", "ati", "realtek", "package", "placeholdertilelogofolder",
    "assembly", "fonts", "default", "public", "all users", "msocache", "windows kits", "windows.old",
    "pip", "pypa", "npm-cache", "npm", "yarn", "pnpm", "pnpm-cache", "pnpm-state", "uv", "pypoetry", "gradle",
    "nuget", "go-build", "deno", "bun", "electron", "electron-builder", "ms-playwright", "ms-playwright-go",
    "puppeteer", "cypress", "node-gyp", "conda", "pub", "flutter", "android", "jedi", "pylint", "black", "mypy",
    "ruff", "virtualenv", "pipenv", "pipx", "jupyter", "ipython", "cmake", "vcpkg", "docker", "wsl", "tidyscope",
    "squirreltemp", "cache", "caches", "logs", "log", "crashpad", "downloaded installations", "installer",
    "intl", "nltk_data", "huggingface", "torch", "matplotlib", "selenium", "wdm",
}
SAVES = re.compile(r"save|zapis", re.I)             # a subfolder with game saves → red, never a quick yes
DRIVER_FILES = (".sys", ".inf", ".cat")             # driver packages are never “leftovers”
# Data of apps you build yourself: new Flutter/Android projects are called com.example.<name> until renamed
OWN_APPS = ("com.example",)
# Words too common to say which program a folder belongs to
GENERIC = {"the", "open", "free", "software", "game", "games", "studio", "data", "system", "systems", "tools",
           "update", "updater", "win", "windows", "app", "apps", "application", "global", "digital", "media", "inc",
           "llc", "corporation", "corp", "ltd", "gmbh", "company", "group", "technologies", "technology",
           "international", "interactive", "entertainment", "launcher", "client", "service", "services", "setup",
           "program", "programs", "files", "common", "shared", "bin", "x64", "x86", "lib", "user", "users", "local",
           "roaming", "default", "helper", "driver", "drivers", "network", "online", "desktop", "mobile", "cloud",
           "pro", "plus", "home", "edition", "version", "beta", "new", "team", "labs", "works", "soft", "dev"}


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def roots() -> list[tuple[Path, bool, str]]:
    """(folder, changing it needs admin rights, label shown to the user)."""
    out = []
    for var in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
        if os.environ.get(var):
            out.append((Path(os.environ[var]), True, os.path.basename(os.environ[var])))
    out += [(PROGRAMDATA, True, "ProgramData"), (LOCAL / "Programs", False, r"AppData\Local\Programs"),
            (LOCAL, False, r"AppData\Local"), (ROAMING, False, r"AppData\Roaming"),
            (HOME / "AppData" / "LocalLow", False, r"AppData\LocalLow")]
    seen, unique = set(), []
    for folder, admin, label in out:
        key = os.path.normcase(str(folder))
        if key not in seen:
            seen.add(key)
            unique.append((folder, admin, label))
    return unique


class Known:
    """Everything that tells us a folder is still in use: names and paths."""

    def __init__(self, names=(), paths=()):
        self.names: set[str] = set()     # normalized names: “bravesoftware”, “spybotsearchdestroy2”…
        self.prefixes: set[str] = set()  # first words: “ubisoft”, “valve”…
        self.paths: set[str] = set()     # normcase paths (folders and files) known to be in use
        for n in names:
            self.add_name(n)
        for p in paths:
            self.add_path(p)

    def add_name(self, text: str) -> None:
        if not text:
            return
        n = norm(text)
        if len(n) >= 3 and n not in GENERIC:
            self.names.add(n)
        words = [w for w in re.split(r"[^a-z0-9]+", text.lower()) if w]
        if words and len(words[0]) >= 4 and words[0] not in GENERIC:
            self.prefixes.add(words[0])

    def add_path(self, path: str) -> None:
        path = (path or "").strip().strip('"')
        if len(path) > 3 and (":" in path or path.startswith("\\\\")):
            self.paths.add(os.path.normcase(os.path.normpath(os.path.expandvars(path))))

    def name_matches(self, folder_name: str) -> bool:
        f = norm(folder_name)
        if len(f) < 3:
            return True  # too short to tell – leave it alone
        if any(f.startswith(p) for p in self.prefixes):
            return True
        return any(f in k or (len(k) >= 4 and k in f) for k in self.names)

    def used_inside(self, folder: str) -> bool:
        prefix = os.path.normcase(os.path.normpath(folder)) + "\\"
        return any(p.startswith(prefix) or p + "\\" == prefix for p in self.paths)


def _program_facts(known: Known, programs, games) -> None:
    for p in programs:
        for text in (p.name, p.publisher, os.path.basename(p.location.rstrip("\\"))):
            known.add_name(text)
        for path in (p.location, p.icon_exe):
            known.add_path(path)
        exe = startup.exe_from_command(p.uninstall)
        if exe:
            known.add_path(exe)
            known.add_name(os.path.basename(os.path.dirname(exe)))
        for root, _admin, _label in roots():  # “C:\Program Files\Vendor\Product” → “Vendor” is in use too
            rel = os.path.relpath(p.location, root) if p.location and p.location.lower().startswith(
                str(root).lower() + "\\") else ""
            if rel:
                known.add_name(rel.split("\\")[0])
    for g in games:
        known.add_name(g.name)
        known.add_path(g.location)


SHORTCUTS_PS = (
    "$sh = New-Object -ComObject WScript.Shell; $dirs = @({dirs}); "
    "ConvertTo-Json -Compress -InputObject @(Get-ChildItem -LiteralPath $dirs -Recurse -Filter *.lnk "
    "-ErrorAction SilentlyContinue | ForEach-Object {{ $t = ''; try {{ $t = $sh.CreateShortcut($_.FullName).TargetPath }} "
    "catch {{ }}; [pscustomobject]@{{ name = $_.BaseName; target = [string]$t }} }})")


def start_menu_shortcuts() -> list[dict]:
    dirs = [ROAMING / "Microsoft" / "Windows" / "Start Menu" / "Programs",
            PROGRAMDATA / "Microsoft" / "Windows" / "Start Menu" / "Programs", HOME / "Desktop"]
    quoted = ",".join("'" + str(d).replace("'", "''") + "'" for d in dirs if d.is_dir())
    if not quoted:
        return []
    try:
        data = json.loads(run_powershell(SHORTCUTS_PS.format(dirs=quoted), timeout=90) or "[]")
    except (RuntimeError, ValueError) as exc:
        report("reading the Start menu shortcuts", exc)
        return []
    return [d for d in (data if isinstance(data, list) else [data]) if isinstance(d, dict)]


def collect_known(programs, games) -> Known:
    known = Known()
    _program_facts(known, programs, games)
    for entry in startup.read_entries() + startup.read_services():
        known.add_name(entry.name)
        known.add_name(entry.extra.get("display", ""))
        known.add_path(entry.exe or startup.exe_from_command(entry.command))
    for s in start_menu_shortcuts():
        known.add_name(s.get("name", ""))
        known.add_path(s.get("target", ""))
    for exe in running_exes():
        known.add_path(exe)
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        known.add_path(folder)
    return known


def candidates(known: Known, skip_paths=()) -> list[tuple[str, bool, str]]:
    """Folders whose name and contents point to no installed program: (path, needs admin, root label)."""
    out = []
    skip_paths = {os.path.normcase(str(p)) for p in skip_paths}
    root_paths = {os.path.normcase(str(r)) for r, _a, _l in roots()}
    for root, admin, label in roots():
        try:
            entries = [e for e in os.scandir(root) if e.is_dir(follow_symlinks=False)]
        except OSError:
            continue
        for e in entries:
            name = e.name
            key = os.path.normcase(e.path)
            if (name.lower() in SKIP or name.startswith((".", "{", "$", "_")) or key in root_paths
                    or name.lower().startswith(OWN_APPS)
                    or key in skip_paths or key in USER_FOLDERS or known.name_matches(name) or known.used_inside(e.path)):
                continue
            out.append((e.path, admin, label))
    return out


def inspect(path: str, cutoff: float, cancel=None) -> dict | None:
    """Walks the folder once: size, newest change, programs, game saves, driver files.
    None as soon as something inside changed after `cutoff` (still in use) or driver files turn up."""
    info = {"size": 0, "changed": 0.0, "programs": False, "saves": False}
    stack = [(path, 0)]
    while stack:
        if cancel is not None and cancel.is_set():
            return None
        folder, depth = stack.pop()
        try:
            with os.scandir(folder) as it:
                entries = list(it)
        except OSError:
            continue
        for e in entries:
            try:
                if is_link(e):
                    continue
                st = e.stat(follow_symlinks=False)
            except OSError:
                continue
            changed = max(st.st_mtime, getattr(st, "st_birthtime", None) or st.st_ctime)
            if changed > cutoff:
                return None
            info["changed"] = max(info["changed"], changed)
            name = e.name.lower()
            if e.is_dir(follow_symlinks=False):
                if depth < 3 and SAVES.search(name):
                    info["saves"] = True
                stack.append((e.path, depth + 1))
                continue
            if depth < 3 and name.endswith(DRIVER_FILES):
                return None
            if name.endswith(".exe"):
                info["programs"] = True
            if not is_cloud_only(st):
                info["size"] += st.st_size
    return info


def leftover_item(path: str, admin: bool, label: str, info: dict) -> CleanupItem:
    name = os.path.basename(path)
    effect = _("Folder trafi do Kosza. Mogą w nim być ustawienia albo zapisy gier — jeśli planujesz wrócić do tego "
               "programu, zostaw go.")
    if info["programs"]:
        what = _("Folder z plikami programu w {where}, którego nie ma na liście zainstalowanych programów. Może to "
                 "pozostałość po odinstalowanym programie albo program bez instalatora (przenośny).").format(where=label)
        risk = Risk.CAREFUL
    else:
        what = _("Folder w {where}, z którego nie korzysta żaden zainstalowany program — zwykle zostaje po "
                 "odinstalowaniu (ustawienia, dane, logi).").format(where=label)
        risk = Risk.CHECK
    if info["saves"]:
        risk = Risk.CAREFUL
        effect = _("W środku są zapisy gry — po usunięciu stracisz postępy, jeśli gra nie trzyma ich w chmurze. "
                   "Folder trafi do Kosza.")
    return CleanupItem(
        name, [path], what, effect, _("Przywróć go z Kosza."), risk=risk, mode=Mode.WHOLE, size=info["size"],
        last_used=info["changed"] or None, title=_("Pozostałość: {name}").format(name=name),
        meta={"group": GROUP_LEFTOVER, "admin": admin, "source": label, "usage_source": "changed",
              "facts": [(_("Folder"), path)]})


def scan_leftovers(programs, games, cancel, progress, skip_paths=()) -> list[CleanupItem]:
    progress(_("Szukam pozostałości po odinstalowanych programach…"))
    known = collect_known(programs, games)
    if cancel.is_set():  # the program list may be incomplete – don't guess what is left over
        return []
    cutoff = time.time() - UNCHANGED_DAYS * 86400

    def check(candidate):
        path, admin, label = candidate
        info = inspect(path, cutoff, cancel)
        if info is None or info["size"] < MIN_SIZE:
            return None  # still in use, a driver package, or too small to matter
        return leftover_item(path, admin, label, info)

    with ThreadPoolExecutor(max_workers=4) as pool:
        return [i for i in pool.map(check, candidates(known, skip_paths)) if i]
