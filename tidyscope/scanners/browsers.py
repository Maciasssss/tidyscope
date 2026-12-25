"""Web browsers and programs built like one (Discord, VS Code…): what they saved from the internet.

They all share Chromium's folder layout, so one description of it covers every browser and app; Firefox has its own.
Only the listed cache folders are ever touched – passwords, history, bookmarks, cookies and settings live elsewhere.
"""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from ..config import LOCAL, ROAMING
from ..i18n import _
from ..models import CleanupItem, Risk
from .caches import _measure
from .registry import cache_source

PROFILE_CACHES = ("Cache", "Code Cache", "GPUCache", "DawnCache", "DawnGraphiteCache", "DawnWebGPUCache",
                  "GPUPersistentCache")
SHARED_CACHES = ("ShaderCache", "GrShaderCache", "GraphiteDawnCache")  # next to the profiles
OFFLINE_DATA = ("CacheStorage", "ScriptCache")                          # inside “Service Worker”

CHROMIUM_BROWSERS = (  # (name, folders with the profiles)
    ("Chrome", (LOCAL / "Google" / "Chrome" / "User Data",)),
    ("Edge", (LOCAL / "Microsoft" / "Edge" / "User Data",)),
    ("Brave", (LOCAL / "BraveSoftware" / "Brave-Browser" / "User Data",)),
    ("Vivaldi", (LOCAL / "Vivaldi" / "User Data",)),
    ("Opera", (LOCAL / "Opera Software" / "Opera Stable", ROAMING / "Opera Software" / "Opera Stable")),
    ("Opera GX", (LOCAL / "Opera Software" / "Opera GX Stable", ROAMING / "Opera Software" / "Opera GX Stable")),
    ("Chromium", (LOCAL / "Chromium" / "User Data",)),
)
FIREFOX_PROFILES = LOCAL / "Mozilla" / "Firefox" / "Profiles"
FIREFOX_CACHES = ("cache2", "startupCache", "jumpListCache")

APP_NAMES = {"code": "VS Code", "code - insiders": "VS Code Insiders", "discord": "Discord", "slack": "Slack",
             "steam": "Steam", "riot-client-ux": "Riot Client", "g hub": "Logitech G HUB", "claude": "Claude",
             "claude-data": "Claude", "steelseries-gg-client": "SteelSeries GG", "ollama app.exe": "Ollama",
             ".minecraft": "Minecraft"}
APP_EXTRA = ("CachedData", "CachedExtensionVSIXs")  # VS Code: compiled code and downloaded extension packages
NOT_APPS = {"temp", "packages", "microsoft", "google", "bravesoftware", "vivaldi", "opera software", "chromium",
            "mozilla", "ms-playwright", "tidyscope"}
APP_MIN_SIZE = 5 << 20  # smaller ones would only make the list longer


def _subfolders(folder: Path) -> list[Path]:
    try:
        with os.scandir(folder) as it:
            return [Path(e.path) for e in it if e.is_dir(follow_symlinks=False) and not e.is_symlink()]
    except OSError:
        return []


def _existing(parent: Path, names) -> list[Path]:
    return [parent / n for n in names if (parent / n).is_dir()]


def cache_dirs(root: Path) -> list[Path]:
    """Every cache folder of a browser: in each profile, next to them, and in root when it is a profile itself."""
    out = _existing(root, SHARED_CACHES) + _existing(root, PROFILE_CACHES)
    for profile in _subfolders(root):
        out += _existing(profile, PROFILE_CACHES)
    return out


def offline_dirs(root: Path) -> list[Path]:
    return [d for profile in (root, *_subfolders(root)) for d in _existing(profile / "Service Worker", OFFLINE_DATA)]


def browser_items() -> list[CleanupItem]:
    out = []
    found = [(name, [r for r in roots if r.is_dir()]) for name, roots in CHROMIUM_BROWSERS]
    effect = _("Strony załadują się raz trochę wolniej. Hasła, historia i zakładki ZOSTAJĄ. Najlepiej zamknij {name}.")
    for name, roots in found:
        out.append(CleanupItem(_("Cache przeglądarki {name}").format(name=name), [d for r in roots for d in cache_dirs(r)],
                               _("Zapisane kawałki stron internetowych."), effect.format(name=name)))
        out.append(CleanupItem(
            _("Dane stron do pracy bez internetu ({name})").format(name=name), [d for r in roots for d in offline_dirs(r)],
            _("Pliki, które strony (np. YouTube, dokumenty online, komunikatory) zapisały, żeby szybciej się otwierać i "
              "działać bez internetu."),
            _("Strony pobiorą je ponownie przy następnej wizycie. Rzeczy zapisane do użycia bez internetu (np. "
              "dokumenty offline) trzeba będzie pobrać jeszcze raz — zrób to, zanim stracisz dostęp do sieci. Hasła i "
              "zakładki ZOSTAJĄ. Zamknij {name} przed czyszczeniem.").format(name=name),
            _("Otwórz stronę z włączonym internetem — zapisze te pliki od nowa."), risk=Risk.CHECK))
    out.append(CleanupItem(_("Cache przeglądarki {name}").format(name="Firefox"),
                           [d for p in _subfolders(FIREFOX_PROFILES) for d in _existing(p, FIREFOX_CACHES)],
                           _("Zapisane kawałki stron internetowych."), effect.format(name="Firefox")))
    return [i for i in out if i.paths]


# ── programs built like a browser ─────────────────────────────────────────────────────────────────────────────────
def _app_root(folder: Path) -> Path | None:
    """The folder with a Chromium layout, recognised strictly: its “Local State” file and a real web cache."""
    for root, cache in ((folder, "Cache"), (folder, "Default\\Cache"), (folder / "EBWebView", "Default\\Cache")):
        if (root / cache / "Cache_Data").is_dir() and (root / "Local State").is_file():
            return root
    return None


def app_folders(bases=(ROAMING, LOCAL)) -> dict[str, list[Path]]:
    """{program's name: its Chromium folders}, looking up to two levels deep."""
    found: dict[str, list[Path]] = {}
    for base in bases:
        for folder in _subfolders(base):
            if folder.name.lower() in NOT_APPS:
                continue
            root = _app_root(folder)
            roots = [root] if root else [r for r in map(_app_root, _subfolders(folder)) if r]
            if roots:
                found.setdefault(APP_NAMES.get(folder.name.lower(), folder.name), []).extend(roots)
    return found


def app_cache_items() -> list[CleanupItem]:
    out = []
    for name, roots in app_folders().items():
        dirs = [d for r in roots for d in cache_dirs(r) + _existing(r, APP_EXTRA)]
        dirs += [d for r in roots for part in _subfolders(r / "Partitions") for d in _existing(part, PROFILE_CACHES)]
        if dirs:
            out.append(CleanupItem(
                _("Cache aplikacji {name}").format(name=name), dirs,
                _("Obrazki i inne pliki, które {name} pobiera z internetu i trzyma, żeby szybciej działać.").format(name=name),
                _("Aplikacja uruchomi się raz trochę wolniej i pobierze je ponownie. Konto, ustawienia i rozmowy "
                  "ZOSTAJĄ. Najlepiej ją wcześniej zamknij.")))
    return out


@cache_source
def browser_and_app_caches(cancel, progress):
    items = [(i, 0) for i in browser_items()] + [(i, APP_MIN_SIZE) for i in app_cache_items()]
    with ThreadPoolExecutor(max_workers=6) as pool:
        jobs = {pool.submit(_measure, item, cancel, progress): smallest for item, smallest in items}
        for job in as_completed(jobs):
            item = job.result()
            if item and item.size >= jobs[job]:
                yield item
