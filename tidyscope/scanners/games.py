"""Installed games – read from the launchers themselves, so sizes and play dates are exact.

* Steam: every library (libraryfolders.vdf) and its appmanifest_*.acf files – exact SizeOnDisk and LastPlayed.
  Steam's own entries in the Windows program list have no size (and sometimes no folder), which is why games
  used to show up as 0 B.
* Epic Games: the launcher's .item manifests (JSON) – size and folder.
* Xbox / Microsoft Store: X:\\XboxGames\\<game> folders.
* Games installed by other launchers (Battle.net, EA, Riot, Ubisoft, GOG…) are regular Windows programs;
  is_game() recognises them so the Programs tab can put them in the Games group.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from ..config import PROGRAMDATA
from ..errorlog import report
from ..utils import vdf


@dataclass
class Game:
    name: str
    source: str              # "Steam", "Epic Games", "Xbox"
    location: str
    size: int = 0            # 0 = unknown, measure the folder
    last_played: float = 0   # 0 = unknown
    never_played: bool = False
    updated: float = 0       # last install/update (Steam) – a recently installed game isn't “unused” yet
    uninstall_url: str = ""  # handed to the launcher, which asks for confirmation itself; "" = only in the launcher
    key: str = ""            # dedupe key, e.g. "steam:2694490"
    tool: bool = False       # a runtime the launcher installs for other games (Steamworks, Proton…)
    exe: str = ""            # main .exe, if known (for the Windows launch history)
    extra: dict = field(default_factory=dict)


# Steam “apps” that are shared components, not games
STEAM_TOOL = re.compile(r"^(steamworks common redistributables|proton\b|steam linux runtime|steamvr)", re.I)


def steam_root() -> Path | None:
    import winreg
    for root, sub, value in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                             (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
                             (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath")):
        try:
            with winreg.OpenKey(root, sub) as key:
                path = Path(str(winreg.QueryValueEx(key, value)[0]))
        except OSError:
            continue
        if (path / "steamapps").is_dir():
            return path
    return None


def steam_libraries(root: Path) -> list[Path]:
    """All Steam library folders (the main one plus e.g. D:\\SteamLibrary), without duplicates."""
    libs = [root]
    data = vdf.load(root / "steamapps" / "libraryfolders.vdf")
    for entry in (data.get("libraryfolders") or data.get("LibraryFolders") or {}).values():
        path = entry.get("path") if isinstance(entry, dict) else entry  # older files: "1" "D:\\SteamLibrary"
        if isinstance(path, str) and path.strip():
            libs.append(Path(path))
    seen, out = set(), []
    for lib in libs:
        norm = os.path.normcase(os.path.abspath(lib))
        if norm not in seen and (lib / "steamapps").is_dir():
            seen.add(norm)
            out.append(lib)
    return out


def parse_appmanifest(data: dict, library: Path) -> Game | None:
    app = data.get("AppState") or data.get("appstate") or {}
    appid, name = str(app.get("appid", "")), str(app.get("name", "")).strip()
    if not appid or not name:
        return None

    def number(key):
        try:
            return int(str(app.get(key, "0")) or 0)
        except ValueError:
            return 0

    location = str(library / "steamapps" / "common" / str(app.get("installdir", "")))
    last = number("LastPlayed")
    return Game(name=name, source="Steam", location=location if app.get("installdir") else "",
                size=number("SizeOnDisk"), last_played=last, never_played=last == 0,
                updated=number("LastUpdated"), uninstall_url=f"steam://uninstall/{appid}",
                key=f"steam:{appid}", tool=bool(STEAM_TOOL.match(name)))


def steam_games(root: Path | None = None) -> list[Game]:
    root = root or steam_root()
    if not root:
        return []
    out = []
    for lib in steam_libraries(root):
        for acf in sorted((lib / "steamapps").glob("appmanifest_*.acf")):
            game = parse_appmanifest(vdf.load(acf), lib)
            if game:
                out.append(game)
    return out


def epic_games(manifests: Path | None = None) -> list[Game]:
    folder = manifests or PROGRAMDATA / "Epic" / "EpicGamesLauncher" / "Data" / "Manifests"
    out = []
    for item in sorted(folder.glob("*.item")) if folder.is_dir() else []:
        try:
            data = json.loads(item.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            continue
        name, location = str(data.get("DisplayName") or ""), str(data.get("InstallLocation") or "")
        if not name or data.get("bIsIncompleteInstall") or not os.path.isdir(location):
            continue
        exe = os.path.join(location, data["LaunchExecutable"]) if data.get("LaunchExecutable") else ""
        out.append(Game(name=name, source="Epic Games", location=location, size=int(data.get("InstallSize") or 0),
                        key=f"epic:{data.get('AppName') or name}", exe=exe))
    return out


def xbox_games(drives=None) -> list[Game]:
    from ..utils.winapi import fixed_drives
    out = []
    for drive in drives if drives is not None else fixed_drives():
        root = Path(drive) / "XboxGames"
        try:
            entries = sorted(os.scandir(root), key=lambda e: e.name.lower())
        except OSError:
            continue
        for e in entries:
            if e.is_dir(follow_symlinks=False) and e.name.lower() != "gamesave":
                out.append(Game(name=e.name, source="Xbox", location=e.path, key=f"xbox:{e.name.lower()}"))
    return out


def all_launcher_games() -> list[Game]:
    games = []
    for finder in (steam_games, epic_games, xbox_games):
        try:
            games += finder()
        except Exception as exc:  # noqa: BLE001 – one launcher's odd data must not hide the other games
            report(f"reading the games ({finder.__name__})", exc)
    return games


# ── recognising games among regular Windows programs ─────────────────────────
GAME_FOLDER = re.compile(r"\\(steamapps\\common|xboxgames|epic games|gog games|gog galaxy\\games|riot games|"
                         r"ea games|ubisoft game launcher\\games|battle\.net\\games|games)\\", re.I)
GAME_PUBLISHER = re.compile(r"blizzard|riot games|electronic arts|ubisoft|cd projekt|gog\.com|bethesda|rockstar|"
                            r"square enix|bandai namco|capcom|sega|grinding gear|mojang|wargaming|gaijin|"
                            r"activision|2k games|paradox interactive|focus entertainment", re.I)
# the launchers themselves are programs, not games
LAUNCHER = re.compile(r"^(steam|battle\.net|epic games launcher|ea app|ea|origin|ubisoft connect|gog galaxy|"
                      r"riot client|xbox|amazon games|rockstar games launcher|google play games|gry google play)\b",
                      re.I)
STEAM_UNINSTALL = re.compile(r"steam://uninstall/(\d+)", re.I)


def is_game(name: str, publisher: str, location: str, uninstall: str) -> bool:
    if LAUNCHER.match(name.strip()):
        return False
    if STEAM_UNINSTALL.search(uninstall):
        return True
    path = (location or "").rstrip("\\") + "\\"
    return bool(GAME_FOLDER.search(path) or GAME_PUBLISHER.search(publisher or ""))


def is_unused(last_used: float, never_used: bool, updated: float, days: int, now: float | None = None) -> bool:
    """Unused for `days`: last use is older – or never used and installed/updated longer ago than that."""
    now = now or time.time()
    cutoff = now - days * 86400
    if last_used:
        return last_used < cutoff
    return bool(never_used and updated and updated < cutoff)
