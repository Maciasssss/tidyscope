"""The window layer without a window: the list model, the controller with a fake window, the page bridge."""
from __future__ import annotations

import json
import threading
import time
import unittest
from unittest import mock

from tidyscope.gui.listmodel import ListModel

DAY = 86400


def safe_settings():
    """Nothing is protected – the user's own list must not change the results."""
    return mock.patch.multiple("tidyscope.gui.listmodel.SETTINGS", is_protected_path=lambda p: False,
                               is_protected_package=lambda n: False)


class ListModelTest(unittest.TestCase):
    def setUp(self):
        self.patch = safe_settings()
        self.patch.start()
        self.m = ListModel([("Co", 300, "w"), ("Rozmiar", 90, "e")])
        now = time.time()
        self.a = self.m.add("alpha", ("1 GB",), {"paths": ["C:/x/a"], "size": 1 << 30, "risk": "safe"}, keys=("alpha", 1 << 30))
        self.b = self.m.add("beta", ("2 GB",), {"paths": ["C:/x/b"], "size": 2 << 30, "risk": "check",
                                               "last_used": now - 400 * DAY}, keys=("beta", 2 << 30))
        self.c = self.m.add("gamma", ("3 GB",), {"paths": ["C:/x/c"], "size": 3 << 30, "risk": "careful",
                                                "last_used": now - 400 * DAY}, keys=("gamma", 3 << 30))

    def tearDown(self):
        self.patch.stop()

    def test_risk_column_added(self):
        self.assertEqual([c["title"] for c in self.m.columns][0], "Co")
        self.assertEqual(len(self.m.columns), 3)
        snap = self.m.snapshot()
        self.assertEqual(snap["rows"][0]["values"][1], "1 GB")
        json.dumps(snap)  # everything the page gets must be JSON

    def test_select_by_never_takes_red_items(self):
        n, _size = self.m.select_by(older_days=365)
        self.assertEqual(n, 1)
        self.assertEqual(self.m.checked, {self.b})  # gamma is red – the user selects red ones themselves

    def test_select_by_risk_and_summary(self):
        self.m.select_by({"safe", "check"})
        s = self.m.summary()
        self.assertEqual(s["count"], 2)
        self.assertEqual(s["size"], 3 << 30)

    def test_filter_hides_and_counts_hidden_checked(self):
        self.m.toggle([self.a, self.b], True)
        self.m.set_filter("alp")
        self.assertEqual(self.m.visible_top(), [self.a])
        self.assertEqual(self.m.hidden_checked(), 1)
        self.assertIn("alp", self.m.snapshot()["filter"])

    def test_check_all_only_visible(self):
        self.m.set_filter("beta")
        self.m.check_all(True)
        self.assertEqual(self.m.checked, {self.b})

    def test_sort_by_size_desc(self):
        self.m.sort_by(2, desc=True)  # column 2 = size (after the risk column)
        self.assertEqual(self.m.top, [self.c, self.b, self.a])

    def test_groups(self):
        m = ListModel([("Co", 300, "w"), ("Rozmiar", 90, "e")])
        g = m.add("Grupa", ("",), {"paths": [], "size": 0}, checkable=False, tags=("group",), open=True)
        k = m.add("dziecko", ("1",), {"paths": ["C:/y"], "size": 5, "risk": "safe"}, parent=g)
        self.assertFalse(m.rows[g]["checkable"])
        m.toggle([g])  # a group itself can't be checked
        self.assertEqual(m.checked, set())
        m.toggle([k])
        row = m.snapshot()["rows"][0]
        self.assertTrue(row["group"])
        self.assertTrue(row["kids"][0]["checked"])

    def test_protected_items_are_locked(self):
        self.patch.stop()
        with mock.patch.multiple("tidyscope.gui.listmodel.SETTINGS", is_protected_path=lambda p: p == "C:/keep",
                                 is_protected_package=lambda n: False):
            m = ListModel([("Co", 300, "w")])
            i = m.add("keep", (), {"paths": ["C:/keep"], "size": 1, "risk": "safe"})
            self.assertEqual(m.rows[i]["risk"], "protected")
            m.toggle([i], True)
            self.assertEqual(m.checked, set())
        self.patch.start()


class FakeBridge:
    def __init__(self, answer=False):
        self.pushed, self.messages, self.answer = [], [], answer

    def push(self, kind, data):
        json.dumps(data)  # must reach the page as JSON
        self.pushed.append((kind, data))

    def ask(self, text, icon="question", default_no=False):
        self.messages.append(("ask", text))
        return self.answer

    def inform(self, text, icon="info"):
        self.messages.append(("inform", text))

    def pick_folder(self, *a):
        return None

    def pick_file(self, *a):
        return None

    def hwnd(self):
        return 0

    def close(self):
        pass


def make_app(bridge):
    from tidyscope.gui.app import App
    with mock.patch("tidyscope.gui.tabs.summary.reminder_enabled", return_value=False), \
            mock.patch("tidyscope.gui.tabs.dev.find_pythons", return_value=[]):
        return App(bridge, start_scan=False)


class ControllerTest(unittest.TestCase):
    def setUp(self):
        self.bridge = FakeBridge()
        self.app = make_app(self.bridge)

    def test_describe_and_views_are_json(self):
        info = self.app.describe()
        self.assertEqual([t["id"] for t in info["tabs"]],
                         ["summary", "space", "cache", "dev", "programs", "startup", "updates", "dups", "large", "clutter",
                          "history"])
        self.assertIn("yes", info["strings"])
        self.app.flush(force=True)
        kinds = {k for k, _ in self.bridge.pushed}
        self.assertEqual(kinds, {"state", "tab"})
        self.assertEqual(sum(1 for k, _ in self.bridge.pushed if k == "tab"), 11)

    def test_technical_columns_follow_the_option(self):
        tab = self.app.by_key["cache"]
        simple = len(tab.view()["list"]["columns"])
        with mock.patch("tidyscope.gui.app.SETTINGS.save"):
            self.app.set_option("detailed", True)
            detailed = len(tab.view()["list"]["columns"])
            self.app.set_option("detailed", False)
        self.assertEqual(detailed, simple + 1)
        cols = tab.view()["list"]["columns"]
        self.assertEqual([c["index"] for c in cols], [0, 1, 2, 3, 4])  # the model's own index – for sorting

    def test_actions_are_routed(self):
        tab = self.app.by_key["cache"]
        rid = tab.list.add("x", ("1 B", "—", "", ""), {"paths": ["C:/nope"], "size": 1, "risk": "safe"})
        tab.handle("check", {"ids": [rid], "value": True})
        self.assertEqual(tab.list.checked, {rid})
        tab.handle("check_all", {"value": False})
        self.assertEqual(tab.list.checked, set())
        with self.assertRaises(ValueError):
            tab.handle("no_such_action", {})

    def test_delete_asks_and_no_means_nothing_happens(self):
        tab = self.app.by_key["cache"]
        rid = tab.list.add("x", ("1 B", "—", "", ""), {"paths": ["C:/nope"], "size": 1, "risk": "safe", "mode": "whole"})
        tab.list.set_checked(rid, True)
        with mock.patch.object(self.app.deletion, "delete") as delete:
            tab.handle("primary", {})
        self.assertEqual(self.bridge.messages[0][0], "ask")
        delete.assert_not_called()
        self.assertFalse(self.app.busy)

    def test_nothing_checked_only_informs(self):
        self.app.by_key["large"].handle("delete", {})
        self.assertEqual(self.bridge.messages[0][0], "inform")

    def test_close_question_only_while_deleting(self):
        self.assertIsNone(self.app.close_question())
        self.app.busy, self.app.task_critical, self.app.task_title = True, True, "Usuwam…"
        self.assertIn("Usuwam", self.app.close_question())

    def test_startup_tab_never_switches_without_consent(self):
        from tidyscope.scanners.startup import StartupEntry
        tab = self.app.by_key["startup"]
        e = StartupEntry(name="X", command="x.exe", source="run_user", enabled=True, exe="C:/x.exe")
        tab.entries, tab.usage, tab.scanned = [e], {}, True
        tab.render()
        tab.list.check_all(True)
        with mock.patch("tidyscope.gui.tabs.startup.startup.set_enabled") as set_enabled:
            tab.handle("disable", {})  # the fake window answers “No”
        set_enabled.assert_not_called()


class WebBridgeTest(unittest.TestCase):
    def test_poll_keeps_newest_view_of_each_tab(self):
        from tidyscope.gui.window import WebBridge
        b = WebBridge()
        b.push("state", {"n": 1})
        b.push("tab", {"id": "cache", "v": 1})
        b.push("dialog", {"id": 1})
        b.push("tab", {"id": "cache", "v": 2})
        b.push("state", {"n": 2})
        msgs = b.poll(0.1)
        self.assertEqual([m["kind"] for m in msgs], ["dialog", "tab", "state"])
        self.assertEqual(msgs[1]["data"]["v"], 2)
        self.assertEqual(b.poll(0.05), [])

    def test_ask_waits_for_the_page(self):
        from tidyscope.gui.window import WebBridge
        b = WebBridge()
        result = []
        t = threading.Thread(target=lambda: result.append(b.ask("Czy?")))
        t.start()
        msg = b.poll(2)[0]
        self.assertEqual(msg["kind"], "dialog")
        b.answer(msg["data"]["id"], True)
        t.join(2)
        self.assertEqual(result, [True])

    def test_closing_releases_a_waiting_question(self):
        from tidyscope.gui.window import WebBridge
        b = WebBridge()
        result = []
        t = threading.Thread(target=lambda: result.append(b.ask("Czy?")))
        t.start()
        b.poll(2)
        b.closed.set()
        t.join(3)
        self.assertEqual(result, [False])


class SpeedTest(unittest.TestCase):
    """What keeps the window quick: a click sends only the selection, “Scan everything” scans at the same time."""

    def setUp(self):
        self.patch = safe_settings()
        self.patch.start()
        self.bridge = FakeBridge()
        self.app = make_app(self.bridge)

    def tearDown(self):
        self.patch.stop()

    def test_click_sends_only_the_selection(self):
        tab = self.app.by_key["cache"]
        ids = [tab.list.add(f"f{i}", ("1 B", "—", "", ""), {"paths": [f"C:/nope/f{i}"], "size": 1, "risk": "safe"})
               for i in range(500)]
        self.app.flush(force=True)
        self.bridge.pushed.clear()
        shape = tab.list.shape
        tab.handle("check", {"ids": [ids[3]], "value": True})
        self.assertEqual(tab.list.shape, shape)  # a click doesn't change the rows
        self.app.flush()
        self.assertEqual([k for k, _d in self.bridge.pushed if k == "tab"], [])  # the summary doesn't rebuild either
        cache_msgs = [(k, d) for k, d in self.bridge.pushed if d.get("id") == "cache"]
        self.assertEqual([k for k, _d in cache_msgs], ["checks"])
        self.assertEqual(cache_msgs[0][1]["checked"], [ids[3]])
        self.assertEqual(cache_msgs[0][1]["summary"]["count"], 1)
        self.assertLess(len(json.dumps(cache_msgs[0][1])), 1000)  # not 500 rows
        self.bridge.pushed.clear()
        tab.handle("filter", {"text": "f1"})  # the rows change → the whole view
        self.app.flush()
        self.assertEqual([k for k, d in self.bridge.pushed if d.get("id") == "cache"], ["tab"])

    def test_scan_everything_runs_the_scans_at_the_same_time(self):
        from tidyscope.gui.app import SCAN_ALL
        barrier = threading.Barrier(len(SCAN_ALL), timeout=10)  # only passes if all scans run at once
        shown, done = [], threading.Event()
        patches = []
        for key in SCAN_ALL:
            tab = self.app.by_key[key]

            def scan(_params, _cancel, _progress, key=key):
                barrier.wait()
                return key

            def show(result, key=key):
                shown.append(result)
                if len(shown) == len(SCAN_ALL):
                    done.set()

            patches += [mock.patch.object(tab, "scan_params", return_value={}), mock.patch.object(tab, "scan", scan),
                        mock.patch.object(tab, "show", show)]
        for pt in patches:
            pt.start()
        try:
            with mock.patch.object(self.app, "refresh_disk_info"):
                self.app.start()
            self.app.post(self.app.scan_all)
            self.assertTrue(done.wait(15), "the scans didn't all finish")
        finally:
            self.app.stop()
            for pt in patches:
                pt.stop()
        self.assertEqual(sorted(shown), sorted(SCAN_ALL))


class ConfirmTextTest(unittest.TestCase):
    def test_bin_permanent_and_big_change(self):
        from tidyscope.gui.confirm import deletion_question
        row = {"title": "x", "size": 1, "mode": "whole", "paths": ["C:/nope/x"]}
        text, big = deletion_question([row], recycle=True, admin=False)
        self.assertIn("Kosza", text)
        self.assertFalse(big)
        text, _big = deletion_question([row], recycle=False, admin=False)
        self.assertIn("NA ZAWSZE", text)
        cmd = {"title": "DISM", "size": 1, "mode": "command", "command": ["Dism.exe", "/Online"]}
        _text, big = deletion_question([cmd], recycle=True, admin=True)
        self.assertTrue(big)  # Windows commands → a restore point is offered first

    def test_hidden_and_careful_warnings(self):
        from tidyscope.gui.confirm import deletion_question
        row = {"title": "x", "size": 1, "mode": "whole", "paths": ["C:/nope/x"], "risk": "careful"}
        text, _big = deletion_question([row], recycle=True, admin=False, hidden=1)
        self.assertIn("UWAGA", text)


class ScanCacheTest(unittest.TestCase):
    def test_remembers_for_a_while_and_forgets(self):
        import tempfile
        from pathlib import Path
        from tidyscope.utils.scan_cache import ScanCache
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "cache.json"
            c = ScanCache(path)
            self.assertIsNone(c.get("k", 60))
            c.put("k", [True, 123])
            self.assertEqual(ScanCache(path).get("k", 60), [True, 123])  # survives a restart
            self.assertIsNone(c.get("k", 0))  # too old
            c.forget("k")
            self.assertIsNone(ScanCache(path).get("k", 60))


if __name__ == "__main__":
    unittest.main()
