"""Projects: venv, node_modules, build output."""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..config import HOME, ROOT_SKIP
from ..safety import looks_like_program_dir
from ..models import RESTORE_AUTO
from ..utils.format import age_days, fmt_age
from ..utils.fs import dir_size, last_access, newest_mtime, read_ini, safe_is_dir, tree_stats
from ..i18n import _


REQ_FILES = ("requirements.txt", "requirements-dev.txt", "pyproject.toml", "setup.py", "pipfile", "environment.yml")


LOCK_FILES = ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "bun.lock")


def read_venv(path: str) -> dict:
    # last-use date first – just reading pyvenv.cfg below would change its open date
    used = last_access([os.path.join(path, "pyvenv.cfg"), os.path.join(path, "Scripts", "python.exe")])
    cfg = read_ini(Path(path) / "pyvenv.cfg")
    version = cfg.get("version") or cfg.get("version_info") or "?"
    base = cfg.get("home", "")
    broken = bool(base) and not os.path.isdir(base)
    parent = os.path.dirname(path)
    try:
        siblings = {n.lower() for n in os.listdir(parent)}
    except OSError:
        siblings = set()
    has_reqs = any(f in siblings for f in REQ_FILES)
    rec = {"kind": _("Środowisko Python (venv)"), "project": parent, "paths": [path],
           "last": newest_mtime(parent, {os.path.basename(path).lower()}),
           "python": os.path.join(path, "Scripts", "python.exe"), "broken": broken,
           "what": _("Osobna instalacja Pythona {version} z pakietami dla tego projektu.").format(version=version)}
    if broken:
        rec.update(note=_("Python {version} — ZEPSUTE: Python, z którego powstało, już nie istnieje").format(version=version), risk="safe",
                   effect=_("Nic — to środowisko i tak już nie działa."),
                   restore=_("python -m venv .venv, potem pip install -r requirements.txt"))
    elif has_reqs:
        rec.update(note=_("Python {version} — projekt ma listę pakietów").format(version=version), risk="check",
                   effect=_("Projekt nie uruchomi się, dopóki nie odtworzysz środowiska. "
                          "Na wszelki wypadek zapiszę listę pakietów do requirements_tidyscope_backup.txt."),
                   restore=_("python -m venv .venv, potem .venv\\Scripts\\pip install -r requirements.txt"),
                   freeze_python=rec["python"])
    else:
        rec.update(note=_("Python {version} — brak pliku requirements.txt").format(version=version), risk="careful",
                   effect=_("Projekt nie uruchomi się bez środowiska, a nie ma listy jego pakietów. Przed usunięciem "
                          "zapiszę ją do requirements_tidyscope_backup.txt w folderze projektu."),
                   restore=_("python -m venv .venv, potem .venv\\Scripts\\pip install -r requirements_tidyscope_backup.txt"),
                   freeze_python=rec["python"])
    rec["used"], rec["used_how"] = used, _("ostatnie uruchomienie Pythona z tego środowiska")
    if rec["risk"] == "careful" and age_days(used) > 180:
        rec["risk"] = "check"
        rec["note"] += _(" — nieużywane od {value}").format(value=fmt_age(used).split('· ')[-1])
    return rec


def node_modules_used(nm: str) -> float:
    """Node.js reads package.json of every package it uses – the latest open = the last use."""
    files = []
    try:
        for e in os.scandir(nm):
            if e.name.startswith("@") and e.is_dir():
                try:
                    files += [os.path.join(s.path, "package.json") for s in os.scandir(e.path)][:500]
                except OSError:
                    pass
            elif e.is_dir() and not e.name.startswith("."):
                files.append(os.path.join(e.path, "package.json"))
            if len(files) > 3000:
                break
    except OSError:
        pass
    return last_access(files)


def scan_projects(root: str, cancel, progress):
    home = str(HOME).lower()
    records, pycache, toolcache = [], [], []
    stack = [root]
    while stack:
        if cancel.is_set():
            break
        cur = stack.pop()
        progress(_("Przeszukuję: {cur}").format(cur=cur))
        try:
            with os.scandir(cur) as it:
                entries = list(it)
        except OSError:
            continue
        dirs = {e.name.lower(): e.path for e in entries if safe_is_dir(e)}
        files = {e.name.lower() for e in entries if not safe_is_dir(e)}

        if "pyvenv.cfg" in files:
            records.append(read_venv(cur))
            continue
        if cur != root and looks_like_program_dir(cur, entries, git=False):
            continue  # an installed program or SDK (Flutter, Blender…) – it needs its files
        if "conda-meta" in dirs:  # a Conda installation/environment – that's managed with “conda”
            continue

        handled: set[str] = set()

        def take(kind, names, note, what, effect, restore, risk="safe"):
            paths = [dirs[n] for n in names if n in dirs]
            if paths:
                rec = {"kind": kind, "project": cur, "paths": paths, "note": note, "what": what,
                       "effect": effect, "restore": restore, "risk": risk, "last": newest_mtime(cur, set(names))}
                if names == ["node_modules"]:
                    rec["used"], rec["used_how"] = node_modules_used(paths[0]), _("ostatnie wczytanie paczek przez Node.js")
                else:
                    rec["used_how"] = _("ostatnia kompilacja / zmiana tych plików")  # date filled in while measuring
                records.append(rec)
                handled.update(names)

        if "package.json" in files:
            locked = any(f in files for f in LOCK_FILES)
            take(_("Paczki Node.js (node_modules)"), ["node_modules"],
                 _("Odtworzysz poleceniem: npm install") + ("" if locked else _(" (brak pliku package-lock)")),
                 _("Biblioteki JavaScript pobrane dla tego projektu."),
                 _("Projekt nie uruchomi się, dopóki nie wpiszesz „npm install”.") +
                 ("" if locked else _(" Bez pliku package-lock.json mogą się pobrać trochę inne wersje.")),
                 _("npm install  (w folderze projektu)"), "safe" if locked else "check")
        if "pubspec.yaml" in files:
            take(_("Pliki budowania Flutter/Dart"), ["build", ".dart_tool"],
                 _("Odtworzą się przy: flutter pub get / flutter run"),
                 _("Skompilowane wersje aplikacji (np. pliki .apk) i pliki pośrednie."),
                 _("Następne uruchomienie projektu skompiluje go od nowa (pierwszy raz potrwa dłużej)."),
                 _("flutter pub get, potem flutter run — odtworzą się same."))
        if "cargo.toml" in files:
            take(_("Pliki budowania Rust (target)"), ["target"], _("Odtworzą się przy: cargo build"),
                 _("Skompilowane pliki projektu Rust."), _("Następna kompilacja potrwa dłużej."), "cargo build")
        if "project.godot" in files:
            take(_("Cache importu Godot (.godot)"), [".godot"], _("Godot odtworzy go przy otwarciu projektu"),
                 _("Zaimportowane zasoby gry."), _("Pierwsze otwarcie projektu w Godocie potrwa dłużej."),
                 _("Otwórz projekt w Godocie — odtworzy się sam."))
        if "assets" in dirs and "projectsettings" in dirs:
            take(_("Cache Unity (Library, Temp, obj)"), ["library", "temp", "obj"],
                 _("Unity odtworzy je przy otwarciu projektu"), _("Zaimportowane zasoby i pliki pośrednie Unity."),
                 _("Pierwsze otwarcie projektu w Unity może potrwać nawet kilkadziesiąt minut."),
                 _("Otwórz projekt w Unity — odtworzy się sam."), "check")

        for name, path in dirs.items():
            if name in handled:
                continue
            if name == "__pycache__":
                pycache.append(path)
            elif name in (".pytest_cache", ".mypy_cache", ".ruff_cache"):
                toolcache.append(path)
            elif name in ("node_modules", ".git", "appdata", "$recycle.bin", "system volume information"):
                continue
            elif len(cur) <= 3 and name in ROOT_SKIP:
                continue
            elif cur.lower() == home and name.startswith("."):
                continue  # .vscode, .cache, .gradle… – program settings and caches, not projects
            else:
                stack.append(path)

    def measure(r):
        progress(_("Liczę rozmiar: {value}").format(value=r['paths'][0]))
        size = newest = 0
        for p in r["paths"]:
            s, n = tree_stats(p, cancel)
            size, newest = size + s, max(newest, n)
        r["size"] = size
        if r.get("used") is None:
            r["used"] = newest

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(measure, records))
    common = {"project": _("(w całym przeszukanym folderze)"), "last": 0, "risk": "safe", "restore": RESTORE_AUTO}
    if pycache:
        progress(_("Liczę rozmiar folderów __pycache__…"))
        records.append({**common, "kind": _("Foldery __pycache__ ({count} szt.)").format(count=len(pycache)), "paths": pycache,
                        "note": _("Skompilowany Python – odtworzy się sam"), "size": sum(dir_size(p) for p in pycache),
                        "what": _("Skompilowane wersje skryptów Pythona, tworzone automatycznie."),
                        "effect": _("Nic — Python utworzy je ponownie przy uruchomieniu skryptów.")})
    if toolcache:
        records.append({**common, "kind": _("Cache narzędzi Python ({count} szt.)").format(count=len(toolcache)), "paths": toolcache,
                        "note": ".pytest_cache / .mypy_cache / .ruff_cache", "size": sum(dir_size(p) for p in toolcache),
                        "what": _("Pamięć podręczna narzędzi do testów i sprawdzania kodu."),
                        "effect": _("Nic — następne uruchomienie testów potrwa odrobinę dłużej.")})
    return [r for r in records if r.get("size", 0) > 0]
