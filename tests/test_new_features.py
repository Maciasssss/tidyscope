import importlib.util
import unittest

from tidyscope.deletion import UninstallStrategy, strategy_for
from tidyscope.history import DeletionLog
from tidyscope.models import Mode
from tidyscope.scanners.programs import NEEDED_BY_OTHERS, parse_program
from tidyscope.scanners.similar_photos import group_similar
from tidyscope.scanners.windows_cleanup import compact_script
from tidyscope.utils.winapi import split_command_line

from tests.helpers import TempDirTest

HAS_PIL = importlib.util.find_spec("PIL") is not None


class ProgramsTest(unittest.TestCase):
    def test_parse_regular_program(self):
        p = parse_program({"DisplayName": "Gra", "DisplayVersion": "1.2", "Publisher": "Studio",
                           "InstallDate": "20240115", "EstimatedSize": 2048, "InstallLocation": r'"C:\Gry\Gra"',
                           "UninstallString": r'"C:\Gry\Gra\unins000.exe"', "DisplayIcon": r'"C:\Gry\Gra\gra.exe",0'})
        self.assertEqual((p.name, p.size, p.location, p.icon_exe), ("Gra", 2048 * 1024, r"C:\Gry\Gra", r"C:\Gry\Gra\gra.exe"))
        self.assertGreater(p.installed, 0)

    def test_skips_updates_and_system_components(self):
        base = {"DisplayName": "X", "UninstallString": "x.exe"}
        self.assertIsNone(parse_program({**base, "SystemComponent": 1}))
        self.assertIsNone(parse_program({**base, "ParentKeyName": "Office"}))
        self.assertIsNone(parse_program({**base, "ReleaseType": "Update"}))
        self.assertIsNone(parse_program({"DisplayName": "Bez deinstalatora"}))

    def test_msi_repair_becomes_uninstall(self):
        p = parse_program({"DisplayName": "X", "UninstallString": "MsiExec.exe /I{1234-ABCD}"})
        self.assertIn("/X{1234-ABCD}", p.uninstall)

    def test_needed_by_others(self):
        for name in ("Microsoft Visual C++ 2015 Redistributable", "Microsoft .NET Runtime 8.0", "Python 3.13.1",
                     "Windows Software Development Kit"):
            self.assertTrue(NEEDED_BY_OTHERS.search(name), name)
        for name in ("Battle.net", "GIMP 3.0.4", "Overwatch"):
            self.assertFalse(NEEDED_BY_OTHERS.search(name), name)

    def test_uninstall_strategy_is_registered(self):
        self.assertIsInstance(strategy_for(Mode.UNINSTALL, True), UninstallStrategy)

    def test_split_command_line_like_windows(self):
        self.assertEqual(split_command_line(r'"C:\Program Files\X\unins.exe" /SILENT'),
                         [r"C:\Program Files\X\unins.exe", "/SILENT"])


class SimilarPhotosTest(TempDirTest):
    def test_groups_close_hashes_only(self):
        a = 0xF0F0_F0F0_0F0F_0F0F
        near = a ^ 0b101          # 2 bits of difference
        far = ~a & (2 ** 64 - 1)  # completely different
        groups = group_similar([a, near, far])
        self.assertEqual([sorted(g) for g in groups], [[0, 1]])

    @unittest.skipUnless(HAS_PIL, "brak biblioteki Pillow")
    def test_resized_photo_is_similar(self):
        from PIL import Image, ImageDraw
        import os
        from tidyscope.scanners.similar_photos import dhash
        folder = str(self.tmp)
        img = Image.new("RGB", (800, 600), "white")
        draw = ImageDraw.Draw(img)
        draw.rectangle((100, 100, 500, 400), fill="navy")
        draw.ellipse((450, 50, 750, 350), fill="orange")
        big, small = os.path.join(folder, "big.jpg"), os.path.join(folder, "small.jpg")
        img.save(big, quality=95)
        img.resize((200, 150)).save(small, quality=60)
        other = Image.new("RGB", (800, 600), "black")
        ImageDraw.Draw(other).rectangle((0, 300, 800, 600), fill="green")
        diff = os.path.join(folder, "other.jpg")
        other.save(diff)
        h_big, h_small, h_diff = dhash(big)[0], dhash(small)[0], dhash(diff)[0]
        self.assertLessEqual((h_big ^ h_small).bit_count(), 6)
        self.assertGreater((h_big ^ h_diff).bit_count(), 6)
        self.assertEqual(dhash(big)[1], 800 * 600)


class HistoryTotalsTest(TempDirTest):
    def test_uninstalled_programs_count_as_recovered(self):
        log = DeletionLog(self.tmp / "d.txt")
        log.record(DeletionLog.ODINSTALOWANO, [("Gra", 10 * 1024 ** 3)])
        self.assertGreater(log.totals()["permanent"], 9 * 1024 ** 3)


class WslCompactTest(unittest.TestCase):
    def test_script_targets_given_disk_and_shuts_wsl_down_first(self):
        script = compact_script(r"C:\Users\X\AppData\Local\Docker\wsl\disk\docker_data.vhdx")
        self.assertLess(script.index("wsl.exe --shutdown"), script.index("compact vdisk"))
        self.assertIn(r"docker_data.vhdx", script)
        self.assertIn("attach vdisk readonly", script)
