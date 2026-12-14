"""The “Programs & games” tab – installed programs and games in groups: size, when last used, uninstalling."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ...i18n import _, plural
from ...models import CleanupItem, Mode, Risk
from ...scanners.games import is_unused
from ...scanners.programs import (GROUP_GAME, GROUP_NEEDED, GROUP_PROGRAM, SOURCE_PREFETCH, SOURCE_STEAM,
                                  SOURCE_USERASSIST, scan_programs)
from ...settings import SETTINGS
from ...ui.tabs.base import ScanTab
from ...ui.widgets import TECH, CheckList, default_details
from ...utils.format import fmt_age, fmt_date, human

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
)
USAGE_SOURCES = {
    SOURCE_STEAM: _("Steam — dokładna data ostatniej gry"),
    SOURCE_PREFETCH: _("historia uruchomień Windows (Prefetch)"),
    SOURCE_USERASSIST: _("historia uruchomień z menu Start i Eksploratora"),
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
                           "(biblioteki Visual C++, .NET, sterowniki…) jest zwinięta — zostaw ją."))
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
        self.primary(self.list, _("Odinstaluj zaznaczone"), self.uninstall)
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
        self.app.set_status(_("Programy i gry: {count} pozycji, razem {size} (w tym gry: {games}).").format(
            count=len(items), size=human(sum(i.size for i in items)), games=human(sum(i.size for i in games))))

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
                summary += " • " + _("nieużywane od pół roku: {count} ({size})").format(
                    count=len(old), size=human(sum(i.size for i in old)))
            g = self.list.add(title, (human(total), summary, "", ""), {"paths": [], "size": 0, "title": title},
                              checkable=False, tags=("group",), keys=(title, total, 0, 0, ""), open=is_open)
            for item in items:
                installed = item.meta.get("installed") or 0
                who = " • ".join(x for x in (item.meta.get("source"), item.meta.get("publisher"),
                                             item.meta.get("version")) if x)
                self.list.add(item.name, (human(item.size) if item.size else "?", last_used_text(item),
                                          fmt_date(installed), who), item.to_row(), parent=g,
                              checkable=item.meta.get("checkable", True),
                              tags=("muted",) if item.risk == Risk.CAREFUL else (),
                              keys=(item.name.lower(), item.size, item.last_used or 0, installed, who.lower()))
        self.list.set_empty(_("Nic nie pasuje do wybranego filtra.") if days else _("Nie znaleziono programów."))

    def candidates(self) -> list:
        """(risk, size) of programs and games not used for half a year – for the Summary."""
        return [(i.risk, i.size) for i in self.items
                if unused(i) and i.risk != Risk.CAREFUL and i.mode != Mode.INFO
                and not (i.paths and SETTINGS.is_protected_path(i.paths[0]))]

    def details(self, d, _iid):
        if "group" in self.list.tree.item(_iid, "tags"):
            return [("title", d.get("title", ""))]
        lines = default_details(d)
        lines.insert(2, (_("Ostatnio używane"), last_used_text(d)))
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
