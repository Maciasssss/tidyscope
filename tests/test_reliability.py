"""Things that must hold when something goes wrong: a crash while saving, a failed command, “Stop”, an odd path."""
from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import threading
import time
import unittest
from unittest import mock

from tests.helpers import FakeSettings, TempDirTest
from tests.test_gui import FakeBridge, make_app, safe_settings
from tidyscope import deletion, errorlog, safety
from tidyscope.config import HOME, LOCAL
from tidyscope.deletion import DeletionService
from tidyscope.history import DeletionLog, PackageLog
from tidyscope.models import CleanupItem, Mode
from tidyscope.safety import SafetyPolicy, copy_survives, is_critical_path
from tidyscope.scanners.programs import parse_program, program_item
from tidyscope.settings import Settings
from tidyscope.utils import safe_file
from tidyscope.utils.proc import Cancelled, run_command

PY = sys.executable


def setUpModule():
    logging.getLogger("tidyscope").addHandler(logging.NullHandler())  # expected errors: no tracebacks in the output
    logging.getLogger("tidyscope").propagate = False


def junction(link, target):
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)


class SettingsSafetyTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.path = self.tmp / "ustawienia.json"
        s = Settings(self.path)
        s.data["protected_paths"] = ["C:/wazne"]
        s.data["services_off"] = {"svc": "auto"}
        self.assertTrue(s.save())
        s.save()  # the second save makes the backup copy

    def test_damaged_file_is_restored_from_the_copy(self):
        whole = self.path.read_text(encoding="utf-8")
        self.path.write_text(whole[:len(whole) // 2], encoding="utf-8")
        s = Settings(self.path)
        self.assertEqual((s.problem, s.data["protected_paths"]), (Settings.RESTORED, ["C:/wazne"]))
        self.assertEqual(s.data["services_off"], {"svc": "auto"})
        s.save()  # the damaged file must not overwrite the good copy
        self.assertEqual(json.loads(s.backup.read_text(encoding="utf-8"))["protected_paths"], ["C:/wazne"])
        self.assertIsNone(Settings(self.path).problem)

    def test_without_a_copy_the_user_is_told(self):
        s = Settings(self.path)
        s.backup.unlink()
        self.path.write_text("{", encoding="utf-8")
        s = Settings(self.path)
        self.assertEqual(s.problem, Settings.LOST)
        self.assertEqual(s.damaged.read_text(encoding="utf-8"), "{")  # kept, not thrown away

    def test_first_start_is_not_a_problem(self):
        self.assertIsNone(Settings(self.tmp / "nowe.json").problem)

    def test_interrupted_save_leaves_the_old_file(self):
        before = self.path.read_text(encoding="utf-8")
        s = Settings(self.path)
        s.data["protected_paths"] = []
        with mock.patch.object(safe_file.os, "replace", side_effect=OSError("power cut")):
            self.assertFalse(s.save())
        self.assertEqual(self.path.read_text(encoding="utf-8"), before)

    def test_saving_from_many_threads(self):
        s = Settings(self.path)

        def work(n):
            for i in range(10):
                s.data[f"k{n}_{i}"] = i
                s.save()
        threads = [threading.Thread(target=work, args=(n,)) for n in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(sum(k.startswith("k") for k in json.loads(self.path.read_text(encoding="utf-8"))), 40)


class DeletionTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.log = DeletionLog(self.tmp / "dziennik.txt")
        self.packages = PackageLog(self.tmp / "pakiety.txt")
        self.service = DeletionService(SafetyPolicy(FakeSettings()), self.log, self.packages)

    def delete(self, *items):
        return self.service.delete(list(items), False, self.cancel, self.progress)

    def command(self, code, **kw):
        return CleanupItem("polecenie", mode=Mode.COMMAND, command=[PY, "-c", code], size=5 << 30, **kw)


class LogTest(DeletionTest):
    def test_total_equals_what_was_deleted(self):
        paths = [os.path.dirname(self.write(f"f{i}/a.bin", b"x" * 200_000)) for i in range(5)]
        self.delete(CleanupItem("five", paths, mode=Mode.WHOLE, size=1_000_000))
        self.assertAlmostEqual(self.log.totals()["permanent"], 1_000_000, delta=5_000)  # not 5 × the whole item

    def test_locked_file_in_a_cache_is_not_logged_as_deleted(self):
        locked = self.write("cache/zajety.bin", b"x" * 100_000)
        self.write("cache/wolny.bin", b"x" * 50_000)
        with open(locked, "rb"):
            report = self.delete(CleanupItem("cache", [self.tmp / "cache"], mode=Mode.CONTENTS, size=150_000))
        self.assertEqual((report.failed, report.count), ([locked], 1))
        entry = self.log.entries()[0]
        self.assertEqual(entry.status, DeletionLog.CZESCIOWO)
        self.assertAlmostEqual(self.log.totals()["permanent"], 50_000, delta=1_000)
        with open(locked, "rb"):
            self.delete(CleanupItem("cache", [self.tmp / "cache"], mode=Mode.CONTENTS, size=100_000))
        self.assertEqual(self.log.entries()[1].status, DeletionLog.NIEUDANE)

    def test_failed_command_is_logged_as_failed(self):
        report = self.delete(self.command("import sys; sys.exit(3)"), self.command("pass"))
        self.assertEqual((report.count, len(report.errors)), (1, 1))
        self.assertEqual([e.status for e in self.log.entries()], [DeletionLog.NIEUDANE, DeletionLog.OK])
        self.assertAlmostEqual(self.log.totals()["permanent"], 5 << 30, delta=1 << 26)

    def test_estimate_is_not_counted_as_freed(self):
        with mock.patch.object(deletion, "disk_free", return_value=10 ** 12):  # the drive gained nothing
            self.delete(self.command("pass", estimate=True))
        self.assertEqual(self.log.totals()["permanent"], 0)

    def test_history_texts(self):
        tab = make_app(FakeBridge()).by_key["history"]
        row = {"when": "2026-12-25 10:00", "size": 1, "path": "x.exe a"}
        states = {tab._file_row({**row, "how": how, "status": status}, {})[1][2] for how, status in (
            ("POLECENIE", "ok"), ("POLECENIE", "NIEUDANE"), ("POLECENIE", "PRZERWANE"), ("TRWALE", "CZĘŚCIOWO"),
            ("TRWALE", "NIEUDANE"), ("TRWALE", "PRZERWANE"))}
        self.assertEqual(len(states), 6)  # each one says something different

    def test_packages_still_installed_leave_the_restore_list(self):
        self.packages.record("npm", ["old@1"])
        items = [CleanupItem(n, mode=Mode.PIP, meta={"python": "py", "pkg": {"name": n, "version": "1.0"}})
                 for n in ("my_pkg", "other")]
        res = subprocess.CompletedProcess([], 1, "Successfully uninstalled my-pkg-1.0\n", "ERROR: no permission")
        with mock.patch.object(deletion, "run_python", return_value=res):
            report = self.delete(*items)
        self.assertEqual((report.count, len(report.errors)), (1, 1))
        self.assertEqual([p.spec for p in self.packages.entries()], ["old@1", "my_pkg==1.0"])


class RemoveTest(DeletionTest):
    def test_link_inside_a_folder_never_deletes_its_target(self):
        keep = self.write("prawdziwy/wazne.txt")
        self.write("smieci/podfolder/a.txt")
        junction(self.tmp / "smieci" / "podfolder" / "link", self.tmp / "prawdziwy")
        self.delete(CleanupItem("x", [self.tmp / "smieci"], mode=Mode.WHOLE))
        self.assertFalse((self.tmp / "smieci").exists())
        self.assertTrue(os.path.exists(keep))

    def test_read_only_files_are_deleted(self):
        path = self.write("ro/a.txt")
        os.chmod(path, 0o444)
        self.delete(CleanupItem("x", [self.tmp / "ro"], mode=Mode.WHOLE))
        self.assertFalse((self.tmp / "ro").exists())


class DuplicateGuardTest(DeletionTest):
    def setUp(self):
        super().setUp()
        self.copy, self.kept = self.write("a/kopia.txt", b"tresc"), self.write("b/oryginal.txt", b"tresc")

    def item(self, kept=None):
        st, other = os.stat(self.copy), os.stat(self.kept)
        return CleanupItem("kopia", [self.copy], mode=Mode.WHOLE, size=st.st_size, meta={
            "mtime": st.st_mtime, "identical": True, "kept_copies": kept or [(self.kept, other.st_size, other.st_mtime)]})

    def test_deleted_when_the_original_is_there(self):
        self.assertEqual(self.delete(self.item()).count, 1)
        self.assertFalse(os.path.exists(self.copy))

    def test_left_alone_when_the_original_disappeared(self):
        item = self.item()
        os.remove(self.kept)
        report = self.delete(item)
        self.assertEqual((report.count, report.no_copy), (0, [self.copy]))
        self.assertTrue(os.path.exists(self.copy))
        self.assertEqual(self.log.entries(), [])

    def test_left_alone_when_the_original_or_the_copy_changed(self):
        item = self.item()
        self.write("b/oryginal.txt", b"innaa")
        os.utime(self.kept, (5, 5))
        self.assertEqual(self.delete(item).no_copy, [self.copy])
        self.write("b/oryginal.txt", b"tresc")
        self.write("a/kopia.txt", b"moje!")  # edited after the scan
        os.utime(self.copy, (5, 5))
        self.assertEqual(self.delete(item).no_copy, [self.copy])

    def test_touched_but_identical_is_compared_again(self):
        item = self.item()
        os.utime(self.kept, (1, 1))
        self.assertEqual(self.delete(item).count, 1)

    def test_the_same_file_through_a_junction_is_not_a_copy(self):
        junction(self.tmp / "skrot", self.tmp / "a")
        same = str(self.tmp / "skrot" / "kopia.txt")
        st = os.stat(self.copy)
        self.assertFalse(copy_survives(self.copy, st.st_size, st.st_mtime, [(same, st.st_size, st.st_mtime)]))

    def test_the_tab_passes_the_copies_that_stay(self):
        tab = make_app(FakeBridge()).by_key["dups"]
        tab.show((tab.IDENTICAL, [(5, [(self.copy, 1.0), (self.kept, 2.0)])]))
        rows = {tab.list.rows[i]["paths"][0]: i for i in tab.list.all_iids() if tab.list.rows[i].get("paths")}
        tab.list.set_checked(rows[self.copy], True)
        row, = tab.rows_to_delete()
        self.assertEqual((row["paths"], row["kept_copies"], row["identical"]), ([self.copy], [(self.kept, 5, 2.0)], True))


class NeverDeleteTest(TempDirTest):
    def test_gaps_are_closed(self):
        drive = os.environ.get("SystemDrive", "C:")
        for path in (r"\Users\Public", r"\Users\Public\Documents", r"\Users\Default\NTUSER.DAT", r"\Users\InneKonto",
                     r"\$Recycle.Bin\S-1-5", r"\System Volume Information\x", r"\Recovery\WindowsRE", r"\Boot\BCD",
                     r"\EFI\Microsoft", r"\bootmgr", r"\hiberfil.sys", r"\Program Files\Common Files",
                     r"\Program Files\WindowsApps\Paczka", r"\ProgramData\Microsoft"):
            with self.subTest(path=path):
                self.assertTrue(is_critical_path(drive + path))
        for path in (HOME / "OneDrive" / "Documents", HOME / "OneDrive" / "Pulpit", LOCAL / "Microsoft",
                     HOME / "Saved Games", "\\\\?\\" + str(HOME), "\\\\?\\" + drive + r"\Windows"):
            with self.subTest(path=path):
                self.assertTrue(is_critical_path(str(path)))

    def test_moved_folders(self):
        with mock.patch.object(safety, "known_folders", return_value=[str(self.tmp / "Dokumenty na D")]):
            safety._critical_paths.cache_clear()
            try:
                self.assertTrue(is_critical_path(str(self.tmp / "Dokumenty na D")))
                self.assertFalse(is_critical_path(str(self.tmp / "Dokumenty na D" / "plik.txt")))
                self.assertTrue(is_critical_path(str(self.tmp)))  # contains it
            finally:
                safety._critical_paths.cache_clear()
        self.assertFalse(is_critical_path(str(self.tmp)))

    def test_through_a_junction(self):
        link = self.tmp / "skrot"
        junction(link, os.path.join(os.environ["WINDIR"], "System32"))
        self.assertTrue(is_critical_path(str(link / "drivers")))
        self.assertFalse(is_critical_path(str(link)))  # deleting the link itself doesn't touch Windows

    def test_protected_list_works_through_a_junction(self):
        keep = self.write("wazne/a.txt")
        junction(self.tmp / "skrot", self.tmp / "wazne")
        policy = SafetyPolicy(FakeSettings([os.path.dirname(keep)]))
        self.assertEqual(policy.verdict(str(self.tmp / "skrot" / "a.txt")), SafetyPolicy.USER_PROTECTED)


class UninstallerTest(unittest.TestCase):
    ENTRY = {"DisplayName": "App", "UninstallString": r'"C:\App\unins000.exe"',
             "QuietUninstallString": r'"C:\App\unins000.exe" /SILENT'}

    def test_the_asking_uninstaller_is_preferred(self):
        p = parse_program(self.ENTRY)
        self.assertEqual((p.uninstall, p.silent), (r'"C:\App\unins000.exe"', False))

    def test_silent_only_is_said_plainly(self):
        from tidyscope.gui.confirm import deletion_question
        for entry in ({**self.ENTRY, "UninstallString": ""}, {"DisplayName": "App", "UninstallString": "u.exe /S"}):
            p = parse_program(entry)
            self.assertTrue(p.silent)
            item = program_item(p, 1, (0, ""))
            self.assertIn("nie pyta", item.effect)
            self.assertIn("nie pytają o nic", deletion_question([item.to_row()], True, False)[0])


class StopTest(DeletionTest):
    SLEEP = [PY, "-c", "import time; time.sleep(30)"]

    def stop_soon(self, delay=0.6):
        threading.Timer(delay, self.cancel.set).start()

    def test_program_is_stopped_at_once(self):
        self.stop_soon()
        t = time.monotonic()
        with self.assertRaises(Cancelled):
            run_command(self.SLEEP, 60, self.cancel)
        self.assertLess(time.monotonic() - t, 10)

    def test_what_must_not_be_cut_off_finishes(self):
        self.stop_soon(0.1)
        told = []
        res = run_command([PY, "-c", "import time; time.sleep(1); print('koniec')"], 60, self.cancel, lambda: told.append(1))
        self.assertEqual((res.stdout.strip(), told), ("koniec", [1]))

    def test_timeout(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            run_command(self.SLEEP, 0.5)

    def test_stoppable_command(self):
        self.stop_soon()
        stoppable = CleanupItem("docker", mode=Mode.COMMAND, command=self.SLEEP, size=1 << 30, meta={"stoppable": True})
        report = self.delete(stoppable, self.command("pass"))
        self.assertEqual((report.count, report.interrupted, report.not_started), (0, ["docker"], 1))
        self.assertTrue(report.cancelled)
        self.assertEqual([e.status for e in self.log.entries()], [DeletionLog.PRZERWANE])
        self.assertEqual(self.log.totals()["permanent"], 0)
        from tidyscope.gui.confirm import deletion_report
        self.assertIn("Przerwano", deletion_report(report))

    def test_uninstaller_is_left_running(self):
        self.stop_soon()
        proc = []
        real = subprocess.Popen

        def popen(*a, **kw):
            proc.append(real(*a, **kw))
            return proc[-1]
        with mock.patch.object(deletion.subprocess, "Popen", popen):
            report = self.delete(CleanupItem("App", mode=Mode.UNINSTALL, size=5,
                                             meta={"uninstall": subprocess.list2cmdline(self.SLEEP)}))
        try:
            self.assertIsNone(proc[0].poll())
            self.assertEqual((report.left_running, report.count, self.log.entries()), (["App"], 0, []))
        finally:
            proc[0].kill()
            proc[0].wait()

    def test_stopping_between_files(self):
        paths = [self.write(f"p{i}.txt", b"x" * 1000) for i in range(6)]
        real = deletion.remove_permanent

        def remove(path, cancel=None):
            real(path, cancel)
            if path == paths[1]:
                self.cancel.set()
        with mock.patch.object(deletion, "remove_permanent", remove):
            report = self.delete(CleanupItem("x", paths, mode=Mode.WHOLE, size=6000))
        self.assertEqual((report.count, report.not_started, report.failed), (2, 4, []))
        self.assertEqual(len(self.log.entries()), 2)  # only what was really deleted


class WindowTest(unittest.TestCase):
    """The controller with a fake window: an incomplete or failed scan never looks like a clean computer."""

    def setUp(self):
        self.patch = safe_settings()
        self.patch.start()
        self.bridge = FakeBridge()
        self.app = make_app(self.bridge)
        with mock.patch.object(self.app, "refresh_disk_info"):
            self.app.start()

    def tearDown(self):
        self.app.stop()
        self.patch.stop()

    def wait_idle(self):
        end = time.monotonic() + 10
        while time.monotonic() < end:
            if not self.app.call_sync(lambda: self.app.busy):
                self.app.call_sync(lambda: None)
                return
            time.sleep(0.02)
        self.fail("still busy")

    def scan(self, key, scan):
        tab = self.app.by_key[key]
        with mock.patch.object(tab, "scan_params", return_value={}), mock.patch.object(tab, "scan", scan):
            self.app.call_sync(tab.refresh)
            self.wait_idle()
        return tab

    def test_stopped_search_does_not_say_all_clean(self):
        def scan(_p, _cancel, _progress):
            self.app.cancel()
            return self.app.by_key["dups"].IDENTICAL, []
        tab = self.scan("dups", scan)
        self.assertNotIn("porządek", tab.list.empty_text)
        self.assertIn("Przerwano", tab.list.empty_text)
        self.assertIn("Przerwano", self.app.status)
        tab = self.scan("dups", lambda *_a: (tab.IDENTICAL, []))  # a full scan says it again
        self.assertIn("porządek", tab.list.empty_text)

    def test_stopped_before_any_result(self):
        def scan(_p, _cancel, _progress):
            self.app.cancel()
            raise Cancelled("cancelled")
        for key in ("updates", "space"):
            tab = self.scan(key, scan)
            self.assertIn("Przerwano", tab.empty if key == "space" else tab.list.empty_text)
        self.assertEqual(self.bridge.messages, [])  # stopping is not an error
        with mock.patch.object(self.app.by_key["updates"], "refresh") as refresh:
            self.app.call_sync(self.app.select_tab, "updates")
            refresh.assert_not_called()  # the user stopped it – coming back doesn't start it again

    def test_stopped_scan_is_not_remembered(self):
        tab = self.app.by_key["cache"]
        with mock.patch.object(self.app.by_key["summary"], "_save_cache") as save:
            def scan(_p, _cancel, _progress):
                self.app.cancel()
                return []
            self.scan("cache", scan)
            save.reset_mock()
            self.app.call_sync(self.app.by_key["summary"].extra_view)
            self.assertTrue(tab.partial)
            save.assert_not_called()

    def test_failing_tab_is_shown(self):
        from tidyscope.gui.app import SCAN_ALL
        patches = []
        for key in SCAN_ALL:
            tab = self.app.by_key[key]
            scan = mock.Mock(side_effect=ValueError("bum")) if key == "startup" else mock.Mock(side_effect=Cancelled())
            patches += [mock.patch.object(tab, "scan_params", return_value={}), mock.patch.object(tab, "scan", scan)]
        for p in patches:
            p.start()
        try:
            before = errorlog.count()
            self.app.call_sync(self.app.scan_all)
            self.wait_idle()
        finally:
            for p in patches:
                p.stop()
        self.assertEqual(errorlog.count(), before + 1)
        self.assertEqual(len(self.bridge.messages), 1)
        self.assertIn("Autostart", self.bridge.messages[0][1])
        self.assertIn("bledy.log", self.app.by_key["startup"].list.empty_text)

    def test_skipped_source_is_mentioned(self):
        def scan(*_a):
            errorlog.report("one source", ValueError("x"))
            return []
        self.scan("cache", scan)
        self.assertIn("bledy.log", self.app.status)

    def test_damaged_settings_notice(self):
        from tidyscope.gui import app as app_module
        fake = mock.Mock(problem="lost", LOST="lost", RESTORED="restored")
        fake.damaged.name = "ustawienia.uszkodzone.json"
        with mock.patch.object(app_module, "SETTINGS", fake):
            self.app.call_sync(self.app._settings_notice)
            self.app.call_sync(self.app._settings_notice)
        self.assertEqual(len(self.bridge.messages), 1)  # said once
        self.assertIn("Chronione", self.bridge.messages[0][1])


class ErrorFileTest(TempDirTest):
    def test_error_file(self):
        path = self.tmp / "bledy.log"
        logger = logging.getLogger("tidyscope")
        before = list(logger.handlers)
        with mock.patch.object(sys, "excepthook"), mock.patch.object(threading, "excepthook"), \
                mock.patch.object(sys, "stderr", None):  # like the .exe without a console
            errorlog.setup(path)
            try:
                self.assertFalse(path.exists())  # it appears only with the first error
                try:
                    raise ValueError("bum")
                except ValueError as exc:
                    errorlog.report("test", exc)
            finally:
                for h in [h for h in logger.handlers if h not in before]:
                    logger.removeHandler(h)
                    h.close()
        text = path.read_text(encoding="utf-8")
        self.assertIn("ValueError: bum", text)
        self.assertIn("test_error_file", text)  # with the place it happened


if __name__ == "__main__":
    unittest.main()
