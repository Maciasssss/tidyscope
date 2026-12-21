"""What to do about each driver and program – the rules behind the “Updates” tab, without any window code.

Everything found (installed drivers, what Windows Update offers, program updates from winget, old driver versions in
the store, the BIOS and the CPU) becomes an Entry with:
* a section – what kind of hardware it is (graphics card, processor and chipset, audio and headsets…);
* a state – recommended / worth checking / fine / updated by Windows / careful / unnecessary.

The state of a driver comes from a chain of small rules (Chain of Responsibility): the first rule that knows the answer
wins. A new rule is a new function added to DRIVER_RULES – the rest of the code doesn't change.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from ..i18n import _
from ..utils.format import human
from . import drivers as drv


# ── states ────────────────────────────────────────────────────────────────────────────────────────────────────────
class State:
    RECOMMENDED = "recommended"   # a newer version is waiting – worth installing
    CHECK = "check"               # worth a look at the maker's app or site
    CAREFUL = "careful"           # only if you have a reason (BIOS)
    UNKNOWN = "unknown"           # couldn't be checked (no internet, winget didn't answer)
    OK = "ok"                     # up to date, nothing to do
    AUTO = "auto"                 # Windows keeps it up to date by itself
    SKIP = "skip"                 # unnecessary: an older offer, an old copy in the driver store


ORDER = (State.RECOMMENDED, State.CHECK, State.CAREFUL, State.UNKNOWN, State.OK, State.AUTO, State.SKIP)
FILTERS = (  # the “Show” switch: (id, label, states)
    ("all", _("Wszystko"), set(ORDER)),
    ("recommended", _("Zalecane"), {State.RECOMMENDED, State.CHECK}),
    ("ok", _("Nie wymaga aktualizacji"), {State.OK, State.AUTO, State.CAREFUL, State.UNKNOWN}),
    ("skip", _("Zbędne"), {State.SKIP}),
)
STATE_LABEL = {
    State.RECOMMENDED: _("Zalecana"), State.CHECK: _("Sprawdź"), State.CAREFUL: _("Ostrożnie"),
    State.UNKNOWN: _("Nie sprawdzono"), State.OK: _("Aktualny"), State.AUTO: _("Automatycznie"), State.SKIP: _("Zbędne"),
}

# ── sections ──────────────────────────────────────────────────────────────────────────────────────────────────────
SEC_PROGRAMS, SEC_GPU, SEC_CPU, SEC_AUDIO, SEC_BOARD = "programs", "gpu", "cpu", "audio", "board"
SEC_NET, SEC_STORAGE, SEC_DEVICES, SEC_OTHER, SEC_SYSTEM = "net", "storage", "devices", "other", "system"
SECTIONS = (  # display order
    (SEC_PROGRAMS, _("Programy")),
    (SEC_GPU, _("Karta graficzna")),
    (SEC_CPU, _("Procesor i chipset")),
    (SEC_AUDIO, _("Dźwięk i słuchawki")),
    (SEC_BOARD, _("Płyta główna i BIOS")),
    (SEC_NET, _("Sieć i Bluetooth")),
    (SEC_STORAGE, _("Dyski")),
    (SEC_DEVICES, _("Mysz, klawiatura, pady, kamera i USB")),
    (SEC_OTHER, _("Inne urządzenia")),
    (SEC_SYSTEM, _("Systemowe (sterowniki Windows)")),
)
SECTION_LABEL = dict(SECTIONS)

HEADSET = re.compile(r"headset|headphone|słuchawk|earbud|airpods|\bbuds\b|arctis|hyperx|kraken|blackshark|"
                     r"hands-free|handsfree|a2dp|\bavrcp\b|astro a\d|\bpro x\b", re.I)
CPU_MAKER = re.compile(r"advanced micro devices|\bamd\b|\bintel\b", re.I)
VIRTUAL = re.compile(r"wan miniport|virtual|\bvpn\b|tap-windows|wireguard|hyper-v|kernel debug|remote desktop|"
                     r"teredo|isatap|loopback|vmware|virtualbox|enumerator|\bumbus\b", re.I)
DEVICE_CLASSES = {"USB", "HIDCLASS", "KEYBOARD", "MOUSE", "XNACOMPOSITE", "CAMERA", "IMAGE", "BIOMETRIC",
                  "SMARTCARDREADER", "PORTS"}
STORAGE_CLASSES = {"HDC", "SCSIADAPTER", "DISKDRIVE"}


def section_of(d: drv.Driver) -> str:
    """What kind of hardware a driver belongs to – by its class, name and maker."""
    cls, text = d.device_class.upper(), f"{d.name} {d.provider} {d.manufacturer}"
    if cls == "DISPLAY":
        return SEC_GPU
    if cls in ("MEDIA", "AUDIOPROCESSINGOBJECT") or HEADSET.search(d.name):
        return SEC_AUDIO
    if d.from_microsoft:  # Windows' own drivers: only real hardware you'd recognise gets its own section
        return SEC_STORAGE if cls == "DISKDRIVE" else SEC_SYSTEM
    if cls == "SYSTEM":
        return SEC_CPU if CPU_MAKER.search(text) else SEC_BOARD
    if cls in ("SECURITYDEVICES", "FIRMWARE"):
        return SEC_BOARD
    if cls in ("NET", "BLUETOOTH"):
        return SEC_OTHER if VIRTUAL.search(d.name) else SEC_NET
    if cls in STORAGE_CLASSES:
        return SEC_STORAGE
    if cls in DEVICE_CLASSES or "GAMING" in cls:
        return SEC_DEVICES
    return SEC_OTHER


def section_of_class(driver_class: str, text: str = "") -> str:
    """For things that aren't installed drivers (an offer from Windows Update, an old copy in the store)."""
    cls = (driver_class or "").upper()
    if HEADSET.search(text):
        return SEC_AUDIO
    return {"DISPLAY": SEC_GPU, "MEDIA": SEC_AUDIO, "AUDIOPROCESSINGOBJECT": SEC_AUDIO, "NET": SEC_NET,
            "BLUETOOTH": SEC_NET, "FIRMWARE": SEC_BOARD,
            "SYSTEM": SEC_CPU if CPU_MAKER.search(text) else SEC_BOARD}.get(
        cls, SEC_STORAGE if cls in STORAGE_CLASSES else SEC_DEVICES if cls in DEVICE_CLASSES else SEC_OTHER)


# ── entries ───────────────────────────────────────────────────────────────────────────────────────────────────────
@dataclass
class Entry:
    section: str
    state: str
    name: str
    status: str                     # short – the “State” column
    advice: str                     # what to do
    version: str = ""
    date: str = ""
    provider: str = ""
    hardware_id: str = ""
    vendor: str = ""                # the official source…
    url: str = ""                   # …and its page
    facts: list = field(default_factory=list)   # (label, value) – technical details
    package_id: str = ""            # winget: the tab can update it
    size: int = 0
    go_tab: str = ""                # where to deal with it (e.g. the old driver copies → "cache")

    @property
    def order(self) -> tuple:
        return ORDER.index(self.state), self.name.lower()


@dataclass
class Context:
    """What the rules know about one driver."""
    driver: drv.Driver
    hw: drv.Hardware
    update: drv.DriverUpdate | None   # a newer version waiting in Windows Update
    checked: bool                     # Windows Update answered
    error: str | None
    link: tuple | None                # (vendor, url) of the official source

    @property
    def vendor(self) -> str:
        return self.link[0] if self.link else ""


Rule = Callable[[Context], "tuple[str, str, str] | None"]  # → (state, status, advice) or None = not mine


def rule_generic_gpu(c: Context):
    if c.driver.generic_gpu:
        return (State.RECOMMENDED, _("Brak sterownika producenta karty"),
                _("Karta działa na zastępczym sterowniku Windows — gry i filmy będą działać słabo. Zainstaluj "
                  "sterownik producenta karty (przycisk „Strona producenta”)."))
    return None


def rule_windows_update(c: Context):
    if c.update:
        return (State.RECOMMENDED,
                _("Nowsza wersja w Windows Update: {version}").format(version=c.update.version or c.update.date),
                _("Zainstaluj ją w Ustawienia → Windows Update → Aktualizacje opcjonalne (przycisk „Otwórz "
                  "Windows Update”)."))
    return None


def rule_virtual(c: Context):
    if VIRTUAL.search(c.driver.name):
        return (State.OK, _("Urządzenie wirtualne — nie wymaga aktualizacji"),
                _("To nie jest sprzęt, tylko część Windows albo programu (VPN, maszyny wirtualne). Aktualizuje się "
                  "razem z nimi."))
    return None


def rule_windows_driver(c: Context):
    if c.driver.from_microsoft:
        return (State.AUTO, _("Aktualizowany automatycznie przez Windows"),
                _("Nic — Windows aktualizuje te sterowniki sam."))
    return None


def rule_gpu_maker(c: Context):
    if c.driver.category == drv.CAT_GPU and c.link:
        return (State.CHECK, _("Najnowszy sprawdzisz w aplikacji {vendor}").format(vendor=c.vendor),
                _("Producent karty wydaje nowe sterowniki częściej niż Windows Update. Sprawdź w aplikacji "
                  "{vendor} albo na jego stronie (przycisk „Strona producenta”).").format(vendor=c.vendor))
    return None


def rule_old(c: Context):
    if not drv.is_old(c.driver.date):
        return None
    year = c.driver.date[:4]
    if c.link:
        return (State.CHECK, _("Stary sterownik (z {year}) — sprawdź u producenta").format(year=year),
                _("Windows Update nie ma nowszego. Sprawdź stronę {vendor} (przycisk „Strona producenta”)."
                  ).format(vendor=c.vendor))
    return (State.OK, _("Stary, ale Windows Update nie ma nowszego (z {year})").format(year=year),
            _("Jeśli urządzenie działa dobrze, nie musisz nic robić."))


def rule_up_to_date(c: Context):
    if not c.checked:
        return None
    advice = (_("Nic pilnego. Najnowsze wersje sterowników płyty, dźwięku i sieci są na stronie {vendor}.").format(
        vendor=c.vendor) if c.link else
        _("Ten sterownik instaluje program producenta urządzenia (np. aplikacja myszy, słuchawek, kierownicy) — "
          "aktualizuje się razem z nim."))
    return State.OK, _("Aktualny — Windows Update nie ma nowszej wersji"), advice


def rule_not_checked(c: Context):
    return (State.UNKNOWN, _("Nie sprawdzono (brak połączenia z Windows Update)") if c.error else "—",
            _("Kliknij „Sprawdź aktualizacje”, gdy będziesz mieć internet."))


DRIVER_RULES: tuple[Rule, ...] = (rule_generic_gpu, rule_windows_update, rule_virtual, rule_windows_driver,
                                  rule_gpu_maker, rule_old, rule_up_to_date, rule_not_checked)


def friendly_version(d: drv.Driver) -> str:
    """NVIDIA's own numbering (621.40) next to Windows' (32.0.16.2140) – the one its app shows."""
    vendor = drv.gpu_vendor(d.provider + d.name) if d.category == drv.CAT_GPU else None
    nv = drv.nvidia_version(d.version) if vendor and vendor[0] == "NVIDIA" else ""
    return f"{nv} ({d.version})" if nv else d.version


def driver_entry(c: Context) -> Entry:
    state, status, advice = next(r for r in (rule(c) for rule in DRIVER_RULES) if r)
    d = c.driver
    facts = [(_("Wersja"), friendly_version(d)), (_("Data sterownika"), d.date or "—"),
             (_("Dostawca sterownika"), d.provider or "—"), (_("Producent urządzenia"), d.manufacturer or "—"),
             (_("Plik INF"), d.inf or "—"), (_("Identyfikator sprzętu"), d.hardware_id or "—")]
    if c.update:
        facts.insert(1, (_("Wersja w Windows Update"),
                         f"{c.update.version or '?'} ({c.update.date or '?'}, {human(c.update.size)})"))
    return Entry(section_of(d), state, d.name, status, advice, friendly_version(d), d.date, d.provider,
                 d.hardware_id, c.vendor, c.link[1] if c.link else "", facts)


# ── Windows Update offers ─────────────────────────────────────────────────────────────────────────────────────────
def sort_offers(drivers: list[drv.Driver], updates: list[drv.DriverUpdate]):
    """({id(driver): newer update}, [(older-or-same offer, its driver)], [offers matching no listed device])."""
    newer, older, loose = {}, [], []
    for upd in updates:
        hits = [d for d in drivers if drv.matches(upd, d)]
        if not hits:
            loose.append(upd)
            continue
        for d in hits:
            if not upd.version or not d.version or drv.version_tuple(upd.version) > drv.version_tuple(d.version):
                newer[id(d)] = upd
            else:
                older.append((upd, d))
    return newer, older, loose


def offer_entry(u: drv.DriverUpdate, state: str, status: str, advice: str, installed: drv.Driver | None = None) -> Entry:
    facts = [(_("Urządzenie"), u.model or "—"), (_("Klasa"), u.driver_class or "—"),
             (_("Rozmiar pobierania"), human(u.size)), (_("Identyfikator sprzętu"), u.hardware_id or "—")]
    if installed:
        facts.insert(0, (_("Zainstalowana wersja"), installed.version or "—"))
    section = section_of(installed) if installed else section_of_class(u.driver_class, f"{u.title} {u.model}")
    return Entry(section, state, u.title, status, advice, u.version, u.date, u.manufacturer, u.hardware_id,
                 facts=facts, size=u.size)


# ── hardware rows that aren't drivers ─────────────────────────────────────────────────────────────────────────────
def hardware_entries(hw: drv.Hardware) -> list[Entry]:
    out = []
    if hw.board_model:
        board = drv.board_vendor(hw.board_maker)
        out.append(Entry(
            SEC_BOARD, State.CAREFUL, _("BIOS płyty głównej {model}").format(model=hw.board_model),
            _("Aktualizuj tylko według instrukcji producenta"),
            _("Aktualizacja BIOS-u bywa ryzykowna (np. zanik prądu w trakcie może uszkodzić płytę). Rób ją tylko, "
              "jeśli masz problem, który nowa wersja naprawia, i dokładnie według instrukcji producenta płyty."),
            hw.bios_version, hw.bios_date, hw.board_maker, vendor=board[0] if board else "",
            url=board[1] if board else "",
            facts=[(_("Wersja BIOS-u"), hw.bios_version or "—"), (_("Data BIOS-u"), hw.bios_date or "—"),
                   (_("Producent płyty"), hw.board_maker or "—")]))
    if hw.cpu:
        out.append(Entry(SEC_CPU, State.OK, hw.cpu, _("Nie potrzebuje osobnego sterownika"),
                         _("Procesor nie ma osobnego sterownika — poprawki dostarczają Windows Update i BIOS płyty "
                           "głównej. Sterowniki chipsetu znajdziesz w tej samej sekcji.")))
    return out


def store_entries(packages) -> list[Entry]:
    """Old copies of drivers in Windows' driver store (see scanners/driver_store.py) – unnecessary, take space."""
    from .driver_store import friendly_version as store_version

    out = []
    for p in packages:
        section = section_of_class(p.cls, f"{p.provider} {p.inf}")
        out.append(Entry(
            section, State.SKIP, _("Stara kopia sterownika: {label}").format(label=p.label),
            _("Zbędna kopia w magazynie sterowników — {size}").format(size=human(p.size)),
            _("Żadne urządzenie jej nie używa — działa nowsza wersja. Usuniesz ją w zakładce „Cache i narzędzia” "
              "(w trybie administratora) — przycisk „Pokaż, gdzie usunąć stare kopie”."),
            store_version(p), p.date, p.provider, size=p.size, go_tab="cache",
            facts=[(_("Plik INF"), f"{p.inf} ({p.published})"), (_("Folder"), str(p.folder))]))
    return out


# ── the whole plan ────────────────────────────────────────────────────────────────────────────────────────────────
def plan(data: dict) -> list[Entry]:
    """All entries for the tab, from the scan result (drivers, hardware, updates, programs, old store copies)."""
    drivers, hw = data.get("drivers") or [], data.get("hardware") or drv.Hardware()
    newer, older, loose = sort_offers(drivers, data.get("updates") or [])
    out = list(program_entries(data))
    out += hardware_entries(hw)
    for d in drivers:
        out.append(driver_entry(Context(d, hw, newer.get(id(d)), bool(data.get("checked")), data.get("update_error"),
                                        drv.maker_link(d, hw))))
    for u in loose:
        out.append(offer_entry(u, State.RECOMMENDED, _("Proponowana przez Windows Update"),
                               _("Zainstaluj w Ustawienia → Windows Update → Aktualizacje opcjonalne (przycisk "
                                 "„Otwórz Windows Update”).")))
    for u, d in older:
        out.append(offer_entry(
            u, State.SKIP, _("Zbędna — nie nowsza niż zainstalowana ({version})").format(version=d.version or "?"),
            _("Nie instaluj — masz już tę albo nowszą wersję (zwykle od producenta). Windows Update proponuje ją, "
              "bo nie zna sterownika producenta."), installed=d))
    out += store_entries(data.get("old_packages") or [])
    return out


def program_entries(data: dict):
    error = data.get("programs_error")
    if error:
        yield Entry(SEC_PROGRAMS, State.UNKNOWN, _("winget nie odpowiedział"), error[:120],
                    _("Jeśli winget prosi o zgodę na warunki źródła, uruchom raz w terminalu: winget upgrade — i "
                      "zaakceptuj je sam. Potem kliknij „Sprawdź aktualizacje”."))
        return
    for p in data.get("programs") or []:
        yield Entry(SEC_PROGRAMS, State.RECOMMENDED, p.name, _("Nowa wersja: {version}").format(version=p.available),
                    _("Zaznacz i kliknij „Aktualizuj zaznaczone programy” — winget pobierze nową wersję od producenta "
                      "i zainstaluje ją. Twoje ustawienia w programie zostają."),
                    f"{p.version} → {p.available}", provider=p.package_id, package_id=p.package_id,
                    facts=[(_("Zainstalowana wersja"), p.version), (_("Nowa wersja"), p.available),
                           (_("Identyfikator winget"), p.package_id)])


def counts(entries: list[Entry]) -> dict[str, int]:
    """How many entries each “Show” filter would show."""
    return {fid: sum(1 for e in entries if e.state in states) for fid, _label, states in FILTERS}
