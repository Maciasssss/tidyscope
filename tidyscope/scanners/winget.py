"""Program updates through winget – Microsoft's official package manager, built into Windows 10/11.

Listing is read-only. Updating runs only for the programs the user ticked and confirmed; installers may show
their own window or a Windows permission prompt. TidyScope never accepts winget's *source* terms on the user's
behalf: if winget asks for them, the user runs it once in a terminal.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass

from ..config import NO_WINDOW
from ..i18n import _

SOURCE = "winget"  # the community repository; the Microsoft Store source needs its own terms


@dataclass
class Upgrade:
    name: str
    package_id: str
    version: str
    available: str


def winget_exe() -> str | None:
    return shutil.which("winget")


def parse_upgrades(text: str) -> list[Upgrade]:
    """Parses winget's table (any language): a header line, a line of dashes, then rows aligned to the header."""
    lines = [line.split("\r")[-1].rstrip() for line in text.splitlines()]
    try:
        dash = next(i for i, line in enumerate(lines) if i and re.fullmatch(r"-{10,}", line.strip()))
    except StopIteration:
        return []
    header = lines[dash - 1]
    starts = [m.start() for m in re.finditer(r"\S+", header)]
    if len(starts) < 4:
        return []
    out = []
    for line in lines[dash + 1:]:
        if not line.strip() or len(line) < starts[3]:
            break  # the table ends with an empty line / “N upgrades available.”
        cols = [line[a:b].strip() for a, b in zip(starts, starts[1:] + [len(line) + 1])]
        name, pid, version, available = cols[:4]
        if pid and available and " " not in pid:
            out.append(Upgrade(name, pid, version, available))
    return out


def list_upgrades(timeout: int = 180) -> list[Upgrade]:
    """Programs with a newer version in winget. Raises RuntimeError with winget's message on failure."""
    exe = winget_exe()
    if not exe:
        raise RuntimeError(_("winget nie jest zainstalowany (aplikacja „Instalator aplikacji” ze sklepu Microsoft)."))
    try:
        res = subprocess.run([exe, "upgrade", "--source", SOURCE, "--disable-interactivity"], capture_output=True,
                             text=True, encoding="utf-8", errors="replace", timeout=timeout, creationflags=NO_WINDOW)
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(str(exc)) from exc
    upgrades = parse_upgrades(res.stdout)
    if not upgrades and res.returncode not in (0, -1978335212):  # 0x8A15002C = “no applicable upgrade”
        msg = (res.stdout + res.stderr).strip().splitlines()
        raise RuntimeError(msg[-1] if msg else f"winget: {res.returncode}")
    return upgrades


def upgrade_command(package_id: str) -> list[str]:
    """--accept-package-agreements: the user agreed to the programs' licence terms in TidyScope's confirmation."""
    return [winget_exe() or "winget", "upgrade", "--id", package_id, "--exact", "--source", SOURCE,
            "--disable-interactivity", "--accept-package-agreements"]


def upgrade(package_id: str, timeout: int = 3600) -> tuple[bool, str]:
    try:
        res = subprocess.run(upgrade_command(package_id), capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=timeout, creationflags=NO_WINDOW)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    lines = (res.stdout + res.stderr).strip().splitlines()
    return res.returncode == 0, (lines[-1] if lines else "")
