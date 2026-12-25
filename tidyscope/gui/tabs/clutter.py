"""The “Empty folders and shortcuts” tab."""
from __future__ import annotations

import os

from ...config import HOME
from ...i18n import _, plural
from ...scanners.clutter import EMPTY_MIN_AGE, scan_clutter
from ..listmodel import ListModel
from .base import ScanTab, action, control


class ClutterTab(ScanTab):
    key, icon = "clutter", "clutter"
    title = _("Puste foldery i skróty")
    intro = _("Foldery bez ani jednego pliku i skróty, które prowadzą do nieistniejących programów (na Pulpicie, w menu "
              "Start i w wybranym folderze). Nie zajmują miejsca — chodzi o porządek. Pomijam foldery programów, "
              "repozytoria git, ukryte i te utworzone w ostatnim tygodniu. Skrótów do dysków sieciowych i odłączonych "
              "nie uznaję za zepsute.")
    task_title = _("Szukam pustych folderów i zepsutych skrótów…")
    primary_action = "delete"

    def __init__(self, app):
        super().__init__(app)
        self.init_folder("clutter", HOME)
        self.list = ListModel([(_("Nazwa"), 300, "w"), (_("Gdzie"), 420, "w"), (_("Uwagi"), 420, "w")],
                              empty=_("Wybierz folder i kliknij „Szukaj”."))

    def controls(self):
        return [self.folder_control("clutter"), control("button", "refresh", text=_("Szukaj"), primary=True)]

    def actions(self):
        return [action("delete", _("Usuń zaznaczone"), primary=True)]

    def scan_params(self):
        root = self.folder_value("clutter")
        return root and {"root": root}

    def scan(self, p, cancel, progress):
        return scan_clutter(p["root"], cancel, progress)

    def show(self, found):
        self.scanned = True
        self.list.clear()
        folders, shortcuts = found["folders"], found["shortcuts"]
        note = _("pusty od co najmniej {days} dni").format(days=EMPTY_MIN_AGE)
        for title, items in ((_("Zepsute skróty"), shortcuts), (_("Puste foldery"), folders)):
            if not items:
                continue
            n = len(items)
            group = self.list.add(title, (f"{n} {plural(n, 'pozycja', 'pozycje', 'pozycji')}", ""),
                                  {"paths": [], "size": 0, "title": title}, checkable=False, tags=("group",), open=True)
            for item in items:
                about = _("prowadzi do: {target}").format(target=item.meta["target"]) if item.meta.get("target") else note
                self.list.add(item.name, (os.path.dirname(item.paths[0]), about), item.to_row(), parent=group,
                              checkable=not (item.meta.get("admin") and not self.app.admin),
                              keys=(item.name.lower(), os.path.dirname(item.paths[0]).lower(), about.lower()))
        self.list.set_empty(self.empty_text(_("Czysto — nie ma tu pustych folderów ani zepsutych skrótów.")))
        self.app.set_status(_("Puste foldery: {folders}, zepsute skróty: {shortcuts}.").format(
            folders=len(folders), shortcuts=len(shortcuts)))

    def do_delete(self):
        self.app.delete_rows(self.list.checked_rows(), after=lambda _res: self.list.remove_missing(),
                             hidden=self.list.hidden_checked())
