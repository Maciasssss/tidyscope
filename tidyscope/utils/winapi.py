"""Windows API calls: Recycle Bin, administrator rights, drives, single program instance."""
from __future__ import annotations

import ctypes
import os
import subprocess
import time
import uuid
from ctypes import wintypes

from ..config import NO_WINDOW


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:  # noqa: BLE001
        return False


# ── Recycle Bin ────────────────────────────────────────────────────────────────
class SHFILEOPSTRUCTW(ctypes.Structure):
    _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT),
                ("pFrom", ctypes.c_void_p), ("pTo", ctypes.c_void_p),
                ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", ctypes.c_void_p)]


class SHQUERYRBINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("i64Size", ctypes.c_longlong), ("i64NumItems", ctypes.c_longlong)]


FO_DELETE = 3
FOF_SILENT, FOF_NOCONFIRMATION, FOF_ALLOWUNDO = 0x0004, 0x0010, 0x0040
FOF_NOERRORUI, FOF_WANTNUKEWARNING = 0x0400, 0x4000


def send_to_recycle_bin(paths: list[str]) -> None:
    """Moves files/folders to the Recycle Bin (like the Delete key in Explorer)."""
    joined = "\0".join(os.path.abspath(p) for p in paths) + "\0\0"
    buf = ctypes.create_string_buffer(joined.encode("utf-16-le"))
    op = SHFILEOPSTRUCTW()
    op.wFunc = FO_DELETE
    op.pFrom = ctypes.addressof(buf)
    # FOF_WANTNUKEWARNING: if something doesn't fit in the Recycle Bin, Windows asks instead of deleting it forever
    op.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI | FOF_WANTNUKEWARNING
    ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))


def recycle_bin_info():
    info = SHQUERYRBINFO()
    info.cbSize = ctypes.sizeof(info)
    if ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info)) != 0:
        return None
    return info.i64Size, info.i64NumItems


# ── system ─────────────────────────────────────────────────────────────────────
_SID = None


def current_sid() -> str:
    global _SID
    if _SID is None:
        try:
            out = subprocess.run(["whoami", "/user", "/fo", "csv", "/nh"], capture_output=True, text=True, timeout=15,
                                 creationflags=NO_WINDOW).stdout
            _SID = out.strip().split(",")[-1].strip('"')
        except (OSError, subprocess.SubprocessError):
            _SID = ""
    return _SID


KNOWN_FOLDER_IDS = (  # your main folders – Windows knows where they are, also after moving them (OneDrive, drive D:)
    "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}",  # Desktop
    "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}",  # Documents
    "{374DE290-123F-4565-9164-39C4925E467B}",  # Downloads
    "{33E28130-4E1E-4676-835A-98395C3BC3BB}",  # Pictures
    "{18989B1D-99B5-455B-841C-AB7C74E4DDFC}",  # Videos
    "{4BD8D571-6D19-48D3-BE97-422220080E43}",  # Music
    "{4C5C32FF-BB9D-43B0-B5B4-2D72E54EAAA4}",  # Saved Games
    "{A52BBA46-E9E1-435F-B3D9-28DAA648C0F6}",  # OneDrive
    "{DFDF76A2-C82A-4D63-906A-5644AC457385}",  # Public
    "{C4AA340D-F20F-4863-AFEF-F87EF2E6BA25}",  # Public Desktop
)


def known_folders() -> list[str]:
    """Where Windows keeps your main folders right now (SHGetKnownFolderPath)."""
    shell32, ole32 = ctypes.WinDLL("shell32"), ctypes.WinDLL("ole32")
    shell32.SHGetKnownFolderPath.argtypes = [ctypes.c_char_p, wintypes.DWORD, wintypes.HANDLE,
                                             ctypes.POINTER(ctypes.c_void_p)]
    shell32.SHGetKnownFolderPath.restype = ctypes.c_long
    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    out = []
    for guid in KNOWN_FOLDER_IDS:
        found = ctypes.c_void_p()
        if shell32.SHGetKnownFolderPath(uuid.UUID(guid).bytes_le, 0, None, ctypes.byref(found)) == 0 and found.value:
            out.append(ctypes.wstring_at(found.value))
        ole32.CoTaskMemFree(found)
    return out


def fixed_drives() -> list[str]:
    mask = ctypes.windll.kernel32.GetLogicalDrives()
    drives = [f"{chr(65 + i)}:\\" for i in range(26) if mask >> i & 1]
    return [d for d in drives if ctypes.windll.kernel32.GetDriveTypeW(d) == 3]  # 3 = local disk


def split_command_line(command: str) -> list[str]:
    """Splits a command exactly like Windows does (CommandLineToArgvW) – e.g. uninstallers from the registry."""
    shell32 = ctypes.WinDLL("shell32")
    shell32.CommandLineToArgvW.restype = ctypes.POINTER(wintypes.LPWSTR)
    shell32.CommandLineToArgvW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_int)]
    count = ctypes.c_int()
    argv = shell32.CommandLineToArgvW(command, ctypes.byref(count))
    if not argv:
        return [command]
    try:
        return [argv[i] for i in range(count.value)]
    finally:
        ctypes.windll.kernel32.LocalFree(argv)


def enable_dpi_awareness():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:  # noqa: BLE001
            pass


# ── single instance ────────────────────────────────────────────────────────────
_INSTANCE_MUTEX = None  # we keep the handle for the whole lifetime of the program


def acquire_single_instance(name: str, wait: float = 0) -> bool:
    """True if this is the only TidyScope window. Two at once could write the log and settings at the same time.

    wait – how many seconds to wait for the previous window to close (a restart after a language change
    or as administrator: the new process starts before the old one has finished).
    """
    global _INSTANCE_MUTEX
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    deadline = time.monotonic() + wait
    while True:
        handle = kernel32.CreateMutexW(None, False, name)
        error = ctypes.get_last_error()
        # 183 = ERROR_ALREADY_EXISTS; 5 = ACCESS_DENIED (the lock is held by a window running as administrator)
        if handle and error != 183:
            _INSTANCE_MUTEX = handle
            return True
        if not handle and error != 5:
            return True  # unusual error – the lock can't be created, but we don't block startup
        if handle:
            kernel32.CloseHandle(handle)
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.2)


def bring_window_to_front(title: str) -> bool:
    user32 = ctypes.windll.user32
    user32.FindWindowW.restype = wintypes.HWND
    hwnd = user32.FindWindowW(None, title)
    if not hwnd:
        return False
    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    user32.SetForegroundWindow(hwnd)
    return True


def running_exes() -> list[str]:
    """Full paths of the programs running right now (those we are allowed to see – enough to tell what is in use)."""
    psapi, kernel32 = ctypes.windll.psapi, ctypes.windll.kernel32
    pids = (wintypes.DWORD * 8192)()
    needed = wintypes.DWORD()
    if not psapi.EnumProcesses(pids, ctypes.sizeof(pids), ctypes.byref(needed)):
        return []
    out = []
    for pid in pids[:needed.value // ctypes.sizeof(wintypes.DWORD)]:
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            continue
        try:
            buf, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
            if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                out.append(buf.value)
        finally:
            kernel32.CloseHandle(handle)
    return out


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD), ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def total_ram() -> int:
    """Installed memory in bytes (0 if Windows won't say)."""
    status = MEMORYSTATUSEX()
    status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    return status.ullTotalPhys if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else 0
