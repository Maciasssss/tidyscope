"""The “Updates” rules (sections, states, Windows Update offers) and old driver copies in the driver store.
Sample data and temporary folders only – PowerShell, Windows Update and the real driver store are never touched."""
import os
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import TempDirTest
from tests.test_drivers import DRIVERS_JSON, HW, UPDATES_JSON
from tidyscope.scanners import driver_store as ds
from tidyscope.scanners import drivers as drv
from tidyscope.scanners import update_advisor as adv
from tidyscope.scanners.winget import Upgrade


def driver(name, cls, provider="Maker", version="1.0", date="2026-01-01", **kw):
    return drv.Driver(name, cls, provider, kw.get("maker", provider), version, date, kw.get("inf", "oem1.inf"),
                      kw.get("hwid", "HW\\" + name), kw.get("devid", "DEV\\" + name))


class SectionTest(unittest.TestCase):
    def test_sections_by_hardware(self):
        cases = [
            (driver("NVIDIA GeForce RTX 3070 Ti", "DISPLAY", "NVIDIA"), adv.SEC_GPU),
            (driver("Microsoft Basic Display Adapter", "DISPLAY", "Microsoft"), adv.SEC_GPU),
            (driver("Realtek High Definition Audio", "MEDIA", "Realtek"), adv.SEC_AUDIO),
            (driver("Logitech PRO X Wireless Gaming Headset", "HIDCLASS", "Microsoft"), adv.SEC_AUDIO),
            (driver("AMD GPIO Controller", "SYSTEM", "Advanced Micro Devices, Inc"), adv.SEC_CPU),
            (driver("MSI Software Component Interface", "SYSTEM", "Micro-Star INT'L CO., LTD."), adv.SEC_BOARD),
            (driver("PCI Express Root Port", "SYSTEM", "Microsoft"), adv.SEC_SYSTEM),
            (driver("Samsung SSD 980 PRO 1TB", "DISKDRIVE", "Microsoft"), adv.SEC_STORAGE),
            (driver("Intel(R) Wi-Fi 6 AX200", "NET", "Intel"), adv.SEC_NET),
            (driver("TAP-Windows Adapter V9", "NET", "TAP-Windows Provider V9"), adv.SEC_OTHER),
            (driver("Logitech G HUB Virtual Keyboard", "KEYBOARD", "Logitech"), adv.SEC_DEVICES),
            (driver("Fanatec Wheel", "FANATEC GAMING DEVICES", "Fanatec"), adv.SEC_DEVICES),
        ]
        for d, section in cases:
            with self.subTest(d.name):
                self.assertEqual(adv.section_of(d), section)

    def test_every_section_has_a_label(self):
        self.assertEqual({s for s, _label in adv.SECTIONS},
                         {adv.SEC_PROGRAMS, adv.SEC_GPU, adv.SEC_CPU, adv.SEC_AUDIO, adv.SEC_BOARD, adv.SEC_NET,
                          adv.SEC_STORAGE, adv.SEC_DEVICES, adv.SEC_OTHER, adv.SEC_SYSTEM})


class RulesTest(unittest.TestCase):
    def entry(self, d, update=None, checked=True, error=None):
        return adv.driver_entry(adv.Context(d, HW, update, checked, error, drv.maker_link(d, HW)))

    def test_first_matching_rule_wins(self):
        gpu = driver("NVIDIA GeForce RTX 3070 Ti", "DISPLAY", "NVIDIA", "32.0.16.2140")
        self.assertEqual(self.entry(gpu).state, adv.State.CHECK)  # the maker's app has newer ones
        offer = drv.DriverUpdate("NVIDIA Display (32.0.16.9999)", gpu.name, "NVIDIA", "Display", "2026-12-01", "x")
        self.assertEqual(self.entry(gpu, offer).state, adv.State.RECOMMENDED)
        generic = driver("Microsoft Basic Display Adapter", "DISPLAY", "Microsoft")
        self.assertEqual(self.entry(generic).state, adv.State.RECOMMENDED)
        self.assertEqual(self.entry(driver("PCI Express Root Port", "SYSTEM", "Microsoft")).state, adv.State.AUTO)
        self.assertEqual(self.entry(driver("WAN Miniport (IP)", "NET", "Microsoft")).state, adv.State.OK)

    def test_old_drivers(self):
        old_net = driver("Realtek PCIe GbE Family Controller", "NET", "Realtek", date="2019-02-02")
        e = self.entry(old_net)
        self.assertEqual(e.state, adv.State.CHECK)  # old, and the board maker has a page for it
        self.assertIn("2019", e.status)
        app_driver = driver("Some Wheel", "HIDCLASS", "WheelCo", date="2018-01-01")
        self.assertEqual(self.entry(app_driver).state, adv.State.OK)  # no page to point to: nothing to do

    def test_without_windows_update(self):
        e = self.entry(driver("Some Wheel", "HIDCLASS", "WheelCo"), checked=False, error="offline")
        self.assertEqual(e.state, adv.State.UNKNOWN)
        self.assertEqual(self.entry(driver("Some Wheel", "HIDCLASS", "WheelCo")).state, adv.State.OK)


class PlanTest(unittest.TestCase):
    def data(self, **kw):
        out = {"drivers": drv.parse_drivers(DRIVERS_JSON), "hardware": HW, "updates": drv.parse_updates(UPDATES_JSON),
               "checked": True, "update_error": None,
               "programs": [Upgrade("Visual Studio Code", "Microsoft.VisualStudioCode", "1.96.4", "1.97.2")],
               "programs_error": None, "old_packages": []}
        out.update(kw)
        return out

    def test_offers_newer_older_and_loose(self):
        entries = adv.plan(self.data())
        by_name = {e.name: e for e in entries}
        # MSI 1.0.0.16 > 1.0.0.15 installed → recommended on the device's own row
        self.assertEqual(by_name["MSI Software Component Interface"].state, adv.State.RECOMMENDED)
        # Realtek offer 1100.0.0.1 < 1168… installed → an unnecessary offer, the device itself stays as it was
        older = by_name["Realtek Net Driver Update (1100.0.0.1)"]
        self.assertEqual(older.state, adv.State.SKIP)
        self.assertEqual(older.section, adv.SEC_NET)
        # SteelSeries matches no listed device → still recommended (Windows Update only offers what fits this PC)
        self.assertEqual(by_name["SteelSeries ApS Extension Driver Update (1.0.19.0)"].state, adv.State.RECOMMENDED)

    def test_programs_bios_cpu_and_counts(self):
        entries = adv.plan(self.data())
        by_name = {e.name: e for e in entries}
        code = by_name["Visual Studio Code"]
        self.assertEqual((code.section, code.state, code.package_id),
                         (adv.SEC_PROGRAMS, adv.State.RECOMMENDED, "Microsoft.VisualStudioCode"))
        bios = next(e for e in entries if e.name.startswith("BIOS"))
        self.assertEqual(bios.state, adv.State.CAREFUL)  # never “recommended” – only with a reason
        self.assertEqual(by_name[HW.cpu].section, adv.SEC_CPU)
        counts = adv.counts(entries)
        self.assertEqual(counts["all"], len(entries))
        self.assertEqual(counts["all"], counts["recommended"] + counts["ok"] + counts["skip"])

    def test_winget_error_is_shown(self):
        entries = adv.plan(self.data(programs=[], programs_error="no winget"))
        err = [e for e in entries if e.section == adv.SEC_PROGRAMS]
        self.assertEqual([e.state for e in err], [adv.State.UNKNOWN])

    def test_old_copies_are_unnecessary(self):
        pkg = ds.DriverPackage("nv_dispi.inf", Path("C:/x/nv_dispi.inf_amd64_1"), 0, "oem5.inf", "32.0.15.7652",
                               "2025-06-15", "NVIDIA", "karta graficzna", "display", 2_500_000_000)
        entries = adv.plan(self.data(old_packages=[pkg]))
        copy = next(e for e in entries if e.go_tab)
        self.assertEqual((copy.section, copy.state, copy.go_tab), (adv.SEC_GPU, adv.State.SKIP, "cache"))
        self.assertIn("576.52", copy.version)  # NVIDIA's own numbering


INF = """; sample
[Version]
Signature="$WINDOWS NT$"
Class=Display
Provider=%Maker%
DriverVer=06/15/2025,32.0.15.7652

[Strings]
Maker="NVIDIA"
"""


class DriverStoreTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.repo, self.infs = self.tmp / "FileRepository", self.tmp / "INF"
        self.repo.mkdir()
        self.infs.mkdir()

    def package(self, folder, inf, version, date, published=None, size=1000, mtime=None):
        d = self.repo / folder
        d.mkdir()
        text = INF.replace("06/15/2025,32.0.15.7652", f"{date},{version}") + f"; {folder}\n"
        (d / inf).write_text(text, encoding="utf-8")
        (d / "payload.bin").write_bytes(b"x" * size)
        if published:
            (self.infs / published).write_text(text, encoding="utf-8")  # Windows' oemNN.inf is an exact copy
        if mtime:
            os.utime(d, (mtime, mtime))

    def test_only_unused_older_third_party_versions(self):
        now = time.time()
        self.package("nv_dispi.inf_amd64_aaaa", "nv_dispi.inf", "32.0.15.7652", "06/15/2025", "oem5.inf", 3000, now - 300)
        self.package("nv_dispi.inf_amd64_bbbb", "nv_dispi.inf", "32.0.16.1692", "11/26/2026", "oem76.inf", 3000, now - 100)
        self.package("nv_dispi.inf_amd64_cccc", "nv_dispi.inf", "32.0.16.1062", "07/05/2026", "oem37.inf", 3000, now - 200)
        self.package("usb.inf_amd64_dddd", "usb.inf", "10.0.1", "06/21/2006", None, 10)    # Windows' own: never
        self.package("usb.inf_amd64_eeee", "usb.inf", "10.0.2", "06/21/2007", None, 10)
        self.package("solo.inf_amd64_ffff", "solo.inf", "1.0", "01/01/2020", "oem9.inf", 10)  # only one version
        old = ds.old_packages({"oem37.inf"}, threading.Event(), self.repo, self.infs)  # oem37 is in use
        self.assertEqual([p.published for p in old], ["oem5.inf"])  # newest (oem76) and in-use (oem37) stay
        p = old[0]
        self.assertEqual((p.version, p.date, p.provider, p.cls), ("32.0.15.7652", "2025-06-15", "NVIDIA", "display"))
        self.assertGreaterEqual(p.size, 3000)

    def test_item_uses_pnputil_without_force(self):
        p = ds.DriverPackage("nv_dispi.inf", self.repo / "x", 0, "oem5.inf", "32.0.15.7652", "2025-06-15", "NVIDIA",
                             "karta graficzna", "display", 2_000_000_000)
        item = ds.to_item(p)
        self.assertEqual(item.command, ["pnputil.exe", "/delete-driver", "oem5.inf"])
        self.assertNotIn("/force", item.command)
        self.assertTrue(item.meta["admin"])
        self.assertEqual(item.risk, "check")  # yellow: never selected by “select safe”

    def test_utf16_inf_and_unknown_provider(self):
        path = self.tmp / "u.inf"
        path.write_bytes(INF.encode("utf-16"))
        facts = ds.inf_facts(ds.read_text(path))
        self.assertEqual((facts["provider"], facts["version"]), ("NVIDIA", "32.0.15.7652"))
        self.assertEqual(ds.inf_facts("[Version]\nProvider=%Missing%\n")["provider"], "Missing")

    def test_source_lists_nothing_without_in_use_info(self):
        with mock.patch.object(ds, "REPOSITORY", self.repo), \
                mock.patch.object(ds, "in_use_infs", side_effect=RuntimeError("no WMI")):
            self.assertEqual(list(ds.old_driver_versions(threading.Event(), lambda _t: None)), [])


if __name__ == "__main__":
    unittest.main()
