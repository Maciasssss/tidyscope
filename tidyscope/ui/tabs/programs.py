"""The “Programs” tab – installed apps: size, when they were last run, uninstalling."""
from __future__ import annotations

import time
import tkinter as tk
from tkinter import ttk

from ...models import CleanupItem, Risk
from ...scanners.programs import scan_programs
from ...settings import SETTINGS
from ...ui.tabs.base import ScanTab
from ...ui.widgets import CheckList, default_details
from ...utils.format import fmt_age, fmt_date, human
from ...i18n import _

LAST_RUN_TIP = (_("Kiedy program był ostatnio uruchamiany – z historii uruchomień Windows (Prefetch, gdy masz\n"
                "uprawnienia administratora, oraz lista uruchomień z menu Start/Eksploratora).\n"
                "„—” = brak śladu uruchomienia: zwykle program nieużywany od dawna (albo działający jako usługa)."))
NO_TRACE = -1  # the “no trace of a launch” filter


class ProgramsTab(ScanTab):
    task_title = _("Czytam listę programów…")
    waiting_text = _("Czytam listę zainstalowanych programów…")
    FILTERS = {_("Wszystkie"): None, _("Nieużywane od 3 miesięcy"): 90, _("Nieużywane od pół roku"): 180,
               _("Nieużywane od roku"): 365, _("Bez śladu uruchomienia"): NO_TRACE}

    def __init__(self, nb, app):
        super().__init__(nb, app,
                         _("Zainstalowane programy z rozmiarem i datą ostatniego uruchomienia. Odinstalowanie uruchamia "
                         "własny deinstalator programu (on zapyta o potwierdzenie i posprząta po sobie). Czerwone są "
                         "potrzebne innym programom (biblioteki Visual C++, .NET, sterowniki…) — zostaw je."))
        self.list = CheckList(self, app, [
            (_("Program"), 320, "w"), (_("Rozmiar"), 90, "e"), (_("Ostatnio uruchamiany"), 200, "w", LAST_RUN_TIP),
            (_("Zainstalowany"), 105, "w"), (_("Wydawca / wersja"), 360, "w")], details=self.details,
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
        self.app.set_status(_("Programy: {count} zainstalowanych, razem {size}.").format(count=len(items), size=human(sum(i.size for i in items))))

    def render(self):
        days = self.FILTERS.get(self.filter_var.get())
        cutoff = time.time() - days * 86400 if days and days > 0 else None
        self.list.clear()
        for item in sorted(self.items, key=lambda i: -i.size):
            if days == NO_TRACE and item.last_used:
                continue
            if cutoff and not (item.last_used and item.last_used < cutoff):
                continue
            installed = item.meta.get("installed") or 0
            who = " • ".join(x for x in (item.meta.get("publisher"), item.meta.get("version")) if x)
            self.list.add(item.name, (human(item.size) if item.size else "?", fmt_age(item.last_used),
                                      fmt_date(installed), who), item.to_row(),
                          keys=(item.name.lower(), item.size, item.last_used or 0, installed, who.lower()))
        self.list.set_empty(_("Nic nie pasuje do wybranego filtra.") if days else _("Nie znaleziono programów."))

    def candidates(self) -> list:
        """(risk, size) of programs not run for half a year – for the Summary."""
        cutoff = time.time() - 180 * 86400
        return [(i.risk, i.size) for i in self.items
                if i.last_used and i.last_used < cutoff and i.risk != Risk.CAREFUL
                and not (i.paths and SETTINGS.is_protected_path(i.paths[0]))]

    def details(self, d, _iid):
        lines = default_details(d)
        lines.insert(2, (_("Ostatnio uruchamiany"), fmt_age(d.get("last_used"))))
        lines.append((_("Deinstalator"), d.get("uninstall", "")))
        return lines

    def uninstall(self):
        self.app.delete_rows(self.list.checked_rows(), after=lambda _res: self.refresh(),
                             hidden=self.list.hidden_checked())
