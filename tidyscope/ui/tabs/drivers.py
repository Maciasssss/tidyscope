"""The “Drivers” tab – installed drivers by category, newer versions in Windows Update and where to get the rest.

Read-only: nothing is installed from here. Updates are installed by the user in Windows Update or from the
hardware maker's own site.
"""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from tkinter import messagebox, ttk

from ...config import APP_NAME
from ...i18n import _, plural
from ...scanners import drivers as drv
from ...scanners import winget
from ...ui.tabs.base import ScanTab
from ...ui.widgets import TECH, CheckList
from ...utils.format import human

WINDOWS_UPDATE_URI = "ms-settings:windowsupdate-optionalupdates"
GROUP_UPDATES = "updates"


def friendly_version(d: drv.Driver) -> str:
    """NVIDIA's own numbering (621.40) next to Windows' (32.0.16.2140) – the one its app shows."""
    nv = drv.nvidia_version(d.version) if d.category == drv.CAT_GPU and drv.gpu_vendor(d.provider + d.name) \
        and drv.gpu_vendor(d.provider + d.name)[0] == "NVIDIA" else ""
    return f"{nv} ({d.version})" if nv else d.version


class DriversTab(ScanTab):
    """“Updates”: programs with newer versions (winget, updated on request) and drivers (read-only)."""
    task_title = _("Sprawdzam aktualizacje…")
    waiting_text = _("Sprawdzam programy (winget) i sterowniki (Windows Update)… (zwykle do minuty)")

    def __init__(self, nb, app):
        super().__init__(nb, app,
                         _("Nowsze wersje Twoich programów i sterowników. Programy zaktualizujesz tutaj — zaznacz je i "
                           "kliknij „Aktualizuj zaznaczone programy” (oficjalne narzędzie Windows: winget). Sterowników "
                           "TidyScope nie instaluje — pyta Windows Update o nowsze wersje i podpowiada oficjalne źródło. "
                           "Instaluj sterowniki tylko z Windows Update albo ze stron producentów, nigdy z "
                           "„uniwersalnych” programów do aktualizacji sterowników."))
        self.list = CheckList(self, app, [
            (_("Program / urządzenie"), 360, "w"), (_("Stan"), 430, "w"), (_("Wersja"), 170, "w"),
            (_("Data sterownika"), 115, "w"), (_("Dostawca / identyfikator"), 220, "w"),
            (_("Identyfikator sprzętu"), 260, "w")],
            risk=False, tech_columns=(4, 5), details=self.details,
            details_height=6, empty=_("Kliknij „Sprawdź aktualizacje”."))
        ttk.Button(self.list.extra, text=_("Sprawdź aktualizacje"), command=self.refresh).pack(side="right")
        self.list.pack(fill="both", expand=True)
        upd = ttk.Button(self.list.actions, text=_("Aktualizuj zaznaczone programy"), style="Accent.TButton",
                         command=self.update_programs)
        upd.pack(side="right")
        app.tips.attach(upd, _("Pobiera i instaluje nowsze wersje zaznaczonych programów przez winget (oficjalne "
                               "narzędzie Windows). Instalator może pokazać własne okno albo pytanie o uprawnienia."))
        wu = ttk.Button(self.list.actions, text=_("Otwórz Windows Update"), command=self.open_windows_update)
        wu.pack(side="right", padx=app.px(8))
        app.tips.attach(wu, _("Otwiera Ustawienia → Windows Update → Aktualizacje opcjonalne. Tam zaznaczasz "
                              "sterowniki do zainstalowania — Windows pobiera je i instaluje bezpiecznie."))
        site = ttk.Button(self.list.actions, text=_("Strona producenta"), command=self.open_maker_site)
        site.pack(side="right", padx=app.px(8))
        app.tips.attach(site, _("Otwiera w przeglądarce oficjalną stronę ze sterownikami dla podświetlonego "
                                "urządzenia (np. aplikacja NVIDIA, strona AMD albo producenta płyty głównej)."))
        self.data = None

    # ── scanning ──
    def scan(self, _params, cancel, progress):
        def programs():
            try:
                return winget.list_upgrades(), None
            except RuntimeError as exc:
                return [], str(exc)

        with ThreadPoolExecutor(max_workers=2) as pool:  # winget and Windows Update answer at the same time
            job = pool.submit(programs)
            data = drv.scan_drivers(cancel, progress)
            data["programs"], data["programs_error"] = job.result()
        return data

    def show(self, data):
        self.scanned = True
        self.data = data
        self.render()
        n = len(data["updates"])
        parts = [_("Programy z nowszą wersją: {count}.").format(count=len(data["programs"]))
                 if not data["programs_error"] else _("Nie udało się zapytać winget o programy.")]
        if data["update_error"]:
            parts.append(_("Sterowniki wczytane, ale nie udało się zapytać Windows Update (brak internetu?)."))
        else:
            parts.append(_("Sterowniki: {count} {word}, nowsze wersje w Windows Update: {updates}.").format(
                count=len(data["drivers"]), word=plural(len(data["drivers"]), "urządzenie", "urządzenia", "urządzeń"),
                updates=n))
        self.app.set_status("  ".join(parts))

    # ── building rows ──
    def driver_row(self, d: drv.Driver, update, hw: drv.Hardware):
        link = drv.maker_link(d, hw)
        vendor = link[0] if link else ""
        checked, error = self.data["checked"], self.data["update_error"]
        if d.generic_gpu:
            status = _("Brak sterownika producenta karty")
            advice = _("Karta działa na zastępczym sterowniku Windows — gry i filmy będą działać słabo. Zainstaluj "
                       "sterownik producenta karty (przycisk „Strona producenta”).")
        elif update:
            status = _("Nowsza wersja w Windows Update: {version}").format(version=update.version or update.date)
            advice = _("Zainstaluj ją w Ustawienia → Windows Update → Aktualizacje opcjonalne (przycisk „Otwórz "
                       "Windows Update”).")
        elif d.category == drv.CAT_WINDOWS:
            status = _("Aktualizowany automatycznie przez Windows")
            advice = _("Nic — Windows aktualizuje te sterowniki sam.")
        elif d.category == drv.CAT_GPU and link:
            status = _("Najnowszy sprawdzisz w aplikacji {vendor}").format(vendor=vendor)
            advice = _("Producent karty wydaje nowe sterowniki częściej niż Windows Update. Sprawdź w aplikacji "
                       "{vendor} albo na jego stronie (przycisk „Strona producenta”).").format(vendor=vendor)
        elif drv.is_old(d.date):
            status = _("Stary sterownik (z {year}) — sprawdź u producenta").format(year=d.date[:4])
            advice = (_("Windows Update nie ma nowszego. Sprawdź stronę {vendor} (przycisk „Strona producenta”)."
                        ).format(vendor=vendor) if link else
                      _("Windows Update nie ma nowszego. Jeśli urządzenie działa dobrze, nie musisz nic robić."))
        elif checked:
            status = _("Windows Update nie ma nowszej wersji")
            advice = (_("Nic pilnego. Najnowsze wersje sterowników płyty, dźwięku i sieci są na stronie {vendor}."
                        ).format(vendor=vendor) if link else
                      _("Ten sterownik instaluje program producenta urządzenia (np. aplikacja myszy, słuchawek, "
                        "kierownicy) — aktualizuje się razem z nim."))
        else:
            status = _("Nie sprawdzono (brak połączenia z Windows Update)") if error else "—"
            advice = _("Kliknij „Sprawdź sterowniki”, gdy będziesz mieć internet.")
        data = {"title": d.name, "paths": [], "size": 0, "status": status, "advice": advice,
                "url": link[1] if link else "", "vendor": vendor,
                "facts": [(_("Wersja"), friendly_version(d)), (_("Data sterownika"), d.date or "—"),
                          (_("Dostawca sterownika"), d.provider or "—"), (_("Producent urządzenia"), d.manufacturer or "—"),
                          (_("Plik INF"), d.inf or "—"), (_("Identyfikator sprzętu"), d.hardware_id or "—")]}
        if update:
            data["facts"].insert(1, (_("Wersja w Windows Update"),
                                     f"{update.version or '?'} ({update.date or '?'}, {human(update.size)})"))
        values = (status, friendly_version(d), d.date or "—", d.provider, d.hardware_id)
        return d.name, values, data, (d.name.lower(), status.lower(), drv.version_tuple(d.version), d.date,
                                      d.provider.lower(), d.hardware_id.lower())

    def hardware_rows(self, hw: drv.Hardware) -> dict:
        """Extra rows that aren't drivers: the BIOS (Motherboard group) and the CPU (Processor group)."""
        rows = {}
        board = drv.board_vendor(hw.board_maker)
        if hw.board_model:
            label = _("BIOS płyty głównej {model}").format(model=hw.board_model)
            status = _("Aktualizuj tylko według instrukcji producenta")
            advice = _("Aktualizacja BIOS-u bywa ryzykowna (np. zanik prądu w trakcie może uszkodzić płytę). Rób ją "
                       "tylko, jeśli masz problem, który nowa wersja naprawia, i dokładnie według instrukcji "
                       "producenta płyty.")
            rows[drv.CAT_BOARD] = [(label, (status, hw.bios_version, hw.bios_date or "—", hw.board_maker, ""),
                                    {"title": label, "paths": [], "size": 0, "status": status, "advice": advice,
                                     "url": board[1] if board else "", "vendor": board[0] if board else "",
                                     "facts": [(_("Wersja BIOS-u"), hw.bios_version or "—"),
                                               (_("Data BIOS-u"), hw.bios_date or "—"),
                                               (_("Producent płyty"), hw.board_maker or "—")]},
                                    (label.lower(), status.lower(), (), hw.bios_date, "", ""))]
        if hw.cpu:
            status = _("Nie potrzebuje osobnego sterownika")
            advice = _("Procesor nie ma osobnego sterownika — poprawki dostarczają Windows Update i BIOS płyty "
                       "głównej.")
            rows[drv.CAT_CPU] = [(hw.cpu, (status, "", "", "", ""),
                                  {"title": hw.cpu, "paths": [], "size": 0, "status": status, "advice": advice,
                                   "url": "", "vendor": "", "facts": []},
                                  (hw.cpu.lower(), status.lower(), (), "", "", ""))]
        return rows

    def render(self):
        if not self.data:
            return
        self.list.clear()
        self.render_programs()
        drivers, hw = self.data["drivers"], self.data["hardware"]
        found, _loose = drv.match_updates(drivers, self.data["updates"])
        updates = self.data["updates"]
        if updates:
            title = _("Proponowane przez Windows Update")
            g = self.list.add(title, (_("{count} do zainstalowania").format(count=len(updates)), "", "", "", ""),
                              {"paths": [], "size": 0, "title": title, "group": GROUP_UPDATES}, checkable=False,
                              tags=("group",), keys=("0", "", (), "", "", ""), open=True)
            for u in updates:
                status = _("Do zainstalowania w Windows Update")
                self.list.add(u.title, (status, u.version, u.date or "—", u.manufacturer, u.hardware_id),
                              {"title": u.title, "paths": [], "size": 0, "status": status,
                               "advice": _("Zainstaluj w Ustawienia → Windows Update → Aktualizacje opcjonalne "
                                           "(przycisk „Otwórz Windows Update”)."),
                               "url": "", "vendor": "",
                               "facts": [(_("Urządzenie"), u.model or "—"), (_("Klasa"), u.driver_class or "—"),
                                         (_("Rozmiar pobierania"), human(u.size)),
                                         (_("Identyfikator sprzętu"), u.hardware_id or "—")]},
                              parent=g, checkable=False,
                              keys=(u.title.lower(), status.lower(), drv.version_tuple(u.version), u.date,
                                    u.manufacturer.lower(), u.hardware_id.lower()))
        extra = self.hardware_rows(hw)
        for cat, label in drv.CATEGORIES:
            rows = [self.driver_row(d, found.get(id(d)), hw) for d in drivers if d.category == cat]
            rows = extra.get(cat, []) + sorted(rows, key=lambda r: r[0].lower())
            if not rows:
                continue
            n = len(rows)
            waiting = sum(1 for d in drivers if d.category == cat and id(d) in found)
            summary = f"{n} {plural(n, 'urządzenie', 'urządzenia', 'urządzeń')}"
            if waiting:
                summary += " • " + _("nowsze w Windows Update: {count}").format(count=waiting)
            g = self.list.add(label, (summary, "", "", "", ""), {"paths": [], "size": 0, "title": label},
                              checkable=False, tags=("group",), keys=(str(cat), "", (), "", "", ""),
                              open=cat != drv.CAT_WINDOWS)
            for name, values, data, keys in rows:
                self.list.add(name, values, data, parent=g, checkable=False, keys=keys,
                              tags=("muted",) if cat == drv.CAT_WINDOWS else ())
        self.list.set_empty(_("Nie znaleziono sterowników."))

    def render_programs(self):
        programs, error = self.data.get("programs") or [], self.data.get("programs_error")
        title = _("Programy z nowszą wersją (winget)")
        if error:
            g = self.list.add(title, (_("nie udało się sprawdzić"), "", "", "", ""),
                              {"paths": [], "size": 0, "title": title, "status": error}, checkable=False,
                              tags=("group",), keys=("00", "", (), "", "", ""), open=True)
            self.list.add(_("winget nie odpowiedział"), (error[:120], "", "", "", ""),
                          {"title": _("winget nie odpowiedział"), "paths": [], "size": 0, "status": error,
                           "advice": _("Jeśli winget prosi o zgodę na warunki źródła, uruchom raz w terminalu: winget "
                                       "upgrade — i zaakceptuj je sam. Potem kliknij „Sprawdź aktualizacje”."),
                           "facts": []}, parent=g, checkable=False)
            return
        if not programs:
            return
        g = self.list.add(title, (_("{count} do aktualizacji").format(count=len(programs)), "", "", "", ""),
                          {"paths": [], "size": 0, "title": title}, checkable=False, tags=("group",),
                          keys=("00", "", (), "", "", ""), open=True)
        for p in sorted(programs, key=lambda p: p.name.lower()):
            status = _("Nowa wersja: {version}").format(version=p.available)
            self.list.add(p.name, (status, f"{p.version} → {p.available}", "", p.package_id, ""),
                          {"title": p.name, "paths": [], "size": 0, "status": status, "package_id": p.package_id,
                           "advice": _("Zaznacz i kliknij „Aktualizuj zaznaczone programy” — winget pobierze nową wersję "
                                       "od producenta i zainstaluje ją. Twoje ustawienia w programie zostają."),
                           "facts": [(_("Zainstalowana wersja"), p.version), (_("Nowa wersja"), p.available),
                                     (_("Identyfikator winget"), p.package_id)]},
                          parent=g, keys=(p.name.lower(), status.lower(), drv.version_tuple(p.available), "",
                                          p.package_id.lower(), ""))

    def update_programs(self):
        rows = [r for r in self.list.checked_rows() if r.get("package_id")]
        if not rows:
            messagebox.showinfo(APP_NAME, _("Zaznacz programy do aktualizacji (kwadracik przy nazwie, w grupie "
                                            "„Programy z nowszą wersją”)."))
            return
        if self.app.busy:
            messagebox.showinfo(APP_NAME, _("Poczekaj, aż skończy się bieżące zadanie (albo kliknij „Przerwij”)."))
            return
        names = "\n".join(f"• {r['title']}" for r in rows[:12]) + (
            _("\n… i jeszcze {value}").format(value=len(rows) - 12) if len(rows) > 12 else "")
        question = _("Zaktualizować {count} {word}?\n\n{names}\n\nwinget pobierze nowe wersje od producentów i je "
                     "zainstaluje. Instalatory mogą pokazać własne okno albo pytanie Windows o uprawnienia. Aktualizując, "
                     "akceptujesz warunki licencji tych programów — tak jak przy ręcznej instalacji. Zamknij te programy "
                     "przed aktualizacją.").format(count=len(rows),
                                                   word=plural(len(rows), "program", "programy", "programów"),
                                                   names=names)
        if not messagebox.askyesno(APP_NAME, question, icon="question"):
            return

        def work():
            results = []
            for r in rows:
                if self.app.cancel_event.is_set():
                    break
                self.app.progress(_("Aktualizuję: {name}…").format(name=r["title"]))
                results.append((r["title"], *winget.upgrade(r["package_id"])))
            return results

        def done(results):
            ok = [name for name, success, _msg in results if success]
            bad = [f"{name}: {msg}" for name, success, msg in results if not success]
            text = _("Zaktualizowano: {count}.").format(count=len(ok))
            if bad:
                text += _("\n\nNie udało się:\n") + "\n".join(bad[:6])
            self.app.set_status(text.split("\n")[0])
            messagebox.showinfo(APP_NAME, text)
            self.refresh()

        self.app.with_restore_point(_("aktualizacją programów"),
                                    lambda: self.app.run_task(_("Aktualizuję programy…"), work, done, critical=True))

    # ── details and actions ──
    def details(self, d, iid):
        if "group" in self.list.tree.item(iid, "tags"):
            return [("title", d.get("title", ""))]
        lines = [("title", d.get("title", "")), (_("Stan"), d.get("status", "")), (_("Co zrobić"), d.get("advice", ""))]
        if d.get("vendor"):
            lines.append((_("Oficjalne źródło"), d["vendor"] + (f" — {d['url']}" if d.get("url") else "")))
        lines += [(label, text, TECH) for label, text in d.get("facts") or []]
        return lines

    def open_windows_update(self):
        try:
            os.startfile(WINDOWS_UPDATE_URI)
        except OSError:
            os.startfile("ms-settings:windowsupdate")

    def open_maker_site(self):
        sel = self.list.tree.selection()
        row = self.list.rows.get(sel[0]) if sel else None
        if row and row.get("url"):
            os.startfile(row["url"])
        else:
            messagebox.showinfo(APP_NAME, _("Najpierw podświetl urządzenie, które ma oficjalną stronę producenta "
                                            "(np. karta graficzna albo płyta główna). Sterowniki wbudowane w Windows "
                                            "i te instalowane przez aplikacje urządzeń nie mają osobnej strony."))
