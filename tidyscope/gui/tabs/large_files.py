"""The “Largest files” tab."""
from __future__ import annotations

import os

from ...config import HOME, PROTECTED_FILES
from ...i18n import _
from ...safety import risky_location
from ...scanners.large_files import EXT_TO_KIND, KIND_INFO, find_large_files
from ...settings import SETTINGS
from ...utils.format import fmt_age, fmt_date, human
from ...utils.fs import atime_enabled
from ..listmodel import ListModel
from .base import ScanTab, action, control

SKIP_TEXT = _("Pomijaj foldery systemowe, programy i katalogi programistyczne")


class LargeFilesTab(ScanTab):
    key, icon = "large", "large"
    title = _("Największe pliki")
    intro = _("Lista największych plików w wybranym folderze — często to zapomniane instalatory, obrazy płyt, "
              "filmy czy stare kopie zapasowe. Żeby przeszukać cały dysk, wpisz C:\\  (pliki systemowe są "
              "oznaczone i nie da się ich zaznaczyć).")
    task_title = _("Szukam największych plików…")
    primary_action = "delete"

    def __init__(self, app):
        super().__init__(app)
        self.init_folder("large", HOME)
        self.values["count"] = SETTINGS.get("large_count", "200")
        self.values["skip"] = SETTINGS.get("large_skip", True)
        self.list = ListModel([
            (_("Plik"), 290, "w"), (_("Rozmiar"), 90, "e"), (_("Folder"), 390, "w"),
            (_("Ostatnio otwierany"), 190, "w", _("Kiedy plik był ostatnio otwierany (np. film oglądany, instalator "
                                                 "uruchamiany). Pliki nieotwierane od lat to dobrzy kandydaci do "
                                                 "usunięcia.")),
            (_("Rodzaj"), 160, "w")], preview=True,
            empty=_("Wybierz folder i kliknij „Szukaj”.\nŻeby przeszukać cały dysk, wpisz C:\\"))

    def controls(self):
        return [self.folder_control("large"),
                control("select", "count", label=_("Ile pokazać:"), value=self.values["count"],
                        options=["100", "200", "500", "1000"]),
                control("button", "refresh", text=_("Szukaj"), primary=True),
                control("toggle", "skip", label=SKIP_TEXT, value=self.values["skip"],
                        tip=_("Zalecane. Pliki w środku zainstalowanych programów są im potrzebne. "
                              "Całe foldery venv/node_modules znajdziesz w zakładce Programowanie."))]

    def actions(self):
        return [action("delete", _("Usuń zaznaczone"), primary=True)]

    def save_state(self):
        SETTINGS.set("large_count", self.values["count"])
        SETTINGS.set("large_skip", bool(self.values["skip"]))

    def scan_params(self):
        root = self.folder_value("large")
        return root and {"root": root, "limit": int(self.values["count"]), "skip": bool(self.values["skip"])}

    def scan(self, p, cancel, progress):
        return find_large_files(p["root"], p["limit"], p["skip"], cancel, progress)

    def show(self, files):
        self.list.clear()
        restore = _("Z Kosza (gdy włączona jest opcja „Usuwaj do Kosza”).")
        for size, path, mtime, atime in files:
            opened = atime if atime_enabled() else mtime
            name = os.path.basename(path)
            ext = os.path.splitext(name)[1].lower()
            if name.lower() in PROTECTED_FILES:
                kind, risk, effect, checkable = _("plik systemowy Windows"), "protected", _("Windows go potrzebuje."), False
            else:
                kind = EXT_TO_KIND.get(ext, ext or "—")
                risk, effect = KIND_INFO.get(kind, ("careful", _("Zniknie plik — może to być Twoje zdjęcie, film, "
                                                               "dokument albo część programu. Sprawdź, zanim usuniesz.")))
                where = risky_location(path)
                if where:
                    risk, effect = "careful", _("Ten plik leży w miejscu: {where}. Usunięcie może zepsuć program.").format(
                        where=where)
                checkable = True
            self.list.add(name, (human(size), os.path.dirname(path), fmt_age(opened), kind),
                          {"paths": [path], "size": size, "title": path, "mode": "whole", "risk": risk,
                           "what": _("Plik: {kind}. Ostatnio otwierany: {age}, zmieniany: {date}.").format(
                               kind=kind, age=fmt_age(opened), date=fmt_date(mtime)),
                           "effect": effect, "restore": restore, "last_used": opened},
                          checkable=checkable, keys=(name.lower(), size, os.path.dirname(path).lower(), opened, kind))
        self.scanned = True
        self.list.set_empty(self.empty_text(_("Nic nie znaleziono.")))
        self.app.set_status(_("Największe pliki: pokazano {count}, razem {size}.").format(
            count=len(files), size=human(sum(f[0] for f in files))))

    def do_delete(self):
        self.app.delete_rows(self.list.checked_rows(), after=lambda _res: self.list.remove_missing(),
                             hidden=self.list.hidden_checked())
