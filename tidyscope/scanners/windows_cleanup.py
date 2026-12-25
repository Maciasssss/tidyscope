"""Cleaning Windows itself (needs administrator rights) and compacting Docker/WSL disks.

Without administrator rights the items are visible (you can see how much they take), but can't be selected –
the tab suggests “Run as administrator”.
"""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from ..config import HOME, LOCAL, WINDIR
from ..models import CleanupItem, Mode, Risk
from ..utils.format import fmt_date
from ..utils.fs import dir_size, last_access, old_children
from ..utils.proc import Cancelled, run_command
from ..utils.scan_cache import SlowMeasure
from ..utils.winapi import is_admin, total_ram
from .registry import cache_source
from ..i18n import _

ADMIN_NOTE = _(" Wymaga uruchomienia TidyScope jako administrator.")
COMPONENT_STORE_KEY = "component_store"
COMPONENT_STORE_MAX_AGE = 24 * 3600


def _admin(item: CleanupItem) -> CleanupItem:
    item.meta["admin"] = True
    if not is_admin():
        item.what += ADMIN_NOTE
    return item


@cache_source
def windows_update_cache(cancel, progress):
    folder = WINDIR / "SoftwareDistribution" / "Download"
    progress(_("Liczę pobrane aktualizacje Windows…"))
    size = dir_size(folder, cancel)
    if size:
        yield _admin(CleanupItem(
            _("Pobrane aktualizacje Windows"), [folder], _("Pliki instalacyjne aktualizacji, które Windows już zainstalował."),
            _("Nic — Windows pobierze ponownie to, czego jeszcze potrzebuje."), risk=Risk.SAFE, mode=Mode.CONTENTS,
            min_age=2, size=size))


DUMP_MIN_AGE = 7  # days; a fresh one may still be needed to find out what happened


def dump_folders() -> list[tuple[Path, str]]:
    """[(folder, pattern)] where Windows writes its memory after a crash of the system or of the graphics driver."""
    reports = WINDIR / "LiveKernelReports"
    try:
        kinds = [Path(e.path) for e in os.scandir(reports) if e.is_dir(follow_symlinks=False)]
    except OSError:
        kinds = []
    return [(d, "*.dmp") for d in (reports, *kinds, WINDIR / "Minidump") if d.is_dir()] + [(WINDIR, "MEMORY.DMP")]


@cache_source
def windows_crash_dumps(cancel, progress):
    progress(_("Szukam zrzutów pamięci Windows…"))
    for pattern in ("*.dmp", "MEMORY.DMP"):
        folders = [d for d, p in dump_folders() if p == pattern]
        files = [f for d in folders for f in old_children(str(d), DUMP_MIN_AGE, cancel, (pattern,))]
        if not files:
            continue
        newest = max(os.path.getmtime(path) for path, _size in files)
        yield _admin(CleanupItem(
            _("Zrzuty pamięci Windows po awariach") if pattern == "*.dmp" else _("Pełny zrzut pamięci Windows (MEMORY.DMP)"),
            folders, _("Zapis pamięci komputera z chwili, gdy zawiesił się Windows albo sterownik (np. karty graficznej). "
                       "Plików: {count}, najnowszy z {date}.").format(count=len(files), date=fmt_date(newest)),
            _("Nic się nie zepsuje. Nie da się już tylko zbadać przyczyny tamtych awarii — jeśli właśnie szukasz powodu "
              "zawieszania się komputera, zostaw je."),
            _("Nie da się ich odtworzyć — nowe powstaną dopiero przy kolejnej awarii."),
            risk=Risk.CHECK, mode=Mode.CONTENTS, min_age=DUMP_MIN_AGE, size=sum(size for _path, size in files),
            meta={"only": (pattern,)}))


@cache_source
def delivery_optimization(cancel, progress):
    folder = WINDIR / "ServiceProfiles" / "NetworkService" / "AppData" / "Local" / "Microsoft" / "Windows" / \
        "DeliveryOptimization" / "Cache"
    progress(_("Liczę cache Delivery Optimization…"))
    size = dir_size(folder, cancel)
    if size:
        yield _admin(CleanupItem(
            _("Cache Delivery Optimization"), [folder],
            _("Kawałki aktualizacji, które Windows trzyma, żeby dzielić się nimi z innymi komputerami."),
            _("Nic ważnego — aktualizacje po prostu pobiorą się z internetu."), risk=Risk.SAFE, mode=Mode.COMMAND,
            command=["powershell", "-NoProfile", "-Command", "Delete-DeliveryOptimizationCache -Force"], size=size))


# Windows makes hiberfil.sys 40% of RAM (“full”: hibernation + fast startup) or 20% (“reduced”: fast startup only)
FULL_HIBERFILE = 0.3   # a file bigger than this share of RAM is the full one


def hibernation_items(size: int, ram: int) -> list[CleanupItem]:
    """Turning hibernation off (the whole file) and – when the file is the full one – shrinking it instead."""
    off = _admin(CleanupItem(
        _("Plik hibernacji (hiberfil.sys)"), [], _("Zapis pamięci RAM na dysku — do hibernacji i szybkiego uruchamiania."),
        _("Wyłączy hibernację i „szybkie uruchamianie”. Komputer po wyłączeniu będzie startował odrobinę wolniej."),
        _("W terminalu administratora: powercfg /hibernate on"), risk=Risk.CHECK, mode=Mode.COMMAND,
        command=["powercfg", "/hibernate", "off"], size=size))
    if not ram or size < ram * FULL_HIBERFILE:
        return [off]
    # runs only while the file still exists – if “turn off” was also selected and ran first, there's nothing to shrink
    shrink = _admin(CleanupItem(
        _("Zmniejszenie pliku hibernacji (szybkie uruchamianie zostaje)"), [],
        _("Plik hibernacji o połowę mniejszy: Windows dalej uruchamia się szybko, znika tylko opcja „Hibernuj” w menu "
          "zasilania."),
        _("Nie da się hibernować komputera (rzadko używane na komputerach stacjonarnych). Szybkie uruchamianie działa "
          "jak dotąd."),
        _("W terminalu administratora: powercfg /hibernate /type full"), risk=Risk.SAFE, mode=Mode.COMMAND,
        command=["powershell", "-NoProfile", "-Command",
                 "if (Test-Path -LiteralPath ($env:SystemDrive + '\\hiberfil.sys')) { powercfg /hibernate /type reduced }"],
        size=max(0, size - int(ram * 0.2)), estimate=True))
    return [off, shrink]


@cache_source
def hibernation_file(cancel, progress):
    root = os.environ.get("SystemDrive", "C:") + "\\"
    try:  # the file is locked – take its size from the directory listing, without opening it
        size = next((e.stat().st_size for e in os.scandir(root) if e.name.lower() == "hiberfil.sys"), 0)
    except OSError:
        size = 0
    if size:
        yield from hibernation_items(size, total_ram())


# Disk Cleanup (cleanmgr) runs only the categories that carry this StateFlags number – we set it for the one
# category we clean and remove it again afterwards, so no other cleanup category is ever touched.
CLEANMGR_PROFILE = 7417
VOLUME_CACHES = r"HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\VolumeCaches"


def cleanmgr_script(category: str) -> str:
    """PowerShell: Windows' own Disk Cleanup for one category (e.g. 'Previous Installations')."""
    key = f"{VOLUME_CACHES}\\{category}"
    flag = f"StateFlags{CLEANMGR_PROFILE:04d}"
    return (f"$k = '{key}'; New-ItemProperty -Path $k -Name {flag} -Value 2 -PropertyType DWord -Force | Out-Null; "
            f"try {{ Start-Process cleanmgr.exe -ArgumentList '/sagerun:{CLEANMGR_PROFILE}' -Wait }} "
            f"finally {{ Remove-ItemProperty -Path $k -Name {flag} -ErrorAction SilentlyContinue }}")


@cache_source
def previous_windows(cancel, progress):
    folder = Path(os.environ.get("SystemDrive", "C:") + "\\") / "Windows.old"
    if not folder.is_dir():
        return
    progress(_("Liczę poprzednią instalację Windows (Windows.old)…"))
    size = dir_size(folder, cancel)
    if size:
        yield _admin(CleanupItem(
            _("Poprzednia instalacja Windows (Windows.old)"), [folder],
            _("Kopia poprzedniej wersji Windows, zostawiona po dużej aktualizacji, żeby dało się do niej wrócić."),
            _("Nie da się już cofnąć ostatniej dużej aktualizacji Windows (Windows i tak usuwa ten folder sam po "
              "ok. 10 dniach). Usuwa go oficjalne Oczyszczanie dysku Windows."),
            _("Nie da się — po usunięciu powrót do poprzedniej wersji Windows nie będzie możliwy."),
            risk=Risk.CHECK, mode=Mode.COMMAND, size=size, estimate=True,
            command=["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                     cleanmgr_script("Previous Installations")]))


def parse_component_store(text: str) -> tuple[bool, int]:
    """(cleanup recommended, roughly reclaimable bytes) from `DISM /AnalyzeComponentStore /English`."""
    recommended = bool(re.search(r"Component Store Cleanup Recommended\s*:\s*Yes", text, re.I))
    total = 0
    for label in ("Backups and Disabled Features", "Cache and Temporary Data"):
        m = re.search(label + r"\s*:\s*([\d.,]+)\s*(bytes|KB|MB|GB|TB)", text, re.I)
        if m:
            unit = {"bytes": 1, "kb": 1 << 10, "mb": 1 << 20, "gb": 1 << 30, "tb": 1 << 40}[m.group(2).lower()]
            total += int(float(m.group(1).replace(",", "")) * unit)
    return recommended, total


def analyze_component_store(cancel):
    """[cleanup recommended, reclaimable bytes] from DISM – takes 30–50 s. It only reads, so stopping it is safe."""
    try:
        res = run_command(["Dism.exe", "/Online", "/Cleanup-Image", "/AnalyzeComponentStore", "/English"], 300, cancel)
    except (OSError, subprocess.SubprocessError, Cancelled):
        return None
    return list(parse_component_store(res.stdout)) if res.returncode == 0 else None


COMPONENT_STORE = SlowMeasure(COMPONENT_STORE_KEY, COMPONENT_STORE_MAX_AGE, analyze_component_store)


@cache_source
def component_store(cancel, progress):
    """WinSxS: old versions of system components kept after updates. Analysing needs administrator rights and takes
    long, so the last answer is shown at once and a new one (at most once a day) comes from the background."""
    if not is_admin() or cancel.is_set():
        return
    yield from component_store_items()
    if not COMPONENT_STORE.fresh():
        COMPONENT_STORE.renew()


def component_store_items():
    known = COMPONENT_STORE.last()
    if not known:
        return
    (recommended, size), measured = known
    if recommended and size:
        yield _admin(CleanupItem(
            _("Stare składniki systemu Windows (WinSxS)"), [],
            _("Starsze wersje plików systemowych, które Windows trzyma po aktualizacjach.") + " " + _(
                "Zmierzone {date}.").format(date=fmt_date(measured)),
            _("Windows usunie wersje zastąpione przez nowsze (oficjalne narzędzie DISM, potrwa kilka minut). "
              "Zainstalowanych już aktualizacji nie da się potem odinstalować."),
            _("Nie trzeba — działająca wersja systemu zostaje."), risk=Risk.SAFE, mode=Mode.COMMAND,
            command=["Dism.exe", "/Online", "/Cleanup-Image", "/StartComponentCleanup"], size=size, estimate=True,
            meta={"forget": COMPONENT_STORE_KEY}))


def wsl_disks() -> list[Path]:
    """Linux (WSL) and Docker disk files – they grow but never shrink by themselves."""
    found = []
    for pattern_root, pattern in ((LOCAL / "Docker" / "wsl", "**/*.vhdx"), (LOCAL / "Packages", "*/LocalState/*.vhdx"),
                                  (HOME / "AppData" / "Local" / "wsl", "**/*.vhdx")):
        if pattern_root.is_dir():
            found += [p for p in pattern_root.glob(pattern) if p.is_file()]
    return sorted(set(found))


def compact_script(vhdx: Path) -> str:
    """PowerShell: shut down WSL/Docker and compact the disk file with diskpart (the data inside stays)."""
    return (
        "$ErrorActionPreference='Stop'; wsl.exe --shutdown; "
        "$f = Join-Path $env:TEMP 'tidyscope_compact.txt'; "
        f"Set-Content -Encoding ascii $f @('select vdisk file=\"{vhdx}\"','attach vdisk readonly',"
        "'compact vdisk','detach vdisk'); diskpart /s $f; Remove-Item $f")


@cache_source
def docker_wsl_disks(cancel, progress):
    for vhdx in wsl_disks():
        if cancel.is_set():
            return
        size = vhdx.stat().st_size
        owner = "Docker Desktop" if "docker" in str(vhdx).lower() else _("Linux (WSL)")
        yield _admin(CleanupItem(
            _("Dysk {owner}: {name}").format(owner=owner, name=vhdx.name), [vhdx],
            _("Plik dysku {owner}. Rośnie, gdy coś zapisujesz, ale sam się nie zmniejsza po usunięciu danych — "
                  "zmniejszenie odzyska tylko to puste miejsce (rozmiar to górna granica).").format(owner=owner),
            _("Na chwilę zamknę WSL i {owner}; Twoje dane w środku zostają. Zamknij Docker Desktop przed "
                  "startem.").format(owner=owner),
            _("Nic nie znika — to tylko zmniejszenie pliku."), risk=Risk.CHECK, mode=Mode.COMMAND,
            command=["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", compact_script(vhdx)],
            size=size, estimate=True, last_used=last_access([str(vhdx)])))
