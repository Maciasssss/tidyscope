"""Developer tools: Android emulators, old IDEs and extensions, Conda, Docker."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from ..config import HOME, LOCAL, NO_WINDOW, PROGRAMDATA, ROAMING
from ..models import CleanupItem as loc
from .registry import cache_source
from ..utils.format import age_days
from ..utils.fs import dir_size, last_access, read_ini, safe_is_dir, tree_stats
from ..i18n import _


EDITOR_EXT_DIRS = [("VS Code", HOME / ".vscode" / "extensions"), ("VS Code Insiders", HOME / ".vscode-insiders" / "extensions"),
                   ("Cursor", HOME / ".cursor" / "extensions"), ("Windsurf", HOME / ".windsurf" / "extensions")]


EXT_NAME = re.compile(r"^(.+?)-(\d+(?:\.\d+)+)(?:-[A-Za-z0-9-]+)?$")


def old_extension_dirs(ext_dir: Path) -> list[str]:
    """Folders of older extension versions left behind by the editor after an update."""
    try:
        entries = [e for e in os.scandir(ext_dir) if safe_is_dir(e) and not e.name.startswith(".")]
    except OSError:
        return []
    parsed = {}
    for e in entries:
        m = EXT_NAME.match(e.name)
        if m:
            parsed[e.name.lower()] = (m.group(1).lower(), tuple(int(x) for x in m.group(2).split(".")))
    obsolete = set()
    try:
        obsolete = {k.lower() for k in json.loads((ext_dir / ".obsolete").read_text(encoding="utf-8"))}
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    used = None
    try:
        data = json.loads((ext_dir / "extensions.json").read_text(encoding="utf-8"))
        used = {str(x.get("relativeLocation") or Path((x.get("location") or {}).get("fsPath", "")).name).lower()
                for x in data}
        used.discard("")
    except (OSError, ValueError, AttributeError, TypeError):
        used = None
    old = {e.path for e in entries if e.name.lower() in obsolete}
    if used:
        # old version = a folder the editor doesn't use while another version of the same extension is in use
        used_bases = {parsed[n][0] for n in used if n in parsed}
        old |= {e.path for e in entries if e.name.lower() not in used and e.name.lower() in parsed
                and parsed[e.name.lower()][0] in used_bases}
    else:
        groups: dict[str, list] = {}
        for e in entries:
            if e.name.lower() in parsed:
                base, ver = parsed[e.name.lower()]
                groups.setdefault(base, []).append((ver, e.path))
        for versions in groups.values():
            versions.sort()
            old |= {p for _v, p in versions[:-1]}
    return sorted(old)


@cache_source
def editor_items(cancel, progress):
    for editor, ext_dir in EDITOR_EXT_DIRS:
        old = old_extension_dirs(ext_dir)
        if not old or cancel.is_set():
            continue
        progress(_("Liczę stare rozszerzenia {editor}…").format(editor=editor))
        names = ", ".join(os.path.basename(p) for p in old[:3]) + (" …" if len(old) > 3 else "")
        yield loc(_("Stare wersje rozszerzeń {editor} ({count})").format(editor=editor, count=len(old)), old,
                  _("Starsze wersje rozszerzeń, które {editor} zostawił po aktualizacji: {names}").format(editor=editor, names=names),
                  _("Nic — {editor} używa nowszych wersji. Najlepiej zamknij {editor2} przed usuwaniem.").format(editor=editor, editor2=editor),
                  _("Nie trzeba — używane wersje zostają."), mode="whole", size=sum(dir_size(p, cancel) for p in old))


IDE_NAMES = {"AndroidStudio": "Android Studio", "IntelliJIdea": "IntelliJ IDEA", "IdeaIC": "IntelliJ IDEA CE",
             "PyCharmCE": "PyCharm CE", "WebStorm": "WebStorm", "PyCharm": "PyCharm", "CLion": "CLion",
             "Rider": "Rider", "GoLand": "GoLand", "PhpStorm": "PhpStorm", "DataGrip": "DataGrip"}


@cache_source
def ide_items(cancel, progress):
    """Settings and caches of older Android Studio / JetBrains versions, left behind after an update."""
    found: dict[str, dict] = {}
    for root in (LOCAL / "Google", ROAMING / "Google", LOCAL / "JetBrains", ROAMING / "JetBrains"):
        try:
            entries = list(os.scandir(root))
        except OSError:
            continue
        for e in entries:
            m = re.match(r"^([A-Za-z]+)(\d{4}\.\d+(?:\.\d+)*)$", e.name)
            if m and safe_is_dir(e):
                ver = tuple(int(x) for x in m.group(2).split("."))
                found.setdefault(m.group(1), {}).setdefault(ver, []).append(e.path)
    for product, versions in found.items():
        if len(versions) < 2 or cancel.is_set():
            continue
        newest = max(versions)
        nice = IDE_NAMES.get(product, product)
        for ver, paths in versions.items():
            if ver == newest:
                continue
            v, nv = ".".join(map(str, ver)), ".".join(map(str, newest))
            progress(_("Liczę: {nice} {v}…").format(nice=nice, v=v))
            stats = [tree_stats(p, cancel) for p in paths]
            yield loc(_("Dane starej wersji {nice} {v}").format(nice=nice, v=v), paths,
                      _("Ustawienia, logi i cache wersji {v}. Masz już nowszą wersję {nv}, która ma własne dane.").format(v=v, nv=nv),
                      _("Jeśli nadal uruchamiasz {nice} {v}, straci swoje ustawienia. Nowsza wersja {nv} działa dalej.").format(nice=nice, v=v, nv=nv),
                      _("Nie da się odtworzyć ustawień starej wersji (nowsza ma swoje)."),
                      risk="check", mode="whole", size=sum(s for s, _n in stats),
                      last_used=max(n for _s, n in stats))


def android_sdk_dir() -> Path:
    for env in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        v = os.environ.get(env)
        if v and os.path.isdir(v):
            return Path(v)
    return LOCAL / "Android" / "Sdk"


@cache_source
def android_items(cancel, progress):
    avd_root = Path(os.environ.get("ANDROID_AVD_HOME") or HOME / ".android" / "avd")
    used_by: dict[str, list] = {}
    used_at: dict[str, float] = {}
    try:
        inis = sorted(avd_root.glob("*.ini"))
    except OSError:
        inis = []
    for ini in inis:
        if cancel.is_set():
            return
        name = ini.stem
        avd_dir = Path(read_ini(ini).get("path") or avd_root / f"{name}.avd")
        if not avd_dir.is_dir():
            avd_dir = avd_root / f"{name}.avd"
        sysdir = read_ini(avd_dir / "config.ini").get("image.sysdir.1", "")
        parts = [p for p in re.split(r"[\\/]+", sysdir) if p]
        api = parts[1].lower() if len(parts) > 1 else ""
        used_by.setdefault(api, []).append(name)
        progress(_("Liczę emulator: {name}").format(name=name))
        size, newest = tree_stats(avd_dir, cancel)  # a running emulator writes its files
        used_at[api] = max(used_at.get(api, 0), newest)
        stale = age_days(newest) > 90
        yield loc(f"Emulator: {name}", [avd_dir, ini],
                  _("Wirtualny telefon do testowania aplikacji ({value}).").format(value=api.replace('android-', 'Android API ') or 'Android')
                  + (_(" Od dawna nieużywany — prawdopodobnie zbędny.") if stale else ""),
                  _("Emulator zniknie razem z zainstalowanymi w nim aplikacjami i danymi. Zamknij go przed usuwaniem."),
                  _("Android Studio → Device Manager → Create Virtual Device (utworzysz nowy, pusty)."),
                  risk="check" if stale else "careful", mode="whole", size=size + ini.stat().st_size,
                  last_used=newest)
    images = android_sdk_dir() / "system-images"
    try:
        api_dirs = sorted(d for d in images.iterdir() if d.is_dir())
    except OSError:
        api_dirs = []
    for d in api_dirs:
        if cancel.is_set():
            return
        users = used_by.get(d.name.lower(), [])
        label = d.name.replace("android-", "Android API ")
        progress(_("Liczę obraz systemu: {label}").format(label=label))
        if users:
            risk, effect = "check", _("Przestaną się uruchamiać emulatory: {join}.").format(join=', '.join(users))
        else:
            risk, effect = "safe", _("Nic — żaden z Twoich emulatorów z niego nie korzysta.")
        used = used_at.get(d.name.lower()) or last_access([str(f) for f in d.glob("*/*/system.img")])
        yield loc(_("Obraz systemu {label}").format(label=label), [d],
                  _("Obraz systemu Android, z którego Android Studio buduje emulatory."), effect,
                  _("Android Studio → SDK Manager → SDK Platforms → „Show Package Details” → zaznacz obraz systemu."),
                  risk=risk, mode="whole", size=dir_size(d, cancel), last_used=used)


@cache_source
def conda_items(cancel, progress):
    exe = shutil.which("conda")
    base = None
    for c in (HOME / "anaconda3", HOME / "miniconda3", HOME / "miniforge3", LOCAL / "anaconda3", LOCAL / "miniconda3",
              PROGRAMDATA / "anaconda3", PROGRAMDATA / "miniconda3"):
        if (c / "Scripts" / "conda.exe").is_file():
            base = c
            exe = exe or str(c / "Scripts" / "conda.exe")
            break
    if not exe:
        return
    base = base or Path(exe).resolve().parent.parent
    pkgs = base / "pkgs"
    progress(_("Liczę cache Conda…"))
    size = dir_size(pkgs, cancel) if pkgs.is_dir() else 0
    yield loc(_("Cache pakietów Conda"), [pkgs], _("Pobrane archiwa i pakiety Conda (rozmiar to górna granica)."),
              _("conda usunie tylko to, czego nie używa żadne środowisko (polecenie: conda clean --all)."),
              _("Pobierze się przy następnej instalacji."), mode="command", command=[exe, "clean", "--all", "-y"],
              size=size, estimate=True, meta={"stoppable": True})


def parse_docker_size(text: str) -> int:
    m = re.match(r"\s*([\d.]+)\s*([kKMGT]?B)", text or "")
    if not m:
        return 0
    mult = {"B": 1, "kB": 1e3, "KB": 1e3, "MB": 1e6, "GB": 1e9, "TB": 1e12}
    return int(float(m.group(1)) * mult.get(m.group(2), 1))


@cache_source
def docker_items(cancel, progress):
    exe = shutil.which("docker")
    if not exe:
        return
    progress(_("Pytam Dockera o zajęte miejsce…"))
    try:
        r = subprocess.run([exe, "system", "df", "--format", "{{json .}}"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=25, creationflags=NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return
    if r.returncode != 0:
        return  # Docker Desktop isn't running
    reclaim = {}
    for line in r.stdout.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        reclaim[d.get("Type")] = parse_docker_size(str(d.get("Reclaimable", "")))
    note = (_(" Uwaga: Docker Desktop trzyma dane w pliku dysku WSL — Windows może pokazać wolne miejsce dopiero po "
            "jego zmniejszeniu (Docker Desktop → Troubleshoot → Clean / Purge data)."))
    if reclaim.get("Build Cache"):
        yield loc(_("Cache budowania Docker"), [], _("Warstwy pośrednie zapisane podczas budowania obrazów (docker build)."),
                  _("Następne budowanie obrazów potrwa dłużej.") + note, _("Odtworzy się przy następnym docker build."),
                  mode="command", command=[exe, "builder", "prune", "-f"], size=reclaim["Build Cache"],
                  meta={"stoppable": True})
    if reclaim.get("Images"):
        yield loc(_("Nieużywane obrazy Docker"), [], _("Obrazy, z których nie korzysta żaden kontener."),
                  _("Trzeba będzie je ponownie pobrać (docker pull) albo zbudować.") + note, _("docker pull <nazwa obrazu>"),
                  risk="check", mode="command", command=[exe, "image", "prune", "-a", "-f"], size=reclaim["Images"],
                  meta={"stoppable": True})
