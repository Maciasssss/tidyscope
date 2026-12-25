"""Drivers: reading, categories, matching Windows Update offers and where to get each driver.
Runs on sample data only – PowerShell and Windows Update are never called."""
import json
import threading
import time
import unittest
from unittest import mock

from tidyscope.scanners import drivers as drv

DRIVERS_JSON = json.dumps([
    {"name": "NVIDIA GeForce RTX 3070 Ti", "cls": "DISPLAY", "provider": "NVIDIA", "maker": "NVIDIA",
     "version": "32.0.16.2140", "date": "2026-11-21", "inf": "oem12.inf", "hwid": "PCI\\VEN_10DE&DEV_2482",
     "devid": "PCI\\VEN_10DE&DEV_2482&SUBSYS\\4&1"},
    {"name": "NVIDIA High Definition Audio", "cls": "MEDIA", "provider": "NVIDIA Corporation", "maker": "NVIDIA",
     "version": "1.4.6.6", "date": "2026-08-25", "inf": "oem3.inf", "hwid": "HDAUDIO\\FUNC_01", "devid": "HDAUDIO\\X"},
    {"name": "MSI Software Component Interface", "cls": "SYSTEM", "provider": "Micro-Star INT'L CO., LTD.",
     "maker": "MSI", "version": "1.0.0.15", "date": "2026-07-01", "inf": "oem40.inf", "hwid": "ACPI\\MBAD0001",
     "devid": "ACPI\\MBAD0001\\0"},
    {"name": "AMD SMBus", "cls": "SYSTEM", "provider": "Advanced Micro Devices, Inc", "maker": "AMD",
     "version": "5.12.0.44", "date": "2025-09-09", "inf": "oem5.inf", "hwid": "PCI\\VEN_1022&DEV_790B",
     "devid": "PCI\\VEN_1022&DEV_790B\\3"},
    {"name": "Realtek PCIe GbE Family Controller", "cls": "NET", "provider": "Realtek", "maker": "Realtek",
     "version": "1168.29.50.202", "date": "2019-02-02", "inf": "oem7.inf", "hwid": "PCI\\VEN_10EC&DEV_8168",
     "devid": "PCI\\VEN_10EC&DEV_8168\\1"},
    {"name": "Logitech G HUB Virtual Keyboard", "cls": "KEYBOARD", "provider": "Logitech", "maker": "Logitech",
     "version": "2026.0.0.0", "date": "2026-05-02", "inf": "oem9.inf", "hwid": "LGHUB\\KBD", "devid": "LGHUB\\KBD\\1"},
    {"name": "WAN Miniport (IP)", "cls": "NET", "provider": "Microsoft", "maker": "Microsoft",
     "version": "10.0.26100.1", "date": "2006-06-21", "inf": "netrasa.inf", "hwid": "ms_ndiswanip", "devid": "X"},
    {"name": "Volume", "cls": "VOLUME", "provider": "Microsoft", "version": "10.0", "date": "2006-06-21"},
    {"name": "AMD Ryzen 7 3700X 8-Core Processor", "cls": "PROCESSOR", "provider": "Microsoft", "version": "10.0"},
])
UPDATES_JSON = json.dumps([
    {"title": "Micro-Star INT'L CO., LTD. System Driver Update (1.0.0.16)", "model": "MSI Software Component Interface",
     "maker": "Micro-Star INT'L CO., LTD.", "cls": "OtherHardware", "date": "2026-07-07", "hwid": "acpi\\mbad0001",
     "size": 123456},
    {"title": "Realtek Net Driver Update (1100.0.0.1)", "model": "Realtek PCIe GbE Family Controller",
     "maker": "Realtek", "cls": "Net", "date": "2018-01-01", "hwid": "pci\\ven_10ec&dev_8168", "size": 1},
    {"title": "SteelSeries ApS Extension Driver Update (1.0.19.0)", "model": "SteelSeries GG Extension",
     "maker": "SteelSeries ApS", "cls": "Extension", "date": "2026-11-03", "hwid": "usb\\vid_1038&pid_1840"},
])
HW = drv.Hardware("Micro-Star International Co., Ltd", "B450 TOMAHAWK MAX (MS-7C02)", "3.K0", "2025-04-14",
                  "AMD Ryzen 7 3700X 8-Core Processor")


class ParseTest(unittest.TestCase):
    def test_drivers_and_categories(self):
        found = {d.name: d for d in drv.parse_drivers(DRIVERS_JSON)}
        self.assertNotIn("Volume", found)                                  # virtual entries are skipped
        self.assertNotIn("AMD Ryzen 7 3700X 8-Core Processor", found)     # CPU cores – shown once from hardware()
        self.assertEqual(found["NVIDIA GeForce RTX 3070 Ti"].category, drv.CAT_GPU)
        self.assertEqual(found["NVIDIA High Definition Audio"].category, drv.CAT_AUDIO)
        self.assertEqual(found["AMD SMBus"].category, drv.CAT_BOARD)
        self.assertEqual(found["WAN Miniport (IP)"].category, drv.CAT_WINDOWS)
        self.assertEqual(found["Logitech G HUB Virtual Keyboard"].category, drv.CAT_USB)

    def test_single_object_and_garbage(self):
        one = json.dumps({"name": "X", "cls": "NET", "provider": "Intel", "version": "1"})
        self.assertEqual(len(drv.parse_drivers(one)), 1)  # PowerShell returns an object, not a list, for one item
        self.assertEqual(drv.parse_drivers("not json"), [])
        self.assertEqual(drv.parse_updates(""), [])

    def test_generic_display_driver_is_flagged(self):
        [d] = drv.parse_drivers(json.dumps({"name": "Microsoft Basic Display Adapter", "cls": "DISPLAY",
                                            "provider": "Microsoft", "version": "10.0"}))
        self.assertEqual(d.category, drv.CAT_GPU)
        self.assertTrue(d.generic_gpu)

    def test_hardware(self):
        hw = drv.parse_hardware(json.dumps({"board_maker": "ASUSTeK", "board_model": "PRIME", "bios_version": "1",
                                            "bios_date": "2024-01-01", "cpu": " Intel Core i5 "}))
        self.assertEqual((hw.board_maker, hw.cpu), ("ASUSTeK", "Intel Core i5"))
        self.assertEqual(drv.parse_hardware("[]"), drv.Hardware())


class MatchTest(unittest.TestCase):
    def test_updates_match_devices_and_older_offers_are_ignored(self):
        drivers = drv.parse_drivers(DRIVERS_JSON)
        updates = drv.parse_updates(UPDATES_JSON)
        found, loose = drv.match_updates(drivers, updates)
        by_name = {d.name: found.get(id(d)) for d in drivers}
        self.assertEqual(by_name["MSI Software Component Interface"].version, "1.0.0.16")  # newer → offered
        self.assertIsNone(by_name["Realtek PCIe GbE Family Controller"])  # WU offers an OLDER one → not an update
        self.assertEqual([u.model for u in loose], ["SteelSeries GG Extension"])  # no listed device – still shown

    def test_versions(self):
        self.assertGreater(drv.version_tuple("1.0.0.16"), drv.version_tuple("1.0.0.15"))
        self.assertGreater(drv.version_tuple("1.10"), drv.version_tuple("1.9"))
        self.assertEqual(drv.nvidia_version("32.0.16.2140"), "621.40")
        self.assertEqual(drv.nvidia_version("31.0.15.5222"), "552.22")
        self.assertEqual(drv.nvidia_version("bad"), "")


class AdviceTest(unittest.TestCase):
    def link(self, name):
        d = next(x for x in drv.parse_drivers(DRIVERS_JSON) if x.name == name)
        res = drv.maker_link(d, HW)
        return res[0] if res else None

    def test_official_sources(self):
        self.assertEqual(self.link("NVIDIA GeForce RTX 3070 Ti"), "NVIDIA")
        self.assertEqual(self.link("NVIDIA High Definition Audio"), "NVIDIA")       # not the motherboard maker
        self.assertEqual(self.link("AMD SMBus"), "AMD")                             # chipset from AMD
        self.assertEqual(self.link("Realtek PCIe GbE Family Controller"), "MSI")   # LAN from the board maker
        self.assertEqual(self.link("MSI Software Component Interface"), "MSI")
        self.assertIsNone(self.link("Logitech G HUB Virtual Keyboard"))            # comes with the device's app
        self.assertIsNone(self.link("WAN Miniport (IP)"))                          # Windows' own

    def test_is_old(self):
        now = time.mktime(time.strptime("2026-12-15", "%Y-%m-%d"))
        self.assertTrue(drv.is_old("2019-02-02", now=now))
        self.assertFalse(drv.is_old("2025-09-09", now=now))
        self.assertFalse(drv.is_old("", now=now))


class ScanTest(unittest.TestCase):
    def fake_ps(self, script, timeout=0, cancel=None):
        if "Win32_PnPSignedDriver" in script:
            return DRIVERS_JSON
        if "Win32_BaseBoard" in script:
            return json.dumps(vars(HW))
        if "Microsoft.Update.Session" in script:
            if self.offline:
                raise RuntimeError("0x8024402C")
            return UPDATES_JSON
        raise AssertionError(script)

    def run_scan(self, offline=False):
        drv.DRIVER_LIST.forget()
        self.offline = offline
        with mock.patch.object(drv, "run_powershell", self.fake_ps):
            return drv.scan_drivers(threading.Event(), lambda _t: None)

    def test_online(self):
        res = self.run_scan()
        self.assertTrue(res["checked"])
        self.assertEqual((len(res["updates"]), res["hardware"].bios_version), (3, "3.K0"))

    def test_offline_still_lists_drivers(self):
        res = self.run_scan(offline=True)
        self.assertFalse(res["checked"])
        self.assertIn("0x8024402C", res["update_error"])
        self.assertTrue(res["drivers"])


if __name__ == "__main__":
    unittest.main()
