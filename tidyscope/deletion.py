"""Deletion (Strategy + Factory + Template Method patterns).

* Each deletion mode (models.Mode) has its own strategy – a new mode = a new class, no changes elsewhere.
* strategy_for() is the factory: it picks the strategy for the mode and the “Delete to Recycle Bin” setting.
* PathStrategy is a template method: a shared flow (list of targets → safety check → delete
  → log), and subclasses only override the steps: where the targets come from and how to delete them.
* DeletionService ties everything together and is the only entry point for the window (it depends on
  abstractions, not details).
"""
from __future__ import annotations

import ctypes
import datetime as dt
import os
import shutil
import stat
import subprocess
import sys
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from .config import NO_WINDOW
from .history import DELETION_LOG, PACKAGE_LOG, DeletionLog, LogEntry, PackageLog
from .models import CleanupItem, Mode
from .safety import SafetyPolicy
from .utils.fs import dir_size, disk_free, old_children
from .utils.proc import run_python
from .utils.winapi import send_to_recycle_bin, split_command_line
from .i18n import _


# ── file operations ────────────────────────────────────────────────────────────
def _retry_writable(func, path, _exc):
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except OSError:
        pass  # file in use – skip it


def remove_permanent(path: str) -> None:
    try:
        if os.path.islink(path) or (hasattr(os.path, "isjunction") and os.path.isjunction(path)):
            try:
                os.unlink(path)
            except OSError:
                os.rmdir(path)
        elif os.path.isdir(path):
            if sys.version_info >= (3, 12):
                shutil.rmtree(path, onexc=_retry_writable)
            else:
                shutil.rmtree(path, onerror=_retry_writable)
        else:
            try:
                os.remove(path)
            except PermissionError:
                os.chmod(path, stat.S_IWRITE)
                os.remove(path)
    except OSError:
        pass


def backup_venv_packages(python: str, folder: str):
    """Before deleting a venv, saves the list of its packages so it can be recreated."""
    if not os.path.isfile(python):
        return None
    try:
        r = run_python(python, ["-m", "pip", "freeze"], timeout=180)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0 or not r.stdout.strip():
        return None
    target = os.path.join(folder, "requirements_tidyscope_backup.txt")
    try:
        with open(target, "a", encoding="utf-8") as f:
            f.write(_("# Pakiety z {python} — zapisane przez TidyScope {now:%Y-%m-%d %H:%M}\n").format(python=python, now=dt.datetime.now()))
            f.write(r.stdout)
        return target
    except OSError:
        return None


# ── result and context ─────────────────────────────────────────────────────────
@dataclass
class DeletionReport:
    count: int = 0
    failed: list = field(default_factory=list)     # could not be deleted (in use, no permission)
    skipped: list = field(default_factory=list)    # protected by you
    critical: list = field(default_factory=list)   # protected by the program (drive, Windows, account…)
    errors: list = field(default_factory=list)     # errors from commands, pip, npm
    backups: list = field(default_factory=list)    # saved venv package lists
    handed_over: list = field(default_factory=list)  # (name, launcher) – the launcher finishes it in its own window
    not_removed: list = field(default_factory=list)  # uninstaller finished, but the program is still there
    freed: int = 0
    to_bin: bool = False


@dataclass
class DeletionContext:
    cancel: threading.Event
    progress: callable
    policy: SafetyPolicy
    log: DeletionLog
    packages: PackageLog
    report: DeletionReport


# ── strategies ─────────────────────────────────────────────────────────────────
class DeletionStrategy(ABC):
    """One way of deleting."""

    @abstractmethod
    def run(self, items: list[CleanupItem], ctx: DeletionContext) -> None:
        ...


class PathStrategy(DeletionStrategy):
    """Template method for modes that delete paths."""
    log_how = DeletionLog.TRWALE
    contents = False

    def run(self, items, ctx):
        planned: list[tuple[CleanupItem, str]] = []
        for item in items:
            self.before(item, ctx)
            for path in self.targets(item, ctx):
                verdict = ctx.policy.verdict(path)
                if verdict == SafetyPolicy.USER_PROTECTED:
                    ctx.report.skipped.append(path)
                elif verdict == SafetyPolicy.SYSTEM:
                    ctx.report.critical.append(path)
                else:
                    planned.append((item, path))
        self.remove([p for _i, p in planned], ctx)
        ctx.report.count += len(planned)
        failed = [p for _i, p in planned if os.path.lexists(p)]
        ctx.report.failed += failed
        self.write_log(items, set(failed), ctx)

    # steps overridden in subclasses
    def before(self, item: CleanupItem, ctx: DeletionContext) -> None:
        """Before deleting a venv – save the list of its packages (so it can be recreated)."""
        python = item.meta.get("freeze_python")
        if python and item.paths:
            ctx.progress(_("Zapisuję listę pakietów: {value}").format(value=item.paths[0]))
            saved = backup_venv_packages(python, item.meta.get("project") or os.path.dirname(item.paths[0]))
            if saved:
                ctx.report.backups.append(saved)

    def targets(self, item: CleanupItem, ctx: DeletionContext) -> list[str]:
        return list(item.paths)

    @abstractmethod
    def remove(self, paths: list[str], ctx: DeletionContext) -> None:
        ...

    def write_log(self, items, failed: set, ctx: DeletionContext) -> None:
        now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
        protected = set(ctx.report.skipped) | set(ctx.report.critical)
        entries = []
        for item in items:
            for p in item.paths:
                status = "NIEUDANE" if p in failed else ("CHRONIONE" if p in protected else "ok")
                entries.append(LogEntry(now, self.log_how, status, item.size,
                                        ("zawartość: " if self.contents else "") + p))
        ctx.log.append(entries)


class RecycleBinStrategy(PathStrategy):
    """To the Recycle Bin – can be restored after a mistake."""
    log_how = DeletionLog.KOSZ

    def remove(self, paths, ctx):
        if not paths:
            return
        ctx.report.to_bin = True
        ctypes.windll.ole32.CoInitializeEx(None, 2)
        for i in range(0, len(paths), 100):
            if ctx.cancel.is_set():
                break
            batch = paths[i:i + 100]
            ctx.progress(_("Przenoszę do Kosza: {i}/{count}").format(i=i, count=len(paths)))
            send_to_recycle_bin(batch)
            for p in [p for p in batch if os.path.lexists(p)]:  # one locked file can stop a whole batch
                send_to_recycle_bin([p])


class PermanentStrategy(PathStrategy):
    """Permanently (when the Recycle Bin option is off)."""

    def remove(self, paths, ctx):
        for n, p in enumerate(paths):
            if ctx.cancel.is_set():
                break
            if n % 20 == 0:
                ctx.progress(_("Usuwam: {n}/{count}   {p}").format(n=n, count=len(paths), p=p))
            remove_permanent(p)


class ContentsStrategy(PermanentStrategy):
    """Contents of a cache/Temp folder – permanently, only things older than item.min_age days."""
    contents = True

    def before(self, item, ctx):
        pass

    def targets(self, item, ctx):
        out = []
        for folder in item.paths:
            ctx.progress(_("Sprawdzam: {folder}").format(folder=folder))
            out += [path for path, _size in old_children(folder, item.min_age, ctx.cancel)]
        return out


class CommandStrategy(DeletionStrategy):
    """A command of a program that knows what to remove (conda clean, docker prune, nvm uninstall, DISM…)."""

    def run(self, items, ctx):
        for item in items:
            if ctx.cancel.is_set():
                break
            ctx.progress(_("Uruchamiam: {join}").format(join=' '.join(item.command)))
            try:
                res = subprocess.run(item.command, capture_output=True, text=True, encoding="utf-8",
                                     errors="replace", timeout=3600, creationflags=NO_WINDOW)
                if res.returncode != 0:
                    ctx.report.errors.append(f"{item.title}: {(res.stderr or res.stdout).strip()[-300:]}")
            except (OSError, subprocess.SubprocessError) as exc:
                ctx.report.errors.append(f"{item.title}: {exc}")
            ctx.report.count += 1
        ctx.log.record(DeletionLog.POLECENIE, [(" ".join(i.command), i.size) for i in items])


class PipStrategy(DeletionStrategy):
    """Uninstalling Python packages – first the list for restoring, then one pip uninstall per interpreter."""

    def run(self, items, ctx):
        by_python: dict[str, list] = {}
        for item in items:
            by_python.setdefault(item.meta["python"], []).append(item.meta["pkg"])
        for py, pkgs in by_python.items():
            if ctx.cancel.is_set():
                break
            ctx.progress(_("Odinstalowuję {count} pakietów Pythona…").format(count=len(pkgs)))
            try:
                ctx.packages.record(py, [f"{p['name']}=={p['version']}" for p in pkgs])
                res = run_python(py, ["-m", "pip", "uninstall", "-y", *[p["name"] for p in pkgs]], timeout=1800)
                if res.returncode != 0:
                    ctx.report.errors.append("pip: " + (res.stderr or res.stdout).strip()[-300:])
            except (OSError, subprocess.SubprocessError) as exc:
                ctx.report.errors.append(f"pip: {exc}")
            ctx.report.count += len(pkgs)


class NpmStrategy(DeletionStrategy):
    """Uninstalling global npm packages."""

    def run(self, items, ctx):
        if not items or ctx.cancel.is_set():
            return
        ctx.progress(_("Odinstalowuję {count} pakietów npm…").format(count=len(items)))
        try:
            ctx.packages.record("npm", [f"{i.meta['npm_name']}@{i.meta['version']}" for i in items])
            res = subprocess.run([shutil.which("npm") or "npm", "uninstall", "-g", *[i.meta["npm_name"] for i in items]],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800,
                                 creationflags=NO_WINDOW)
            if res.returncode != 0:
                ctx.report.errors.append("npm: " + (res.stderr or res.stdout).strip()[-300:])
        except (OSError, subprocess.SubprocessError) as exc:
            ctx.report.errors.append(f"npm: {exc}")
        ctx.report.count += len(items)


class UninstallStrategy(DeletionStrategy):
    """Uninstalling a program with its own uninstaller – it asks for confirmation and cleans up after itself."""
    OK_CODES = (0, 1605, 1641, 3010)  # 1605 = already uninstalled, 1641/3010 = restart required

    def run(self, items, ctx):
        removed = []
        for item in items:
            if ctx.cancel.is_set():
                break
            if item.meta.get("uninstall_url"):
                # A launcher (e.g. Steam) uninstalls in its own window and may be cancelled there – so it is
                # NOT logged as freed space; the next scan simply won't show the game any more.
                try:
                    os.startfile(item.meta["uninstall_url"])
                    ctx.report.handed_over.append((item.name, item.meta.get("source", "")))
                except OSError as exc:
                    ctx.report.errors.append(f"{item.name}: {exc}")
                continue
            ctx.progress(_("Odinstalowuję: {name} — okno deinstalatora może czekać na Ciebie").format(name=item.name))
            try:
                code = self._run(item.meta["uninstall"])
            except (OSError, subprocess.SubprocessError) as exc:
                ctx.report.errors.append(f"{item.name}: {exc}")
                continue
            if code not in self.OK_CODES:
                ctx.report.errors.append(_("{name}: deinstalator zakończył się kodem {code}").format(name=item.name, code=code))
                continue
            left = self._left_on_disk(item)
            if left is None:
                removed.append((item.name, item.size))
                ctx.report.count += 1
            else:
                ctx.report.not_removed.append(item.name)
        ctx.log.record(DeletionLog.ODINSTALOWANO, removed)

    @staticmethod
    def _left_on_disk(item) -> int | None:
        """None if the program is really gone; otherwise how much of it is still on disk.
        Uninstallers often leave a few settings files behind – that still counts as removed."""
        folder = item.paths[0] if item.paths else ""
        if not folder or not os.path.isdir(folder):
            return None
        left = dir_size(folder)
        return left if item.size and left > item.size * 0.5 else None

    @staticmethod
    def _run(command: str) -> int:
        try:
            return subprocess.run(command, timeout=7200).returncode
        except OSError as exc:
            if getattr(exc, "winerror", None) != 740:  # 740 = the uninstaller requires administrator rights
                raise
            exe, *args = split_command_line(command)
            ps_args = ",".join("'" + a.replace("'", "''") + "'" for a in args) or "' '"
            script = (f"$p = Start-Process -FilePath '{exe}' -ArgumentList {ps_args} -Verb RunAs -Wait -PassThru; "
                      "exit $p.ExitCode")
            return subprocess.run(["powershell", "-NoProfile", "-Command", script], timeout=7200,
                                  creationflags=NO_WINDOW).returncode


def strategy_for(mode: str, to_bin: bool) -> DeletionStrategy | None:
    """Strategy factory. Mode.INFO (preview only) has no strategy – such items are never deleted."""
    if mode == Mode.WHOLE:
        return RecycleBinStrategy() if to_bin else PermanentStrategy()
    return {Mode.CONTENTS: ContentsStrategy, Mode.COMMAND: CommandStrategy, Mode.PIP: PipStrategy,
            Mode.NPM: NpmStrategy, Mode.UNINSTALL: UninstallStrategy}.get(mode, lambda: None)()


# ── service ────────────────────────────────────────────────────────────────────
# Order matters: files first, then commands, packages and finally uninstallers (they wait for you).
ORDER = (Mode.WHOLE, Mode.CONTENTS, Mode.COMMAND, Mode.PIP, Mode.NPM, Mode.UNINSTALL)


class DeletionService:
    """The single entry point for deleting. Dependencies (policy, logs) can be swapped – e.g. in tests."""

    def __init__(self, policy: SafetyPolicy | None = None, log: DeletionLog | None = None,
                 packages: PackageLog | None = None):
        self.policy = policy or SafetyPolicy()
        self.log = log or DELETION_LOG
        self.packages = packages or PACKAGE_LOG

    def delete(self, items: list[CleanupItem], to_bin: bool, cancel: threading.Event, progress) -> DeletionReport:
        report = DeletionReport()
        ctx = DeletionContext(cancel, progress, self.policy, self.log, self.packages, report)
        by_mode: dict[str, list] = {}
        for item in items:
            by_mode.setdefault(item.mode, []).append(item)
        drives = {os.environ.get("SystemDrive", "C:") + "\\"}
        drives |= {os.path.splitdrive(os.path.abspath(p))[0] + "\\" for i in items for p in i.paths if p}
        free_before = {d: disk_free(d) for d in drives}
        for mode in ORDER:
            strategy = strategy_for(mode, to_bin)
            if by_mode.get(mode) and strategy and not cancel.is_set():
                strategy.run(by_mode[mode], ctx)
        report.freed = sum(max(0, (disk_free(d) or 0) - (free_before[d] or 0)) for d in drives)
        return report
