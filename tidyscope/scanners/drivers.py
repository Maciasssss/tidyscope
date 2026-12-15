"""Device drivers: what is installed, sorted into categories, and whether Windows Update has a newer one.

Nothing is installed here – drivers are installed by the user in Windows Update or from the hardware maker's own
site, never by a third-party “driver updater”. Sources:
* Win32_PnPSignedDriver – the installed drivers (name, class, provider, version, date, hardware ID);
* Win32_BaseBoard / Win32_BIOS / Win32_Processor – motherboard, BIOS and CPU;
* the Windows Update Agent (Microsoft.Update.Session) – driver updates waiting for this PC (read-only search).
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass

from ..i18n import _
from ..utils.proc import run_powershell

CAT_GPU, CAT_AUDIO, CAT_BOARD, CAT_CPU, CAT_NET = "gpu", "audio", "board", "cpu", "net"
CAT_BT, CAT_STORAGE, CAT_USB, CAT_OTHER, CAT_WINDOWS = "bluetooth", "storage", "usb", "other", "windows"
CATEGORIES = (  # display order
    (CAT_GPU, _("Karta graficzna")),
    (CAT_AUDIO, _("Dźwięk")),
    (CAT_BOARD, _("Płyta główna i chipset")),
    (CAT_CPU, _("Procesor")),
    (CAT_NET, _("Sieć (Ethernet, Wi-Fi)")),
    (CAT_BT, _("Bluetooth")),
    (CAT_STORAGE, _("Dyski i kontrolery dysków")),
    (CAT_USB, _("USB i urządzenia (mysz, klawiatura, pady)")),
    (CAT_OTHER, _("Inne urządzenia")),
    (CAT_WINDOWS, _("Wbudowane sterowniki Windows (Microsoft)")),
)
CLASS_TO_CATEGORY = {
    "DISPLAY": CAT_GPU, "MEDIA": CAT_AUDIO, "SYSTEM": CAT_BOARD, "NET": CAT_NET, "BLUETOOTH": CAT_BT,
    "HDC": CAT_STORAGE, "SCSIADAPTER": CAT_STORAGE, "DISKDRIVE": CAT_STORAGE, "USB": CAT_USB, "HIDCLASS": CAT_USB,
    "KEYBOARD": CAT_USB, "MOUSE": CAT_USB, "XNACOMPOSITE": CAT_USB,
}
# Virtual entries that aren't hardware you'd ever update (volumes, print queues, speaker endpoints, CPU cores)
SKIP_CLASSES = {"VOLUME", "VOLUMESNAPSHOT", "PRINTQUEUE", "AUDIOENDPOINT", "SOFTWAREDEVICE", "LEGACYDRIVER",
                "COMPUTER", "PROCESSOR"}
OLD_DRIVER_YEARS = 3


@dataclass
class Driver:
    name: str
    device_class: str
    provider: str
    manufacturer: str
    version: str
    date: str            # yyyy-mm-dd or ""
    inf: str
    hardware_id: str
    device_id: str

    @property
    def from_microsoft(self) -> bool:
        return self.provider.lower().startswith("microsoft")

    @property
    def category(self) -> str:
        if self.device_class.upper() == "DISPLAY":
            return CAT_GPU  # even Microsoft's “Basic Display Adapter” – that one means the real driver is missing
        if self.from_microsoft:
            return CAT_WINDOWS
        return CLASS_TO_CATEGORY.get(self.device_class.upper(), CAT_OTHER)

    @property
    def generic_gpu(self) -> bool:
        """Windows' fallback display driver – games and video run badly until the maker's driver is installed."""
        return self.category == CAT_GPU and self.from_microsoft


@dataclass
class DriverUpdate:
    title: str
    model: str
    manufacturer: str
    driver_class: str
    date: str
    hardware_id: str
    size: int = 0

    @property
    def version(self) -> str:
        m = re.search(r"\(([\d.]+)\)\s*$", self.title)
        return m.group(1) if m else ""


@dataclass
class Hardware:
    board_maker: str = ""
    board_model: str = ""
    bios_version: str = ""
    bios_date: str = ""
    cpu: str = ""


# ── reading (PowerShell without a window; only double-quote-free scripts) ───────────────────────────────────────
DRIVERS_PS = (
    "ConvertTo-Json -Compress -Depth 2 -InputObject @(Get-CimInstance Win32_PnPSignedDriver | "
    "Where-Object { $_.DeviceName } | ForEach-Object { [pscustomobject]@{ "
    "name = [string]$_.DeviceName; cls = [string]$_.DeviceClass; provider = [string]$_.DriverProviderName; "
    "maker = [string]$_.Manufacturer; version = [string]$_.DriverVersion; "
    "date = $(if ($_.DriverDate) { $_.DriverDate.ToString('yyyy-MM-dd') } else { '' }); "
    "inf = [string]$_.InfName; hwid = [string]$_.HardWareID; devid = [string]$_.DeviceID } })")
HARDWARE_PS = (
    "$b = Get-CimInstance Win32_BaseBoard; $bios = Get-CimInstance Win32_BIOS; "
    "$cpu = @(Get-CimInstance Win32_Processor)[0]; "
    "ConvertTo-Json -Compress -InputObject ([pscustomobject]@{ board_maker = [string]$b.Manufacturer; "
    "board_model = [string]$b.Product; bios_version = [string]$bios.SMBIOSBIOSVersion; "
    "bios_date = $(if ($bios.ReleaseDate) { $bios.ReleaseDate.ToString('yyyy-MM-dd') } else { '' }); "
    "cpu = [string]$cpu.Name })")
UPDATES_PS = (
    "$s = New-Object -ComObject Microsoft.Update.Session; $s.ClientApplicationID = 'TidyScope'; "
    "$r = $s.CreateUpdateSearcher().Search('IsInstalled=0 and Type=''Driver'' and IsHidden=0'); "
    "ConvertTo-Json -Compress -Depth 2 -InputObject @(foreach ($u in $r.Updates) { [pscustomobject]@{ "
    "title = [string]$u.Title; model = [string]$u.DriverModel; maker = [string]$u.DriverManufacturer; "
    "cls = [string]$u.DriverClass; "
    "date = $(if ($u.DriverVerDate) { $u.DriverVerDate.ToString('yyyy-MM-dd') } else { '' }); "
    "hwid = [string]$u.DriverHardwareID; size = [int64]$u.MaxDownloadSize } })")


def _json_list(text: str) -> list[dict]:
    try:
        data = json.loads(text.strip() or "[]")
    except ValueError:
        return []
    data = data if isinstance(data, list) else [data]
    return [d for d in data if isinstance(d, dict)]


def parse_drivers(text: str) -> list[Driver]:
    out = []
    for d in _json_list(text):
        cls = str(d.get("cls") or "")
        if not d.get("name") or cls.upper() in SKIP_CLASSES:
            continue
        out.append(Driver(str(d["name"]).strip(), cls, str(d.get("provider") or ""), str(d.get("maker") or ""),
                          str(d.get("version") or ""), str(d.get("date") or ""), str(d.get("inf") or ""),
                          str(d.get("hwid") or ""), str(d.get("devid") or "")))
    return out


def parse_updates(text: str) -> list[DriverUpdate]:
    return [DriverUpdate(str(d.get("title") or ""), str(d.get("model") or ""), str(d.get("maker") or ""),
                         str(d.get("cls") or ""), str(d.get("date") or ""), str(d.get("hwid") or ""),
                         int(d.get("size") or 0)) for d in _json_list(text) if d.get("title")]


def parse_hardware(text: str) -> Hardware:
    data = (_json_list(text) or [{}])[0]
    return Hardware(**{k: str(data.get(k) or "").strip() for k in Hardware.__dataclass_fields__})


def installed_drivers() -> list[Driver]:
    return parse_drivers(run_powershell(DRIVERS_PS, timeout=120))


def hardware() -> Hardware:
    return parse_hardware(run_powershell(HARDWARE_PS, timeout=60))


def windows_update_drivers() -> list[DriverUpdate]:
    """Driver updates Windows Update has for this PC. Needs the internet; only searches, never installs."""
    return parse_updates(run_powershell(UPDATES_PS, timeout=300))


# ── matching and advice ─────────────────────────────────────────────────────────────────────────────────────────
def version_tuple(version: str) -> tuple:
    return tuple(int(p) for p in re.findall(r"\d+", version or ""))


def matches(update: DriverUpdate, driver: Driver) -> bool:
    hw = update.hardware_id.lower()
    if hw and (driver.hardware_id.lower() == hw or driver.device_id.lower().startswith(hw + "\\")):
        return True
    return bool(update.model) and update.model.lower() == driver.name.lower()


def match_updates(drivers: list[Driver], updates: list[DriverUpdate]) -> tuple[dict, list]:
    """({id(driver): update} for drivers with a newer version waiting, [updates not tied to a listed device])."""
    found, loose = {}, []
    for upd in updates:
        hit = False
        for drv in drivers:
            if matches(upd, drv):
                hit = True
                newer = not upd.version or not drv.version or version_tuple(upd.version) > version_tuple(drv.version)
                if newer:
                    found[id(drv)] = upd
        if not hit:
            loose.append(upd)
    return found, loose


def nvidia_version(version: str) -> str:
    """Windows' 32.0.16.2140 is what NVIDIA calls 621.40 – the number you see in the NVIDIA app."""
    parts = version.split(".")
    if len(parts) != 4:
        return ""
    digits = (parts[2] + parts[3])[-5:]
    return f"{digits[:3]}.{digits[3:]}" if len(digits) == 5 and digits.isdigit() else ""


GPU_VENDORS = (
    (re.compile(r"nvidia", re.I), "NVIDIA", "https://www.nvidia.com/en-us/software/nvidia-app/"),
    (re.compile(r"advanced micro devices|\bamd\b|\bati\b|radeon", re.I), "AMD",
     "https://www.amd.com/en/support/download/drivers.html"),
    (re.compile(r"\bintel\b", re.I), "Intel",
     "https://www.intel.com/content/www/us/en/support/intel-driver-support-assistant.html"),
)
BOARD_VENDORS = (
    (re.compile(r"micro-star|\bmsi\b", re.I), "MSI", "https://www.msi.com/support"),
    (re.compile(r"asustek|\basus\b", re.I), "ASUS", "https://www.asus.com/support/"),
    (re.compile(r"gigabyte", re.I), "Gigabyte", "https://www.gigabyte.com/Support"),
    (re.compile(r"asrock", re.I), "ASRock", "https://www.asrock.com/support/index.asp"),
    (re.compile(r"\bdell\b", re.I), "Dell", "https://www.dell.com/support/home"),
    (re.compile(r"\bhp\b|hewlett", re.I), "HP", "https://support.hp.com/drivers"),
    (re.compile(r"lenovo", re.I), "Lenovo", "https://support.lenovo.com"),
    (re.compile(r"\bacer\b", re.I), "Acer", "https://www.acer.com/support"),
)


def gpu_vendor(text: str):
    return next(((name, url) for rx, name, url in GPU_VENDORS if rx.search(text)), None)


def board_vendor(text: str):
    return next(((name, url) for rx, name, url in BOARD_VENDORS if rx.search(text)), None)


# Chips whose drivers usually ship on the motherboard / laptop maker's support page
BOARD_CHIPS = re.compile(r"realtek|broadcom|qualcomm|atheros|mediatek|killer|asmedia|marvell|aquantia|nuvoton|"
                         r"via technologies|conexant|synaptics", re.I)


def maker_link(driver: Driver, hw: Hardware):
    """(maker, url) of the official place to get this driver – or None: Windows' own drivers, and drivers that a
    device's own app installs (mouse, headset, wheel…) and keeps up to date."""
    if driver.category == CAT_WINDOWS:
        return None
    who = f"{driver.provider} {driver.manufacturer} {driver.name}"
    vendor = gpu_vendor(who)  # NVIDIA (also its HD Audio), AMD (also chipset), Intel
    if vendor or driver.category == CAT_GPU:
        return vendor
    if BOARD_CHIPS.search(who) or board_vendor(who):
        return board_vendor(hw.board_maker)
    return None


def is_old(date: str, years: int = OLD_DRIVER_YEARS, now: float | None = None) -> bool:
    try:
        ts = time.mktime(time.strptime(date, "%Y-%m-%d"))
    except (ValueError, OverflowError):
        return False
    return (now or time.time()) - ts > years * 365 * 86400


def scan_drivers(cancel, progress, check_updates: bool = True) -> dict:
    progress(_("Czytam zainstalowane sterowniki…"))
    out = {"drivers": installed_drivers(), "hardware": Hardware(), "updates": [], "update_error": None,
           "checked": False}
    try:
        out["hardware"] = hardware()
    except RuntimeError:
        pass
    if check_updates and not cancel.is_set():
        progress(_("Pytam Windows Update o nowsze sterowniki… (zwykle do minuty, potrzebny internet)"))
        try:
            out["updates"] = windows_update_drivers()
            out["checked"] = True
        except RuntimeError as exc:
            out["update_error"] = str(exc)
    return out
