"""The “Updates” tab – programs with newer versions (winget, updated on request) and drivers sorted by hardware, each
with a clear state: recommended, nothing to do, or unnecessary. The rules live in scanners/update_advisor.py; this
class only scans, lays the entries out by section and runs the buttons.

Drivers are read-only: nothing is installed from here. Updates are installed by the user in Windows Update or from
the hardware maker's own site.
"""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor

from ...errorlog import report
from ...i18n import _, plural
from ...scanners import driver_store, winget
from ...scanners import drivers as drv
from ...scanners import update_advisor as adv
from ...utils.format import human
from ...utils.proc import Cancelled
from ..listmodel import TECH, ListModel
from .base import ScanTab, action, control

WINDOWS_UPDATE_URI = "ms-settings:windowsupdate-optionalupdates"
FILTER_TONE = {"all": "", "recommended": adv.State.RECOMMENDED, "ok": adv.State.OK, "skip": adv.State.SKIP}
OLD_COPIES_SEARCH = _("Stara wersja sterownika")  # what the Caches tab calls these items (used as its search text)


class UpdatesTab(ScanTab):
    """“Updates”: programs with newer versions (winget, updated on request) and drivers by hardware (read-only)."""
    key, icon = "updates", "update"
    remembers = True
    title = _("Aktualizacje")
    intro = _("Programy i sterowniki posegregowane według sprzętu: karta graficzna, procesor, dźwięk i słuchawki, "
              "system… Każda pozycja ma stan — zalecana aktualizacja, nic nie trzeba robić albo zbędne. Programy "
              "zaktualizujesz tutaj (winget). Sterowników TidyScope nie instaluje — pyta Windows Update i podpowiada "
              "oficjalne źródło. Nigdy nie używaj „uniwersalnych” programów do aktualizacji sterowników.")
    task_title = _("Sprawdzam aktualizacje…")
    waiting_text = _("Sprawdzam programy (winget) i sterowniki (Windows Update)… (zwykle do minuty)")
    primary_action = "update"

    def __init__(self, app):
        super().__init__(app)
        self.list = ListModel([
            (_("Program / urządzenie"), 330, "w"), (_("Stan"), 400, "w"), (_("Wersja"), 170, "w"),
            (_("Data"), 105, "w"), (_("Dostawca / identyfikator"), 220, "w"), (_("Identyfikator sprzętu"), 260, "w")],
            risk=False, tech_columns=(4, 5), empty=_("Kliknij „Sprawdź aktualizacje”."))
        self.data = None
        self.entries: list[adv.Entry] = []
        self.values["show"] = "all"

    # ── what the window shows ──
    def controls(self):
        counts = adv.counts(self.entries) if self.entries else {}
        return [control("button", "refresh", text=_("Sprawdź aktualizacje")),
                control("segments", "show", value=self.values["show"],
                        options=[{"value": fid, "label": label, "count": counts.get(fid), "tone": FILTER_TONE[fid]}
                                 for fid, label, _states in adv.FILTERS])]

    def actions(self):
        out = [action("maker", _("Strona producenta"),
                      tip=_("Otwiera w przeglądarce oficjalną stronę ze sterownikami dla podświetlonego urządzenia "
                            "(np. aplikacja NVIDIA, strona AMD albo producenta płyty głównej).")),
               action("windows_update", _("Otwórz Windows Update"),
                      tip=_("Otwiera Ustawienia → Windows Update → Aktualizacje opcjonalne. Tam zaznaczasz sterowniki "
                            "do zainstalowania — Windows pobiera je i instaluje bezpiecznie."))]
        if any(e.go_tab for e in self.entries):
            out.append(action("old_copies", _("Pokaż, gdzie usunąć stare kopie"),
                              tip=_("Przechodzi do „Cache i narzędzia”, gdzie stare kopie sterowników usuniesz "
                                    "oficjalnym narzędziem Windows (w trybie administratora).")))
        out.append(action("update", _("Aktualizuj zaznaczone programy"), primary=True,
                          tip=_("Pobiera i instaluje nowsze wersje zaznaczonych programów przez winget (oficjalne "
                                "narzędzie Windows). Instalator może pokazać własne okno albo pytanie o uprawnienia.")))
        return out

    def on_show(self):
        if not (self.scanned or self.partial or self.app.busy):
            self.refresh()  # first visit: check right away (reading only, nothing is changed)

    def on_set(self, cid, value):
        if cid == "show":
            self.render()

    # ── scanning ──
    def scan(self, _params, cancel, progress):
        def programs():
            try:
                return winget.list_upgrades(cancel=cancel), None
            except Cancelled:
                return [], None
            except RuntimeError as exc:
                return [], str(exc)

        def old_copies():
            try:
                return driver_store.old_packages(driver_store.in_use_infs(cancel), cancel)
            except Cancelled:
                return []
            except RuntimeError as exc:
                report("looking for old driver versions", exc)
                return []

        drv.DRIVER_LIST.forget()  # “Check for updates” reads the drivers anew – once, for both jobs below
        with ThreadPoolExecutor(max_workers=2) as pool:  # winget, the driver store and Windows Update at once
            job_programs, job_store = pool.submit(programs), pool.submit(old_copies)
            data = drv.scan_drivers(cancel, progress)
            data["programs"], data["programs_error"] = job_programs.result()
            data["old_packages"] = [p for p in job_store.result() if p.size >= driver_store.MIN_SIZE]
        return data

    def show(self, data):
        self.scanned = True
        self.data = data
        self.render()
        counts = adv.counts(self.entries)
        parts = [_("Zalecane: {count}.").format(count=counts["recommended"])]
        if data["programs_error"]:
            parts.append(_("Nie udało się zapytać winget o programy."))
        if data["update_error"]:
            parts.append(_("Sterowniki wczytane, ale nie udało się zapytać Windows Update (brak internetu?)."))
        old = data.get("old_packages") or []
        if old:
            parts.append(_("Stare kopie sterowników: {count} ({size}).").format(
                count=len(old), size=human(sum(p.size for p in old))))
        self.app.set_status("  ".join(parts))

    # ── building rows ──
    def render(self):
        keep = {r["package_id"] for r in self.list.checked_rows() if r.get("package_id")}
        if not self.data:
            return
        self.list.clear()
        self.entries = adv.plan(self.data)
        show = self.values.get("show", "all")
        states = next(s for fid, _label, s in adv.FILTERS if fid == show)
        shown = [e for e in self.entries if e.state in states]
        for index, (section, label) in enumerate(adv.SECTIONS):
            items = sorted((e for e in shown if e.section == section), key=lambda e: e.order)
            if not items:
                continue
            n = len(items)
            summary = f"{n} {plural(n, 'pozycja', 'pozycje', 'pozycji')}"
            todo = sum(1 for e in items if e.state in (adv.State.RECOMMENDED, adv.State.CHECK))
            if todo:
                summary += " • " + _("zalecane: {count}").format(count=todo)
            g = self.list.add(label, (summary, "", "", "", ""), {"paths": [], "size": 0, "title": label},
                              checkable=False, tags=("group",), keys=(f"{index:02}", (), (), "", "", ""),
                              open=section != adv.SEC_SYSTEM or show != "all")
            for e in items:
                iid = self.list.add(e.name, (e.status, e.version or "—", e.date or "—", e.provider, e.hardware_id),
                                    self.row_data(e), parent=g, checkable=bool(e.package_id),
                                    keys=(e.name.lower(), e.order, drv.version_tuple(e.version), e.date,
                                          e.provider.lower(), e.hardware_id.lower()),
                                    tags=("muted",) if e.state == adv.State.AUTO else ())
                if e.package_id in keep:
                    self.list.set_checked(iid, True)
        self.list.set_empty(self.empty_text(_("Nic tu nie ma w tym widoku.") if self.entries else _("Nie znaleziono sterowników.")))
        self.touch()  # the filter's counts changed

    @staticmethod
    def row_data(e: adv.Entry) -> dict:
        return {"title": e.name, "paths": [], "size": e.size, "status": e.status, "advice": e.advice,
                "state": e.state, "tone": e.state, "url": e.url, "vendor": e.vendor, "facts": e.facts,
                "package_id": e.package_id, "go_tab": e.go_tab}

    # ── details and actions ──
    def details_lines(self, d, iid):
        if self.list.is_group(iid):
            return [("title", d.get("title", ""))]
        lines = [("title", d.get("title", "")),
                 (_("Stan"), f"{adv.STATE_LABEL.get(d.get('state'), '')} — {d.get('status', '')}"),
                 (_("Co zrobić"), d.get("advice", ""))]
        if d.get("vendor"):
            lines.append((_("Oficjalne źródło"), d["vendor"] + (f" — {d['url']}" if d.get("url") else "")))
        lines += [(label, text, TECH) for label, text in d.get("facts") or []]
        return lines

    def do_update(self):
        app = self.app
        rows = [r for r in self.list.checked_rows() if r.get("package_id")]
        if not rows:
            app.bridge.inform(_("Zaznacz programy do aktualizacji (kwadracik przy nazwie, w sekcji „Programy”)."))
            return
        if app.busy:
            app.bridge.inform(_("Poczekaj, aż skończy się bieżące zadanie (albo kliknij „Przerwij”)."))
            return
        names = "\n".join(f"• {r['title']}" for r in rows[:12]) + (
            _("\n… i jeszcze {value}").format(value=len(rows) - 12) if len(rows) > 12 else "")
        question = _("Zaktualizować {count} {word}?\n\n{names}\n\nwinget pobierze nowe wersje od producentów i je "
                     "zainstaluje. Instalatory mogą pokazać własne okno albo pytanie Windows o uprawnienia. Aktualizując, "
                     "akceptujesz warunki licencji tych programów — tak jak przy ręcznej instalacji. Zamknij te programy "
                     "przed aktualizacją.").format(count=len(rows),
                                                   word=plural(len(rows), "program", "programy", "programów"),
                                                   names=names)
        if not app.bridge.ask(question):
            return

        def work():
            results = []
            for r in rows:
                if app.cancel_event.is_set():
                    break
                app.progress(_("Aktualizuję: {name}…").format(name=r["title"]))
                results.append((r["title"], *winget.upgrade(
                    r["package_id"], cancel=app.cancel_event, on_wait=lambda name=r["title"]: app.progress(
                        _("Kończę: {name} — tego nie można bezpiecznie uciąć w połowie. Następnych już nie uruchomię."
                          ).format(name=name)))))
            return results

        def done(results):
            ok = [name for name, success, _msg in results if success]
            bad = [f"{name}: {msg}" for name, success, msg in results if not success]
            text = _("Zaktualizowano: {count}.").format(count=len(ok))
            if bad:
                text += _("\n\nNie udało się:\n") + "\n".join(bad[:6])
            app.set_status(text.split("\n")[0])
            app.bridge.inform(text, "done")
            self.refresh()

        app.with_restore_point(_("aktualizacją programów"),
                               lambda: app.run_task(_("Aktualizuję programy…"), work, done, critical=True))

    def do_windows_update(self):
        try:
            os.startfile(WINDOWS_UPDATE_URI)
        except OSError:
            os.startfile("ms-settings:windowsupdate")

    def do_maker(self):
        row = self.list.selected_row()
        if row and row.get("url"):
            os.startfile(row["url"])
        else:
            self.app.bridge.inform(_("Najpierw podświetl urządzenie, które ma oficjalną stronę producenta "
                                     "(np. karta graficzna albo płyta główna). Sterowniki wbudowane w Windows "
                                     "i te instalowane przez aplikacje urządzeń nie mają osobnej strony."))

    def do_old_copies(self):
        """Opens “Caches & tools” filtered to the old driver copies (scanning it first if needed)."""
        cache = self.app.by_key["cache"]
        cache.list.set_filter(OLD_COPIES_SEARCH)
        self.app.select_tab("cache")
        if not cache.scanned and not self.app.busy:
            cache.refresh()
