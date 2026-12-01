import os
import struct
import sys
import time

from tidyscope.config import HOME
from tidyscope.deletion import (CommandStrategy, ContentsStrategy, DeletionService, NpmStrategy, PermanentStrategy,
                                PipStrategy, RecycleBinStrategy, strategy_for)
from tidyscope.history import DeletionLog, PackageLog, RecycleBin
from tidyscope.models import CleanupItem, Mode
from tidyscope.safety import SafetyPolicy

from tests.helpers import FakeSettings, TempDirTest


class FactoryTest(TempDirTest):
    def test_strategy_for_each_mode(self):
        self.assertIsInstance(strategy_for(Mode.WHOLE, to_bin=True), RecycleBinStrategy)
        self.assertIsInstance(strategy_for(Mode.WHOLE, to_bin=False), PermanentStrategy)
        self.assertIsInstance(strategy_for(Mode.CONTENTS, True), ContentsStrategy)
        self.assertIsInstance(strategy_for(Mode.COMMAND, True), CommandStrategy)
        self.assertIsInstance(strategy_for(Mode.PIP, True), PipStrategy)
        self.assertIsInstance(strategy_for(Mode.NPM, True), NpmStrategy)
        self.assertIsNone(strategy_for(Mode.INFO, True))  # preview only – we don't delete


class DeletionServiceTest(TempDirTest):
    def service(self, protected=()):
        self.log = DeletionLog(self.tmp / "dziennik.txt")
        return DeletionService(SafetyPolicy(FakeSettings(protected)), self.log, PackageLog(self.tmp / "pakiety.txt"))

    def test_permanent_delete_and_log(self):
        folder = os.path.dirname(self.write("smieci/a.bin", b"1" * 100))
        report = self.service().delete([CleanupItem("smieci", [folder], mode=Mode.WHOLE, size=100)], False,
                                       self.cancel, self.progress)
        self.assertFalse(os.path.exists(folder))
        self.assertEqual((report.count, report.failed, report.to_bin), (1, [], False))
        entry = self.log.entries()[0]
        self.assertEqual((entry.how, entry.status, entry.path), (DeletionLog.TRWALE, "ok", folder))

    def test_protected_path_is_skipped(self):
        keep = self.write("chronione/zdjecie.jpg")
        report = self.service(protected=[os.path.dirname(keep)]).delete(
            [CleanupItem("x", [keep], mode=Mode.WHOLE)], False, self.cancel, self.progress)
        self.assertTrue(os.path.exists(keep))
        self.assertEqual(report.skipped, [keep])
        self.assertEqual(self.log.entries()[0].status, "CHRONIONE")

    def test_critical_path_is_never_deleted(self):
        report = self.service().delete([CleanupItem("konto", [str(HOME)], mode=Mode.WHOLE)], False,
                                       self.cancel, self.progress)
        self.assertEqual(report.critical, [str(HOME)])
        self.assertTrue(HOME.exists())

    def test_contents_keeps_freshly_created_items(self):
        cache = self.tmp / "cache"
        old_file = self.write("cache/stary_ale_swiezo_rozpakowany.dll")
        ancient = time.time() - 60 * 86400
        os.utime(old_file, (ancient, ancient))
        os.utime(cache, (ancient, ancient))
        self.service().delete([CleanupItem("cache", [cache], mode=Mode.CONTENTS, min_age=2)], False,
                              self.cancel, self.progress)
        self.assertTrue(os.path.exists(old_file), "plik utworzony dziś nie może być uznany za stary")
        self.service().delete([CleanupItem("cache", [cache], mode=Mode.CONTENTS, min_age=0)], False,
                              self.cancel, self.progress)
        self.assertTrue(cache.exists())                    # the folder itself stays…
        self.assertEqual(list(cache.iterdir()), [])         # …and its contents are gone

    def test_command_errors_are_reported(self):
        ok = CleanupItem("ok", mode=Mode.COMMAND, command=[sys.executable, "-c", "pass"])
        bad = CleanupItem("zle", mode=Mode.COMMAND, command=[sys.executable, "-c", "import sys; sys.exit(3)"])
        report = self.service().delete([ok, bad], True, self.cancel, self.progress)
        self.assertEqual(len(report.errors), 1)
        self.assertIn("zle", report.errors[0])


class HistoryTest(TempDirTest):
    def test_log_totals(self):
        log = DeletionLog(self.tmp / "d.txt")
        log.record(DeletionLog.TRWALE, [("a", 1024 ** 2)])
        log.record(DeletionLog.KOSZ, [("b", 2 * 1024 ** 2)])
        log.record(DeletionLog.KOSZ, [("c", 5 * 1024 ** 2)], status="NIEUDANE")
        totals = log.totals()
        self.assertAlmostEqual(totals["permanent"], 1024 ** 2, delta=60_000)
        self.assertAlmostEqual(totals["bin"], 2 * 1024 ** 2, delta=60_000)

    def test_package_log_pip_and_npm(self):
        log = PackageLog(self.tmp / "p.txt")
        log.record(r"C:\Python\python.exe", ["requests==2.0"])
        log.record("npm", ["@scope/narzedzie@1.2.3", "typescript@5.0.0"])
        entries = log.entries()
        self.assertEqual([e.spec for e in entries], ["requests==2.0", "@scope/narzedzie@1.2.3", "typescript@5.0.0"])
        self.assertTrue(entries[1].is_npm)

    def test_recycle_info_parsing(self):
        path = r"C:\Users\X\Desktop\plik.txt"
        filetime = int((1_700_000_000 + 11_644_473_600) * 10_000_000)
        raw = path.encode("utf-16-le") + b"\0\0"
        data = struct.pack("<qqqi", 2, 123, filetime, len(raw) // 2) + raw
        orig, deleted = RecycleBin.parse_info(data)
        self.assertEqual(orig, path)
        self.assertAlmostEqual(deleted, 1_700_000_000, delta=1)
