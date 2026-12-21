"""Old driver versions that Windows keeps in its driver store (C:\\Windows\\System32\\DriverStore\\FileRepository).

Every driver installation – e.g. each graphics driver update – adds a full new copy (an NVIDIA one is 1–3 GB) and
Windows never removes the old ones by itself. Reading needs no rights:
* the store's folders are named <original>.inf_<arch>_<hash>, so versions of one driver share the name;
* Windows publishes each third-party package as %WINDIR%\\INF\\oemNN.inf – a byte-for-byte copy of its .inf, which is
  how a store folder is matched to the name that pnputil needs;
* Win32_PnPSignedDriver says which oemNN.inf each device is using right now.

A version is listed as old only when it is third-party (Windows' own drivers are left alone), no device uses it and
a newer version of the same driver is in the store. Removing goes through Windows' own tool, pnputil /delete-driver
(administrator), without /force – so Windows itself refuses a driver that a device is using.
"""
from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path

from ..config import WINDIR
from ..i18n import _
from ..models import CleanupItem, Mode, Risk
from ..utils.fs import dir_size
from ..utils.proc import run_powershell
from ..utils.winapi import is_admin
from .registry import cache_source

REPOSITORY = WINDIR / "System32" / "DriverStore" / "FileRepository"
INF_DIR = WINDIR / "INF"
FOLDER = re.compile(r"^(?P<inf>.+?\.inf)_(?:amd64|x86|arm64|ia64)_[0-9a-f]+$", re.I)
MIN_SIZE = 20 * 1024 ** 2  # smaller old versions aren't worth a row (and a decision) in the list
IN_USE_PS = "(Get-CimInstance Win32_PnPSignedDriver | Where-Object { $_.InfName }).InfName"

KIND = {  # the .inf's Class → what the driver is for
    "display": _("karta graficzna"), "media": _("dźwięk"), "net": _("sieć"), "bluetooth": _("Bluetooth"),
    "hidclass": _("urządzenie (mysz, klawiatura, pad)"), "usb": _("USB"), "system": _("płyta główna i chipset"),
    "extension": _("dodatek do sterownika"), "softwarecomponent": _("składnik sterownika"),
    "audioprocessingobject": _("efekty dźwięku"), "camera": _("kamera"), "printer": _("drukarka"),
}


@dataclass
class DriverPackage:
    inf: str                 # the original name, e.g. nv_dispi.inf
    folder: Path
    added: float             # when Windows copied it into the store
    published: str = ""      # oemNN.inf – the name pnputil needs
    version: str = ""
    date: str = ""           # the driver's own date (yyyy-mm-dd)
    provider: str = ""
    kind: str = ""
    cls: str = ""          # the .inf's Class, e.g. display
    size: int = 0
    in_use: bool = False

    @property
    def label(self) -> str:
        who = self.provider or self.inf
        return f"{who} ({self.kind})" if self.kind else who


# ── reading .inf files ────────────────────────────────────────────────────────────────────────────────────────────
def read_text(path: Path) -> str:
    try:
        raw = path.read_bytes()
    except OSError:
        return ""
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", "replace")
    return raw.decode("utf-8-sig", "replace") if raw[:3] == b"\xef\xbb\xbf" else raw.decode("latin-1")


def inf_facts(text: str) -> dict:
    """DriverVer, Provider and Class from an .inf (Provider may be a %token% defined under [Strings])."""
    def value(key):
        m = re.search(rf"^\s*{key}\s*=\s*([^;\r\n]*)", text, re.I | re.M)
        return m.group(1).strip().strip('"') if m else ""

    def resolve(v):
        m = re.fullmatch(r"%([^%]+)%", v)
        if not m:
            return v
        s = re.search(rf"^\s*{re.escape(m.group(1))}\s*=\s*\"?([^\"\r\n;]*)", text, re.I | re.M)
        return s.group(1).strip() if s else v.strip("%")

    out = {"version": "", "date": "", "provider": resolve(value("Provider")), "cls": value("Class").lower()}
    ver = value("DriverVer")
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})\s*,\s*([\d.]+)", ver)
    if m:
        out["date"] = f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
        out["version"] = m.group(4)
    return out


def _digest(path: Path) -> str:
    try:
        return hashlib.sha1(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def published_names(packages: list[DriverPackage], inf_dir: Path = INF_DIR) -> None:
    """Fills .published: the oemNN.inf whose content is identical to the package's .inf (sizes first – fast)."""
    by_size: dict[int, list[Path]] = {}
    try:
        for p in inf_dir.glob("oem*.inf"):
            by_size.setdefault(p.stat().st_size, []).append(p)
    except OSError:
        return
    cache: dict[Path, str] = {}
    for pkg in packages:
        own = pkg.folder / pkg.inf
        try:
            candidates = by_size.get(own.stat().st_size, [])
        except OSError:
            continue
        if not candidates:
            continue
        mine = _digest(own)
        for c in candidates:
            if c not in cache:
                cache[c] = _digest(c)
            if mine and cache[c] == mine:
                pkg.published = c.name.lower()
                break


# ── finding old versions ──────────────────────────────────────────────────────────────────────────────────────────
def families(repository: Path = REPOSITORY) -> dict[str, list[DriverPackage]]:
    """Store folders grouped by the original .inf name – only names with more than one version."""
    groups: dict[str, list[DriverPackage]] = {}
    try:
        entries = list(os.scandir(repository))
    except OSError:
        return {}
    for e in entries:
        m = FOLDER.match(e.name)
        if not m or not e.is_dir():
            continue
        try:
            added = e.stat().st_mtime
        except OSError:
            continue
        groups.setdefault(m.group("inf").lower(), []).append(DriverPackage(m.group("inf").lower(), Path(e.path), added))
    return {k: v for k, v in groups.items() if len(v) > 1}


def in_use_infs() -> set[str]:
    """oemNN.inf names that devices are using right now."""
    return {line.strip().lower() for line in run_powershell(IN_USE_PS, timeout=120).splitlines() if line.strip()}


def old_packages(in_use: set[str], cancel=None, repository: Path = REPOSITORY, inf_dir: Path = INF_DIR,
                 measure: bool = True) -> list[DriverPackage]:
    """Third-party versions no device uses, when a newer version of the same driver is in the store."""
    groups = families(repository)
    every = [p for pkgs in groups.values() for p in pkgs]
    published_names(every, inf_dir)
    out = []
    for pkgs in groups.values():
        pkgs = [p for p in pkgs if p.published]  # Windows' own drivers (no oemNN.inf) are never touched
        if len(pkgs) < 2:
            continue
        for p in pkgs:
            p.in_use = p.published in in_use
            facts = inf_facts(read_text(p.folder / p.inf))
            p.version, p.date, p.provider = facts["version"], facts["date"], facts["provider"]
            p.cls, p.kind = facts["cls"], KIND.get(facts["cls"], "")
        pkgs.sort(key=lambda p: (p.date, p.added), reverse=True)
        for p in pkgs[1:]:  # the newest version always stays
            if p.in_use:
                continue
            if cancel is not None and cancel.is_set():
                return out
            if measure:
                p.size = dir_size(p.folder, cancel)
            out.append(p)
    out.sort(key=lambda p: (p.inf, p.date))
    return out


def friendly_version(pkg: DriverPackage) -> str:
    from .drivers import nvidia_version  # NVIDIA's own numbering (566.36) is the one people know

    nv = nvidia_version(pkg.version) if "nvidia" in pkg.provider.lower() and pkg.inf.startswith("nv_disp") else ""
    return f"{nv} ({pkg.version})" if nv else pkg.version


def to_item(pkg: DriverPackage) -> CleanupItem:
    version = friendly_version(pkg)
    item = CleanupItem(
        _("Stara wersja sterownika: {label} {version}").format(label=pkg.label, version=version),
        [], _("Kopia starszej wersji sterownika z {date}, którą Windows trzyma po aktualizacji. Żadne urządzenie jej "
              "nie używa — działa nowsza wersja.").format(date=pkg.date or "?"),
        _("Windows usunie tę wersję ze swojego magazynu sterowników (oficjalne narzędzie pnputil). Sterownika, którego "
          "używa jakieś urządzenie, Windows nie pozwoli usunąć. Stracisz tylko możliwość cofnięcia sterownika do tej "
          "wersji."),
        _("Starszą wersję pobierzesz w razie potrzeby ze strony producenta (np. archiwum sterowników NVIDIA)."),
        risk=Risk.CHECK, mode=Mode.COMMAND, command=["pnputil.exe", "/delete-driver", pkg.published], size=pkg.size)
    item.meta.update({"admin": True, "driver_inf": pkg.inf, "driver_folder": str(pkg.folder)})
    if not is_admin():
        item.what += _(" Wymaga uruchomienia TidyScope jako administrator.")
    return item


@cache_source
def old_driver_versions(cancel, progress):
    if not REPOSITORY.is_dir() or cancel.is_set():
        return
    progress(_("Szukam starych wersji sterowników…"))
    try:
        in_use = in_use_infs()
    except RuntimeError:
        return  # without knowing what is in use nothing is listed
    if not in_use:
        return
    for pkg in old_packages(in_use, cancel):
        if pkg.size >= MIN_SIZE:
            yield to_item(pkg)
