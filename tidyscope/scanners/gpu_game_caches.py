"""Leftovers of graphics drivers and games: shader caches, driver installer folders, Steam's caches.

Shader caches are compiled pieces of games' graphics. Only files untouched for SHADER_MIN_AGE days are removed,
so the games you play now keep their cache; old games just rebuild it on their next start.
"""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from ..config import HOME, LOCAL, PROGRAMDATA
from ..errorlog import report
from ..i18n import _
from ..models import CleanupItem as loc
from ..models import Mode, Risk
from .caches import _measure
from .registry import cache_source

SHADER_MIN_AGE = 30
LOCAL_LOW = HOME / "AppData" / "LocalLow"
SYSTEM_DRIVE = Path(os.environ.get("SystemDrive", "C:") + "\\")


def _shader(name: str, paths: list, vendor: str) -> loc:
    return loc(name, paths,
               _("Skompilowane shadery gier zapisane przez {vendor} — przyspieszają ładowanie gier.").format(
                   vendor=vendor),
               _("Usuwam tylko pliki nieużywane od ponad {days} dni — gry, w które grasz teraz, zachowają swój cache. "
                 "Dawno nieuruchamiane gry przy następnym starcie przygotują shadery od nowa (pierwsze uruchomienie "
                 "potrwa dłużej).").format(days=SHADER_MIN_AGE),
               risk=Risk.SAFE, mode=Mode.CONTENTS, min_age=SHADER_MIN_AGE)


def steam_library_folders() -> list[Path]:
    from .games import steam_libraries, steam_root
    try:
        root = steam_root()
        return steam_libraries(root) if root else []
    except Exception as exc:  # noqa: BLE001 – unusual Steam data must not break the cache scan
        report("reading the Steam libraries", exc)
        return []


def gpu_game_locations() -> list[loc]:
    libs = steam_library_folders()
    return [
        _shader(_("Cache shaderów NVIDIA (DirectX)"),
                [LOCAL / "NVIDIA" / "DXCache", LOCAL_LOW / "NVIDIA" / "PerDriverVersion" / "DXCache"],
                _("sterownik NVIDIA")),
        _shader(_("Cache shaderów NVIDIA (OpenGL/Vulkan)"),
                [LOCAL / "NVIDIA" / "GLCache", LOCAL_LOW / "NVIDIA" / "PerDriverVersion" / "GLCache"],
                _("sterownik NVIDIA")),
        _shader(_("Cache shaderów AMD"), [LOCAL / "AMD" / sub for sub in ("DxCache", "DxcCache", "VkCache", "GLCache")],
                _("sterownik AMD")),
        _shader(_("Cache shaderów Intel"), [LOCAL_LOW / "Intel" / "ShaderCache"], _("sterownik Intel")),
        _shader(_("Cache shaderów DirectX (Windows)"), [LOCAL / "D3DSCache"], _("Windows (DirectX)")),
        _shader(_("Cache shaderów Steam"), [lib / "steamapps" / "shadercache" for lib in libs], "Steam"),
        loc(_("Pozostałości instalatorów sterowników"), [SYSTEM_DRIVE / "NVIDIA", SYSTEM_DRIVE / "AMD"],
            _("Rozpakowane pliki instalacyjne sterowników NVIDIA i AMD (C:\\NVIDIA, C:\\AMD) — zostają po instalacji."),
            _("Nic — zainstalowane sterowniki działają dalej. Nowy instalator rozpakuje się sam, gdy będzie potrzebny."),
            risk=Risk.SAFE, mode=Mode.CONTENTS),
        loc(_("Pobrane sterowniki NVIDIA"), [PROGRAMDATA / "NVIDIA Corporation" / "Downloader"],
            _("Sterowniki pobrane przez aplikację NVIDIA — już zainstalowane albo czekające na instalację."),
            _("Aplikacja NVIDIA pobierze sterownik ponownie, jeśli będzie potrzebny."),
            risk=Risk.SAFE, mode=Mode.CONTENTS, min_age=7),
        loc(_("Niedokończone pobierania Steam"), [lib / "steamapps" / sub for lib in libs for sub in ("downloading", "temp")],
            _("Pliki pobierania i aktualizacji gier, które Steam zostawił (np. po przerwanej aktualizacji)."),
            _("Usuwam tylko pliki nieruszane od tygodnia. Jeśli wstrzymałeś pobieranie gry, Steam zacznie je od "
              "nowa. Najlepiej zamknij Steam przed czyszczeniem."),
            _("Steam pobierze brakujące pliki przy następnej aktualizacji."),
            risk=Risk.CHECK, mode=Mode.CONTENTS, min_age=7),
    ]


@cache_source
def gpu_and_game_caches(cancel, progress):
    """Shader caches and driver/game leftovers – measured in parallel like the other cache folders."""
    with ThreadPoolExecutor(max_workers=4) as pool:
        for job in as_completed([pool.submit(_measure, item, cancel, progress) for item in gpu_game_locations()]):
            item = job.result()
            if item:
                yield item
