"""Cleaning Windows itself (needs administrator rights) and compacting Docker/WSL disks.

Without administrator rights the items are visible (you can see how much they take), but can't be selected –
the tab suggests “Run as administrator”.
"""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from ..config import HOME, LOCAL, NO_WINDOW, WINDIR
from ..models import CleanupItem, Mode, Risk
from ..utils.fs import dir_size, last_access
from ..utils.scan_cache import CACHE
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


@cache_source
def component_store(cancel, progress):
    """WinSxS: old versions of system components kept after updates. Analysing needs administrator rights."""
    if not is_admin() or cancel.is_set():
        return
    known = CACHE.get(COMPONENT_STORE_KEY, COMPONENT_STORE_MAX_AGE)  # DISM takes ~30 s – its answer is kept a day
    if known is None:
        progress(_("Sprawdzam magazyn składników Windows (DISM, do minuty)…"))
        try:
            res = subprocess.run(["Dism.exe", "/Online", "/Cleanup-Image", "/AnalyzeComponentStore", "/English"],
                                 capture_output=True, text=True, errors="replace", timeout=300, creationflags=NO_WINDOW)
        except (OSError, subprocess.SubprocessError):
            return
        if res.returncode != 0 or cancel.is_set():
            return
        known = list(parse_component_store(res.stdout))
        CACHE.put(COMPONENT_STORE_KEY, known)
    recommended, size = known
    if recommended and size:
        yield _admin(CleanupItem(
            _("Stare składniki systemu Windows (WinSxS)"), [],
            _("Starsze wersje plików systemowych, które Windows trzyma po aktualizacjach."),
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
