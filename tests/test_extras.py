"""Version 1.4: the fast disk reader, remembered results, background measuring, dumps, browsers, clutter, the map."""
from __future__ import annotations

import io
import json
import logging
import os
import struct
import threading
import time
import unittest
from array import array
from pathlib import Path
from unittest import mock

from tests.helpers import FakeSettings, TempDirTest
from tests.test_gui import FakeBridge, make_app
from tidyscope import releases, safety, support
from tidyscope.deletion import DeletionService
from tidyscope.gui.listmodel import ListModel
from tidyscope.gui.results import ResultStore
from tidyscope.models import CleanupItem, Mode, Risk
from tidyscope.safety import EMPTY, NO_TARGET, SafetyPolicy, is_critical_path
from tidyscope.scanners import browsers, clutter, drivers, space, windows_cleanup
from tidyscope.settings import Settings
from tidyscope.utils import mft, shortcuts
from tidyscope.utils.fs import is_empty_tree, old_children
from tidyscope.utils.scan_cache import ScanCache, SlowMeasure

NEVER = threading.Event()
WIN = os.environ.get("SystemRoot", r"C:\Windows")


def setUpModule():
    logging.getLogger("tidyscope").addHandler(logging.NullHandler())
    logging.getLogger("tidyscope").propagate = False


def quiet(*_a):
    pass


def make_old(path, days=30):
    when = time.time() - days * 86400
    os.utime(path, (when, when))


def in_a_month():
    """Files also have a creation date, which a test can't change – so the clock moves instead."""
    return mock.patch("tidyscope.utils.fs.time.time", return_value=time.time() + 30 * 86400)


def delete(items):
    service = DeletionService(SafetyPolicy(FakeSettings()), mock.Mock(), mock.Mock())
    return service.delete(items, False, threading.Event(), quiet)


# ── the file table ────────────────────────────────────────────────────────────────────────────────────────────────
def attribute(kind, body, far=False, named=0):
    size = (24 + len(body) + 7) & ~7
    head = struct.pack("<IIBBHHH", kind, size, far, named, 24, 0, 0)
    return (head + (body if far else struct.pack("<IHH", len(body), 24, 0) + body)).ljust(size, b"\0")


def name_attr(parent, name, space_kind=1):
    return attribute(0x30, struct.pack("<Q", parent | 7 << 48) + bytes(56) + bytes([len(name), space_kind]) +
                     name.encode("utf-16-le"))


def flags_attr(flags):
    return attribute(0x10, bytes(32) + struct.pack("<I", flags) + bytes(12))


def far_data(size, first=0):
    return attribute(0x80, struct.pack("<QQHH4xQQQ", first, 0, 64, 0, size, size, size), far=True)


def record(*attrs, folder=False, base=0, used=True):
    body = b"".join(attrs) + struct.pack("<II", mft.END, 0)
    head = struct.pack("<4sHHQHHHHIIQ", b"FILE", 48, 3, 0, 1, 1, 56, used | folder << 1, 56 + len(body), 1024, base)
    raw = bytearray((head.ljust(56, b"\0") + body).ljust(1024, b"\0"))
    for sector in (0, 1):  # as on the disk: the sector ends are kept at the record's beginning
        at = sector * 512 + 510
        raw[50 + sector * 2:52 + sector * 2] = raw[at:at + 2]
        raw[at:at + 2] = b"\x01\x02"
    struct.pack_into("<H", raw, 48, 0x0201)
    return bytes(raw)


class FileTableTest(unittest.TestCase):
    def build(self, extra):
        """Records 0–15 belong to NTFS, 5 is the root; `extra` start at 16."""
        records = [record(name_attr(5, "$x")) for _ in range(16)] + list(extra)
        records[5] = record(name_attr(5, "."), folder=True)
        n = len(records)
        table = mft.Table(size=array("q", bytes(8 * n)), count=array("q", bytes(8 * n)))
        buf = bytearray(b"".join(records))
        mft.fix_up(buf, 1024)
        mft.parse_block(buf, 0, 1024, table)
        return mft.assemble(table, "C:\\")

    def test_sizes_add_up_the_tree(self):
        got = self.build([
            record(name_attr(5, "PROGRA~1", 2), name_attr(5, "Program Files"), folder=True),   # 16
            record(name_attr(16, "app"), folder=True),                                         # 17
            record(flags_attr(0x20), name_attr(17, "small.txt"), attribute(0x80, b"x" * 100)),
            record(flags_attr(0x20), name_attr(17, "big.bin"), far_data(5 << 30)),
            record(flags_attr(0x20), name_attr(5, "root.sys"), far_data(1000)),
            record(name_attr(17, "deleted.bin"), far_data(1 << 40), used=False)])
        self.assertEqual(got["sizes"]["C:\\Program Files\\app"], [(5 << 30) + 100, 2])
        self.assertEqual(got["sizes"]["C:\\"], [(5 << 30) + 1100, 3])
        self.assertEqual(got["children"]["C:\\"], ["C:\\Program Files"])

    def test_special_files(self):
        link = attribute(0xC0, struct.pack("<IHH", 0xA0000003, 0, 0))
        got = self.build([
            record(name_attr(5, "dir"), folder=True),
            record(flags_attr(mft.REPARSE), name_attr(16, "junction"), link, folder=True),        # not entered
            record(flags_attr(0x400000), name_attr(16, "cloud"), far_data(9 << 30)),              # OneDrive, online-only
            record(flags_attr(0x40000), name_attr(16, "game.pak"), far_data(700)),                # extended attributes only
            record(flags_attr(0x20), name_attr(16, "a"), name_attr(5, "b"), far_data(50))])       # two names: once
        self.assertEqual(got["sizes"]["C:\\dir"], [750, 3])
        self.assertEqual(got["children"]["C:\\dir"], [])

    def test_file_continued_in_another_record(self):
        listed = attribute(0x20, b"")
        got = self.build([
            record(name_attr(5, "dir"), folder=True),
            record(flags_attr(0x20), listed, name_attr(16, "fragmented.vhdx")),                   # 17: no contents here
            record(far_data(4096, first=10), base=17),                                          # a later part: ignored
            record(far_data(123456), base=17),
            record(flags_attr(0x10), listed, folder=True),                                        # 20: a name elsewhere
            record(name_attr(16, "moved"), base=20)])
        self.assertEqual(got["sizes"]["C:\\dir"], [123456, 1])
        self.assertEqual(got["children"]["C:\\dir"], ["C:\\dir\\moved"])

    def test_data_runs(self):
        raw = bytes([0x21, 0x10, 0x00, 0x01, 0x11, 0x08, 0xF0, 0x00])
        self.assertEqual(mft.data_runs(raw), [(256, 16), (240, 8)])
        with self.assertRaises(mft.MftError):
            mft.data_runs(bytes([0x01, 0x10, 0x00]))  # a hole

    def test_failure_goes_back_to_walking(self):
        with mock.patch.object(space, "is_admin", return_value=True), \
                mock.patch.object(space.mft, "scan_drive", side_effect=mft.MftError("no")), \
                mock.patch.object(space, "walk_sizes", return_value={"root": "C:\\"}) as walk:
            self.assertEqual(space.scan_sizes("C:\\", NEVER, quiet), {"root": "C:\\"})
        walk.assert_called_once()

    def test_a_folder_or_no_admin_is_always_walked(self):
        for admin, root in ((True, r"C:\Users"), (False, "C:\\")):
            with mock.patch.object(space, "is_admin", return_value=admin), \
                    mock.patch.object(space.mft, "scan_drive") as fast, mock.patch.object(space, "walk_sizes"):
                space.scan_sizes(root, NEVER, quiet)
            fast.assert_not_called()


# ── speed ─────────────────────────────────────────────────────────────────────────────────────────────────────────
class SlowMeasureTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.cache = ScanCache(self.tmp / "cache.json")

    def wait(self, event):
        self.assertTrue(event.wait(5))

    def test_old_answer_first_then_the_new_one(self):
        self.cache.put("k", 1)
        ready = threading.Event()
        m = SlowMeasure("k", 0, lambda cancel: 2, self.cache)
        m.on_ready = ready.set
        self.assertEqual(m.last()[0], 1)
        self.assertFalse(m.fresh())
        m.renew()
        self.wait(ready)
        self.assertEqual(m.last()[0], 2)

    def test_runs_once_and_a_stopped_one_saves_nothing(self):
        started, done = threading.Event(), threading.Event()

        def slow(cancel):
            started.set()
            cancel.wait(5)
            done.set()
            return 99

        m = SlowMeasure("k", 60, slow, self.cache)
        self.assertTrue(m.renew())
        self.wait(started)
        self.assertFalse(m.renew())
        m.stop()
        self.wait(done)
        time.sleep(.05)
        self.assertIsNone(m.last())

    def test_driver_list_is_read_once(self):
        lst = drivers.DriverList()
        with mock.patch.object(drivers, "run_powershell", return_value="[]") as ps:
            threads = [threading.Thread(target=lst.read) for _ in range(4)]
            [t.start() for t in threads], [t.join() for t in threads]
            self.assertEqual(ps.call_count, 1)
            lst.forget()
            lst.read()
            self.assertEqual(ps.call_count, 2)

    def test_in_use_infs_include_nameless_devices(self):
        text = json.dumps([{"name": "Card", "inf": "OEM7.inf"}, {"name": None, "inf": "oem9.inf"}])
        with mock.patch.object(drivers.DRIVER_LIST, "read", return_value=text):
            self.assertEqual(drivers.in_use_infs(), {"oem7.inf", "oem9.inf"})
            self.assertEqual([d.name for d in drivers.installed_drivers()], ["Card"])


class RememberedResultsTest(TempDirTest):
    def model(self):
        return ListModel([("Co", 300, "w"), ("Rozmiar", 90, "e")], risk=True)

    def filled(self):
        m = self.model()
        g = m.add("Grupa", ("",), {"paths": [], "size": 0}, checkable=False, tags=("group",), open=True)
        m.add("x", ("1 KB",), {"paths": [Path("C:/x")], "size": 1024, "risk": "safe", "title": "x", "mode": "command",
                              "command": ["format", "c:"]}, parent=g, keys=("x", 1024))
        return m

    def test_come_back_locked_and_harmless(self):
        store = ResultStore(self.tmp / "r.json")
        store.put("cache", json.loads(json.dumps(self.filled().dump())))
        when, rows = ResultStore(self.tmp / "r.json").get("cache")
        self.assertAlmostEqual(when, time.time(), delta=10)
        m = self.model()
        m.load(rows)
        snap = m.snapshot()["rows"][0]["kids"][0]
        self.assertEqual((snap["label"], snap["values"][-1], snap["checkable"], snap["stale"]), ("x", "1 KB", False, True))
        m.check_all(True)
        m.select_by({"safe"}, None)
        self.assertEqual(m.checked, set())
        self.assertNotIn("command", (self.tmp / "r.json").read_text(encoding="utf-8").replace('"mode"', ""))
        self.assertEqual(m.dump(), [])  # old results are never saved again as new ones
        m.drop_stale()
        self.assertEqual((m.top, m.rows, m.note), ([], {}, ""))

    def test_other_language_or_damaged_file_is_ignored(self):
        path = self.tmp / "r.json"
        ResultStore(path).put("cache", [])
        with mock.patch("tidyscope.gui.results.i18n.LANG", "xx"):
            self.assertIsNone(ResultStore(path).get("cache"))
        path.write_text("{", encoding="utf-8")
        self.assertIsNone(ResultStore(path).get("cache"))

    def test_window_shows_them_and_the_scan_replaces_them(self):
        app = make_app(FakeBridge(answer=True))
        tab = app.by_key["cache"]
        old = CleanupItem("Stary", ["C:/a"], "opis", size=10)
        tab.add_item(old)
        tab.add_item(CleanupItem("Zniknął", ["C:/b"], "opis", size=10))
        rows = json.loads(json.dumps(tab.list.dump()))
        tab.list.clear()
        tab.show_previous(time.time(), rows)
        self.assertIn("poprzedniego skanu", tab.view()["list"]["note"])
        iid = tab.list.top[0]
        self.assertTrue(any("poprzedniego" in line["text"] for line in tab.details(iid)["lines"]))
        with mock.patch.object(app.deletion, "delete") as delete:  # even handed over directly
            app.delete_rows([tab.list.rows[iid]], after=quiet)
        delete.assert_not_called()
        self.assertIsNone(app.by_key["summary"].collect()["cache"])  # they aren't counted as found now
        tab.before_scan()
        self.assertEqual(len(tab.list.top), 2)
        tab.add_item(old)
        self.assertEqual(len(tab.list.top), 2)
        tab.show([old])
        self.assertEqual([tab.list.labels[i] for i in tab.list.top], ["Stary"])
        self.assertEqual((tab.list.stale, tab.list.note), (set(), ""))

    def test_a_stopped_scan_keeps_the_rest_locked(self):
        app = make_app(FakeBridge())
        tab = app.by_key["cache"]
        tab.add_item(CleanupItem("A", ["C:/a"], "opis", size=10))
        rows = tab.list.dump()
        tab.show_previous(time.time(), rows)
        app.cancel_event.set()
        app.results = mock.Mock()
        tab.finish_scan([])
        self.assertEqual(len(tab.list.stale), 1)
        self.assertIn("przerwano", tab.list.note)
        app.results.put.assert_not_called()


# ── what can be cleaned ───────────────────────────────────────────────────────────────────────────────────────────
class CrashDumpsTest(TempDirTest):
    def test_only_dumps_in_the_windows_folder(self):
        for name in (r"LiveKernelReports\WATCHDOG-1.dmp", r"LiveKernelReports\WATCHDOG\a.DMP", r"Minidump\1.dmp", "MEMORY.DMP"):
            self.assertFalse(is_critical_path(os.path.join(WIN, name)), name)
        for name in ("LiveKernelReports", "Minidump", r"LiveKernelReports\x.dll", r"System32\x.dmp", "x.dmp",
                     r"System32\MEMORY.DMP", r"LiveKernelReports2\x.dmp", r"Minidump\..\System32\x.dmp"):
            self.assertTrue(is_critical_path(os.path.join(WIN, name)), name)

    def test_only_matching_old_files_are_taken(self):
        for name in ("old.dmp", "other.txt", "fresh.dmp"):
            (self.tmp / name).write_bytes(b"12345")
        (self.tmp / "folder.dmp").mkdir()
        make_old(self.tmp / "fresh.dmp", days=-29)
        with in_a_month():
            self.assertEqual(old_children(str(self.tmp), 7, None, ("*.dmp",)), [(str(self.tmp / "old.dmp"), 5)])

    def test_deleting_leaves_everything_else(self):
        for name in ("thumbcache_1.db", "other.db"):
            (self.tmp / name).write_bytes(b"1")
        item = CleanupItem("t", [str(self.tmp)], "x", mode=Mode.CONTENTS, meta={"only": ("thumbcache_*.db",)})
        delete([item])
        self.assertEqual(os.listdir(self.tmp), ["other.db"])

    def test_scanner(self):
        reports = self.tmp / "LiveKernelReports" / "WATCHDOG"
        reports.mkdir(parents=True)
        files = [reports / "a.dmp", self.tmp / "MEMORY.DMP", reports / "keep.txt", self.tmp / "explorer.exe"]
        for f in files:
            f.write_bytes(b"x" * 10)
        # the temporary folder plays C:\Windows, for the scanner and for the safety rules alike
        with mock.patch.object(windows_cleanup, "WINDIR", self.tmp), mock.patch.object(safety, "WINDIR", self.tmp), \
                in_a_month():
            items = list(windows_cleanup.windows_crash_dumps(NEVER, quiet))
            self.assertEqual([(i.size, i.risk, i.meta["only"]) for i in items],
                             [(10, Risk.CHECK, ("*.dmp",)), (10, Risk.CHECK, ("MEMORY.DMP",))])
            delete(items)
        self.assertEqual([f.exists() for f in files], [False, False, True, True])


class BrowsersTest(TempDirTest):
    def folder(self, *parts, data=b"x"):
        d = self.tmp.joinpath(*parts)
        d.mkdir(parents=True)
        (d / "f").write_bytes(data)
        return d

    def test_browser_parts(self):
        root = self.tmp / "User Data"
        cache = self.folder("User Data", "Profile 1", "Cache")
        shaders = self.folder("User Data", "ShaderCache")
        offline = self.folder("User Data", "Default", "Service Worker", "CacheStorage")
        self.folder("User Data", "Default", "Service Worker", "Database")
        self.folder("User Data", "Default", "Local Storage")
        with mock.patch.object(browsers, "CHROMIUM_BROWSERS", (("Test", (root,)),)), \
                mock.patch.object(browsers, "FIREFOX_PROFILES", self.tmp / "none"):
            items = browsers.browser_items()
        self.assertEqual([(set(i.paths), i.risk) for i in items], [({str(cache), str(shaders)}, Risk.SAFE), ({str(offline)}, Risk.CHECK)])

    def test_firefox(self):
        cache = self.folder("Profiles", "abc.default", "cache2")
        self.folder("Profiles", "abc.default", "storage")
        with mock.patch.object(browsers, "CHROMIUM_BROWSERS", ()), \
                mock.patch.object(browsers, "FIREFOX_PROFILES", self.tmp / "Profiles"):
            item, = browsers.browser_items()
        self.assertEqual(item.paths, [str(cache)])

    def test_apps_are_recognised_strictly(self):
        for name in ("discord", "Maker/App", "Temp"):
            self.folder(*name.split("/"), "Cache", "Cache_Data")
            (self.tmp / name / "Local State").write_text("{}")
        self.folder("Game", "Cache", "Cache_Data")  # no “Local State”: maybe the program's own data
        self.assertEqual(set(browsers.app_folders((self.tmp,))), {"Discord", "Maker"})


def shortcut(target, drive_type=3, flags=0x2, env=None):
    volume = struct.pack("<4I", 17, drive_type, 0, 16) + b"\0"
    base = target.encode("mbcs") + b"\0"
    at = 28 + len(volume)
    info = struct.pack("<7I", at + len(base) + 1, 28, 1, 28, at, 0, at + len(base)) + volume + base + b"\0"
    out = b"\x4c\0\0\0" + shortcuts.LINK_CLASS + struct.pack("<I", flags) + bytes(52) + info
    if env:
        out += struct.pack("<I", 0x314) + shortcuts.ENVIRONMENT_BLOCK + bytes(260) + env.encode("utf-16-le").ljust(520, b"\0")
    return out


class ClutterTest(TempDirTest):
    def lnk(self, name, *a, **k):
        path = self.tmp / name
        path.write_bytes(shortcut(*a, **k))
        return str(path)

    def test_broken_only_when_certain(self):
        gone, drive = str(self.tmp / "gone.exe"), os.path.splitdrive(self.tmp)[0][0]
        exists = self.tmp / "here.exe"
        exists.touch()
        with mock.patch.object(shortcuts, "fixed_drives", return_value=[drive + ":\\"]):
            self.assertEqual(shortcuts.broken_target(self.lnk("a.lnk", gone)), gone)
            self.assertIsNone(shortcuts.broken_target(self.lnk("b.lnk", str(exists))))
            self.assertIsNone(shortcuts.broken_target(self.lnk("net.lnk", gone, drive_type=4)))
            self.assertIsNone(shortcuts.broken_target(self.lnk("msi.lnk", gone, flags=0x1002)))
            self.assertIsNone(shortcuts.broken_target(self.lnk("env.lnk", gone, flags=0x202, env=str(exists))))
            self.assertIsNone(shortcuts.broken_target(self.lnk("other.lnk", "Q:\\x\\y.exe")))
            cut = self.tmp / "cut.lnk"
            for n in (0, 30, 80, 100):
                cut.write_bytes(shortcut(gone)[:n])
                self.assertIsNone(shortcuts.broken_target(str(cut)))

    def test_topmost_empty_folders(self):
        for d in ("a/b/c", "full/empty", "new", ".hidden", "repo/.git", "repo/x", "My Games/x/save"):
            (self.tmp / d).mkdir(parents=True)
        (self.tmp / "full" / "f.txt").touch()
        for base, dirs, _f in os.walk(self.tmp, topdown=False):
            [make_old(os.path.join(base, d)) for d in dirs if d != "new"]
        with mock.patch.object(clutter, "is_critical_path", return_value=False):
            found, _links = clutter.empty_folders(str(self.tmp), NEVER, quiet)
        self.assertEqual([os.path.relpath(f, self.tmp) for f in found], ["a", os.path.join("full", "empty")])

    def test_checked_again_right_before_deleting(self):
        filled, empty = self.tmp / "filled", self.tmp / "empty"
        for d in (filled, empty):
            d.mkdir()
        (filled / "work.txt").write_text("important")  # appeared after the scan
        works = self.lnk("works.lnk", str(filled))
        items = [CleanupItem("x", [str(p)], "x", mode=Mode.WHOLE, meta={"only_if": why})
                 for p, why in ((filled, EMPTY), (empty, EMPTY), (works, NO_TARGET))]
        res = delete(items)
        self.assertEqual(sorted(res.now_needed), sorted([str(filled), works]))
        self.assertTrue((filled / "work.txt").exists() and os.path.exists(works))
        self.assertFalse(empty.exists())

    def test_unknown_condition_means_no(self):
        self.assertFalse(safety.still_unneeded(str(self.tmp), "something new"))
        self.assertTrue(safety.still_unneeded(str(self.tmp), None))
        self.assertFalse(is_empty_tree(str(self.tmp / "missing")))


# ── the rest ──────────────────────────────────────────────────────────────────────────────────────────────────────
class ReleasesTest(TempDirTest):
    def ask(self, version, page=releases.PAGE_PREFIX + "tag/x", current="1.4.0"):
        answer = io.BytesIO(json.dumps({"tag_name": version, "html_url": page}).encode())
        with mock.patch.object(releases.urllib.request, "urlopen", return_value=answer) as urlopen:
            cache = ScanCache(self.tmp / f"{version}.json")
            res = releases.newer_release(cache, current)
            releases.newer_release(cache, current)
        self.assertLessEqual(urlopen.call_count, 2)
        return res, urlopen

    def test_versions(self):
        self.assertEqual(self.ask("v1.10.0")[0].version, "1.10.0")
        for same_or_older in ("v1.4.0", "v1.3.9"):
            self.assertIsNone(self.ask(same_or_older)[0])

    def test_asked_once_a_day_without_personal_data(self):
        _res, urlopen = self.ask("v2.0")
        self.assertEqual(urlopen.call_count, 1)
        request = urlopen.call_args[0][0]
        self.assertEqual((request.full_url, request.get_header("User-agent")), (releases.API_URL, "TidyScope"))

    def test_foreign_page_is_refused(self):
        self.assertIsNone(self.ask("v9.0", "https://example.com/x")[0])
        self.assertIsNone(self.ask("v9.0; rm")[0])

    def test_offline_is_silent(self):
        with mock.patch.object(releases.urllib.request, "urlopen", side_effect=OSError("offline")):
            self.assertIsNone(releases.newer_release(ScanCache(self.tmp / "o.json")))


class SupportTest(TempDirTest):
    def test_report_has_no_personal_data(self):
        log = self.tmp / "bledy.log"
        log.write_text("".join(f"2026-12-25 10:00:0{i}  error {i}\n  File \"C:\\Users\\Jan Kowalski\\x.py\", KOMPUTER-JANA "
                               f"jan@example.com\n" for i in range(8)), encoding="utf-8")
        with mock.patch.dict(os.environ, {"USERNAME": "Jan Kowalski", "COMPUTERNAME": "KOMPUTER-JANA"}):
            text = support.build_report(True, "pl", log)
        for secret in ("Kowalski", "KOMPUTER", "example.com"):
            self.assertNotIn(secret, text)
        self.assertIn("error 7", text)
        self.assertNotIn("error 2", text)  # only the latest five
        self.assertIn(r"C:\Users\you\x.py", text)


class SettingsCopyTest(TempDirTest):
    def test_export_and_import(self):
        here, there = Settings(self.tmp / "a.json"), Settings(self.tmp / "b.json")
        here.data.update(recycle=True, protected_paths=["C:/one", "C:/both"], services_off={"x": "auto"}, detailed=True)
        there.data.update(recycle=False, protected_paths=["C:/both", "C:/mine"], services_off={"y": "auto"})
        here.export_to(self.tmp / "copy.json")
        self.assertNotIn("services_off", (self.tmp / "copy.json").read_text(encoding="utf-8"))
        self.assertEqual(there.import_from(self.tmp / "copy.json"), 1)
        self.assertEqual(there.data["protected_paths"], ["C:/both", "C:/mine", "C:/one"])  # joined, nothing lost
        self.assertEqual((there.data["recycle"], there.data["detailed"], there.data["services_off"]), (True, True, {"y": "auto"}))

    def test_other_files_are_refused(self):
        s = Settings(self.tmp / "a.json")
        for text in ("{}", "[]", "{", '{"protected_paths": ["x"]}'):
            (self.tmp / "x.json").write_text(text, encoding="utf-8")
            with self.assertRaises(ValueError):
                s.import_from(self.tmp / "x.json")


class DiskMapTest(TempDirTest):
    def setUp(self):
        super().setUp()
        for name, size in (("big/inner/deep/a.bin", 5000), ("big/b.bin", 1000), ("small/c.bin", 300), ("d.bin", 700)):
            p = self.tmp / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"x" * size)
        self.tab = make_app(FakeBridge()).by_key["space"]
        self.tab.show(space.walk_sizes(str(self.tmp), NEVER, quiet))
        with mock.patch("tidyscope.gui.tabs.space.SETTINGS"):
            self.tab.handle("set", {"id": "view", "value": "map"})

    def map(self):
        view = self.tab.view()
        json.dumps(view)
        self.assertEqual(view["kind"], "map")
        return view["extra"]["map"]

    def test_tiles_and_going_deeper(self):
        m = self.map()
        self.assertEqual([(t["label"], t["bytes"]) for t in m["tiles"]], [("big", 6000), ("d.bin", 700), ("small", 300)])
        inner = m["tiles"][0]["kids"][0]
        self.assertEqual((inner["label"], inner["bytes"]), ("inner", 5000))
        self.assertIn("inner", self.tab.details(inner["id"])["path"])
        self.tab.handle("map_go", {"id": inner["id"]})
        m = self.map()
        self.assertEqual([c["label"] for c in m["crumbs"]][1:], ["big", "inner"])
        self.assertEqual([t["label"] for t in m["tiles"]], ["deep"])

    def test_made_up_ids_are_ignored(self):
        self.tab.handle("map_go", {"id": f"{self.tab.root_id}|C:\\Windows"})
        self.assertEqual(self.tab.map_id, self.tab.root_id)
        self.assertEqual(self.tab.details("s999|x"), {"lines": []})

    def test_deleted_folder_disappears(self):
        big = self.map()["tiles"][0]
        inner = self.tab._resolve(big["kids"][0]["id"])
        import shutil
        shutil.rmtree(self.tab.items[inner]["path"])
        self.tab.after_delete(inner)
        m = self.map()
        self.assertEqual((m["bytes"], m["tiles"][0]["bytes"], m["tiles"][0]["kids"]), (2000, 1000, []))


if __name__ == "__main__":
    unittest.main()
