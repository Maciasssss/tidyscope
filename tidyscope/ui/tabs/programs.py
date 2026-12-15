"""The “Programs & games” tab – installed programs and games in groups: size, when last used, uninstalling."""
from __future__ import annotations

import os
import time
import tkinter as tk
from tkinter import messagebox, ttk

from ... import compression
from ...config import APP_NAME
from ...i18n import _, plural
from ...models import CleanupItem, Mode, Risk
from ...scanners.games import is_unused
from ...scanners.leftovers import GROUP_LEFTOVER, UNCHANGED_DAYS
from ...scanners.programs import (GROUP_GAME, GROUP_NEEDED, GROUP_PROGRAM, SOURCE_PREFETCH, SOURCE_STEAM,
                                  SOURCE_USERASSIST, scan_programs)
from ...settings import SETTINGS
from ...ui.tabs.base import ScanTab
from ...ui.widgets import TECH, CheckList, default_details
from ...utils.format import fmt_age, fmt_date, human
from ...utils.winapi import is_admin

LAST_RUN_TIP = (_("Kiedy program albo gra były ostatnio uruchamiane. Gry ze Steam – dokładna data ostatniej gry\n"
                  "zapisana przez Steam. Inne – z historii uruchomień Windows (Prefetch, gdy masz uprawnienia\n"
                  "administratora, oraz lista uruchomień z menu Start/Eksploratora).\n"
                  "„—” = brak śladu uruchomienia: zwykle coś nieużywanego od dawna (albo działającego jako usługa)."))
NO_TRACE = -1  # the “no trace of a launch” filter
UNUSED_DAYS = 180

GROUPS = (  # (group, title, open by default)
    (GROUP_GAME, _("Gry"), True),
    (GROUP_PROGRAM, _("Programy"), True),
    (GROUP_NEEDED, _("Potrzebne innym programom (biblioteki, sterowniki)"), False),
    (GROUP_LEFTOVER, _("Pozostałości po odinstalowanych programach"), True),
)
USAGE_SOURCES = {
    SOURCE_STEAM: _("Steam — dokładna data ostatniej gry"),
    SOURCE_PREFETCH: _("historia uruchomień Windows (Prefetch)"),
    SOURCE_USERASSIST: _("historia uruchomień z menu Start i Eksploratora"),
    "changed": _("ostatnia zmiana jakiegokolwiek pliku w folderze"),
}


def unused(item: CleanupItem, days: int = UNUSED_DAYS) -> bool:
    return is_unused(item.last_used or 0, bool(item.meta.get("never_used")), item.meta.get("updated") or 0, days)


def last_used_text(item_or_row) -> str:
    get = item_or_row.get if isinstance(item_or_row, dict) else lambda k, d=None: (
        getattr(item_or_row, k, None) if k == "last_used" else item_or_row.meta.get(k, d))
    if get("last_used"):
        return fmt_age(get("last_used"))
    if get("never_played"):
        return _("jeszcze nie uruchamiana")
    return "—"


class ProgramsTab(ScanTab):
    task_title = _("Czytam listę programów i gier…")
    waiting_text = _("Czytam listę zainstalowanych programów i gier…")
    FILTERS = {_("Wszystkie"): None, _("Nieużywane od 3 miesięcy"): 90, _("Nieużywane od pół roku"): 180,
               _("Nieużywane od roku"): 365, _("Bez śladu uruchomienia"): NO_TRACE}

    def __init__(self, nb, app):
        super().__init__(nb, app,
                         _("Zainstalowane programy i gry (Steam, Epic Games, Xbox, Battle.net i inne) z rozmiarem i datą "
                           "ostatniego użycia. Odinstalowanie uruchamia własny deinstalator programu albo aplikację, z "
                           "której gra pochodzi — to one pytają o potwierdzenie. Grupa „Potrzebne innym programom” "
                           "(biblioteki Visual C++, .NET, sterowniki…) jest zwinięta — zostaw ją. Na dole: foldery, "
                           "które zostały po odinstalowanych programach (trafiają do Kosza)."))
        self.list = CheckList(self, app, [
            (_("Program / gra"), 330, "w"), (_("Rozmiar"), 90, "e"), (_("Ostatnio używane"), 260, "w", LAST_RUN_TIP),
            (_("Zainstalowany"), 105, "w"), (_("Źródło / wydawca / wersja"), 340, "w")],
            details=self.details, tech_columns=(3, 4),
            empty=_("Lista pojawi się po kliknięciu „Wczytaj programy” (albo „Skanuj wszystko”)."))
        self.filter_var = tk.StringVar(value=SETTINGS.choice("programs_filter", self.FILTERS, _("Wszystkie")))
        flt = ttk.Combobox(self.list.extra, textvariable=self.filter_var, values=list(self.FILTERS), width=24,
                           state="readonly")
        flt.pack(side="right")
        flt.bind("<<ComboboxSelected>>", lambda e: self.render())
        ttk.Label(self.list.extra, text=_("Pokaż:")).pack(side="right", padx=(app.px(16), app.px(4)))
        ttk.Button(self.list.extra, text=_("Wczytaj programy"), command=self.refresh).pack(side="right",
                                                                                        padx=app.px(8))
        self.list.pack(fill="both", expand=True)
        self.primary(self.list, _("Odinstaluj / usuń zaznaczone"), self.uninstall)
        undo = ttk.Button(self.list.actions, text=_("Cofnij kompresję"), command=self.uncompress)
        undo.pack(side="right", padx=(app.px(8), 0))
        comp = ttk.Button(self.list.actions, text=_("Skompresuj zaznaczone"), command=self.compress)
        comp.pack(side="right", padx=(app.px(8), 0))
        app.tips.attach(comp, _("Zamiast usuwać: pliki zostają na miejscu i działają normalnie, ale zajmują mniej "
                                "(wbudowana kompresja Windows, zwykle 10–50% mniej). Najlepsze dla dawno nieużywanych "
                                "gier i programów. W pełni odwracalne."))
        self.items: list[CleanupItem] = []

    def save_state(self):
        SETTINGS.set("programs_filter", self.filter_var.get())

    def scan(self, _params, cancel, progress):
        return scan_programs(cancel, progress)

    def show(self, items):
        self.scanned = True
        self.items = items
        self.render()
        games = [i for i in items if i.meta.get("group") == GROUP_GAME]
        left = [i for i in items if i.meta.get("group") == GROUP_LEFTOVER]
        installed = [i for i in items if i.meta.get("group") != GROUP_LEFTOVER]
        text = _("Programy i gry: {count} pozycji, razem {size} (w tym gry: {games}).").format(
            count=len(installed), size=human(sum(i.size for i in installed)), games=human(sum(i.size for i in games)))
        if left:
            text += " " + _("Pozostałości po odinstalowanych: {count} ({size}).").format(
                count=len(left), size=human(sum(i.size for i in left)))
        self.app.set_status(text)

    def _visible(self, item: CleanupItem, days) -> bool:
        if days == NO_TRACE:
            return not item.last_used
        return not days or unused(item, days)

    def render(self):
        days = self.FILTERS.get(self.filter_var.get())
        self.list.clear()
        for group, title, is_open in GROUPS:
            items = sorted((i for i in self.items if i.meta.get("group", GROUP_PROGRAM) == group
                            and self._visible(i, days)), key=lambda i: -i.size)
            if not items:
                continue
            total, n = sum(i.size for i in items), len(items)
            old = [i for i in items if group != GROUP_NEEDED and unused(i)]
            summary = f"{n} {plural(n, 'pozycja', 'pozycje', 'pozycji')}"
            if old:
                summary += " • " + (_("bez zmian od pół roku: {count} ({size})") if group == GROUP_LEFTOVER else
                                    _("nieużywane od pół roku: {count} ({size})")).format(
                    count=len(old), size=human(sum(i.size for i in old)))
            g = self.list.add(title, (human(total), summary, "", ""), {"paths": [], "size": 0, "title": title},
                              checkable=False, tags=("group",), keys=(title, total, 0, 0, ""), open=is_open)
            for item in items:
                needs_admin = item.meta.get("admin") and not is_admin()
                installed = item.meta.get("installed") or 0
                who = " • ".join(x for x in (item.meta.get("source"), item.meta.get("publisher"),
                                             item.meta.get("version")) if x)
                self.list.add(item.name, (human(item.size) if item.size else "?", last_used_text(item),
                                          fmt_date(installed), who), item.to_row(), parent=g,
                              checkable=item.meta.get("checkable", True) and not needs_admin,
                              tags=("muted",) if item.risk == Risk.CAREFUL else (),
                              keys=(item.name.lower(), item.size, item.last_used or 0, installed, who.lower()))
        self.list.set_empty(_("Nic nie pasuje do wybranego filtra.") if days else _("Nie znaleziono programów."))

    def candidates(self) -> list:
        """(risk, size) of programs and games not used for half a year – for the Summary."""
        return [(i.risk, i.size) for i in self.items
                if unused(i) and i.risk != Risk.CAREFUL and i.mode != Mode.INFO
                and i.meta.get("group") != GROUP_LEFTOVER
                and not (i.paths and SETTINGS.is_protected_path(i.paths[0]))]

    def details(self, d, _iid):
        if "group" in self.list.tree.item(_iid, "tags"):
            return [("title", d.get("title", ""))]
        lines = default_details(d)
        if d.get("group") == GROUP_LEFTOVER:
            lines.insert(2, (_("Ostatnia zmiana"), last_used_text(d)))
            lines.append((_("Dlaczego tu jest"), _(
                "Nazwa folderu nie pasuje do żadnego zainstalowanego programu, gry ani usługi, nic z niego nie "
                "korzysta, a od ponad {days} dni nic się w nim nie zmieniło.").format(days=UNCHANGED_DAYS)))
            if d.get("admin") and not is_admin():
                lines.append((_("Uprawnienia"), _("Usunięcie wymaga trybu administratora (przycisk u góry).")))
            for label, text in d.get("facts") or []:
                lines.append((label, text, TECH))
            return lines
        lines.insert(2, (_("Ostatnio używane"), last_used_text(d)))
        folder = (d.get("paths") or [""])[0]
        rec = compression.record_for(folder)
        if rec:
            lines.append((_("Kompresja"), _("skompresowany {date} — zaoszczędzono {saved} (cofniesz przyciskiem „Cofnij "
                                            "kompresję”)").format(date=fmt_date(rec.get("date")),
                                                                  saved=human(rec.get("saved") or 0))))
        elif folder and (d.get("size") or 0) >= compression.MIN_SIZE and d.get("group") != GROUP_NEEDED:
            lines.append((_("Kompresja"), _("możliwa — zwykle 10–50% mniej, pliki działają dalej (przycisk "
                                            "„Skompresuj zaznaczone”).")))
        lines.append((_("Skąd ta data"), USAGE_SOURCES.get(d.get("usage_source"), _(
            "Windows nie ma śladu uruchomienia — program mógł działać jako usługa albo był uruchamiany bardzo dawno")),
            TECH))
        for label, text in d.get("facts") or []:
            lines.append((label, text, TECH))
        if d.get("uninstall_url"):
            lines.append((_("Odinstalowanie"), d["uninstall_url"], TECH))
        elif d.get("uninstall"):
            lines.append((_("Deinstalator"), d["uninstall"], TECH))
        return lines

    def uninstall(self):
        self.app.delete_rows(self.list.checked_rows(), after=lambda _res: self.refresh(),
                             hidden=self.list.hidden_checked())

    # ── compression (reversible, instead of uninstalling) ──
    def _compressible(self):
        rows, skipped = [], []
        for r in self.list.checked_rows():
            folder = (r.get("paths") or [""])[0]
            if (r.get("group") not in (GROUP_NEEDED, GROUP_LEFTOVER) and folder and os.path.isdir(folder)
                    and (r.get("size") or 0) >= compression.MIN_SIZE and not compression.record_for(folder)):
                rows.append(r)
            else:
                skipped.append(r.get("title", ""))
        return rows, skipped

    def compress(self):
        if self.app.busy:
            messagebox.showinfo(APP_NAME, _("Poczekaj, aż skończy się bieżące zadanie (albo kliknij „Przerwij”)."))
            return
        rows, skipped = self._compressible()
        if not rows:
            messagebox.showinfo(APP_NAME, _("Zaznacz gry albo programy do kompresji — co najmniej 200 MB, z folderem na "
                                            "dysku i jeszcze nieskompresowane (biblioteki z grupy „Potrzebne innym "
                                            "programom” są pomijane)."))
            return
        recent = [r for r in rows if r.get("last_used") and r["last_used"] > time.time() - 30 * 86400]
        total = sum(r.get("size") or 0 for r in rows)
        names = "\n".join(f"• {r['title']}" for r in rows[:10])
        text = _("Skompresować {count} {word} ({size})?\n\n{names}\n\nPliki zostają na miejscu i działają normalnie — "
                 "Windows rozpakowuje je w locie przy odczycie. Zwykle oszczędza to 10–50% miejsca (gry z już "
                 "spakowanymi plikami mniej). Trwa kilka minut na każde kilka GB. Cofniesz to przyciskiem „Cofnij "
                 "kompresję”. Zamknij te programy przed kompresją.").format(
            count=len(rows), word=plural(len(rows), "pozycję", "pozycje", "pozycji"), size=human(total), names=names)
        if recent:
            text += _("\n\nUwaga: {count} z nich używasz na bieżąco — kompresja najlepiej sprawdza się dla rzeczy dawno "
                      "nieużywanych.").format(count=len(recent))
        if skipped:
            text += _("\n\nPominę (za małe, bez folderu, już skompresowane albo biblioteki): {count}.").format(
                count=len(skipped))
        if not messagebox.askyesno(APP_NAME, text, icon="question"):
            return

        def work():
            out = []
            for r in rows:
                if self.app.cancel_event.is_set():
                    break
                self.app.progress(_("Kompresuję: {name}… (może to potrwać kilka minut)").format(name=r["title"]))
                out.append((r["title"], compression.compress(r["paths"][0], r["title"], self.app.cancel_event)))
            return out

        def done(results):
            saved = sum(s for _name, s in results)
            text = _("Skompresowano: {count}. Zaoszczędzono {size}.").format(count=len(results), size=human(saved))
            if not is_admin() and saved < total * 0.05:
                text += _("\n\nZaoszczędzono niewiele — część plików (np. w Program Files) wymaga trybu administratora, "
                          "albo pliki były już spakowane przez grę.")
            self.app.set_status(text.split("\n")[0])
            messagebox.showinfo(APP_NAME, text)
            self.app.refresh_disk_info()
            self.render()

        self.app.run_task(_("Kompresuję…"), work, done, critical=True)

    def uncompress(self):
        if self.app.busy:
            messagebox.showinfo(APP_NAME, _("Poczekaj, aż skończy się bieżące zadanie (albo kliknij „Przerwij”)."))
            return
        rows = [r for r in self.list.checked_rows() if compression.record_for((r.get("paths") or [""])[0])]
        if not rows:
            messagebox.showinfo(APP_NAME, _("Zaznacz skompresowane gry albo programy (w szczegółach widać "
                                            "„Kompresja: skompresowany”)."))
            return
        need = sum(compression.record_for(r["paths"][0]).get("saved") or 0 for r in rows)
        if not messagebox.askyesno(APP_NAME, _("Cofnąć kompresję {count} {word}?\n\nPliki znów zajmą pełne miejsce — "
                                               "potrzeba ok. {size} wolnego miejsca.").format(
                count=len(rows), word=plural(len(rows), "pozycję", "pozycje", "pozycji"), size=human(need)),
                icon="question"):
            return

        def work():
            ok = 0
            for r in rows:
                if self.app.cancel_event.is_set():
                    break
                self.app.progress(_("Cofam kompresję: {name}…").format(name=r["title"]))
                ok += compression.uncompress(r["paths"][0], self.app.cancel_event)
            return ok

        def done(ok):
            self.app.set_status(_("Cofnięto kompresję: {count}.").format(count=ok))
            self.app.refresh_disk_info()
            self.render()

        self.app.run_task(_("Cofam kompresję…"), work, done, critical=True)
