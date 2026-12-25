"""The application controller: tabs, background tasks, the shared deletion – without any window code.

It talks to the window only through a Bridge (push a view, ask a question, pick a folder). One “UI thread”
(the dispatcher) runs everything that changes the state, so tabs never need locks: background work hands its
results back with post(), exactly like the old Tk window did with after().
"""
from __future__ import annotations

import ctypes
import os
import queue
import shutil
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable, Protocol

from .. import errorlog, i18n, releases, restore_point, support
from ..config import APP_DIR, APP_NAME, ERROR_LOG, VERSION, launch_args
from ..deletion import DeletionService
from ..i18n import LANGUAGES, _
from ..models import CleanupItem, Mode
from ..settings import SETTINGS
from ..utils.format import human, shorten
from ..utils.proc import Cancelled
from ..utils.scan_cache import SlowMeasure
from ..utils.winapi import is_admin, recycle_bin_info
from .confirm import deletion_question, deletion_report
from .results import ResultStore

MOTION = ("on", "auto", "off")  # animations: always / like Windows / never
SCAN_ALL = ("cache", "dev", "programs", "startup")  # what “Scan everything” scans (all at the same time)
BUSY_TEXT = _("Poczekaj, aż skończy się bieżące zadanie (albo kliknij „Przerwij”).")


class Bridge(Protocol):
    """What the controller needs from a window. ask/inform/pick_* block until the user answers."""

    def push(self, kind: str, data) -> None: ...
    def ask(self, text: str, icon: str = "question", default_no: bool = False) -> bool: ...
    def inform(self, text: str, icon: str = "info") -> None: ...
    def pick_folder(self, title: str, initial: str = "") -> str | None: ...
    def pick_file(self, title: str, filters: tuple = ()) -> str | None: ...
    def save_file(self, title: str, name: str) -> str | None: ...
    def hwnd(self) -> int: ...
    def close(self) -> None: ...


class App:
    def __init__(self, bridge: Bridge, start_scan: bool = True, results: ResultStore | None = None):
        from .tabs import make_tabs  # the tabs import the app module's helpers

        self.bridge = bridge
        self.cancel_event = threading.Event()
        self.deletion = DeletionService()  # the single entry point for deleting (with the safety policy inside)
        self.busy = False
        self.task_title = ""
        self.task_critical = False
        self.recycle = bool(SETTINGS.data.get("recycle", True))
        self.detailed = bool(SETTINGS.data.get("detailed", False))  # “Technical details” – off = simple view
        self.motion = SETTINGS.data.get("motion", "on") if SETTINGS.data.get("motion") in MOTION else "on"
        self.check_updates = bool(SETTINGS.data.get("check_updates", True))
        self.release: releases.Release | None = None  # a newer TidyScope, when there is one
        self._keep_imported = False  # imported settings wait for a restart – closing must not overwrite them
        self.admin = is_admin()
        self.disk_usage = None
        self.disk_text = self.bin_text = ""
        self.status = _("Skróty: Ctrl+F – szukaj na liście, F5 – odśwież, Spacja – zaznacz, Delete – usuń zaznaczone.")
        self._progress = ""
        self._calls: queue.Queue = queue.Queue()
        self._sent: dict[str, object] = {}
        self._state_sent = None
        self._stop = False
        self.tabs = make_tabs(self)
        self.by_key = {t.key: t for t in self.tabs}
        self.current = self.tabs[0].key
        self.results = results  # the lists of the previous scan (None = don't remember them)
        for tab in self.tabs:
            before = results.get(tab.key) if results and getattr(tab, "remembers", False) else None
            if before:
                self._show_previous(tab, *before)
        self._start_scan = start_scan

    @staticmethod
    def _show_previous(tab, when: float, rows: list):
        try:
            tab.show_previous(when, rows)
        except Exception as exc:  # noqa: BLE001 – a damaged file must not stop the program from starting
            errorlog.note(f"showing the previous results of the {tab.key} tab", exc)
            tab.list.clear()

    def remember(self, key: str, rows: list):
        if self.results is not None:  # in the background: the file has a few hundred KB
            threading.Thread(target=self.results.put, args=(key, rows), daemon=True).start()

    # ── the UI thread ──
    def start(self):
        """Runs the dispatcher (the UI thread) in the background; returns at once."""
        threading.Thread(target=self._loop, name="tidyscope-ui", daemon=True).start()
        self.refresh_disk_info()
        self.post(self._settings_notice)
        if self._start_scan:
            self.post(self.scan_all)
            self.look_for_release()

    def stop(self):
        self._stop = True

    def _settings_notice(self):
        """The settings file was damaged (e.g. by a power cut) – never pretend nothing happened."""
        problem, SETTINGS.problem = SETTINGS.problem, None
        if problem == SETTINGS.RESTORED:
            self.bridge.inform(_("Plik ustawień był uszkodzony (np. przez nagłe wyłączenie komputera). Wczytałem jego "
                                 "poprzednią kopię, więc prawie nic nie przepadło.\n\nSprawdź tylko, czy ostatnio "
                                 "dodane rzeczy są w oknie „Chronione…”."), "warning")
        elif problem == SETTINGS.LOST:
            self.bridge.inform(_("Plik ustawień był uszkodzony i nie mam jego kopii, więc zaczynam od ustawień "
                                 "domyślnych.\n\nWAŻNE: lista „Chronione…” jest teraz pusta — dodaj do niej swoje "
                                 "foldery, zanim zaczniesz sprzątać. Usługi wyłączone wcześniej w TidyScope włączysz "
                                 "w Windows (services.msc).\n\nUszkodzony plik zachowałem jako {name}.").format(
                                     name=SETTINGS.damaged.name), "warning")

    def post(self, fn: Callable, *args):
        self._calls.put((fn, args))

    def call_sync(self, fn: Callable, *args, timeout: float = 30):
        """Runs fn on the UI thread and returns its result (for the window's questions, e.g. details)."""
        box: dict = {}
        done = threading.Event()

        def run():
            try:
                box["value"] = fn(*args)
            except Exception as exc:  # noqa: BLE001
                box["error"] = exc
            done.set()

        self.post(run)
        if not done.wait(timeout):
            raise TimeoutError(fn)
        if "error" in box:
            raise box["error"]
        return box.get("value")

    def _loop(self):
        while not self._stop:
            try:
                fn, args = self._calls.get(timeout=0.12)
            except queue.Empty:
                self.flush()
                continue
            try:
                fn(*args)
            except Exception as exc:  # noqa: BLE001
                errorlog.report("the window's action failed", exc)
                self.bridge.inform(self._error_text(exc), "error")
            if self._calls.empty():
                self.flush()

    def flush(self, force: bool = False):
        """Sends the window what changed: the state line and the views of tabs that moved."""
        state = self.state()
        if force or state != self._state_sent:
            self._state_sent = state
            self.bridge.push("state", state)
        for tab in self.tabs:
            sig, shape = tab.signature(), tab.shape()
            sent = self._sent.get(tab.key)
            if not force and sent and sent[0] == sig:
                continue
            self._sent[tab.key] = (sig, shape)
            if not force and sent and sent[1] == shape and tab.list is not None:
                self.bridge.push("checks", {"id": tab.key, **tab.list.checks()})  # a click: a few bytes, not every row
            else:
                self.bridge.push("tab", tab.view())

    # ── what the window shows ──
    def describe(self) -> dict:
        """Everything the window needs once, at start."""
        from .strings import ui_strings

        return {"app": APP_NAME, "lang": i18n.LANG, "languages": LANGUAGES, "strings": ui_strings(),
                "tabs": [{"id": t.key, "title": t.title, "icon": t.icon} for t in self.tabs],
                "current": self.current}

    def state(self) -> dict:
        return {"busy": self.busy, "task": self.task_title, "critical": self.task_critical,
                "status": self._progress if self.busy else self.status, "admin": self.admin,
                "recycle": self.recycle, "detailed": self.detailed, "motion": self.motion,
                "disk": self.disk_text, "bin": self.bin_text,
                "usage": [self.disk_usage.used, self.disk_usage.free, self.disk_usage.total] if self.disk_usage else None,
                "current": self.current, "checkUpdates": self.check_updates, "version": VERSION,
                "release": _("Nowa wersja: {version}").format(version=self.release.version) if self.release else ""}

    # ── a newer version, the report, a copy of the settings ──
    def look_for_release(self):
        if not self.check_updates:
            return

        def work():
            found = releases.newer_release()
            if found:
                self.post(self._release_found, found)

        threading.Thread(target=work, daemon=True).start()

    def _release_found(self, release):
        self.release = release

    def open_release(self):
        if self.release and self.bridge.ask(_(
                "Jest nowa wersja TidyScope: {version} (masz {current}).\n\nOtworzyć jej stronę w przeglądarce? Tam "
                "przeczytasz, co się zmieniło, i pobierzesz nowy plik. TidyScope niczego nie pobiera sam.").format(
                    version=self.release.version, current=VERSION)):
            os.startfile(self.release.url)

    def report_text(self) -> str:
        return support.build_report(self.admin, i18n.LANG)

    def export_settings(self):
        path = self.bridge.save_file(_("Zapisz kopię ustawień"), "TidyScope-ustawienia.json")
        if not path:
            return
        for tab in self.tabs:
            tab.save_state()
        try:
            SETTINGS.export_to(path)
        except OSError as exc:
            self.bridge.inform(_("Nie udało się zapisać kopii ustawień:\n{exc}").format(exc=exc), "error")
            return
        self.set_status(_("Zapisano kopię ustawień: {path}").format(path=path))

    def import_settings(self):
        path = self.bridge.pick_file(_("Wczytaj kopię ustawień"), ("JSON (*.json)",))
        if not path:
            return
        try:
            added = SETTINGS.import_from(path)
        except ValueError:
            self.bridge.inform(_("To nie jest kopia ustawień TidyScope."), "error")
            return
        self._keep_imported = True
        self.recycle = bool(SETTINGS.data.get("recycle", True))
        self.detailed = bool(SETTINGS.data.get("detailed", False))
        self.check_updates = bool(SETTINGS.data.get("check_updates", True))
        self.motion = SETTINGS.data.get("motion") if SETTINGS.data.get("motion") in MOTION else "on"
        self.refresh_protection()
        for tab in self.tabs:
            tab.touch()
        text = _("Wczytano ustawienia. Nowych pozycji na liście „Chronione…”: {added}. Usuwanie do Kosza: {recycle}.").format(
            added=added, recycle=_("włączone") if self.recycle else _("WYŁĄCZONE — pliki będą usuwane na zawsze"))
        if self.busy:
            self.bridge.inform(text + "\n\n" + _("Foldery, filtry i język zadziałają po ponownym uruchomieniu programu."))
        elif self.bridge.ask(text + "\n\n" + _("Foldery, filtry i język zadziałają po ponownym uruchomieniu programu. "
                                               "Uruchomić go teraz ponownie?")):
            self.restart()

    # ── settings the window changes ──
    def set_option(self, name: str, value):
        if name == "recycle":
            self.recycle = bool(value)
            SETTINGS.data["recycle"] = self.recycle
        elif name == "detailed":
            self.detailed = bool(value)
            SETTINGS.data["detailed"] = self.detailed
            for t in self.tabs:
                t.touch()
        elif name == "check_updates":
            self.check_updates = bool(value)
            SETTINGS.data["check_updates"] = self.check_updates
            self.release = self.release if self.check_updates else None
            self.look_for_release()
        elif name == "motion" and value in MOTION:
            self.motion = value
            SETTINGS.data["motion"] = value
        SETTINGS.save()

    def select_tab(self, key: str):
        if key not in self.by_key:
            return
        self.current = key
        tab = self.by_key[key]
        tab.on_show()

    def set_language(self, code: str):
        if code not in LANGUAGES or code == i18n.LANG:
            return
        SETTINGS.data["language"] = code
        SETTINGS.save()
        # bilingual: someone who accidentally has the program in a foreign language will understand this question too
        if self.busy:
            self.bridge.inform("Język zmieni się przy następnym uruchomieniu programu.\n\n"
                               "The language will change the next time you start the program.")
        elif self.bridge.ask("Język zmieni się po ponownym uruchomieniu. Uruchomić program teraz?\n\n"
                             "The language will change after a restart. Restart now?"):
            self.restart()

    def save_settings(self):
        SETTINGS.data["recycle"] = self.recycle
        for tab in () if self._keep_imported else self.tabs:
            tab.save_state()
        SETTINGS.save()

    def restart(self):
        """Restarts the program. The new window waits until this one closes (single instance)."""
        self.save_settings()
        subprocess.Popen(launch_args("--restart"), cwd=str(APP_DIR))
        self.bridge.close()

    def relaunch_as_admin(self):
        exe, *params = launch_args("--restart")  # the new window will wait until this one closes
        self.save_settings()
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, subprocess.list2cmdline(params), str(APP_DIR), 1)
        if rc > 32:
            self.bridge.close()
        else:
            self.bridge.inform(_("Nie uruchomiono jako administrator (anulowano albo brak uprawnień)."))

    def close_question(self) -> str | None:
        """None = close; otherwise the question to ask before closing (a deletion is running)."""
        if self.busy and self.task_critical:
            return _("Trwa: {task_title}\n\nZamknąć mimo to? Zadanie zostanie przerwane (nic się nie zepsuje — "
                     "najwyżej część rzeczy nie zostanie usunięta).").format(task_title=self.task_title)
        return None

    def on_close(self):
        self.cancel_event.set()
        SlowMeasure.stop_all()
        # Closing must always work – an error while saving settings must not keep the program open.
        try:
            self.save_settings()
        except Exception as exc:  # noqa: BLE001
            errorlog.report("closing the window", exc)
        self.stop()

    # ── protected ──
    def protect_rows(self, rows):
        added = []
        for r in rows:
            if r.get("pkg"):
                name = r["pkg"]["name"]
                if name not in SETTINGS.data["protected_packages"]:
                    SETTINGS.data["protected_packages"].append(name)
                    added.append(name)
            elif r.get("paths") and len(r["paths"]) <= 20:
                for p in r["paths"]:
                    if p not in SETTINGS.data["protected_paths"]:
                        SETTINGS.data["protected_paths"].append(p)
                        added.append(p)
        if not added:
            self.bridge.inform(_("Nie dodano nic nowego. (Zbiorczych pozycji, np. wszystkich __pycache__, nie da się "
                                 "chronić — dodaj konkretny folder w oknie „Chronione…”)."))
            return
        SETTINGS.save()
        self.refresh_protection()
        self.set_status(_("Dodano do chronionych: {text}").format(text=shorten(', '.join(added), 120)))

    def protected_lists(self) -> dict:
        return {"paths": list(SETTINGS.data["protected_paths"]), "packages": list(SETTINGS.data["protected_packages"])}

    def change_protected(self, key: str, op: str, value: str = ""):
        """The “Protected…” dialog: add a folder/file/package or remove one from the list."""
        lst = SETTINGS.data["protected_paths" if key == "paths" else "protected_packages"]
        if op == "add_folder":
            value = self.bridge.pick_folder(_("Folder, którego nigdy nie usuwać")) or ""
        elif op == "add_file":
            value = self.bridge.pick_file(_("Plik, którego nigdy nie usuwać")) or ""
        value = os.path.normpath(value) if value and key == "paths" else (value or "").strip()
        if op.startswith("add") and value and value not in lst:
            lst.append(value)
        elif op == "remove" and value in lst:
            lst.remove(value)
        SETTINGS.save()
        self.refresh_protection()
        return self.protected_lists()

    def refresh_protection(self):
        for tab in self.tabs:
            if tab.list is not None:
                tab.list.refresh_protection()

    # ── background tasks (so the window doesn't freeze) ──
    def progress(self, text: str):
        self._progress = shorten(text)

    def set_status(self, text: str):
        self.status = text

    def with_restore_point(self, reason: str, then):
        """Offers a System Restore point before a big change (admin only), then calls `then`."""
        if not self.admin:
            then()
            return
        if not self.bridge.ask(_("Utworzyć najpierw punkt przywracania systemu przed: {reason}?\n\n"
                                 "Zalecane — jeśli coś pójdzie nie tak, przywrócisz Windows do stanu sprzed "
                                 "zmian (Panel sterowania → Odzyskiwanie). Zajmuje to zwykle do minuty."
                                 ).format(reason=reason)):
            then()
            return

        def done(result):
            ok, message = result
            self.set_status(message)
            if ok or self.bridge.ask(_("{message}\n\nKontynuować bez punktu przywracania?").format(message=message),
                                     icon="warning", default_no=True):
                then()

        self.run_task(_("Tworzę punkt przywracania systemu…"), restore_point.create, done)

    def run_task(self, title: str, work, done, critical=False, failed=None):
        """critical=True: deleting/uninstalling – when the window is closed, the program asks whether to stop.
        failed(exc): called after an unexpected error (which is also shown and written to the error file)."""
        if self.busy:
            self.bridge.inform(BUSY_TEXT)
            return
        self.busy = True
        self.task_title = title
        self.task_critical = critical
        self.cancel_event.clear()
        self._progress = title
        errors_before = errorlog.count()

        def runner():
            try:
                result = work()
            except Cancelled as exc:  # stopped before there was anything to show
                self.post(self._task_finished)
                if failed is not None:
                    self.post(failed, exc)
            except Exception as exc:  # noqa: BLE001
                errorlog.report(f"background task: {title}", exc)
                self.post(self._task_finished)
                if failed is not None:
                    self.post(failed, exc)
                self.post(self._task_failed, exc)
            else:
                self.post(self._task_finished)
                self.post(done, result)
                self.post(self._note_errors, errors_before)

        threading.Thread(target=runner, daemon=True).start()

    def _task_finished(self):
        self.busy = False
        self.status = _("Przerwano — pokazuję to, co zdążyłem znaleźć.") if self.cancel_event.is_set() else _("Gotowe.")
        self.by_key["summary"].touch()

    def _note_errors(self, before: int):
        """Something was skipped because of an error – the result is shown, but not silently."""
        if errorlog.count() > before:
            self.status += "  " + _("Części miejsc nie udało się sprawdzić — szczegóły w pliku {name}.").format(
                name=ERROR_LOG.name)

    @staticmethod
    def _error_text(exc) -> str:
        return _("Wystąpił błąd:\n\n{exc}").format(exc=f"{type(exc).__name__}: {exc}") + "\n\n" + _(
            "Szczegóły zapisałem w pliku {name} (obok ustawień programu).").format(name=ERROR_LOG.name)

    def _task_failed(self, exc):
        self.status = _("Wystąpił błąd.")
        self.bridge.inform(self._error_text(exc), "error")

    def cancel(self):
        """“Stop”. Called straight from the window's thread, so it works also while the UI thread is busy."""
        if self.busy and not self.cancel_event.is_set():
            self._progress = _("Przerywam…")  # first the text: the task may answer the event with its own
            self.cancel_event.set()

    def scan_all(self):
        """“Scan everything”: the tabs in SCAN_ALL scan at the same time (Composite: one task made of several
        scans); each tab shows its results the moment its own scan is ready."""
        if self.busy:
            self.bridge.inform(BUSY_TEXT)
            return
        jobs = []
        for key in SCAN_ALL:
            tab = self.by_key[key]
            params = tab.scan_params()
            if params is not None:
                tab.before_scan()
                jobs.append((tab, params))
        cancel, progress = self.cancel_event, self.progress

        def work():
            with ThreadPoolExecutor(max_workers=len(jobs) or 1) as pool:
                broken = []
                running = {pool.submit(tab.scan, params, cancel, progress): tab for tab, params in jobs}
                for job in as_completed(running):
                    tab = running[job]
                    try:
                        result = job.result()
                    except Cancelled as exc:
                        self.post(tab.scan_failed, exc)
                        continue
                    except Exception as exc:  # noqa: BLE001 – one tab failing must not hide the others' results
                        errorlog.report(f"“Scan everything”: the {tab.key} tab", exc)
                        self.post(tab.scan_failed, exc)
                        broken.append(tab.title)
                        continue
                    self.post(tab.finish_scan, result)
            return broken

        def done(broken):
            if broken:
                self.bridge.inform(_("Nie udało się sprawdzić: {names}.\n\nPozostałe zakładki są gotowe. Szczegóły "
                                     "błędu zapisałem w pliku {name}.").format(names=", ".join(broken),
                                                                              name=ERROR_LOG.name), "error")

        self.run_task(_("Skanuję wszystko naraz…"), work, done)
        self.by_key["summary"].touch()

    # ── drive and Recycle Bin ──
    def refresh_disk_info(self):
        def work():
            drive = os.environ.get("SystemDrive", "C:") + "\\"
            try:
                du = shutil.disk_usage(drive)
                disk = _("Dysk {value} — wolne {size} z {size2}").format(value=drive[:2], size=human(du.free),
                                                                        size2=human(du.total))
            except OSError:
                du, disk = None, ""
            info = recycle_bin_info()
            in_bin = _("W Koszu: {size}").format(size=human(info[0])) if info else ""
            self.post(self._disk_info, du, disk, in_bin)

        threading.Thread(target=work, daemon=True).start()

    def _disk_info(self, du, disk, in_bin):
        self.disk_usage, self.disk_text, self.bin_text = du, disk, in_bin
        self.by_key["summary"].touch()

    def empty_bin(self):
        info = recycle_bin_info()
        if info and info[1] == 0:
            self.bridge.inform(_("Kosz jest pusty."))
            return
        ctypes.windll.shell32.SHEmptyRecycleBinW(self.bridge.hwnd() or None, None, 0)  # Windows asks itself
        self.refresh_disk_info()

    # ── shared deletion ──
    def delete_rows(self, rows: list[dict], after, hidden: int = 0):
        if self.busy:  # check first, before asking for consent
            self.bridge.inform(BUSY_TEXT)
            return
        rows = [r for r in rows if r.get("mode") != "info" and not r.get("stale") and
                (r.get("paths") or r.get("mode") in Mode.WITHOUT_PATHS)]
        if not rows:
            self.bridge.inform(_("Najpierw zaznacz, co chcesz usunąć (kliknij w kwadracik przy pozycji)."))
            return
        msg, big_change = deletion_question(rows, self.recycle, self.admin, hidden)
        to_bin = self.recycle
        if not self.bridge.ask(msg, icon="warning", default_no=True):
            return

        def done(res):
            self.refresh_disk_info()
            text = deletion_report(res)
            self.set_status(text.split("\n")[0])
            self.bridge.inform(text, "done")
            after(res)

        def start():
            SlowMeasure.stop_all()  # e.g. DISM must not analyse and clean at the same time
            self.run_task(_("Usuwam…"), lambda: self.deletion.delete(
                [CleanupItem.from_row(r) for r in rows], to_bin, self.cancel_event, self.progress), done, critical=True)

        if big_change:
            self.with_restore_point(_("odinstalowaniem programów albo sprzątaniem Windows"), start)
        else:
            start()
