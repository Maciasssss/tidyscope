import json
import time
import unittest

from tidyscope.models import CleanupItem, Mode, Risk
from tidyscope.settings import Settings
from tidyscope.utils.format import fmt_age, human, parse_human, plural

from tests.helpers import TempDirTest


class FormatTest(unittest.TestCase):
    def test_human_sizes(self):
        self.assertEqual(human(0), "0 B")
        self.assertEqual(human(1536), "1,5 KB")
        self.assertEqual(human(5 * 1024 ** 3), "5,0 GB")
        self.assertEqual(human(None), "?")

    def test_parse_human_roundtrip(self):
        for value in (0, 1536, 512 * 1024 ** 2, 3 * 1024 ** 3):
            self.assertAlmostEqual(parse_human(human(value)), value, delta=value * 0.05 + 1)

    def test_polish_plural(self):
        forms = ("kopia", "kopie", "kopii")
        self.assertEqual([plural(n, *forms) for n in (1, 2, 5, 12, 22, 25)],
                         ["kopia", "kopie", "kopii", "kopii", "kopie", "kopii"])

    def test_age(self):
        self.assertEqual(fmt_age(None), "—")
        self.assertEqual(fmt_age(None, never=True), "nigdy od instalacji")
        self.assertIn("dziś", fmt_age(time.time()))
        self.assertIn("ponad rok temu", fmt_age(time.time() - 400 * 86400))


class CleanupItemTest(unittest.TestCase):
    def test_row_roundtrip_keeps_meta(self):
        item = CleanupItem("Cache pip", ["C:/x"], "co", "skutek", risk=Risk.CHECK, mode=Mode.WHOLE, size=10,
                           meta={"python": "py.exe", "pkg": {"name": "a"}})
        back = CleanupItem.from_row(item.to_row())
        self.assertEqual((back.paths, back.risk, back.mode, back.size), (["C:/x"], Risk.CHECK, Mode.WHOLE, 10))
        self.assertEqual(back.meta["python"], "py.exe")
        self.assertEqual(back.meta["pkg"], {"name": "a"})

    def test_missing_mode_means_whole_item(self):
        self.assertEqual(CleanupItem.from_row({"paths": ["a"], "title": "t"}).mode, Mode.WHOLE)

    def test_paths_are_strings(self):
        from pathlib import Path
        self.assertEqual(CleanupItem("x", [Path("C:/a")]).paths, [str(Path("C:/a"))])


class SettingsTest(TempDirTest):
    def test_broken_file_does_not_crash(self):
        path = self.tmp / "ustawienia.json"
        path.write_text(json.dumps({"protected_paths": "C:\\", "options": [1], "protected_packages": [None, "ok"]}),
                        encoding="utf-8")
        s = Settings(path)
        self.assertEqual((s.data["protected_paths"], s.data["options"], s.data["protected_packages"]), ([], {}, ["ok"]))

    def test_protection_covers_inside_and_parents(self):
        s = Settings(self.tmp / "brak.json")
        s.data["protected_paths"] = [str(self.tmp / "zdjecia")]
        s.save()
        self.assertTrue(s.is_protected_path(str(self.tmp / "zdjecia" / "a.jpg")))
        self.assertTrue(s.is_protected_path(str(self.tmp)))  # a folder that contains protected items
        self.assertFalse(s.is_protected_path(str(self.tmp / "inne")))
        self.assertTrue(s.is_protected_package("pip"))
