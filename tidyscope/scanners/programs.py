"""Installed programs (Windows registry): size, install date and when they were last run."""
from __future__ import annotations

import codecs
import datetime as dt
import os
import re
import struct
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from ..config import WINDIR
from ..errorlog import report
from ..i18n import _
from ..models import CleanupItem, Mode, Risk
from ..utils.fs import dir_size
from . import games

UNINSTALL_PATH = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
# Programs that other programs need – never selected automatically
NEEDED_BY_OTHERS = re.compile(r"redistributable|runtime|(?<![a-z])\.net\b|driver|sterownik|framework|\bsdk\b|"
                              r"development kit|visual c\+\+|webview2|directx|vulkan|physx|^python \d|node\.js|"
                              r"\bjava\b|\bjdk\b", re.I)
HELPER_EXE = re.compile(r"^(unins|uninst|uninstall|update|updater|setup|install|crashpad|crashreporter)", re.I)


@dataclass
class InstalledProgram:
    name: str
    version: str
    publisher: str
    installed: float      # install date (0 = unknown)
    size: int             # bytes (0 = unknown)
    location: str
    uninstall: str        # uninstaller command
    icon_exe: str         # the program's main .exe (from DisplayIcon), if there is one
    key: str
    silent: bool = False  # the uninstaller starts removing at once, without asking


SILENT_SWITCH = re.compile(r"(?:^|\s)(?:/S|/silent|/verysilent|/quiet|/qn|/q|--silent|--quiet|-silent)(?=\s|$)", re.I)


def parse_program(values: dict, key: str = "") -> InstalledProgram | None:
    """Registry entry → program. None for updates, system components and entries without an uninstaller."""
    name = str(values.get("DisplayName") or "").strip()
    # the normal uninstaller, which asks before removing; the quiet one only when the program has no other
    asks = str(values.get("UninstallString") or "").strip()
    uninstall = asks or str(values.get("QuietUninstallString") or "").strip()
    if not name or not uninstall or values.get("SystemComponent") == 1 or values.get("ParentKeyName") \
            or str(values.get("ReleaseType", "")).lower() in ("update", "hotfix", "security update"):
        return None
    if re.match(r'(?i)"?msiexec(\.exe)?"?\s+/i\s*\{', uninstall):  # /I opens “repair”, /X uninstalls
        uninstall = re.sub(r"(?i)/i(\s*\{)", r"/X\1", uninstall, count=1)
    installed = 0.0
    date = str(values.get("InstallDate") or "")
    if re.fullmatch(r"\d{8}", date):
        try:
            installed = dt.datetime.strptime(date, "%Y%m%d").timestamp()
        except ValueError:
            pass
    icon = str(values.get("DisplayIcon") or "").split(",")[0].strip().strip('"')
    icon_exe = icon if icon.lower().endswith(".exe") and not HELPER_EXE.match(os.path.basename(icon)) else ""
    size = values.get("EstimatedSize")
    return InstalledProgram(name, str(values.get("DisplayVersion") or ""), str(values.get("Publisher") or ""),
                            installed, int(size) * 1024 if isinstance(size, int) else 0,
                            str(values.get("InstallLocation") or "").strip().strip('"'), uninstall, icon_exe, key,
                            silent=not asks or bool(SILENT_SWITCH.search(uninstall)))


def read_registry() -> list[InstalledProgram]:
    import winreg
    out = []
    for root, view in ((winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY),
                       (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY), (winreg.HKEY_CURRENT_USER, 0)):
        try:
            parent = winreg.OpenKey(root, UNINSTALL_PATH, 0, winreg.KEY_READ | view)
        except OSError:
            continue
        with parent:
            for i in range(winreg.QueryInfoKey(parent)[0]):
                try:
                    sub = winreg.EnumKey(parent, i)
                    with winreg.OpenKey(parent, sub) as key:
                        values = {}
                        for j in range(winreg.QueryInfoKey(key)[1]):
                            n, v, _t = winreg.EnumValue(key, j)
                            values[n] = v
                except OSError:
                    continue
                program = parse_program(values, sub)
                if program:
                    out.append(program)
    seen, unique = set(), []
    for p in out:  # the same program can appear in both the 32- and 64-bit views
        if (p.name.lower(), p.version) not in seen:
            seen.add((p.name.lower(), p.version))
            unique.append(p)
    return unique


# Windows launch history. .exe open dates are useless – Windows also opens them just to show the icon.
KNOWN_FOLDER_GUIDS = {  # UserAssist stores some paths as {folder GUID}\rest
    "{6D809377-6AF0-444B-8957-A3773F02200E}": os.environ.get("ProgramW6432") or os.environ.get("ProgramFiles", ""),
    "{7C5A40EF-A0FB-4BFC-874A-C0F2E0B9FA8E}": os.environ.get("ProgramFiles(x86)", ""),
    "{F38BF404-1D43-42F2-9305-67DE0B28FC23}": str(WINDIR),
    "{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}": str(WINDIR / "System32"),
}
USERASSIST_EXE = r"Software\Microsoft\Windows\CurrentVersion\Explorer\UserAssist" \
                 r"\{CEBFF5CD-ACE2-4F4F-9178-9926F41749EA}\Count"


def prefetch_times() -> dict:
    """{name.exe: when it last ran} from Windows\\Prefetch (readable only by an administrator)."""
    out = {}
    try:
        for e in os.scandir(WINDIR / "Prefetch"):
            if e.name.lower().endswith(".pf") and "-" in e.name:
                exe = e.name.rsplit("-", 1)[0].lower()
                out[exe] = max(out.get(exe, 0), e.stat().st_mtime)
    except OSError:
        pass
    return out


def userassist_times() -> dict:
    """{.exe path: when it was last started from Explorer/the Start menu} – available without administrator rights."""
    import winreg
    out = {}
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, USERASSIST_EXE)
    except OSError:
        return out
    with key:
        for i in range(winreg.QueryInfoKey(key)[1]):
            try:
                name, data, _kind = winreg.EnumValue(key, i)
            except OSError:
                continue
            path = codecs.decode(name, "rot13")  # names are ROT13-encoded
            for guid, real in KNOWN_FOLDER_GUIDS.items():
                if real and path.upper().startswith(guid):
                    path = real + path[len(guid):]
            if isinstance(data, bytes) and len(data) >= 68:
                filetime = struct.unpack_from("<q", data, 60)[0]
                if filetime > 0:
                    key_path = os.path.normcase(path)
                    out[key_path] = max(out.get(key_path, 0), filetime / 10_000_000 - 11_644_473_600)
    return out


def folder_exes(location: str, first: str = "", limit: int = 300) -> list[str]:
    """.exe files in a folder (excluding uninstallers and updaters) – up to two levels deep."""
    exes = [first] if first else []
    if location and os.path.isdir(location):
        stack = [(location, 0)]
        while stack and len(exes) < limit:
            folder, depth = stack.pop()
            try:
                for e in os.scandir(folder):
                    if e.is_dir(follow_symlinks=False) and depth < 2:
                        stack.append((e.path, depth + 1))
                    elif e.name.lower().endswith(".exe") and not HELPER_EXE.match(e.name):
                        exes.append(e.path)
            except OSError:
                pass
    return exes


def program_exes(p: InstalledProgram, limit: int = 300) -> list[str]:
    """The program's .exe files (excluding uninstallers and updaters) – up to two levels deep."""
    return folder_exes(p.location, p.icon_exe, limit)


# Where a “last used” date came from – shown in the detailed view, so you know how much to trust it
SOURCE_STEAM, SOURCE_PREFETCH, SOURCE_USERASSIST = "steam", "prefetch", "userassist"


def exe_usage(exes: list[str], prefetch: dict, userassist: dict) -> tuple[float, str]:
    """(when one of the .exe files last ran, which Windows history said so) – (0, "") without a trace."""
    best, source = 0.0, ""
    for exe in exes:
        for when, src in ((userassist.get(os.path.normcase(exe), 0), SOURCE_USERASSIST),
                          (prefetch.get(os.path.basename(exe).lower(), 0), SOURCE_PREFETCH)):
            if when > best:
                best, source = when, src
    return best, source


def program_last_used(p: InstalledProgram, prefetch: dict, userassist: dict) -> float:
    return exe_usage(program_exes(p), prefetch, userassist)[0]


# Groups in the “Programs & games” tab
GROUP_GAME, GROUP_PROGRAM, GROUP_NEEDED = "game", "program", "needed"


def _facts(p: InstalledProgram) -> list[tuple[str, str]]:
    """Technical facts for the detailed view."""
    out = [(_("Wydawca"), p.publisher or _("Nieznany wydawca"))]
    if p.version:
        out.append((_("Wersja"), p.version))
    out.append((_("Zainstalowany"), dt.datetime.fromtimestamp(p.installed).strftime("%Y-%m-%d") if p.installed
                else _("data instalacji nieznana")))
    return out


def program_item(p: InstalledProgram, size: int, usage: tuple[float, str]) -> CleanupItem:
    needed = bool(NEEDED_BY_OTHERS.search(p.name))
    game = not needed and games.is_game(p.name, p.publisher, p.location, p.uninstall)
    if needed:
        what = _("Biblioteka albo sterownik, z którego korzystają inne programy.")
        effect = _("Inne programy mogą go potrzebować — usuwaj tylko, jeśli wiesz, że jest zbędny. ")
    elif game:
        what = _("Gra ({publisher}).").format(publisher=p.publisher) if p.publisher else _("Gra.")
        effect = _("Gra zostanie odinstalowana jej własnym deinstalatorem (on zapyta o potwierdzenie). Zapisy gier "
                   "są zwykle w chmurze albo w folderze Dokumenty — sprawdź, zanim usuniesz. ")
    else:
        what = _("Program ({publisher}).").format(publisher=p.publisher) if p.publisher else _("Program.")
        effect = ""
    if p.silent:
        effect = effect if needed else ""
        effect += _("UWAGA: ten deinstalator nie pyta o potwierdzenie — zacznie usuwać od razu, gdy klikniesz „Tak” w "
                    "TidyScope.")
    elif not game:
        effect += _("Program zostanie odinstalowany jego własnym deinstalatorem (to on zapyta o potwierdzenie).")
    return CleanupItem(
        p.name, [p.location] if p.location else [], what, effect.strip(),
        _("Zainstaluj ponownie ze strony producenta albo ze sklepu Microsoft Store."),
        risk=Risk.CAREFUL if needed else Risk.CHECK, mode=Mode.UNINSTALL, size=size,
        last_used=usage[0] or None, title=f"{_('Gra') if game else _('Program')}: {p.name}",
        meta={"uninstall": p.uninstall, "silent": p.silent, "installed": p.installed, "publisher": p.publisher, "version": p.version,
              "group": GROUP_NEEDED if needed else GROUP_GAME if game else GROUP_PROGRAM,
              "usage_source": usage[1], "facts": _facts(p)})


def game_item(g: games.Game, size: int, usage: tuple[float, str]) -> CleanupItem:
    if g.tool:
        return CleanupItem(
            g.name, [g.location] if g.location else [],
            _("Wspólne pliki, których potrzebują gry ze Steam."),
            _("Steam zarządza nimi sam — nie usuwaj ich ręcznie."), _("Steam pobierze je, gdy będą potrzebne."),
            risk=Risk.CAREFUL, mode=Mode.INFO, size=size, last_used=None, title=f"Steam: {g.name}",
            meta={"group": GROUP_NEEDED, "source": g.source, "checkable": False, "facts": []})
    played = g.last_played or usage[0]
    source = SOURCE_STEAM if g.last_played else usage[1]
    if g.uninstall_url:
        effect = _("Przekażę ją do odinstalowania aplikacji {source} — to ona zapyta o potwierdzenie. Zapisy gier "
                   "są zwykle w chmurze albo w folderze Dokumenty.").format(source=g.source)
        mode = Mode.UNINSTALL
    else:
        effect = _("Tę grę odinstalujesz w aplikacji {source} — TidyScope pokazuje, ile zajmuje i kiedy w nią "
                   "grano.").format(source=g.source)
        mode = Mode.INFO
    facts = [(_("Źródło"), g.source)]
    if g.updated:
        facts.append((_("Ostatnia aktualizacja"), dt.datetime.fromtimestamp(g.updated).strftime("%Y-%m-%d")))
    if g.never_played:
        facts.append((_("Uruchomienia"), _("{source} nie zapisał żadnego uruchomienia").format(source=g.source)))
    return CleanupItem(
        g.name, [g.location] if g.location else [], _("Gra z aplikacji {source}.").format(source=g.source), effect,
        _("Zainstaluj ją ponownie w aplikacji {source} (pobierze się tyle danych, ile zajmuje teraz).").format(
            source=g.source),
        risk=Risk.CHECK, mode=mode, size=size, last_used=played or None, title=_("Gra: {name}").format(name=g.name),
        meta={"group": GROUP_GAME, "source": g.source, "uninstall_url": g.uninstall_url, "usage_source": source,
              "never_used": games.is_unused(0, g.never_played, g.updated, 30), "updated": g.updated,
              "never_played": g.never_played,
              "checkable": mode != Mode.INFO, "facts": facts})


def scan_programs(cancel, progress) -> list[CleanupItem]:
    progress(_("Czytam listę zainstalowanych programów…"))
    programs = read_registry()
    progress(_("Czytam gry ze Steam, Epic Games i Xbox…"))
    launcher_games = games.all_launcher_games()
    steam_ids = {g.key.split(":", 1)[1] for g in launcher_games if g.source == "Steam"}
    prefetch, userassist = prefetch_times(), userassist_times()

    def measure(location: str, known: int, name: str) -> int:
        if known or cancel.is_set() or not (location and os.path.isdir(location)):
            return known
        progress(_("Liczę rozmiar: {name}").format(name=name))
        return dir_size(location, cancel)

    def from_registry(p: InstalledProgram):
        steam = games.STEAM_UNINSTALL.search(p.uninstall)
        if cancel.is_set() or (steam and steam.group(1) in steam_ids):
            return None  # shown from Steam's own data (exact size and play date)
        return program_item(p, measure(p.location, p.size, p.name),
                            exe_usage(program_exes(p), prefetch, userassist))

    def from_launcher(g: games.Game):
        if cancel.is_set():
            return None
        usage = (0.0, "") if g.last_played else exe_usage(folder_exes(g.location, g.exe), prefetch, userassist)
        return game_item(g, measure(g.location, g.size, g.name), usage)

    from .leftovers import scan_leftovers  # it uses this module, so it's imported here

    with ThreadPoolExecutor(max_workers=1) as side:  # folders left by uninstalled programs, alongside
        leftovers = side.submit(scan_leftovers, programs, launcher_games, cancel, progress)
        with ThreadPoolExecutor(max_workers=6) as pool:
            items = [i for i in pool.map(from_registry, programs) if i]
            items += [i for i in pool.map(from_launcher, launcher_games) if i]
        try:
            items += leftovers.result()
        except Exception as exc:  # noqa: BLE001 – the leftovers are an extra; the program list must still appear
            report("looking for leftovers of uninstalled programs", exc)
    return items
