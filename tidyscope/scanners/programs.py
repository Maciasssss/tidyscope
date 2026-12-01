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
from ..models import CleanupItem, Mode, Risk
from ..utils.fs import dir_size
from ..i18n import _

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


def parse_program(values: dict, key: str = "") -> InstalledProgram | None:
    """Registry entry → program. None for updates, system components and entries without an uninstaller."""
    name = str(values.get("DisplayName") or "").strip()
    uninstall = str(values.get("QuietUninstallString") or values.get("UninstallString") or "").strip()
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
                            str(values.get("InstallLocation") or "").strip().strip('"'), uninstall, icon_exe, key)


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


def program_exes(p: InstalledProgram, limit: int = 300) -> list[str]:
    """The program's .exe files (excluding uninstallers and updaters) – up to two levels deep."""
    exes = [p.icon_exe] if p.icon_exe else []
    if p.location and os.path.isdir(p.location):
        stack = [(p.location, 0)]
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


def program_last_used(p: InstalledProgram, prefetch: dict, userassist: dict) -> float:
    times = [userassist.get(os.path.normcase(x), 0) for x in program_exes(p)]
    times += [prefetch.get(os.path.basename(x).lower(), 0) for x in program_exes(p)]
    return max(times, default=0)


def scan_programs(cancel, progress) -> list[CleanupItem]:
    progress(_("Czytam listę zainstalowanych programów…"))
    programs = read_registry()
    prefetch, userassist = prefetch_times(), userassist_times()

    def measure(p: InstalledProgram):
        if cancel.is_set():
            return None
        size = p.size
        if not size and p.location and os.path.isdir(p.location):
            progress(_("Liczę rozmiar: {name}").format(name=p.name))
            size = dir_size(p.location, cancel)
        needed = bool(NEEDED_BY_OTHERS.search(p.name))
        facts = [p.publisher or _("Nieznany wydawca")]
        if p.version:
            facts.append(_("wersja {version}").format(version=p.version))
        facts.append(_("zainstalowany {fromtimestamp:%Y-%m-%d}").format(fromtimestamp=dt.datetime.fromtimestamp(p.installed)) if p.installed
                     else _("data instalacji nieznana"))
        return CleanupItem(
            p.name, [p.location] if p.location else [], " • ".join(facts) + ".",
            (_("Inne programy mogą go potrzebować — usuwaj tylko, jeśli wiesz, że jest zbędny. ") if needed else "")
            + _("Program zostanie odinstalowany jego własnym deinstalatorem (to on zapyta o potwierdzenie)."),
            _("Zainstaluj ponownie ze strony producenta albo ze sklepu Microsoft Store."),
            risk=Risk.CAREFUL if needed else Risk.CHECK, mode=Mode.UNINSTALL, size=size,
            last_used=program_last_used(p, prefetch, userassist) or None, title=f"Program: {p.name}",
            meta={"uninstall": p.uninstall, "installed": p.installed, "publisher": p.publisher,
                  "version": p.version})

    with ThreadPoolExecutor(max_workers=6) as pool:
        return [item for item in pool.map(measure, programs) if item]
