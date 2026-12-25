"""Reading Windows shortcuts (.lnk) – just enough to say for certain that one leads nowhere.

“For certain” is the point: a shortcut to a network folder, an unplugged drive, a Store app, a Control Panel page or
anything this reader doesn't understand is never called broken.
"""
from __future__ import annotations

import os
import struct

from .winapi import fixed_drives

HAS_ID_LIST, HAS_LINK_INFO, HAS_EXPANDABLE, IS_ADVERTISED = 0x1, 0x2, 0x200, 0x1000
LINK_CLASS = bytes.fromhex("0114020000000000c000000000000046")
ENVIRONMENT_BLOCK = struct.pack("<I", 0xA0000001)
FIXED = 3  # the drive type written into the shortcut


def _text(data: bytes, at: int, wide: bool = False) -> str:
    if wide:
        end = at
        while data[end:end + 2] not in (b"\0\0", b""):
            end += 2
        return data[at:end].decode("utf-16-le", "replace")
    return data[at:data.index(b"\0", at)].decode("mbcs", "replace")


def local_targets(data: bytes) -> list[str]:
    """Where a shortcut to a file or folder on this computer's own drive leads (one or two spellings of the path).
    Empty = it leads somewhere else, or it can't be told."""
    if len(data) < 76 or data[:4] != b"\x4c\0\0\0" or data[4:20] != LINK_CLASS:
        return []
    flags = struct.unpack_from("<I", data, 20)[0]
    if not flags & HAS_LINK_INFO or flags & IS_ADVERTISED:  # advertised: Windows Installer finds the program itself
        return []
    try:
        at = 76
        if flags & HAS_ID_LIST:
            at += 2 + struct.unpack_from("<H", data, at)[0]
        info = data[at:at + struct.unpack_from("<I", data, at)[0]]
        _size, head, kind, volume, base, _net, suffix = struct.unpack_from("<7I", info, 0)
        if kind != 1 or struct.unpack_from("<I", info, volume + 4)[0] != FIXED:  # 1 = a local path only
            return []
        if head >= 0x24:
            wide_base, wide_suffix = struct.unpack_from("<2I", info, 28)
            path = _text(info, wide_base, True) + _text(info, wide_suffix, True)
        else:
            path = _text(info, base) + _text(info, suffix)
        out = [path]
        if flags & HAS_EXPANDABLE:  # e.g. %ProgramFiles%\… – wins over the path above when Windows opens it
            block = data.find(ENVIRONMENT_BLOCK, at)
            if block < 0:
                return []
            out.append(os.path.expandvars(_text(data, block + 4 + 260, True)))
    except (struct.error, ValueError, IndexError):
        return []
    return out if all(len(p) > 3 and p[1:3] == ":\\" and "%" not in p for p in out) else []


def _missing(path: str) -> bool:
    """Really not there – not merely forbidden to look at."""
    try:
        os.stat(path, follow_symlinks=False)
        return False
    except FileNotFoundError:
        return True
    except OSError:
        return False


def broken_target(link: str) -> str | None:
    """The missing file a shortcut leads to, or None when the shortcut works (or nobody can tell)."""
    try:
        with open(link, "rb") as f:
            targets = local_targets(f.read(1 << 20))
    except OSError:
        return None
    if not targets:
        return None
    here = {d[0].lower() for d in fixed_drives()}
    if any(t[0].lower() not in here or not _missing(t) for t in targets):
        return None
    return targets[-1]
