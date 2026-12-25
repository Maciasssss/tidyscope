"""Games from launchers (Steam, Epic, Xbox), recognising games among programs, and honest uninstall logging.
Everything runs on fake files – no launcher, uninstaller or window is ever started."""
import json
import os
import time
from unittest import mock

from tidyscope.deletion import DeletionContext, DeletionReport, UninstallStrategy
from tidyscope.history import DeletionLog, PackageLog
from tidyscope.models import CleanupItem, Mode
from tidyscope.safety import SafetyPolicy
from tidyscope.scanners import games
from tidyscope.utils import vdf

from tests.helpers import FakeSettings, TempDirTest

NOW = time.time()


def acf(appid, name, installdir, size, last_played, updated=NOW - 400 * 86400):
    return (f'"AppState"\n{{\n\t"appid"\t\t"{appid}"\n\t"name"\t\t"{name}"\n\t"installdir"\t\t"{installdir}"\n'
            f'\t"LastUpdated"\t\t"{int(updated)}"\n\t"LastPlayed"\t\t"{int(last_played)}"\n'
            f'\t"SizeOnDisk"\t\t"{size}"\n\t"InstalledDepots"\n\t{{\n\t\t"1"\n\t\t{{\n\t\t\t"size"\t\t"1"\n'
            '\t\t}\n\t}\n}\n')


class VdfTest(TempDirTest):
    def test_nested_values_and_escaped_paths(self):
        data = vdf.loads('"libraryfolders"\n{\n  "0"\n  {\n    "path"  "C:\\\\Program Files (x86)\\\\Steam"\n'
                         '    // a comment\n    "apps" { "2694490" "154325097553" }\n  }\n}\n')
        lib = data["libraryfolders"]["0"]
        self.assertEqual(lib["path"], "C:\\Program Files (x86)\\Steam")
        self.assertEqual(lib["apps"]["2694490"], "154325097553")

    def test_broken_file_does_not_raise(self):
        self.assertEqual(vdf.loads('"AppState" { "appid" '), {"AppState": {}})


class SteamTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.root, self.lib2 = self.tmp / "Steam", self.tmp / "SteamLibrary"
        (self.root / "steamapps").mkdir(parents=True)
        (self.lib2 / "steamapps").mkdir(parents=True)
        lib2 = str(self.lib2).replace("\\", "\\\\")
        (self.root / "steamapps" / "libraryfolders.vdf").write_text(
            f'"libraryfolders"\n{{\n "0" {{ "path" "{str(self.root).replace(chr(92), chr(92) * 2)}" }}\n'
            f' "1" {{ "path" "{lib2}" }}\n}}\n', encoding="utf-8")
        (self.root / "steamapps" / "appmanifest_2694490.acf").write_text(
            acf(2694490, "Path of Exile 2", "Path of Exile 2", 154325097553, NOW - 3600), encoding="utf-8")
        (self.root / "steamapps" / "appmanifest_228980.acf").write_text(
            acf(228980, "Steamworks Common Redistributables", "Steamworks Shared", 128713194, 0), encoding="utf-8")
        (self.lib2 / "steamapps" / "appmanifest_570.acf").write_text(
            acf(570, "Old Game", "old", 5_000_000_000, 0), encoding="utf-8")

    def test_all_libraries_with_exact_size_and_play_date(self):
        found = {g.name: g for g in games.steam_games(self.root)}
        self.assertEqual(set(found), {"Path of Exile 2", "Steamworks Common Redistributables", "Old Game"})
        poe = found["Path of Exile 2"]
        self.assertEqual((poe.size, poe.source, poe.never_played), (154325097553, "Steam", False))
        self.assertAlmostEqual(poe.last_played, NOW - 3600, delta=2)
        self.assertEqual(poe.uninstall_url, "steam://uninstall/2694490")
        self.assertTrue(poe.location.endswith(os.path.join("steamapps", "common", "Path of Exile 2")))
        self.assertTrue(found["Steamworks Common Redistributables"].tool)
        self.assertTrue(found["Old Game"].never_played)  # from the second library (other drive)

    def test_library_listed_twice_is_read_once(self):
        with open(self.root / "steamapps" / "libraryfolders.vdf", "a", encoding="utf-8") as f:
            f.write(f'"x" {{ "path" "{str(self.root).replace(chr(92), chr(92) * 2)}" }}\n')
        self.assertEqual(len(games.steam_libraries(self.root)), 2)


class OtherLaunchersTest(TempDirTest):
    def test_epic_manifest(self):
        game_dir = self.tmp / "Epic" / "Fortnite"
        game_dir.mkdir(parents=True)
        manifests = self.tmp / "manifests"
        manifests.mkdir()
        (manifests / "a.item").write_text(json.dumps({"DisplayName": "Fortnite", "InstallLocation": str(game_dir),
                                                      "InstallSize": 12345, "AppName": "Fortnite",
                                                      "LaunchExecutable": "Fortnite.exe"}), encoding="utf-8")
        (manifests / "broken.item").write_text("{not json", encoding="utf-8")
        [g] = games.epic_games(manifests)
        self.assertEqual((g.name, g.size, g.source, g.uninstall_url), ("Fortnite", 12345, "Epic Games", ""))
        self.assertTrue(g.exe.endswith("Fortnite.exe"))

    def test_xbox_games_folder(self):
        (self.tmp / "XboxGames" / "Forza Horizon 6" / "Content").mkdir(parents=True)
        (self.tmp / "XboxGames" / "GameSave").mkdir()
        names = [g.name for g in games.xbox_games([str(self.tmp)])]
        self.assertEqual(names, ["Forza Horizon 6"])


class RecogniseGamesTest(TempDirTest):
    def test_is_game(self):
        self.assertTrue(games.is_game("Path of Exile 2", "", "", '"C:\\Steam\\steam.exe" steam://uninstall/2694490'))
        self.assertTrue(games.is_game("Overwatch", "Blizzard Entertainment", "C:\\Overwatch", "x.exe"))
        self.assertTrue(games.is_game("Some Game", "", "D:\\GOG Games\\Some Game", "unins000.exe"))
        self.assertFalse(games.is_game("Battle.net", "Blizzard Entertainment", "C:\\Battle.net", "x.exe"))
        self.assertFalse(games.is_game("GIMP 3.0.4", "The GIMP Team", "C:\\Program Files\\GIMP 3", "x.exe"))

    def test_is_unused(self):
        day = 86400
        self.assertTrue(games.is_unused(NOW - 200 * day, False, 0, 180, NOW))
        self.assertFalse(games.is_unused(NOW - 10 * day, False, 0, 180, NOW))
        self.assertTrue(games.is_unused(0, True, NOW - 300 * day, 180, NOW))   # never played, installed long ago
        self.assertFalse(games.is_unused(0, True, NOW - 5 * day, 180, NOW))    # never played, but just installed
        self.assertFalse(games.is_unused(0, False, 0, 180, NOW))              # no data at all: don't guess


class HonestUninstallTest(TempDirTest):
    def run_strategy(self, items, code=0):
        log = DeletionLog(self.tmp / "dziennik.txt")
        report = DeletionReport()
        ctx = DeletionContext(self.cancel, self.progress, SafetyPolicy(FakeSettings()), log,
                              PackageLog(self.tmp / "p.txt"), report)
        with mock.patch.object(UninstallStrategy, "_run", staticmethod(lambda _cmd, _cancel: code)), \
                mock.patch("os.startfile", create=True) as startfile:
            UninstallStrategy().run(items, ctx)
        return report, log.entries(), startfile

    def test_steam_game_is_handed_over_not_logged_as_freed(self):
        item = CleanupItem("Path of Exile 2", [], mode=Mode.UNINSTALL, size=10 ** 11,
                           meta={"uninstall_url": "steam://uninstall/2694490", "source": "Steam"})
        report, entries, startfile = self.run_strategy([item])
        startfile.assert_called_once_with("steam://uninstall/2694490")
        self.assertEqual(report.handed_over, [("Path of Exile 2", "Steam")])
        self.assertEqual(entries, [])

    def test_program_still_on_disk_is_not_counted(self):
        folder = os.path.dirname(self.write("App/big.bin", b"x" * 10_000))
        item = CleanupItem("App", [folder], mode=Mode.UNINSTALL, size=10_000, meta={"uninstall": "unins.exe"})
        report, entries, _s = self.run_strategy([item])
        self.assertEqual((report.count, report.not_removed, entries), (0, ["App"], []))

    def test_removed_program_is_logged(self):
        item = CleanupItem("Gone", [str(self.tmp / "Gone")], mode=Mode.UNINSTALL, size=500,
                           meta={"uninstall": "unins.exe"})
        report, entries, _s = self.run_strategy([item])
        self.assertEqual(report.count, 1)
        self.assertEqual([(e.how, e.path) for e in entries], [(DeletionLog.ODINSTALOWANO, "Gone")])

    def test_failed_uninstaller_is_not_logged(self):
        item = CleanupItem("Cancelled", [], mode=Mode.UNINSTALL, size=500, meta={"uninstall": "unins.exe"})
        report, entries, _s = self.run_strategy([item], code=1602)
        self.assertEqual((report.count, entries), (0, []))
        self.assertEqual(len(report.errors), 1)


if __name__ == "__main__":
    import unittest
    unittest.main()
