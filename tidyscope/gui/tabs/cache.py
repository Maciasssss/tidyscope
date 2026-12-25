"""The “Caches & tools” tab."""
from __future__ import annotations

import os

from ...i18n import _
from ...models import CleanupItem
from ...scanners import windows_cleanup
from ...scanners.catalog import scan_caches
from ...scanners.drivers import DRIVER_LIST
from ...utils.format import fmt_age, human
from ...utils.scan_cache import CACHE
from ..listmodel import ListModel
from .base import ScanTab, action, control


class CacheTab(ScanTab):
    key, icon = "cache", "cache"
    remembers = True
    title = _("Cache i narzędzia")
    intro = _("Pliki, które programy odtworzą same: pliki tymczasowe, pobrane paczki, cache przeglądarek, "
              "a także rzeczy programistów — emulatory Androida, stare wersje rozszerzeń VS Code i Android "
              "Studio, Docker, Conda. Kliknij wiersz, żeby przeczytać, co się stanie po usunięciu. "
              "Cache i pliki tymczasowe są usuwane od razu, reszta trafia do Kosza.")
    task_title = _("Liczę rozmiary folderów…")
    waiting_text = _("Liczę… wyniki pojawią się tu na bieżąco.")
    primary_action = "clean"

    def __init__(self, app):
        super().__init__(app)
        self.list = ListModel([
            (_("Co to jest"), 310, "w"), (_("Rozmiar"), 90, "e"),
            (_("Ostatnio używane"), 190, "w", _("Kiedy ostatnio używano emulatora, obrazu systemu, starej wersji IDE "
                                               "albo przeglądarek Playwright. Przy cache nie ma to znaczenia — tam "
                                               "jest „—”.")),
            (_("Opis"), 400, "w"), (_("Ścieżka / polecenie"), 280, "w")], tech_columns=(4,),
            empty=_("Liczę… wyniki pojawią się tu na bieżąco."))
        windows_cleanup.COMPONENT_STORE.on_ready = lambda: app.post(self.store_measured)

    def controls(self):
        return [control("button", "refresh", text=_("Przelicz ponownie"))]

    def actions(self):
        return [action("clean", _("Wyczyść zaznaczone"), primary=True)]

    def scan(self, _params, cancel, progress):
        return scan_caches(cancel, progress, on_item=lambda item: self.app.post(self.add_item, item))

    def add_item(self, item: CleanupItem):
        self._replace(item)
        size_txt = _("do {size}").format(size=human(item.size)) if item.estimate else human(item.size)
        if item.command:
            where = " ".join([os.path.basename(item.command[0]), *item.command[1:]])
        else:
            where = " ; ".join(item.paths)
        needs_admin = item.meta.get("admin") and not self.app.admin  # visible, but it can't be selected
        return self.list.add(item.name, (size_txt, fmt_age(item.last_used), item.what, where), item.to_row(),
                             checkable=not needs_admin,
                             keys=(item.name, item.size, item.last_used or 0, item.what, where))

    def _replace(self, item: CleanupItem):
        """The same thing found in the previous scan (locked) – or an older answer of a background measurement."""
        for iid in list(self.list.top):
            row = self.list.rows[iid]
            if (iid in self.list.stale and row.get("title") == item.title) or (
                    item.meta.get("forget") and row.get("forget") == item.meta["forget"]):
                self.list.remove(iid)

    def store_measured(self):
        """The background analysis of Windows' component store is ready: update that one row."""
        chosen = any(r.get("forget") == windows_cleanup.COMPONENT_STORE_KEY for r in self.list.checked_rows())
        items = list(windows_cleanup.component_store_items())
        if not items:
            for iid in [i for i in self.list.top if self.list.rows[i].get("forget") == windows_cleanup.COMPONENT_STORE_KEY]:
                self.list.remove(iid)
        for item in items:
            self.list.set_checked(self.add_item(item), chosen)
        if self.scanned and items:
            self.list.sort_by(2, desc=True)

    def show(self, results):
        self.scanned = True
        if not self.partial:
            self.list.drop_stale()
        self.list.sort_by(2, desc=True)
        self.list.set_empty(self.empty_text(_("Wszystko czyste — nie ma tu nic do usunięcia.")))
        total = sum(item.size for item in results)
        self.app.set_status(_("Cache i narzędzia: razem {size} w {count} miejscach.").format(size=human(total),
                                                                                         count=len(results)))

    def do_clean(self):
        rows = self.list.checked_rows()
        stale = [r["forget"] for r in rows if r.get("forget")]

        def after(_res):
            CACHE.forget(*stale)  # e.g. the DISM analysis – measure again after cleaning it
            DRIVER_LIST.forget()  # an old driver copy may be gone
            self.refresh()

        self.app.delete_rows(rows, after=after, hidden=self.list.hidden_checked())
