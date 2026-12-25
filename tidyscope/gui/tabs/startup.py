"""The “Startup” tab – programs, background tasks and services that start by themselves; turning them off/on
(always reversible, nothing is deleted)."""
from __future__ import annotations

import os

from ...config import LOCAL, PROGRAMDATA, ROAMING
from ...i18n import _, plural
from ...models import Risk
from ...scanners import startup
from ...scanners.programs import exe_usage, prefetch_times, userassist_times
from ..listmodel import TECH, ListModel
from .base import ScanTab, action, control
from ...utils.format import fmt_age

SOURCES = {
    "run_user": _("rejestr, Twoje konto (Run)"),
    "run_machine": _("rejestr, wszyscy użytkownicy (Run)"),
    "run_machine32": _("rejestr, wszyscy użytkownicy (Run, 32-bit)"),
    "folder_user": _("folder Autostart, Twoje konto"),
    "folder_common": _("folder Autostart, wszyscy użytkownicy"),
    "task": _("Harmonogram zadań"),
    "service": _("usługa Windows"),
}
GROUPS = (  # (title, which entries)
    (_("Programy — startują razem z Windows"), lambda e: e.enabled and e.source not in ("task", "service")),
    (_("Zadania w tle (Harmonogram zadań) — włączone"), lambda e: e.enabled and e.source == "task"),
    (_("Usługi innych firm — startują automatycznie"), lambda e: e.enabled and e.source == "service"),
    (_("Wyłączone"), lambda e: not e.enabled),
)


# Windows programs that only run commands – the real “program” is the script given to them
SCRIPT_HOSTS = {"powershell.exe", "pwsh.exe", "cmd.exe", "wscript.exe", "cscript.exe", "rundll32.exe", "mshta.exe",
                "conhost.exe"}


def program_folder(exe: str) -> str:
    """“C:\\Program Files\\Google\\Play Games Services\\1.2\\x.exe” → “Google\\Play Games Services”."""
    roots = [os.environ.get(v) for v in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)")]
    for root in [r for r in roots if r] + [str(PROGRAMDATA), str(LOCAL), str(ROAMING)]:
        if exe.lower().startswith(root.lower().rstrip("\\") + "\\"):
            parts = exe[len(root.rstrip("\\")) + 1:].split("\\")[:-1]
            if parts:
                return "\\".join(parts[:2])
    return os.path.dirname(exe)


def what_text(e: startup.StartupEntry) -> str:
    """What the entry is: the program's own description, else where it comes from – never a bare “unknown”
    when there is anything to go on."""
    if e.description or e.company:
        text = " — ".join(x for x in (e.description, e.company) if x)
    elif os.path.basename(e.exe).lower() in SCRIPT_HOSTS:
        text = _("Skrypt uruchamiany przez {exe} — to nie osobny program, tylko polecenia zapisane w zadaniu.").format(
            exe=os.path.basename(e.exe))
    elif e.exe and os.path.isabs(e.exe):
        text = _("Program z folderu {folder} (bez opisu w pliku).").format(folder=program_folder(e.exe))
    else:
        text = _("Nieznany program")
    author = e.extra.get("author", "")
    system_account = "\\" in author or author.upper() in ("SYSTEM", "NT AUTHORITY")  # “NT AUTHORITY\SYSTEM” says nothing
    if (e.source == "task" and author and not system_account and not author.startswith(("$(", "@"))
            and author.lower() not in text.lower()):
        text += ("" if text.endswith(".") else ".") + " " + _("Zadanie dodał: {who}.").format(who=author)
    return text


def risk_of(entry: startup.StartupEntry) -> str:
    if entry.keep:
        return Risk.CAREFUL
    if entry.reason == "updater":
        return Risk.SAFE
    if entry.source in ("task", "service"):
        return Risk.CHECK
    return Risk.SAFE if entry.exe else Risk.CHECK


def state_text(e: startup.StartupEntry) -> str:
    if e.source == "service":
        return _("Automatyczna") if e.enabled else _("Ręczna (przełączona przez TidyScope)")
    if e.source == "task":
        when = e.when
        return (_("Włączone") if e.enabled else _("Wyłączone")) + (f" — {when}" if when else "")
    return _("Włączony") if e.enabled else _("Wyłączony")


def last_text(e: startup.StartupEntry, last: float) -> str:
    if e.source == "service":
        return _("przy każdym starcie Windows") if e.enabled else _("gdy program jej potrzebuje")
    if e.source == "task":
        return fmt_age(last) if last else _("jeszcze nie uruchamiane")
    return _("przy każdym starcie Windows") if e.enabled else (fmt_age(last) if last else "—")


def advice(e: startup.StartupEntry) -> str:
    reason = e.reason
    if reason == "security":
        return _("Zostaw włączone — to ochrona komputera (antywirus albo jego aktualizacje).")
    if reason == "browser":
        return _("Zostaw włączone — to aktualizator przeglądarki. Dzięki niemu dostajesz poprawki bezpieczeństwa.")
    if reason == "driver":
        return _("Zostaw włączone — to program sterownika albo urządzenia (dźwięk, grafika, kierownica, pad, "
                 "touchpad). Bez niego coś może przestać działać.")
    if reason == "updater":
        return _("To tylko automatyczne aktualizacje programu. Po wyłączeniu program przestanie się sam aktualizować "
                 "— nowsze wersje pokaże zakładka „Aktualizacje”. Wyłączenie jest odwracalne.")
    if e.source == "service":
        return _("Usługa przejdzie na uruchamianie „ręczne”: wystartuje, gdy program jej potrzebuje, ale nie przy "
                 "każdym starcie Windows. Jeśli program, do którego należy, zacznie działać gorzej, włącz ją z "
                 "powrotem. Wyłącz tylko, jeśli wiesz, do czego służy.")
    if e.source == "task":
        return _("Zadanie w tle uruchamiane przez Harmonogram zadań. Po wyłączeniu nie będzie startować samo — "
                 "włączysz je z powrotem tutaj. Wyłącz, jeśli nie wiesz, po co jest, albo nie używasz programu.")
    if not e.exe:
        return _("Nie wiadomo, jaki program to uruchamia. Jeśli go nie rozpoznajesz, wyłącz go — w razie "
                 "kłopotów włączysz go z powrotem.")
    return _("Wyłączenie jest bezpieczne i odwracalne: program działa dalej, gdy go otworzysz, tylko nie "
             "startuje sam. Komputer może uruchamiać się szybciej.")


class StartupTab(ScanTab):
    key, icon = "startup", "startup"
    remembers = True
    title = _("Autostart")
    intro = _("Programy, zadania w tle i usługi, które uruchamiają się same — każde wydłuża start "
              "komputera i zajmuje pamięć, nawet gdy z niego nie korzystasz. Wyłączenie niczego nie usuwa: "
              "program dalej działa, gdy go otworzysz, tylko nie startuje sam. Włączysz go z powrotem tutaj. "
              "Czerwone (ochrona antywirusowa, aktualizacje przeglądarek, programy sterowników) zostaw "
              "włączone.")
    task_title = _("Czytam autostart…")
    waiting_text = _("Czytam programy uruchamiane razem z Windows…")
    primary_action = "disable"

    def __init__(self, app):
        super().__init__(app)
        self.list = ListModel([
            (_("Program"), 330, "w"), (_("Stan"), 280, "w"), (_("Ostatnio uruchamiany"), 210, "w"),
            (_("Polecenie"), 420, "w"), (_("Skąd startuje"), 240, "w")],
            tech_columns=(3, 4), empty=_("Kliknij „Wczytaj autostart”."))
        self.entries: list[startup.StartupEntry] = []
        self.usage: dict = {}

    def controls(self):
        return [control("button", "refresh", text=_("Wczytaj autostart"))]

    def actions(self):
        return [action("enable", _("Włącz zaznaczone")), action("disable", _("Wyłącz zaznaczone"), primary=True)]

    def on_show(self):
        if not (self.scanned or self.partial or self.app.busy):
            self.refresh()  # first visit: check right away (reading only, nothing is changed)

    def scan(self, _params, cancel, progress):
        entries = startup.scan_startup(cancel, progress)
        prefetch, userassist = prefetch_times(), userassist_times()
        usage = {id(e): e.extra.get("last_run", 0) if e.source == "task" else
                 exe_usage([e.exe], prefetch, userassist)[0] if e.exe else 0 for e in entries}
        return entries, usage

    def show(self, result):
        self.scanned = True
        self.entries, self.usage = result
        self.render()
        on = sum(1 for e in self.entries if e.enabled)
        self.app.set_status(_("Autostart: {on} z {count} pozycji startuje samo (programy, zadania w tle, "
                              "usługi).").format(on=on, count=len(self.entries)))

    def render(self):
        self.list.clear()
        admin = self.app.admin
        labels = startup.distinct_labels(self.entries)
        for title, belongs in GROUPS:
            entries = sorted((e for e in self.entries if belongs(e)), key=lambda e: labels[id(e)].lower())
            if not entries:
                continue
            n = len(entries)
            g = self.list.add(title, (f"{n} {plural(n, 'pozycja', 'pozycje', 'pozycji')}", "", "", ""),
                              {"paths": [], "size": 0, "title": title}, checkable=False, tags=("group",),
                              keys=(title, "", 0, "", ""), open=True)
            for e in entries:
                locked = e.machine_wide and not admin
                status = state_text(e) + (_(" (zmiana wymaga trybu administratora)") if locked else "")
                last = self.usage.get(id(e), 0)
                label = labels[id(e)]
                data = {"title": label, "paths": [e.exe] if e.exe else [], "size": 0, "risk": risk_of(e),
                        "entry": e, "status": status, "last_used": None if e.enabled else (last or None)}
                self.list.add(label, (status, last_text(e, last), e.command, self.where(e)), data, parent=g,
                              checkable=not locked,
                              keys=(label.lower(), status.lower(), last, e.command.lower(), e.source))
        self.list.set_empty(self.empty_text(_("Nic nie startuje razem z Windows.")))

    @staticmethod
    def where(e: startup.StartupEntry) -> str:
        if e.source == "task":
            return f"{SOURCES['task']}: {e.name}"
        if e.source == "service":
            return f"{SOURCES['service']}: {e.name}"
        return SOURCES.get(e.source, e.source)

    def details_lines(self, d, iid):
        if self.list.is_group(iid):
            return [("title", d.get("title", ""))]
        e: startup.StartupEntry = d["entry"]
        lines = [("title", d.get("title") or e.label), (_("Stan"), d.get("status", "")), (_("Co to jest"), what_text(e))]
        if e.extra.get("about"):
            lines.append((_("Opis usługi (z Windows)"), e.extra["about"]))
        lines.append((_("Co zrobić"), advice(e)))
        lines += [(_("Polecenie"), e.command, TECH), (_("Skąd startuje"), self.where(e), TECH)]
        if e.exe:
            lines.append((_("Plik programu"), e.exe, TECH))
        return lines

    def do_enable(self):
        self.switch(True)

    def do_disable(self):
        self.switch(False)

    def switch(self, enable: bool):
        app = self.app
        if app.busy:  # check first, before asking for consent
            app.bridge.inform(_("Poczekaj, aż skończy się bieżące zadanie (albo kliknij „Przerwij”)."))
            return
        rows = [r for r in self.list.checked_rows() if r.get("entry")]
        rows = [r for r in rows if r["entry"].enabled != enable]
        if not rows:
            app.bridge.inform(_("Zaznacz programy, które mają być włączone.") if enable else
                              _("Zaznacz programy, które mają przestać startować razem z Windows."))
            return
        names = "\n".join(f"• {r['title']}" for r in rows[:12])
        question = (_("Włączyć autostart {count} {word}?\n\n{names}") if enable else
                    _("Wyłączyć autostart {count} {word}?\n\n{names}\n\nNic nie zostanie usunięte — programy będą działać, "
                      "gdy je otworzysz. Włączysz je z powrotem tutaj.")).format(
            count=len(rows), word=plural(len(rows), "pozycję", "pozycje", "pozycji"), names=names)
        if not enable and any(r["entry"].source == "service" for r in rows):
            question += _("\n\nUsługi przejdą na uruchamianie „ręczne” — wystartują, gdy program ich potrzebuje.")
        careful = [r for r in rows if r["entry"].keep]
        if not enable and careful:
            question += _("\n\nUWAGA: {count} z nich to ochrona komputera, aktualizator przeglądarki albo program "
                          "sterownika — zwykle lepiej zostawić je włączone.").format(count=len(careful))
        if not app.bridge.ask(question):
            return
        cancel = app.cancel_event

        def work():
            """In the background – schtasks and sc take a moment each, the window must not freeze."""
            failed, done = [], 0
            for r in rows:
                if cancel.is_set():
                    break
                app.progress((_("Włączam: {name}…") if enable else _("Wyłączam: {name}…")).format(name=r["title"]))
                try:
                    startup.set_enabled(r["entry"], enable)
                    done += 1
                except OSError as exc:
                    failed.append(f"{r['title']}: {exc}")
            return done, failed

        def finished(result):
            done, failed = result
            self.render()
            text = (_("Włączono: {count}.") if enable else _("Wyłączono: {count}. Zmiana zadziała przy następnym "
                                                             "starcie Windows.")).format(count=done)
            untouched = len(rows) - done - len(failed)
            if untouched:
                text += _("\n\nPrzerwano — pozostałych pozycji nie zmieniono: {count}.").format(count=untouched)
            if failed:
                text += _("\n\nNie udało się:\n") + "\n".join(failed[:5])
            app.set_status(text.split("\n")[0])
            app.bridge.inform(text, "done")

        app.run_task(_("Włączam autostart…") if enable else _("Wyłączam autostart…"), work, finished)
