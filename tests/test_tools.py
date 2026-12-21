"""Startup programs, winget updates, compression, restore points, Windows cleanup and GPU/game caches.
Nothing real is changed or started: the registry, winget, compact.exe, DISM and PowerShell are all faked."""
import datetime as dt
import struct
import threading
import unittest
from unittest import mock

from tidyscope import compression, restore_point
from tidyscope.models import Mode, Risk
from tidyscope.scanners import gpu_game_caches, startup, windows_cleanup, winget
from tidyscope.gui.tabs.startup import risk_of


class StartupTest(unittest.TestCase):
    def test_on_off_bytes_like_task_manager(self):
        self.assertTrue(startup.is_enabled(None))                       # no value = on
        self.assertTrue(startup.is_enabled(bytes([2]) + bytes(11)))
        self.assertTrue(startup.is_enabled(bytes([6]) + bytes(11)))
        self.assertFalse(startup.is_enabled(bytes([3]) + bytes(11)))
        self.assertFalse(startup.is_enabled(bytes([7]) + bytes(11)))
        on, off = startup.approved_value(True), startup.approved_value(False, now=1_700_000_000)
        self.assertEqual((len(on), len(off)), (12, 12))
        self.assertTrue(startup.is_enabled(on))
        self.assertFalse(startup.is_enabled(off))
        filetime = struct.unpack("<Q", off[4:])[0]
        self.assertAlmostEqual(filetime / 10_000_000 - 11_644_473_600, 1_700_000_000, delta=1)

    def test_exe_from_command(self):
        self.assertEqual(startup.exe_from_command('"C:\\Program Files (x86)\\Steam\\steam.exe" -silent'),
                         "C:\\Program Files (x86)\\Steam\\steam.exe")
        self.assertEqual(startup.exe_from_command("C:\\Tools\\app.exe /min"), "C:\\Tools\\app.exe")
        self.assertEqual(startup.exe_from_command("1234567"), "")  # odd values that aren't commands
        self.assertEqual(startup.exe_from_command("C:\\Program Files\\Google\\Play Games\\Service\\gpg.exe --svc"),
                         "C:\\Program Files\\Google\\Play Games\\Service\\gpg.exe")  # unquoted path with spaces

    def test_risk(self):
        e = startup.StartupEntry
        self.assertEqual(risk_of(e("SecurityHealth", "x.exe", "run_machine", exe="SecurityHealthSystray.exe")),
                         Risk.CAREFUL)
        self.assertEqual(risk_of(e("RtkAudUService", "x", "run_machine", exe="RtkAudUService64.exe")), Risk.CAREFUL)
        self.assertEqual(risk_of(e("Discord", "x", "run_user", exe="C:\\Discord\\Update.exe")), Risk.SAFE)
        self.assertEqual(risk_of(e("AF_uuid_1", "abc", "run_user")), Risk.CHECK)  # unknown: no program behind it

    def test_set_enabled_writes_task_managers_switch(self):
        entry = startup.StartupEntry("Discord", "x", "run_user")
        with mock.patch("winreg.CreateKeyEx") as create, mock.patch("winreg.SetValueEx") as set_value:
            create.return_value.__enter__.return_value = "KEY"
            startup.set_enabled(entry, False)
        args = set_value.call_args[0]
        self.assertEqual(args[0], "KEY")
        self.assertEqual(args[1], "Discord")
        self.assertFalse(startup.is_enabled(args[4]))
        self.assertFalse(entry.enabled)
        self.assertTrue(create.call_args[0][1].endswith(r"StartupApproved\Run"))

    def test_machine_wide_entries_need_admin(self):
        self.assertTrue(startup.StartupEntry("x", "y", "run_machine32").machine_wide)
        self.assertFalse(startup.StartupEntry("x", "y", "folder_user").machine_wide)


WINGET_EN = ("\r   - \r   \\ \r"
             "Name                                 Id                        Version      Available    Source\n"
             "---------------------------------------------------------------------------------------------------\n"
             "Microsoft Visual Studio Code         Microsoft.VisualStudioCode 1.139.1      1.149.1      winget\n"
             "Python Launcher                      Python.Launcher           < 3.14.7     3.15.3       winget\n"
             "VLC media player                     VideoLAN.VLC              3.0.23       3.0.24       winget\n"
             "3 upgrades available.\n")
WINGET_PL = ("Nazwa                Identyfikator      Wersja   Dostępne  Źródło\n"
             "------------------------------------------------------------------\n"
             "Paint.NET            dotPDN.PaintDotNet 5.1.12   5.2.1     winget\n"
             "\n"
             "Dostępne uaktualnienia: 1.\n")


class WingetTest(unittest.TestCase):
    def test_parse_english_table_with_spinner(self):
        ups = winget.parse_upgrades(WINGET_EN)
        self.assertEqual([u.package_id for u in ups],
                         ["Microsoft.VisualStudioCode", "Python.Launcher", "VideoLAN.VLC"])
        self.assertEqual((ups[0].version, ups[0].available), ("1.139.1", "1.149.1"))
        self.assertEqual(ups[1].version, "< 3.14.7")

    def test_parse_other_language(self):
        [u] = winget.parse_upgrades(WINGET_PL)
        self.assertEqual((u.name, u.package_id, u.available), ("Paint.NET", "dotPDN.PaintDotNet", "5.2.1"))

    def test_garbage(self):
        self.assertEqual(winget.parse_upgrades("No installed package found matching input criteria."), [])

    def test_upgrade_never_accepts_source_terms(self):
        cmd = winget.upgrade_command("VideoLAN.VLC")
        self.assertIn("--accept-package-agreements", cmd)       # the user agreed in TidyScope's confirmation
        self.assertNotIn("--accept-source-agreements", cmd)     # source terms: only the user, in a terminal
        self.assertEqual(cmd[cmd.index("--id") + 1], "VideoLAN.VLC")
        self.assertIn("--exact", cmd)


class FakeSettings:
    def __init__(self):
        self.data = {}
        self.saved = 0

    def save(self):
        self.saved += 1


class CompressionTest(unittest.TestCase):
    def test_commands(self):
        self.assertEqual(compression.compress_command("D:\\Games\\X"),
                         ["compact.exe", "/c", "/s:D:\\Games\\X", "/exe:XPRESS16K", "/i", "/q"])
        self.assertEqual(compression.uncompress_command("D:\\Games\\X")[:3], ["compact.exe", "/u", "/s:D:\\Games\\X"])

    def test_compress_records_saved_space_and_undo_removes_it(self):
        fake, free = FakeSettings(), iter([100, 350])
        with mock.patch.object(compression, "SETTINGS", fake), \
                mock.patch.object(compression, "_run", return_value=0), \
                mock.patch.object(compression, "disk_free", lambda _p: next(free)):
            saved = compression.compress("D:\\Games\\X", "X", threading.Event())
            self.assertEqual(saved, 250)
            self.assertEqual(compression.record_for("D:\\Games\\X")["saved"], 250)
            self.assertTrue(compression.uncompress("D:\\Games\\X", threading.Event()))
            self.assertIsNone(compression.record_for("D:\\Games\\X"))
        self.assertEqual(fake.saved, 2)

    def test_cancelled_compression_is_not_recorded(self):
        fake = FakeSettings()
        with mock.patch.object(compression, "SETTINGS", fake), \
                mock.patch.object(compression, "_run", return_value=-1), \
                mock.patch.object(compression, "disk_free", lambda _p: 0):
            compression.compress("D:\\Games\\Y", "Y", threading.Event())
        self.assertEqual(fake.data, {})


class RestorePointTest(unittest.TestCase):
    NOW = dt.datetime(2026, 12, 15, 12, 0)

    def test_results(self):
        ok, msg = restore_point.describe_result("2026-12-15 11:58", self.NOW)
        self.assertTrue(ok)
        ok, msg = restore_point.describe_result("2026-12-15 01:00", self.NOW)   # Windows' once-a-day limit
        self.assertTrue(ok)
        self.assertIn("2026-12-15 01:00", msg)
        self.assertFalse(restore_point.describe_result("2026-12-01 10:00", self.NOW)[0])
        self.assertFalse(restore_point.describe_result("", self.NOW)[0])       # System Protection off

    def test_powershell_error(self):
        with mock.patch.object(restore_point, "run_powershell", side_effect=RuntimeError("access denied")):
            self.assertEqual(restore_point.create(), (False, "access denied"))


DISM = """
Component Store (WinSxS) information:

Windows Explorer Reported Size of Component Store : 9.85 GB
Actual Size of Component Store : 9.62 GB
    Shared with Windows : 6.01 GB
    Backups and Disabled Features : 3.37 GB
    Cache and Temporary Data :  245.47 MB
Number of Reclaimable Packages : 4
Component Store Cleanup Recommended : Yes
"""


class WindowsCleanupTest(unittest.TestCase):
    def test_component_store(self):
        recommended, size = windows_cleanup.parse_component_store(DISM)
        self.assertTrue(recommended)
        self.assertAlmostEqual(size, 3.37 * (1 << 30) + 245.47 * (1 << 20), delta=1 << 20)
        self.assertEqual(windows_cleanup.parse_component_store(DISM.replace(": Yes", ": No"))[0], False)

    def test_cleanmgr_touches_only_its_own_profile(self):
        script = windows_cleanup.cleanmgr_script("Previous Installations")
        self.assertIn(r"VolumeCaches\Previous Installations", script)
        self.assertIn("StateFlags7417", script)
        self.assertIn("/sagerun:7417", script)
        self.assertIn("Remove-ItemProperty", script)  # the flag is removed again afterwards


class GpuGameCachesTest(unittest.TestCase):
    def test_shader_caches_keep_recent_files(self):
        with mock.patch.object(gpu_game_caches, "steam_library_folders", return_value=[]):
            items = {i.name: i for i in gpu_game_caches.gpu_game_locations()}
        nvidia = next(i for n, i in items.items() if "NVIDIA" in n and "DirectX" in n)
        self.assertEqual((nvidia.mode, nvidia.min_age, nvidia.risk), (Mode.CONTENTS, 30, Risk.SAFE))
        steam_dl = next(i for n, i in items.items() if "Steam" in n and i.risk == Risk.CHECK)
        self.assertEqual(steam_dl.min_age, 7)
        self.assertTrue(all(i.mode == Mode.CONTENTS for i in items.values()))  # never whole folders


if __name__ == "__main__":
    unittest.main()
