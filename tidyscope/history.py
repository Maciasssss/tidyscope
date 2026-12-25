"""History: the deletion log, the list of uninstalled packages and the Windows Recycle Bin (Repository pattern).

Each class is responsible for one file or one place in the system – the rest of the program doesn't need to know
their format. The functions at the bottom are a thin facade for the tabs (they use the default instances).
"""
from __future__ import annotations

import datetime as dt
import os
import re
import struct
from dataclasses import dataclass
from pathlib import Path

from .config import DELETE_LOG, PIP_RESTORE
from .errorlog import report
from .utils.format import human, parse_human
from .utils.safe_file import write_text
from .utils.winapi import current_sid, fixed_drives
from .i18n import _


def _now() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M")


@dataclass
class LogEntry:
    when: str
    how: str      # KOSZ / TRWALE / POLECENIE / PRZYWRÓCONO / DOWIĄZANIE (Recycle Bin / permanent / command / restored / link)
    status: str   # DeletionLog.OK / CZESCIOWO / NIEUDANE / PRZERWANE / CHRONIONE
    size: int
    path: str


class DeletionLog:
    """Deletion log: a text file, one tab-separated line = one event."""
    KOSZ, TRWALE, POLECENIE, PRZYWROCONO, DOWIAZANIE = "KOSZ", "TRWALE", "POLECENIE", "PRZYWRÓCONO", "DOWIĄZANIE"
    ODINSTALOWANO = "ODINSTALOWANO"
    # statuses: done / deleted in part (size = the part that is gone) / failed / stopped by the user / protected
    OK, CZESCIOWO, NIEUDANE, PRZERWANE, CHRONIONE = "ok", "CZĘŚCIOWO", "NIEUDANE", "PRZERWANE", "CHRONIONE"
    FREED = (OK, CZESCIOWO)  # only these gave space back

    def __init__(self, path: Path = DELETE_LOG):
        self.path = Path(path)

    def append(self, entries: list[LogEntry]) -> None:
        if not entries:
            return
        try:
            with open(self.path, "a", encoding="utf-8") as log:
                for e in entries:
                    log.write(f"{e.when}\t{e.how}\t{e.status}\t{human(e.size)}\t{e.path}\n")
        except OSError as exc:
            report("writing the deletion log", exc)

    def record(self, how: str, items: list[tuple[str, int]], status: str = "ok") -> None:
        """Shortcut: the same kind of event for many (path, size) pairs."""
        now = _now()
        self.append([LogEntry(now, how, status, size, path) for path, size in items])

    def entries(self) -> list[LogEntry]:
        out = []
        try:
            with open(self.path, encoding="utf-8") as f:
                for line in f.read().splitlines():
                    parts = line.split("\t")
                    if len(parts) >= 5:
                        out.append(LogEntry(parts[0], parts[1], parts[2], parse_human(parts[3]), "\t".join(parts[4:])))
        except OSError:
            pass
        return out

    def totals(self) -> dict:
        """How much was deleted in total: permanently, to the Recycle Bin (space comes back once emptied) and reclaimed by links."""
        out = {"permanent": 0, "bin": 0, "links": 0, "restored": 0}
        for e in self.entries():
            if e.status not in self.FREED:
                continue
            key = {self.TRWALE: "permanent", self.POLECENIE: "permanent", self.ODINSTALOWANO: "permanent",
                   self.KOSZ: "bin", self.DOWIAZANIE: "links", self.PRZYWROCONO: "restored"}.get(e.how)
            if key:
                out[key] += e.size
        return out


@dataclass
class PackageEntry:
    when: str
    python: str   # path to python.exe or “npm”
    name: str
    version: str

    @property
    def is_npm(self) -> bool:
        return self.python == "npm"

    @property
    def spec(self) -> str:
        return f"{self.name}@{self.version}" if self.is_npm else f"{self.name}=={self.version}"


class PackageLog:
    """List of uninstalled packages (pip and npm) in a format similar to requirements.txt."""
    HEADER = re.compile(r"#\s*(\d{4}-\d\d-\d\d \d\d:\d\d)\s*—\s*(.+)$")

    def __init__(self, path: Path = PIP_RESTORE):
        self.path = Path(path)

    def record(self, source: str, specs: list[str]) -> None:
        """source = path to python.exe or “npm”; specs = ['name==version'] / ['name@version']."""
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(f"# {_now()} — {source}\n")
            f.writelines(f"{s}\n" for s in specs)

    def withdraw(self, source: str, specs: list[str]) -> None:
        """Takes packages off the newest list of this source – they turned out to be still installed."""
        if not specs:
            return
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
            start = max(i for i, line in enumerate(lines)
                        if (m := self.HEADER.match(line)) and m.group(2).strip() == source)
            end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("#")), len(lines))
            kept = [line for line in lines[start + 1:end] if line.strip() not in specs]
            block = [lines[start], *kept] if any(line.strip() for line in kept) else []
            write_text(self.path, "".join(f"{line}\n" for line in [*lines[:start], *block, *lines[end:]]))
        except (OSError, ValueError) as exc:
            report("updating the package list", exc)

    def entries(self) -> list[PackageEntry]:
        out, current = [], None
        try:
            with open(self.path, encoding="utf-8") as f:
                lines = f.read().splitlines()
        except OSError:
            return out
        for line in lines:
            m = self.HEADER.match(line)
            if m:
                current = (m.group(1), m.group(2).strip())
            elif current and current[1] == "npm" and "@" in line.strip()[1:]:
                name, version = line.strip().rsplit("@", 1)
                out.append(PackageEntry(current[0], "npm", name, version))
            elif current and "==" in line:
                name, version = line.strip().split("==", 1)
                out.append(PackageEntry(current[0], current[1], name, version))
        return out


class RecycleBin:
    """Windows Recycle Bin: what's in it ($I files with the original path) and restoring to the original place."""

    @staticmethod
    def parse_info(data: bytes):
        """$I file: (original path, when it was deleted)."""
        if len(data) < 28:
            return None, 0
        if struct.unpack_from("<q", data, 0)[0] == 2:
            n = struct.unpack_from("<i", data, 24)[0]
            raw = data[28:28 + 2 * n]
        else:
            raw = data[24:24 + 520]
        filetime = struct.unpack_from("<q", data, 16)[0]
        deleted = filetime / 10_000_000 - 11_644_473_600 if filetime > 0 else 0  # FILETIME → seconds since 1970
        return raw.decode("utf-16-le", "replace").split("\0")[0] or None, deleted

    def index(self) -> dict:
        """{original path (normcase): ($I file, $R file/folder, when deleted)} for your Recycle Bin."""
        sid, out = current_sid(), {}
        if not sid:
            return out
        for drive in fixed_drives():
            folder = os.path.join(drive, "$Recycle.Bin", sid)
            try:
                names = os.listdir(folder)
            except OSError:
                continue
            for name in names:
                if not name.upper().startswith("$I"):
                    continue
                ipath = os.path.join(folder, name)
                try:
                    with open(ipath, "rb") as f:
                        orig, deleted = self.parse_info(f.read(4096))
                except OSError:
                    continue
                rpath = os.path.join(folder, "$R" + name[2:])
                key = os.path.normcase(orig) if orig else None
                # the same file deleted several times → restore the newest version
                if key and os.path.lexists(rpath) and deleted >= out.get(key, (None, None, -1))[2]:
                    out[key] = (ipath, rpath, deleted)
        return out

    def restore(self, path: str, index: dict | None = None):
        """Moves an item from the Recycle Bin back to its place. Returns None or a description of the problem."""
        entry = (index if index is not None else self.index()).get(os.path.normcase(path))
        if not entry:
            return _("nie ma go już w Koszu")
        if os.path.lexists(path):
            return _("w tym miejscu jest już plik o tej nazwie")
        ipath, rpath, _deleted = entry
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            os.rename(rpath, path)
        except OSError as exc:
            return str(exc)
        try:
            os.remove(ipath)
        except OSError:
            pass
        return None


# ── facade with default instances (for the tabs) ──────────────────────────────
DELETION_LOG = DeletionLog()
PACKAGE_LOG = PackageLog()
RECYCLE_BIN = RecycleBin()


def recycle_bin_index() -> dict:
    return RECYCLE_BIN.index()


def restore_from_bin(path: str, index: dict):
    return RECYCLE_BIN.restore(path, index)


def read_history():
    """(log entries as dicts, uninstalled packages as dicts) – for the History tab."""
    entries = [vars(e) for e in DELETION_LOG.entries()]
    packages = [{"when": p.when, "python": p.python, "name": p.name, "version": p.version}
                for p in PACKAGE_LOG.entries()]
    return entries, packages


def log_restored(paths_sizes):
    DELETION_LOG.record(DeletionLog.PRZYWROCONO, list(paths_sizes))
