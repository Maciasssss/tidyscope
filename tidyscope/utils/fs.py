"""File operations: folder sizes, last-use dates, reading without changing the last-access date."""
from __future__ import annotations

import ctypes
import fnmatch
import hashlib
import os
import shutil
import stat
import subprocess
import threading
import time
from ctypes import wintypes
from pathlib import Path

from ..config import CLOUD_ONLY_ATTRS, PARTIAL


_ATIME = None


def atime_enabled() -> bool:
    """Whether Windows records when files are OPENED (NtfsDisableLastAccessUpdate). Without it, “last used”
    is computed from modification dates only."""
    global _ATIME
    if _ATIME is None:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\FileSystem") as key:
                _ATIME = not (winreg.QueryValueEx(key, "NtfsDisableLastAccessUpdate")[0] & 1)
        except OSError:
            _ATIME = False
    return _ATIME


def last_access(paths) -> float:
    """The latest open (or modification, when Windows doesn't record opens) among the given files."""
    best = 0.0
    for p in paths:
        try:
            st = os.stat(p)
            best = max(best, st.st_atime if atime_enabled() else st.st_mtime)
        except OSError:
            pass
    return best


def is_link(entry: os.DirEntry) -> bool:
    try:
        return entry.is_symlink() or bool(getattr(entry, "is_junction", lambda: False)())
    except OSError:
        return True


def is_link_path(path: str) -> bool:
    """A symbolic link or a junction (a folder that really is somewhere else)."""
    return os.path.islink(path) or bool(getattr(os.path, "isjunction", lambda _p: False)(path))


def is_cloud_only(st: os.stat_result) -> bool:
    return bool(getattr(st, "st_file_attributes", 0) & CLOUD_ONLY_ATTRS)


def safe_is_dir(entry: os.DirEntry) -> bool:
    try:
        return entry.is_dir(follow_symlinks=False) and not is_link(entry)
    except OSError:
        return False


def _created(st) -> float:
    """Creation date (Windows). Extracted files have old modification dates but a fresh creation date."""
    return getattr(st, "st_birthtime", None) or st.st_ctime


def tree_stats(path, cancel: threading.Event | None = None) -> tuple[int, float]:
    """(size, newest modification or creation date) of a file or a whole folder."""
    path = str(path)
    try:
        st = os.stat(path, follow_symlinks=False)
    except OSError:
        return 0, 0.0
    if not stat.S_ISDIR(st.st_mode):
        return (0 if is_cloud_only(st) else st.st_size), max(st.st_mtime, _created(st))
    total, newest, stack = 0, max(st.st_mtime, _created(st)), [path]
    while stack:
        if cancel is not None and cancel.is_set():
            break
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for e in it:
                    try:
                        if is_link(e):
                            continue
                        est = e.stat(follow_symlinks=False)
                        newest = max(newest, est.st_mtime, _created(est))
                        if e.is_dir(follow_symlinks=False):
                            stack.append(e.path)
                        elif not is_cloud_only(est):
                            total += est.st_size
                    except OSError:
                        pass
        except OSError:
            pass
    return total, newest


def dir_size(path, cancel: threading.Event | None = None) -> int:
    return tree_stats(path, cancel)[0]


def old_children(folder: str, min_age_days: float, cancel=None, only=None) -> list[tuple[str, int]]:
    """Folder entries (path, size) where nothing has changed for min_age_days days.
    only – name patterns (e.g. "*.dmp"): then just the matching FILES, never folders."""
    cutoff = time.time() - min_age_days * 86400
    out = []
    try:
        with os.scandir(folder) as it:
            entries = [e for e in it if only is None or (
                any(fnmatch.fnmatch(e.name.lower(), pattern.lower()) for pattern in only)
                and e.is_file(follow_symlinks=False))]
    except OSError:
        return out
    for e in entries:
        if cancel is not None and cancel.is_set():
            break
        size, newest = tree_stats(e.path, cancel)
        if min_age_days <= 0 or newest < cutoff:
            out.append((e.path, size))
    return out


def is_empty_tree(folder: str) -> bool:
    """A real folder without a single file or link inside, also in its subfolders. Unreadable = not empty."""
    if is_link_path(folder) or not os.path.isdir(folder):
        return False
    stack = [folder]
    while stack:
        try:
            with os.scandir(stack.pop()) as it:
                for e in it:
                    if is_link(e) or not e.is_dir(follow_symlinks=False):
                        return False
                    stack.append(e.path)
        except OSError:
            return False
    return True


def newest_mtime(folder: str, exclude=()) -> float:
    """When anything in the folder last changed (excluding the given subfolders)."""
    newest = 0.0
    try:
        with os.scandir(folder) as it:
            for e in it:
                if e.name.lower() in exclude:
                    continue
                try:
                    newest = max(newest, e.stat(follow_symlinks=False).st_mtime)
                except OSError:
                    pass
    except OSError:
        pass
    return newest


def show_in_explorer(path: str) -> None:
    path = os.path.normpath(path)
    if os.path.exists(path):
        subprocess.Popen(f'explorer /select,"{path}"')
    elif os.path.isdir(os.path.dirname(path)):
        os.startfile(os.path.dirname(path))


def disk_free(drive: str):
    try:
        return shutil.disk_usage(drive).free
    except OSError:
        return None


def read_ini(path: Path) -> dict:
    out = {}
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            key, sep, value = line.partition("=")
            if sep:
                out[key.strip().lower()] = value.strip()
    except OSError:
        pass
    return out


_K32 = ctypes.WinDLL("kernel32", use_last_error=True)


_K32.CreateFileW.restype = ctypes.c_void_p


_K32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                             wintypes.DWORD, ctypes.c_void_p]


_K32.SetFileTime.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(wintypes.FILETIME), ctypes.c_void_p]


_K32.CloseHandle.argtypes = [ctypes.c_void_p]


def open_keep_atime(path: str):
    """Opens a file for reading so that Windows does NOT change its last-access date –
    otherwise just comparing files would spoil the “Last opened” column."""
    try:
        import msvcrt
        handle = _K32.CreateFileW(path, 0x80000000 | 0x100, 7, None, 3, 0x08000000, None)
        if handle in (None, ctypes.c_void_p(-1).value):
            raise OSError
        keep = wintypes.FILETIME(0xFFFFFFFF, 0xFFFFFFFF)  # “don't change the last-access date through this handle”
        _K32.SetFileTime(handle, None, ctypes.byref(keep), None)
        try:
            fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
        except OSError:
            _K32.CloseHandle(handle)
            raise
        return os.fdopen(fd, "rb")
    except Exception:  # noqa: BLE001 – e.g. no permission for attributes: open normally
        return open(path, "rb")


def file_hash(path: str, partial: bool = False, cancel=None):
    h = hashlib.blake2b(digest_size=20)
    try:
        with open_keep_atime(path) as f:
            if partial:  # start + end of the file – a quick first filter
                h.update(f.read(PARTIAL))
                try:
                    f.seek(-PARTIAL, os.SEEK_END)
                    h.update(f.read(PARTIAL))
                except OSError:
                    pass
            else:
                while True:
                    if cancel is not None and cancel.is_set():
                        return None
                    block = f.read(1 << 20)
                    if not block:
                        break
                    h.update(block)
    except OSError:
        return None
    return h.digest()
