"""The “Caches & tools” tab."""
from __future__ import annotations

import os
from tkinter import ttk

from ...models import CleanupItem
from ...scanners.catalog import scan_caches
from ...ui.tabs.base import ScanTab
from ...ui.widgets import CheckList
from ...utils.format import fmt_age, human
from ...utils.winapi import is_admin
from ...i18n import _


class CacheTab(ScanTab):
    task_title = _("Liczę rozmiary folderów…")
    waiting_text = _("Liczę… wyniki pojawią się tu na bieżąco.")
    def __init__(self, nb, app):
        super().__init__(nb, app,
                         _("Pliki, które programy odtworzą same: pliki tymczasowe, pobrane paczki, cache przeglądarek, "
                         "a także rzeczy programistów — emulatory Androida, stare wersje rozszerzeń VS Code i Android "
                         "Studio, Docker, Conda. Kliknij wiersz, żeby przeczytać, co się stanie po usunięciu. "
                         "Cache i pliki tymczasowe są usuwane od razu, reszta trafia do Kosza."))
        self.list = CheckList(self, app, [
            (_("Co to jest"), 310, "w"), (_("Rozmiar"), 90, "e"),
            (_("Ostatnio używane"), 190, "w", _("Kiedy ostatnio używano emulatora, obrazu systemu, starej wersji IDE albo "
                                           "przeglądarek Playwright. Przy cache nie ma to znaczenia — tam jest „—”.")),
            (_("Opis"), 400, "w"), (_("Ścieżka / polecenie"), 280, "w")], tech_columns=(4,),
            empty=_("Liczę… wyniki pojawią się tu na bieżąco."))
        ttk.Button(self.list.extra, text=_("Przelicz ponownie"), command=self.refresh).pack(side="right")
        self.list.pack(fill="both", expand=True)
        self.primary(self.list, _("Wyczyść zaznaczone"), self.clean)

    def scan(self, _params, cancel, progress):
        return scan_caches(cancel, progress, on_item=lambda item: self.app.post(self.add_item, item))

    def add_item(self, item: CleanupItem):
        size_txt = _("do {size}").format(size=human(item.size)) if item.estimate else human(item.size)
        if item.command:
            where = " ".join([os.path.basename(item.command[0]), *item.command[1:]])
        else:
            where = " ; ".join(item.paths)
        needs_admin = item.meta.get("admin") and not is_admin()  # you can see how much it takes, but it can't be selected
        self.list.add(item.name, (size_txt, fmt_age(item.last_used), item.what, where), item.to_row(),
                      checkable=not needs_admin, keys=(item.name, item.size, item.last_used or 0, item.what, where))

    def show(self, results):
        self.scanned = True
        self.list.sort_by(2, desc=True)
        self.list.set_empty(_("Wszystko czyste — nie ma tu nic do usunięcia."))
        total = sum(item.size for item in results)
        self.app.set_status(_("Cache i narzędzia: razem {size} w {count} miejscach.").format(size=human(total), count=len(results)))

    def clean(self):
        self.app.delete_rows(self.list.checked_rows(), after=lambda _res: self.refresh(), hidden=self.list.hidden_checked())
