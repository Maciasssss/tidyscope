"""Cleaning Windows itself (needs administrator rights) and compacting Docker/WSL disks.

Without administrator rights the items are visible (you can see how much they take), but can't be selected –
the tab suggests “Run as administrator”.
"""
from __future__ import annotations

import os
from pathlib import Path

from ..config import HOME, LOCAL, WINDIR
from ..models import CleanupItem, Mode, Risk
from ..utils.fs import dir_size, last_access
from ..utils.winapi import is_admin
from .registry import cache_source
from ..i18n import _

ADMIN_NOTE = _(" Wymaga uruchomienia TidyScope jako administrator.")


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


@cache_source
def hibernation_file(cancel, progress):
    root = os.environ.get("SystemDrive", "C:") + "\\"
    try:  # the file is locked – take its size from the directory listing, without opening it
        size = next((e.stat().st_size for e in os.scandir(root) if e.name.lower() == "hiberfil.sys"), 0)
    except OSError:
        size = 0
    if size:
        yield _admin(CleanupItem(
            _("Plik hibernacji (hiberfil.sys)"), [], _("Zapis pamięci RAM na dysku — do hibernacji i szybkiego uruchamiania."),
            _("Wyłączy hibernację i „szybkie uruchamianie”. Komputer po wyłączeniu będzie startował odrobinę wolniej."),
            _("W terminalu administratora: powercfg /hibernate on"), risk=Risk.CHECK, mode=Mode.COMMAND,
            command=["powercfg", "/hibernate", "off"], size=size))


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
