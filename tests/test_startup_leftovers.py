"""Background tasks and services in Startup, leftovers of uninstalled programs, the hibernation file.
Nothing real is changed: schtasks, sc, the registry and PowerShell are faked; leftovers use temporary folders."""
import os
import time
import unittest
from unittest import mock

from tests.helpers import TempDirTest
from tidyscope.i18n import _
from tidyscope.models import Mode, Risk
from tidyscope.scanners import leftovers, startup, windows_cleanup
from tidyscope.gui.tabs.startup import risk_of


class FakeSettings:
    def __init__(self, data=None):
        self.data = data or {}
        self.saved = 0

    def save(self):
        self.saved += 1


TASKS = [
    {"path": "\\", "name": "GoogleUpdaterTaskSystem{7049A70B-5FB0-4DF5-BA1E-A52C81F2FEA9}", "state": "Ready",
     "user": "SYSTEM", "level": "Highest", "triggers": ["Logon", "Daily"],
     "actions": ['"C:\\Program Files (x86)\\Google\\GoogleUpdater\\updater.exe" --wake'], "last": 1_700_000_000},
    {"path": "\\Ubisoft\\", "name": "Ubisoft Connect Background Update", "state": "Ready", "user": "PC\\Jan",
     "level": "Limited", "triggers": ["Daily"], "actions": ["C:\\Ubisoft\\upc.exe /update"], "last": 0},
    {"path": "\\", "name": "OneDrive Startup Task-S-1-5-21-1-2-3-1001", "state": "Disabled", "user": "Jan",
     "level": "Limited", "triggers": ["Logon"], "actions": ["C:\\OneDrive\\OneDriveLauncher.exe"], "last": 0},
    "garbage", {"name": ""},
]


class TasksTest(unittest.TestCase):
    def test_parse(self):
        google, ubisoft, onedrive = startup.parse_tasks(TASKS, user="Jan")
        self.assertEqual(google.label, startup.task_label("\\GoogleUpdateTaskMachineUA"))  # a readable name
        self.assertEqual(google.when, f"{startup.TRIGGERS['Logon']}, {startup.TRIGGERS['Daily']}")
        self.assertTrue(google.machine_wide)                                  # SYSTEM task → admin only
        self.assertEqual((google.reason, risk_of(google)), ("browser", Risk.CAREFUL))
        self.assertEqual(ubisoft.label, "Ubisoft: Ubisoft Connect Background Update")
        self.assertFalse(ubisoft.machine_wide)                                # the user's own task
        self.assertEqual((ubisoft.reason, risk_of(ubisoft)), ("updater", Risk.SAFE))
        self.assertNotIn("S-1-5", onedrive.label)                              # no account SID
        self.assertEqual(startup.task_label("\\Vendor Sync Task-S-1-5-21-1-2-3-1001"), "Vendor Sync Task")
        self.assertFalse(onedrive.enabled)
        self.assertEqual(startup.parse_tasks({"name": "x", "path": "\\"})[0].name, "\\x")  # one task, not a list

    def test_readable_names(self):
        self.assertNotIn("Task", startup.task_label("\\BraveSoftwareUpdateTaskMachineCore{6F30DB20-9D35-4DBA-8920-578EA03940D1}"))
        self.assertTrue(startup.task_label("\\OperaSoftwareUpdateTaskMachineUA").startswith("Opera "))  # any vendor
        self.assertEqual(startup.task_label("\\Winhance\\BloatRemoval"), "Winhance: BloatRemoval")

    def test_lookalikes_get_told_apart(self):
        core, ua = startup.parse_tasks([
            {"path": "\\", "name": "BraveSoftwareUpdateTaskMachineCore", "triggers": ["Logon", "Daily"]},
            {"path": "\\", "name": "BraveSoftwareUpdateTaskMachineUA", "triggers": ["Daily"]}])
        a = startup.StartupEntry("GamingServices", "x.exe", "service", extra={"display": "Gaming Services"})
        b = startup.StartupEntry("GamingServicesNet", "y.exe", "service", extra={"display": "Gaming Services"})
        one = startup.StartupEntry("Steam", "steam.exe", "run_user")
        labels = startup.distinct_labels([core, ua, a, b, one])
        self.assertEqual(len(set(labels.values())), 5)
        self.assertTrue(labels[id(b)].endswith("(GamingServicesNet)"))
        self.assertTrue(labels[id(ua)].endswith(f"({startup.TRIGGERS['Daily']})"))
        self.assertEqual(labels[id(one)], "Steam")                       # unique names stay as they are

    def test_what_it_is(self):
        from tidyscope.gui.tabs.startup import what_text
        script = startup.StartupEntry("\\Winhance\\BloatRemoval", "powershell.exe -File x.ps1", "task",
                                      exe="powershell.exe", extra={"author": "Winhance"})
        self.assertIn("powershell.exe", what_text(script))
        folder = os.path.join(os.environ.get("ProgramFiles", "C:\\Program Files"), "Google", "Play Games", "1.0", "s.exe")
        svc = startup.StartupEntry("gpg", folder, "service", exe=folder)
        self.assertIn(os.path.join("Google", "Play Games"), what_text(svc))
        self.assertEqual(what_text(startup.StartupEntry("AF_x", "abc", "run_user")), _("Nieznany program"))

    def test_switch_uses_schtasks(self):
        task = startup.parse_tasks(TASKS)[1]
        self.assertEqual(startup.task_command(task, False),
                         ["schtasks.exe", "/Change", "/TN", "\\Ubisoft\\Ubisoft Connect Background Update", "/DISABLE"])
        with mock.patch("subprocess.run") as run:
            run.return_value = mock.Mock(returncode=0, stdout="", stderr="")
            startup.set_enabled(task, False)
        self.assertEqual(run.call_args[0][0][-1], "/DISABLE")
        self.assertFalse(task.enabled)

    def test_failure_is_reported(self):
        task = startup.parse_tasks(TASKS)[0]
        with mock.patch("subprocess.run") as run:
            run.return_value = mock.Mock(returncode=1, stdout="", stderr="ERROR: Access is denied.")
            with self.assertRaises(OSError):
                startup.set_enabled(task, False)
        self.assertTrue(task.enabled)

    def test_powershell_error_gives_no_tasks(self):
        with mock.patch.object(startup, "run_powershell", side_effect=RuntimeError("x")):
            self.assertEqual(startup.read_tasks(), [])


class ServicesTest(unittest.TestCase):
    OWN = 0x10

    def entry(self, name, start=2, image='"C:\\Program Files\\Vendor\\svc.exe"', off=None, **values):
        return startup.service_entry(name, {"Type": self.OWN, "Start": start, "ImagePath": image, **values}, off or {})

    def test_only_other_companies_automatic_services(self):
        self.assertIsNotNone(self.entry("LGHUBUpdaterService", DisplayName="LGHUB Updater Service"))
        self.assertIsNone(self.entry("x", image="C:\\Windows\\system32\\svchost.exe -k netsvcs"))  # Windows' own
        self.assertIsNone(self.entry("x", start=3))                       # already manual – not ours
        self.assertIsNone(self.entry("x", start=4))                       # disabled
        self.assertIsNone(startup.service_entry("drv", {"Type": 1, "Start": 2, "ImagePath": "x.sys"}, {}))  # driver
        mine = self.entry("x", start=3, off={"x": "auto"})                 # switched to manual by TidyScope
        self.assertFalse(mine.enabled)

    def test_risk(self):
        self.assertEqual(risk_of(self.entry("LGHUBUpdaterService", DisplayName="LGHUB Updater Service")), Risk.SAFE)
        self.assertEqual(risk_of(self.entry("WinDefend")), Risk.CAREFUL)
        self.assertEqual(risk_of(self.entry("NvContainerLocalSystem", DisplayName="NVIDIA LocalSystem Container")),
                         Risk.CAREFUL)
        self.assertEqual(risk_of(self.entry("edgeupdate", DisplayName="Microsoft Edge Update Service")), Risk.CAREFUL)
        self.assertEqual(risk_of(self.entry("mosquitto", DisplayName="Mosquitto Broker")), Risk.CHECK)
        self.assertTrue(self.entry("x").machine_wide)
        self.assertEqual(self.entry("x", DisplayName="@oem.dll,-101").label, "x")  # unreadable resource name
        self.assertEqual(self.entry("x", Description="Keeps the wheel firmware").extra["about"], "Keeps the wheel firmware")
        self.assertEqual(self.entry("x", Description="@x.dll,-2").extra["about"], "")

    def test_off_and_back_on_restores_delayed_start(self):
        svc = self.entry("brave", DelayedAutostart=1, DisplayName="Brave Update")
        fake = FakeSettings()
        with mock.patch.object(startup, "SETTINGS", fake), mock.patch("subprocess.run") as run:
            run.return_value = mock.Mock(returncode=0, stdout="", stderr="")
            startup.set_enabled(svc, False)
            self.assertEqual(run.call_args[0][0], ["sc.exe", "config", "brave", "start=", "demand"])
            self.assertEqual(fake.data["services_off"], {"brave": "delayed-auto"})
            svc.extra["delayed"] = False   # as read back after the switch (Manual has no delay)
            startup.set_enabled(svc, True)
            self.assertEqual(run.call_args[0][0], ["sc.exe", "config", "brave", "start=", "delayed-auto"])
        self.assertEqual(fake.data["services_off"], {})
        self.assertEqual(fake.saved, 2)


class LeftoversTest(TempDirTest):
    """Files can't be made “old” (Windows keeps their real creation date), so the cut-off date is moved instead:
    files written by the test count as old, a file dated in the future counts as “still in use”."""

    def make(self, rel, size=2 << 20, fresh=False):
        path = self.write(rel, b"x" * size)
        if fresh:
            later = time.time() + 3 * 86400
            os.utime(path, (later, later))
        return path

    def test_name_matching_is_lenient(self):
        known = leftovers.Known(names=["Spybot - Search & Destroy 2.9", "Ubisoft Connect", "Brave Software Inc",
                                       "Code"])
        self.assertTrue(known.name_matches("Spybot - Search & Destroy 2"))
        self.assertTrue(known.name_matches("Ubisoft Game Launcher"))      # same publisher's first word
        self.assertTrue(known.name_matches("BraveSoftware"))
        self.assertTrue(known.name_matches("Qt"))                         # too short to tell → kept
        self.assertFalse(known.name_matches("Godot"))
        self.assertFalse(known.name_matches("CapCut"))

    def test_used_inside(self):
        known = leftovers.Known(paths=[str(self.tmp / "Tool" / "bin" / "tool.exe")])
        self.assertTrue(known.used_inside(str(self.tmp / "Tool")))
        self.assertFalse(known.used_inside(str(self.tmp / "Too")))

    def test_inspect(self):
        cutoff = time.time() + 86400
        self.make("Old/data.bin")
        info = leftovers.inspect(str(self.tmp / "Old"), cutoff)
        self.assertEqual((info["size"], info["programs"], info["saves"]), (2 << 20, False, False))
        self.make("Fresh/data.bin", fresh=True)
        self.assertIsNone(leftovers.inspect(str(self.tmp / "Fresh"), cutoff))       # still in use
        self.make("Driver/x.inf", 10)
        self.assertIsNone(leftovers.inspect(str(self.tmp / "Driver"), cutoff))      # a driver package
        self.make("Game/Saved/SaveGames/slot1.sav")
        self.make("Game/game.exe", 10)
        info = leftovers.inspect(str(self.tmp / "Game"), cutoff)
        self.assertTrue(info["saves"] and info["programs"])
        item = leftovers.leftover_item(str(self.tmp / "Game"), False, "AppData\\Local", info)
        self.assertEqual((item.risk, item.mode, item.meta["group"]), (Risk.CAREFUL, Mode.WHOLE, "leftover"))

    def test_scan(self):
        root = self.tmp / "AppData"
        for rel in ("Godot/editor_data.bin", "Spybot/x.bin", "Microsoft/x.bin", "Used/x.bin", "Tiny/x.bin"):
            self.make("AppData/" + rel, 10 if rel.startswith("Tiny") else 2 << 20)
        known = leftovers.Known(names=["Spybot"], paths=[str(root / "Used" / "app.exe")])
        with mock.patch.object(leftovers, "roots", return_value=[(root, False, "AppData\\Roaming")]), \
                mock.patch.object(leftovers, "collect_known", return_value=known), \
                mock.patch.object(leftovers, "UNCHANGED_DAYS", -1):
            items = leftovers.scan_leftovers([], [], self.cancel, self.progress)
        self.assertEqual([i.name for i in items], ["Godot"])
        self.assertEqual(items[0].risk, Risk.CHECK)
        self.assertEqual(items[0].paths, [str(root / "Godot")])

    def test_own_flutter_app_data_is_not_a_leftover(self):
        root = self.tmp / "Roaming"
        self.make("Roaming/com.example.my_app/shared_prefs.json")
        with mock.patch.object(leftovers, "roots", return_value=[(root, False, "AppData\\Roaming")]):
            self.assertEqual(leftovers.candidates(leftovers.Known()), [])


class HibernationTest(unittest.TestCase):
    GB = 1 << 30

    def test_full_file_can_also_be_shrunk(self):
        off, shrink = windows_cleanup.hibernation_items(int(12.8 * self.GB), 32 * self.GB)
        self.assertEqual(off.command, ["powercfg", "/hibernate", "off"])
        self.assertEqual(off.risk, Risk.CHECK)
        self.assertEqual(shrink.risk, Risk.SAFE)
        self.assertIn("/type reduced", shrink.command[-1])
        self.assertIn("Test-Path", shrink.command[-1])       # nothing to shrink if “turn off” already ran
        self.assertAlmostEqual(shrink.size, 6.4 * self.GB, delta=0.01 * self.GB)
        self.assertTrue(shrink.estimate)

    def test_reduced_file_only_turns_off(self):
        self.assertEqual(len(windows_cleanup.hibernation_items(int(6.4 * self.GB), 32 * self.GB)), 1)
        self.assertEqual(len(windows_cleanup.hibernation_items(5 * self.GB, 0)), 1)  # RAM unknown


if __name__ == "__main__":
    unittest.main()
