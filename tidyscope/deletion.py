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
import re
import shutil
import stat
import subprocess
import threading
import time
from abc import ABC, abstractmethod
from collections import Counter
from dataclasses import dataclass, field

from .config import NO_WINDOW
from .history import DELETION_LOG, PACKAGE_LOG, DeletionLog, PackageLog
from .models import CleanupItem, Mode
from .safety import SafetyPolicy, copy_survives, still_unneeded
from .utils.fs import dir_size, disk_free, is_link, is_link_path, old_children, tree_stats
from .utils.proc import Cancelled, run_command, run_python
from .utils.winapi import send_to_recycle_bin, split_command_line
from .i18n import _


# ── file operations ────────────────────────────────────────────────────────────
def _force(func, path) -> None:
    """func(path); a read-only file is made writable and tried again. A file in use is simply left."""
    try:
        func(path)
    except PermissionError:
        try:
            os.chmod(path, stat.S_IWRITE)
            func(path)
        except OSError:
            pass
    except OSError:
        pass


def _remove_link(path: str) -> None:
    """Removes a symbolic link or a junction itself – never what it points to."""
    try:
        os.unlink(path)
    except OSError:
        _force(os.rmdir, path)


def _remove_tree(folder: str, cancel: threading.Event | None) -> None:
    """Like shutil.rmtree, but “Stop” works in the middle of a big folder. Links are removed, never entered."""
    try:
        with os.scandir(folder) as it:
            entries = list(it)
    except OSError:
        return
    for e in entries:
        if cancel is not None and cancel.is_set():
            return
        if is_link(e):
            _remove_link(e.path)
        elif e.is_dir(follow_symlinks=False):
            _remove_tree(e.path, cancel)
        else:
            _force(os.remove, e.path)
    _force(os.rmdir, folder)


def remove_permanent(path: str, cancel: threading.Event | None = None) -> None:
    if is_link_path(path):
        _remove_link(path)
    elif os.path.isdir(path):
        _remove_tree(path, cancel)
    else:
        _force(os.remove, path)


def backup_venv_packages(python: str, folder: str, cancel: threading.Event | None = None):
    """Before deleting a venv, saves the list of its packages so it can be recreated."""
    if not os.path.isfile(python):
        return None
    try:
        r = run_python(python, ["-m", "pip", "freeze"], 180, cancel)
    except (OSError, subprocess.SubprocessError, Cancelled):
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
    count: int = 0                                 # really gone (checked afterwards)
    failed: list = field(default_factory=list)     # could not be deleted (in use, no permission)
    skipped: list = field(default_factory=list)    # protected by you
    critical: list = field(default_factory=list)   # protected by the program (drive, Windows, account…)
    errors: list = field(default_factory=list)     # errors from commands, pip, npm
    backups: list = field(default_factory=list)    # saved venv package lists
    handed_over: list = field(default_factory=list)  # (name, launcher) – the launcher finishes it in its own window
    not_removed: list = field(default_factory=list)  # uninstaller finished, but the program is still there
    no_copy: list = field(default_factory=list)      # duplicates left alone: the copy that should stay is gone/changed
    now_needed: list = field(default_factory=list)   # no longer empty / the shortcut works again – left alone
    interrupted: list = field(default_factory=list)  # commands stopped halfway by “Stop”
    left_running: list = field(default_factory=list)  # uninstallers we stopped waiting for
    not_started: int = 0                             # what “Stop” left untouched
    cancelled: bool = False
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
    done: int = 0   # paths dealt with so far and
    total: int = 0  # all of them (for the progress text)


# ── strategies ─────────────────────────────────────────────────────────────────
class DeletionStrategy(ABC):
    """One way of deleting."""

    @abstractmethod
    def run(self, items: list[CleanupItem], ctx: DeletionContext) -> None:
        ...


@dataclass
class Target:
    """One path to delete and the log line it belongs to (many files in a cache folder share the folder's line)."""
    item: CleanupItem
    path: str
    size: int
    log_path: str


class PathStrategy(DeletionStrategy):
    """Template method for modes that delete paths. Works in batches: after each one it checks what is really gone
    and writes the log, so “Stop” (or closing the window) never leaves a deletion without a trace."""
    log_how = DeletionLog.TRWALE
    batch_size = 1

    def run(self, items, ctx):
        queue: list[Target] = []
        for item in items:
            if ctx.cancel.is_set():
                break
            self.before(item, ctx)
            queue += self.allowed(self.targets(item, ctx), ctx)
        if ctx.cancel.is_set():  # stopped while still preparing – nothing has been deleted yet
            ctx.report.not_started += len(queue)
            return
        ctx.done, ctx.total = 0, len(queue)
        waiting = Counter(t.log_path for t in queue)
        gone, left = Counter(), Counter()  # bytes per log line
        failed: set[str] = set()   # log lines with something left
        touched: set[str] = set()  # log lines where anything was tried at all
        while ctx.done < len(queue) and not ctx.cancel.is_set():
            batch = queue[ctx.done:ctx.done + self.batch_size]
            waiting.subtract(t.log_path for t in batch)
            # already gone (e.g. together with its folder) or a duplicate whose other copy disappeared – not ours
            safe = [t for t in batch if os.path.lexists(t.path) and self.copy_stays(t, ctx) and self.unneeded(t, ctx)]
            self.remove([t.path for t in safe], ctx)
            for t in safe:
                touched.add(t.log_path)
                rest = self.left_of(t)
                if rest is None:
                    ctx.report.count += 1
                else:
                    (ctx.report.interrupted if ctx.cancel.is_set() else ctx.report.failed).append(t.path)
                    failed.add(t.log_path)
                gone[t.log_path] += t.size - (rest or 0)
                left[t.log_path] += rest or 0
            finished = dict.fromkeys(t.log_path for t in batch if not waiting[t.log_path])
            self.write_log([p for p in finished if p in touched], gone, left, failed, ctx)
            ctx.done += len(batch)
        # stopped halfway through a folder: log the part that was deleted
        halfway = {p for p, n in waiting.items() if n and p in touched}
        self.write_log(sorted(halfway), gone, left, halfway, ctx)
        ctx.report.not_started += len(queue) - ctx.done

    def allowed(self, targets: list[Target], ctx: DeletionContext) -> list[Target]:
        """The safety policy: what is protected goes to the report and the log, not to the queue."""
        out, protected = [], []
        for t in targets:
            verdict = ctx.policy.verdict(t.path)
            if verdict is None:
                out.append(t)
                continue
            (ctx.report.skipped if verdict == SafetyPolicy.USER_PROTECTED else ctx.report.critical).append(t.path)
            protected.append(t)
        kept_lines = {t.log_path for t in out}
        lines = dict.fromkeys(t.log_path for t in protected if t.log_path not in kept_lines)
        ctx.log.record(self.log_how, [(self.line(p), 0) for p in lines], DeletionLog.CHRONIONE)
        return out

    @staticmethod
    def copy_stays(t: Target, ctx: DeletionContext) -> bool:
        """Duplicates: the copy that is supposed to stay must still be there – checked right before deleting."""
        kept = t.item.meta.get("kept_copies")
        if kept is None or copy_survives(t.path, t.item.size, t.item.meta.get("mtime"), kept,
                                         t.item.meta.get("identical", True), ctx.cancel):
            return True
        if not ctx.cancel.is_set():
            ctx.report.no_copy.append(t.path)
        return False

    @staticmethod
    def unneeded(t: Target, ctx: DeletionContext) -> bool:
        """An empty folder must still be empty, a broken shortcut still broken – also checked right before deleting."""
        if still_unneeded(t.path, t.item.meta.get("only_if")):
            return True
        ctx.report.now_needed.append(t.path)
        return False

    @staticmethod
    def left_of(t: Target) -> int | None:
        """None = gone; otherwise how many bytes are still there (a folder can be deleted in part)."""
        return min(t.size, tree_stats(t.path)[0]) if os.path.lexists(t.path) else None

    # steps overridden in subclasses
    def before(self, item: CleanupItem, ctx: DeletionContext) -> None:
        """Before deleting a venv – save the list of its packages (so it can be recreated)."""
        python = item.meta.get("freeze_python")
        if python and item.paths:
            ctx.progress(_("Zapisuję listę pakietów: {value}").format(value=item.paths[0]))
            saved = backup_venv_packages(python, item.meta.get("project") or os.path.dirname(item.paths[0]), ctx.cancel)
            if saved:
                ctx.report.backups.append(saved)

    def targets(self, item: CleanupItem, ctx: DeletionContext) -> list[Target]:
        """What to delete, each path with its own size (item.size is the total of all of them)."""
        paths = [p for p in item.paths if os.path.lexists(p)]
        if len(item.paths) == 1:
            return [Target(item, p, item.size, p) for p in paths]
        return [Target(item, p, tree_stats(p, ctx.cancel)[0], p) for p in paths]

    @abstractmethod
    def remove(self, paths: list[str], ctx: DeletionContext) -> None:
        ...

    def line(self, path: str) -> str:
        """How the path is written in the log."""
        return path

    def write_log(self, paths, gone, left, failed: set, ctx: DeletionContext) -> None:
        for p in paths:
            if p not in failed:
                status, size = DeletionLog.OK, gone[p]
            elif gone[p]:
                status, size = DeletionLog.CZESCIOWO, gone[p]
            else:
                status = DeletionLog.PRZERWANE if ctx.cancel.is_set() else DeletionLog.NIEUDANE
                size = left[p]
            ctx.log.record(self.log_how, [(self.line(p), size)], status)


class RecycleBinStrategy(PathStrategy):
    """To the Recycle Bin – can be restored after a mistake."""
    log_how = DeletionLog.KOSZ
    batch_size = 100

    def remove(self, paths, ctx):
        if not paths:
            return
        ctypes.windll.ole32.CoInitializeEx(None, 2)
        ctx.progress(_("Przenoszę do Kosza: {i}/{count}").format(i=ctx.done, count=ctx.total))
        send_to_recycle_bin(paths)
        for p in [p for p in paths if os.path.lexists(p)]:  # one locked file can stop a whole batch
            if ctx.cancel.is_set():
                break
            send_to_recycle_bin([p])
        if any(not os.path.lexists(p) for p in paths):
            ctx.report.to_bin = True


class PermanentStrategy(PathStrategy):
    """Permanently (when the Recycle Bin option is off)."""

    def remove(self, paths, ctx):
        for p in paths:
            ctx.progress(_("Usuwam: {n}/{count}   {p}").format(n=ctx.done, count=ctx.total, p=p))
            remove_permanent(p, ctx.cancel)


class ContentsStrategy(PermanentStrategy):
    """Contents of a cache/Temp folder – permanently, only things older than item.min_age days."""

    def before(self, item, ctx):
        pass

    def targets(self, item, ctx):
        out = []
        for folder in item.paths:
            ctx.progress(_("Sprawdzam: {folder}").format(folder=folder))
            out += [Target(item, path, size, folder) for path, size in
                    old_children(folder, item.min_age, ctx.cancel, item.meta.get("only"))]
        return out

    def line(self, path):
        return "zawartość: " + path


def _tail(res: subprocess.CompletedProcess) -> str:
    """The end of what a program printed – enough to see why it failed."""
    return (res.stderr or res.stdout or "").strip()[-300:] or _("kod błędu {code}").format(code=res.returncode)


class CommandStrategy(DeletionStrategy):
    """A command of a program that knows what to remove (conda clean, docker prune, nvm uninstall, DISM…).

    “Stop” cuts off only commands marked meta["stoppable"]; anything else (e.g. DISM changing Windows) is allowed to
    finish, because stopping it halfway could do harm – but no further command is started."""

    def run(self, items, ctx):
        for n, item in enumerate(items):
            if ctx.cancel.is_set():
                ctx.report.not_started += len(items) - n
                break
            line = " ".join(item.command)
            ctx.progress(_("Uruchamiam: {join}").format(join=line))
            drive = os.environ.get("SystemDrive", "C:") + "\\"
            before = disk_free(drive) or 0
            status, error = DeletionLog.OK, ""
            try:
                res = run_command(item.command, 3600, ctx.cancel,
                                  None if item.meta.get("stoppable") else lambda: tell_waiting(item.title, ctx))
                if res.returncode != 0:
                    status, error = DeletionLog.NIEUDANE, _tail(res)
            except Cancelled:
                status = DeletionLog.PRZERWANE
                ctx.report.interrupted.append(item.title)
            except (OSError, subprocess.SubprocessError) as exc:
                status, error = DeletionLog.NIEUDANE, str(exc)
            if error:
                ctx.report.errors.append(f"{item.title}: {error}")
            size = item.size
            if status == DeletionLog.OK:
                ctx.report.count += 1
                if item.estimate:  # “up to 2 GB” is only an upper limit – log what the drive really gained
                    size = min(size, max(0, (disk_free(drive) or 0) - before))
            ctx.log.record(DeletionLog.POLECENIE, [(line, size)], status)


def tell_waiting(name: str, ctx: DeletionContext) -> None:
    ctx.progress(_("Kończę: {name} — tego nie można bezpiecznie uciąć w połowie. Następnych już nie uruchomię.").format(
        name=name))


class PackageStrategy(DeletionStrategy):
    """Template method for package managers: first the list for restoring, then one uninstall per source; what turns
    out to be still installed is taken off the list again."""
    label = ""

    def run(self, items, ctx):
        sources: dict[str, list] = {}
        for item in items:
            sources.setdefault(self.source(item), []).append(item)
        for source, group in sources.items():
            if ctx.cancel.is_set():
                ctx.report.not_started += len(group)
                continue
            specs = {self.name(i): self.spec(i) for i in group}
            removed: set[str] = set()
            try:
                ctx.packages.record(source, list(specs.values()))
                ctx.progress(self.working(len(group)))
                res = self.uninstall(source, list(specs), ctx)
                removed = set(specs) if res.returncode == 0 else self.removed_despite_error(res, list(specs))
                if res.returncode != 0:
                    ctx.report.errors.append(f"{self.label}: {_tail(res)}")
            except (OSError, subprocess.SubprocessError) as exc:
                ctx.report.errors.append(f"{self.label}: {exc}")
            ctx.report.count += len(removed)
            ctx.packages.withdraw(source, [spec for name, spec in specs.items() if name not in removed])

    @abstractmethod
    def source(self, item) -> str: ...

    @abstractmethod
    def name(self, item) -> str: ...

    @abstractmethod
    def spec(self, item) -> str: ...

    @abstractmethod
    def working(self, count: int) -> str: ...

    @abstractmethod
    def uninstall(self, source: str, names: list[str], ctx) -> subprocess.CompletedProcess: ...

    def removed_despite_error(self, _res, _names) -> set[str]:
        return set()


class PipStrategy(PackageStrategy):
    """Uninstalling Python packages, one pip uninstall per interpreter."""
    label = "pip"

    def source(self, item):
        return item.meta["python"]

    def name(self, item):
        return item.meta["pkg"]["name"]

    def spec(self, item):
        return f"{item.meta['pkg']['name']}=={item.meta['pkg']['version']}"

    def working(self, count):
        return _("Odinstalowuję {count} pakietów Pythona…").format(count=count)

    def uninstall(self, source, names, ctx):
        return run_python(source, ["-m", "pip", "uninstall", "-y", *names], 1800, ctx.cancel,
                          lambda: tell_waiting("pip", ctx))

    def removed_despite_error(self, res, names):
        """pip works one by one and says “Successfully uninstalled name-version” after each."""
        done = {re.sub(r"[-_.]+", "-", m).lower()
                for m in re.findall(r"Successfully uninstalled (\S+)-[^-\s]+", res.stdout or "")}
        return {n for n in names if re.sub(r"[-_.]+", "-", n).lower() in done}


class NpmStrategy(PackageStrategy):
    """Uninstalling global npm packages."""
    label = "npm"

    def source(self, item):
        return "npm"

    def name(self, item):
        return item.meta["npm_name"]

    def spec(self, item):
        return f"{item.meta['npm_name']}@{item.meta['version']}"

    def working(self, count):
        return _("Odinstalowuję {count} pakietów npm…").format(count=count)

    def uninstall(self, source, names, ctx):
        return run_command([shutil.which("npm") or "npm", "uninstall", "-g", *names], 1800, ctx.cancel,
                           lambda: tell_waiting("npm", ctx))


class UninstallStrategy(DeletionStrategy):
    """Uninstalling a program with its own uninstaller – it asks for confirmation and cleans up after itself."""
    OK_CODES = (0, 1605, 1641, 3010)  # 1605 = already uninstalled, 1641/3010 = restart required

    def run(self, items, ctx):
        for n, item in enumerate(items):
            if ctx.cancel.is_set():
                ctx.report.not_started += len(items) - n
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
                code = self._run(item.meta["uninstall"], ctx.cancel)
            except (OSError, subprocess.SubprocessError) as exc:
                ctx.report.errors.append(f"{item.name}: {exc}")
                continue
            if code is None:
                ctx.report.left_running.append(item.name)
                continue
            if code not in self.OK_CODES:
                ctx.report.errors.append(_("{name}: deinstalator zakończył się kodem {code}").format(name=item.name, code=code))
                continue
            left = self._left_on_disk(item)
            if left is None:
                ctx.log.record(DeletionLog.ODINSTALOWANO, [(item.name, item.size)])
                ctx.report.count += 1
            else:
                ctx.report.not_removed.append(item.name)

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
    def _run(command: str, cancel: threading.Event) -> int | None:
        """The exit code, or None when we stopped waiting. The uninstaller itself is never killed: half an
        uninstalled program is worse than either – its own window has a Cancel button for that."""
        try:
            proc = subprocess.Popen(command)
        except OSError as exc:
            if getattr(exc, "winerror", None) != 740:  # 740 = the uninstaller requires administrator rights
                raise
            exe, *args = split_command_line(command)
            ps_args = ",".join("'" + a.replace("'", "''") + "'" for a in args) or "' '"
            script = (f"$p = Start-Process -FilePath '{exe}' -ArgumentList {ps_args} -Verb RunAs -Wait -PassThru; "
                      "exit $p.ExitCode")
            proc = subprocess.Popen(["powershell", "-NoProfile", "-Command", script], creationflags=NO_WINDOW)
        deadline = time.monotonic() + 7200
        while not cancel.is_set() and time.monotonic() < deadline:
            try:
                return proc.wait(timeout=0.3)
            except subprocess.TimeoutExpired:
                pass
        return proc.poll()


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
            if by_mode.get(mode) and strategy:
                if cancel.is_set():
                    report.not_started += len(by_mode[mode])
                else:
                    strategy.run(by_mode[mode], ctx)
        report.cancelled = cancel.is_set()
        report.freed = sum(max(0, (disk_free(d) or 0) - (free_before[d] or 0)) for d in drives)
        return report
