"""Programs that start together with Windows (the same list as Task Manager → Startup apps).

Sources: the Run keys in the registry (your account and all users), the two Startup folders, background tasks
in Task Scheduler (outside Microsoft's own folder) and automatic services of other companies.

Nothing is ever deleted – every switch is reversible:
* Run keys and Startup folders: exactly the switch Task Manager uses (Explorer\\StartupApproved);
* scheduled tasks: disabled/enabled in Task Scheduler (schtasks /Change);
* services: switched from “Automatic” to “Manual” – the service still starts when a program asks for it, just not
  with every Windows start. The original start type is remembered, so turning it back on restores it exactly.
"""
from __future__ import annotations

import json
import os
import re
import struct
import subprocess
import time
from dataclasses import dataclass, field

from ..config import NO_WINDOW, PROGRAMDATA, ROAMING, WINDIR
from ..errorlog import report
from ..i18n import _
from ..settings import SETTINGS
from ..utils.proc import Cancelled, run_powershell
from ..utils.winapi import split_command_line

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN32 = r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run"
APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"
USER_FOLDER = ROAMING / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
COMMON_FOLDER = PROGRAMDATA / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "StartUp"

SERVICES = r"SYSTEM\CurrentControlSet\Services"

# Why an entry should keep starting with Windows (checked in this order). Security software and browser updaters
# (security fixes) stay on; driver helpers too – without them sound, graphics, a wheel or a pad may stop working.
SECURITY = re.compile(r"securityhealth|defender|windefend|mdcoresvc|msmpeng|antivirus|\beset\b|kaspersky|avast|\bavg\b|"
                      r"bitdefender|malwarebytes|norton|mcafee|spybot|sdscanner|sdfssvc", re.I)
BROWSER_UPDATE = re.compile(r"google\s*update|googleupdater|edge\s*update|edgeupdate|brave\s*update|braveupdate|"
                            r"braveSoftwareUpdate|mozilla maintenance|opera.*update|chrome.*update", re.I)
UPDATER = re.compile(r"update|updater|upgrade|aktualiz", re.I)
DRIVER = re.compile(r"realtek|rtkaud|nvidia|nvcontainer|\bamd\b|radeon|igfx|intel.*graphics|synaptics|\belan\b|"
                    r"touchpad|bluetooth|waves|dolby|nahimic|fanatec|wheel|xboxservice|gameinput|gamingservices", re.I)
KEEP_REASONS = ("security", "browser", "driver")

# Task Scheduler trigger kinds → when the task starts
TRIGGERS = {
    "Logon": _("przy logowaniu"), "Boot": _("przy starcie Windows"), "Daily": _("codziennie"),
    "Weekly": _("co tydzień"), "Monthly": _("co miesiąc"), "MonthlyDOW": _("co miesiąc"),
    "Time": _("o ustalonej porze"), "Idle": _("gdy komputer nic nie robi"), "Event": _("po zdarzeniu w systemie"),
    "SessionStateChange": _("po zalogowaniu albo odblokowaniu"), "Registration": _("po zainstalowaniu"),
}


@dataclass
class StartupEntry:
    name: str               # registry value name, file name in the Startup folder, task path or service name
    command: str
    source: str             # "run_user", "run_machine", "run_machine32", "folder_user", "folder_common", "task", "service"
    enabled: bool = True
    exe: str = ""
    description: str = ""   # the .exe's own description (e.g. “Steam Client Bootstrapper”)
    company: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def machine_wide(self) -> bool:
        """Entries for all users (HKLM, services, system tasks) – changing them needs administrator rights."""
        if self.source == "task":
            return not self.extra.get("own")
        return self.source in ("run_machine", "run_machine32", "folder_common", "service")

    @property
    def reason(self) -> str:
        """Why it matters: "security", "browser" (browser updater), "driver", "updater" (other updater) or ""."""
        text = f"{self.name} {self.extra.get('display', '')} {self.command} {self.description} {self.company}"
        if SECURITY.search(text):
            return "security"
        if BROWSER_UPDATE.search(text):
            return "browser"
        own = f"{self.name} {self.extra.get('display', '')}"  # Discord starts through Update.exe – not an updater
        if self.source in ("task", "service") and UPDATER.search(own):
            return "updater"
        return "driver" if DRIVER.search(text) else ""

    @property
    def keep(self) -> bool:
        return self.reason in KEEP_REASONS

    @property
    def label(self) -> str:
        if self.source == "service":
            return self.extra.get("display") or self.name
        if self.source == "task":
            return task_label(self.name)
        base = os.path.splitext(self.name)[0] if self.source.startswith("folder") else self.name
        return self.description if self.description and len(base) < 4 else base

    @property
    def when(self) -> str:
        """When a task starts (“at logon, every day”) – empty for other entries."""
        names = []
        for t in self.extra.get("triggers") or []:
            text = TRIGGERS.get(t)
            if text and text not in names:
                names.append(text)
        return ", ".join(names)


# Well-known tasks under a readable name (installers give them technical ones, e.g. “…UpdateTaskMachineCore”)
KNOWN_TASKS = (
    (r"^BraveSoftwareUpdateTask", _("Brave — aktualizacje przeglądarki")),
    (r"^MicrosoftEdgeUpdateTask", _("Microsoft Edge — aktualizacje przeglądarki")),
    (r"^GoogleUpdate(r)?Task", _("Google — aktualizacje (Chrome i inne programy Google)")),
    (r"^NvDriverUpdateCheck", _("NVIDIA — sprawdzanie nowych sterowników")),
    (r"^NVIDIA App SelfUpdate", _("NVIDIA App — aktualizacje")),
    (r"^OneDrive (Per-Machine )?Standalone Update Task", _("OneDrive — aktualizacje")),
    (r"^OneDrive Reporting Task", _("OneDrive — raporty o działaniu")),
    (r"^OneDrive Startup Task", _("OneDrive — uruchamianie przy logowaniu")),
)
# Any other “<Vendor>UpdateTaskMachineCore/UA”-style updater
UPDATE_TASK = re.compile(r"^(?P<vendor>[A-Za-z]+?)(Software)?Update(r)?Task(Machine|User)?(Core|UA)?", re.I)


def task_label(path: str) -> str:
    """A readable name: a known task's description, or “Product: Check for updates” for
    “\\Vendor\\Product\\Check for updates” – without the {GUID} and account (SID) suffixes installers add."""
    folder, _sep, name = path.rstrip("\\").rpartition("\\")
    name = re.sub(r"[_\s-]*\{[0-9A-Fa-f-]{36}\}$", "", name)
    name = re.sub(r"-S-1-5-[\d-]+$", "", name).strip() or path
    for pattern, label in KNOWN_TASKS:
        if re.search(pattern, name, re.I):
            return label
    m = UPDATE_TASK.match(name)
    if m:
        return _("{vendor} — aktualizacje").format(vendor=m.group("vendor"))
    parent = folder.rsplit("\\", 1)[-1]
    return f"{parent}: {name}" if parent else name


def distinct_labels(entries: list["StartupEntry"]) -> dict[int, str]:
    """{id(entry): label}; entries that would look the same get what tells them apart – when a task starts,
    a service's own name (two Xbox services are both called “Gaming Services”)."""
    count: dict[str, int] = {}
    for e in entries:
        count[e.label] = count.get(e.label, 0) + 1
    out = {}
    for e in entries:
        label = e.label
        if count[label] > 1:
            extra = e.when if e.source == "task" and e.when else e.name.rsplit("\\", 1)[-1]
            label = f"{label} ({extra})"
        out[id(e)] = label
    return out


# where each source keeps its on/off switch: (root, StartupApproved subkey)
def approved_location(source: str):
    import winreg
    return {"run_user": (winreg.HKEY_CURRENT_USER, APPROVED + r"\Run"),
            "run_machine": (winreg.HKEY_LOCAL_MACHINE, APPROVED + r"\Run"),
            "run_machine32": (winreg.HKEY_LOCAL_MACHINE, APPROVED + r"\Run32"),
            "folder_user": (winreg.HKEY_CURRENT_USER, APPROVED + r"\StartupFolder"),
            "folder_common": (winreg.HKEY_LOCAL_MACHINE, APPROVED + r"\StartupFolder")}[source]


def is_enabled(data) -> bool:
    """StartupApproved value: first byte even (02, 06) = on, odd (03, 07) = turned off. No value = on."""
    return not (isinstance(data, (bytes, bytearray)) and data and data[0] & 1)


def approved_value(enabled: bool, now: float | None = None) -> bytes:
    """The 12 bytes Task Manager writes: 02 = on; 03 + the time it was turned off (FILETIME) = off."""
    if enabled:
        return bytes([2]) + bytes(11)
    filetime = int(((now or time.time()) + 11_644_473_600) * 10_000_000)
    return bytes([3, 0, 0, 0]) + struct.pack("<Q", filetime)


def exe_from_command(command: str) -> str:
    command = os.path.expandvars(command or "").strip()
    try:
        parts = split_command_line(command)
    except Exception:  # noqa: BLE001 – an odd command line just has no known .exe
        parts = []
    exe = parts[0] if parts else ""
    if exe.lower().endswith(".exe"):
        return os.path.normpath(exe) if os.path.isabs(exe) else exe
    # services and tasks often keep an unquoted path with spaces: C:\Program Files\Vendor App\app.exe --flag
    m = re.match(r"^([A-Za-z]:[\\/][^\"*?<>|]*?\.exe)(?=\s|$)", command, re.I)
    return os.path.normpath(m.group(1)) if m else ""


def _read_values(root, subkey, wow=0) -> dict:
    import winreg
    out = {}
    try:
        with winreg.OpenKey(root, subkey, 0, winreg.KEY_READ | wow) as key:
            for i in range(winreg.QueryInfoKey(key)[1]):
                name, value, _kind = winreg.EnumValue(key, i)
                out[name] = value
    except OSError:
        pass
    return out


def read_entries() -> list[StartupEntry]:
    import winreg
    out = []
    for source, root, sub, wow in (("run_user", winreg.HKEY_CURRENT_USER, RUN, 0),
                                   ("run_machine", winreg.HKEY_LOCAL_MACHINE, RUN, winreg.KEY_WOW64_64KEY),
                                   ("run_machine32", winreg.HKEY_LOCAL_MACHINE, RUN, winreg.KEY_WOW64_32KEY)):
        approved = _read_values(*approved_location(source))
        for name, command in _read_values(root, sub, wow).items():
            if isinstance(command, str) and command.strip():
                out.append(StartupEntry(name, command, source, is_enabled(approved.get(name)),
                                        exe_from_command(command)))
    for source, folder in (("folder_user", USER_FOLDER), ("folder_common", COMMON_FOLDER)):
        approved = _read_values(*approved_location(source))
        try:
            files = sorted(e for e in os.listdir(folder) if e.lower() != "desktop.ini")
        except OSError:
            continue
        for name in files:
            path = str(folder / name)
            out.append(StartupEntry(name, path, source, is_enabled(approved.get(name)),
                                    path if name.lower().endswith(".exe") else "", extra={"file": path}))
    return out


SHORTCUTS_AND_INFO_PS = (
    "$sh = New-Object -ComObject WScript.Shell; $paths = @({paths}); "
    "ConvertTo-Json -Compress -InputObject @(foreach ($p in $paths) {{ "
    "$t = $p; if ($p -like '*.lnk') {{ try {{ $t = $sh.CreateShortcut($p).TargetPath }} catch {{ $t = '' }} }}; "
    "$d = ''; $c = ''; if ($t -and (Test-Path -LiteralPath $t)) {{ $v = (Get-Item -LiteralPath $t).VersionInfo; "
    "$d = [string]$v.FileDescription; $c = [string]$v.CompanyName }}; "
    "[pscustomobject]@{{ path = $p; target = [string]$t; description = $d; company = $c }} }})")


def describe(entries: list[StartupEntry], cancel=None) -> None:
    """Fills in shortcut targets and the .exe descriptions (one PowerShell call for all entries)."""
    paths = [e.extra.get("file") if e.extra.get("file", "").lower().endswith(".lnk") else e.exe for e in entries]
    wanted = [p for p in paths if p]
    if not wanted:
        return
    quoted = ",".join("'" + p.replace("'", "''") + "'" for p in wanted)
    try:
        data = json.loads(run_powershell(SHORTCUTS_AND_INFO_PS.format(paths=quoted), timeout=60, cancel=cancel) or "[]")
    except Cancelled:
        return
    except (RuntimeError, ValueError) as exc:
        report("reading the descriptions of startup programs", exc)
        return
    info = {d.get("path"): d for d in (data if isinstance(data, list) else [data]) if isinstance(d, dict)}
    for entry, path in zip(entries, paths):
        d = info.get(path)
        if not d:
            continue
        if d.get("target", "").lower().endswith(".exe"):
            entry.exe = d["target"]
        entry.description, entry.company = (d.get("description") or "").strip(), (d.get("company") or "").strip()


# ── scheduled tasks ───────────────────────────────────────────────────────────
# One PowerShell call; tasks in \\Microsoft\\ belong to Windows itself and are left out, so are tasks without a trigger
# (they never start by themselves). No double quotes – they don't survive the trip to powershell -Command.
TASKS_PS = (
    "ConvertTo-Json -Compress -Depth 3 -InputObject @(Get-ScheduledTask | "
    "Where-Object { $_.TaskPath -notlike '\\Microsoft\\*' -and $_.Triggers } | ForEach-Object { "
    "$i = $_ | Get-ScheduledTaskInfo -ErrorAction SilentlyContinue; $last = 0; "
    "if ($i -and $i.LastRunTime -and $i.LastRunTime.Year -gt 2000) { "
    "$last = ([DateTimeOffset]$i.LastRunTime).ToUnixTimeSeconds() }; "
    "[pscustomobject]@{ path = $_.TaskPath; name = $_.TaskName; state = [string]$_.State; "
    "author = [string]$_.Author; user = [string]$_.Principal.UserId; level = [string]$_.Principal.RunLevel; "
    "triggers = @($_.Triggers | ForEach-Object { $_.CimClass.CimClassName -replace '^MSFT_Task','' "
    "-replace 'Trigger$','' }); "
    "actions = @($_.Actions | Where-Object { $_.Execute } | ForEach-Object { "
    "([string]$_.Execute).Trim() + ' ' + [string]$_.Arguments }); last = $last } })")


def parse_tasks(data, user: str = "") -> list[StartupEntry]:
    """JSON from TASKS_PS → entries. `user` = the current account name (its own tasks can be changed without admin)."""
    out = []
    for t in data if isinstance(data, list) else [data] if isinstance(data, dict) else []:
        if not isinstance(t, dict) or not t.get("name"):
            continue
        command = " | ".join(a.strip() for a in t.get("actions") or [] if isinstance(a, str) and a.strip())
        account = str(t.get("user") or "").rsplit("\\", 1)[-1].lower()
        own = bool(user) and account == user.lower() and str(t.get("level")).lower() != "highest"
        triggers = [x for x in t.get("triggers") or [] if isinstance(x, str)]
        out.append(StartupEntry(
            (t.get("path") or "\\") + t["name"], command, "task", str(t.get("state")).lower() != "disabled",
            exe_from_command(command.split(" | ")[0]) if command else "",
            extra={"triggers": triggers, "last_run": float(t.get("last") or 0), "own": own,
                   "author": str(t.get("author") or "")}))
    return out


def read_tasks(cancel=None) -> list[StartupEntry]:
    try:
        data = json.loads(run_powershell(TASKS_PS, timeout=90, cancel=cancel) or "[]")
    except Cancelled:
        return []
    except (RuntimeError, ValueError) as exc:
        report("reading the scheduled tasks", exc)
        return []
    return parse_tasks(data, os.environ.get("USERNAME", ""))


# ── services ──────────────────────────────────────────────────────────────────
AUTO, MANUAL = 2, 3          # registry “Start” values
OWN_PROCESS_TYPES = 0x10 | 0x20


def _service_values(key) -> dict:
    import winreg
    values = {}
    for j in range(winreg.QueryInfoKey(key)[1]):
        name, value, _kind = winreg.EnumValue(key, j)
        values[name] = value
    return values


def service_entry(name: str, values: dict, switched_off: dict) -> StartupEntry | None:
    """A service of another company that starts with Windows (or that TidyScope switched to Manual) – else None.
    Windows' own services (in the Windows folder, svchost) and drivers are never listed."""
    if not (values.get("Type", 0) & OWN_PROCESS_TYPES):
        return None
    image = str(values.get("ImagePath") or "")
    expanded = os.path.expandvars(image).lower()
    if not image or str(WINDIR).lower() in expanded or "svchost" in expanded:
        return None
    start = values.get("Start")
    if start == AUTO:
        enabled = True
    elif start == MANUAL and name in switched_off:
        enabled = False
    else:
        return None
    display = str(values.get("DisplayName") or "")
    display = "" if display.startswith("@") else display  # “@file.dll,-101” = a translated name we can't read here
    about = str(values.get("Description") or "")
    about = "" if about.startswith("@") else about
    return StartupEntry(name, image, "service", enabled, exe_from_command(image),
                        extra={"display": display, "about": about, "delayed": bool(values.get("DelayedAutostart"))})


def read_services() -> list[StartupEntry]:
    import winreg
    switched_off = SETTINGS.data.get("services_off") or {}
    out = []
    try:
        root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, SERVICES)
    except OSError:
        return out
    with root:
        for i in range(winreg.QueryInfoKey(root)[0]):
            try:
                name = winreg.EnumKey(root, i)
                with winreg.OpenKey(root, name) as key:
                    entry = service_entry(name, _service_values(key), switched_off)
            except OSError:
                continue
            if entry:
                out.append(entry)
    return out


# ── turning on/off ────────────────────────────────────────────────────────────
def _run(command: list[str]) -> None:
    try:
        res = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=60,
                             creationflags=NO_WINDOW)
    except (OSError, subprocess.SubprocessError) as exc:
        raise OSError(str(exc)) from exc
    if res.returncode != 0:
        raise OSError((res.stderr or res.stdout).strip().splitlines()[-1] if (res.stderr or res.stdout).strip()
                      else f"exit code {res.returncode}")


def task_command(entry: StartupEntry, enabled: bool) -> list[str]:
    return ["schtasks.exe", "/Change", "/TN", entry.name, "/ENABLE" if enabled else "/DISABLE"]


def service_command(entry: StartupEntry, enabled: bool) -> list[str]:
    """sc config: Manual when turned off; the original Automatic (delayed or not) when turned back on."""
    if not enabled:
        start = "demand"
    else:
        was = (SETTINGS.data.get("services_off") or {}).get(entry.name)
        start = was or ("delayed-auto" if entry.extra.get("delayed") else "auto")
    return ["sc.exe", "config", entry.name, "start=", start]


def set_enabled(entry: StartupEntry, enabled: bool) -> None:
    """Turns an entry on/off (reversible, see the module description). Raises OSError (e.g. no admin rights)."""
    if entry.source == "task":
        _run(task_command(entry, enabled))
    elif entry.source == "service":
        _run(service_command(entry, enabled))
        off = dict(SETTINGS.data.get("services_off") or {})
        if enabled:
            off.pop(entry.name, None)
        else:
            off[entry.name] = "delayed-auto" if entry.extra.get("delayed") else "auto"
        SETTINGS.data["services_off"] = off
        SETTINGS.save()
    else:
        import winreg
        root, sub = approved_location(entry.source)
        with winreg.CreateKeyEx(root, sub, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, entry.name, 0, winreg.REG_BINARY, approved_value(enabled))
    entry.enabled = enabled


def scan_startup(cancel, progress) -> list[StartupEntry]:
    progress(_("Czytam programy uruchamiane razem z Windows…"))
    entries = read_entries()
    if not cancel.is_set():
        progress(_("Czytam zadania w tle i usługi…"))
        entries += read_services() + read_tasks(cancel)
    if not cancel.is_set():
        describe(entries, cancel)
    return entries
