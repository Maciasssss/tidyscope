"""The “Largest files” tab."""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk

from ...config import HOME, PROTECTED_FILES
from ...safety import risky_location
from ...scanners.large_files import EXT_TO_KIND, KIND_INFO, find_large_files
from ...settings import SETTINGS
from ...ui.tabs.base import ScanTab
from ...ui.widgets import CheckList, FolderPicker
from ...utils.format import fmt_age, fmt_date, human
from ...utils.fs import atime_enabled
from ...i18n import _


class LargeFilesTab(ScanTab):
    task_title = _("Szukam największych plików…")
    def __init__(self, nb, app):
        super().__init__(nb, app,
                         _("Lista największych plików w wybranym folderze — często to zapomniane instalatory, obrazy płyt, "
                         "filmy czy stare kopie zapasowe. Żeby przeszukać cały dysk, wpisz C:\\  (pliki systemowe są "
                         "oznaczone i nie da się ich zaznaczyć)."))
        bar = self.bar()
        self.picker = FolderPicker(bar, app, "large", HOME)
        self.picker.pack(side="left", fill="x", expand=True)
        ttk.Label(bar, text=_("Ile pokazać:")).pack(side="left", padx=(app.px(10), app.px(4)))
        self.count_var = tk.StringVar(value=SETTINGS.get("large_count", "200"))
        ttk.Combobox(bar, textvariable=self.count_var, values=["100", "200", "500", "1000"], width=6,
                     state="readonly").pack(side="left")
        ttk.Button(bar, text=_("Szukaj"), style="Accent.TButton", command=self.refresh).pack(side="left", padx=app.px(8))
        bar2 = self.bar()
        self.skip_var = tk.BooleanVar(value=SETTINGS.get("large_skip", True))
        skip = ttk.Checkbutton(bar2, text=_("Pomijaj foldery systemowe, programy i katalogi programistyczne"),
                               variable=self.skip_var)
        skip.pack(side="left")
        app.tips.attach(skip, _("Zalecane. Pliki w środku zainstalowanych programów są im potrzebne. "
                              "Całe foldery venv/node_modules znajdziesz w zakładce Programowanie."))
        self.list = CheckList(self, app, [
            (_("Plik"), 290, "w"), (_("Rozmiar"), 90, "e"), (_("Folder"), 390, "w"),
            (_("Ostatnio otwierany"), 190, "w", _("Kiedy plik był ostatnio otwierany (np. film oglądany, instalator "
                                             "uruchamiany). Pliki nieotwierane od lat to dobrzy kandydaci do usunięcia.")),
            (_("Rodzaj"), 160, "w")], preview=True,
                              empty=_("Wybierz folder i kliknij „Szukaj”.\nŻeby przeszukać cały dysk, wpisz C:\\"))
        self.list.pack(fill="both", expand=True)
        self.primary(self.list, _("Usuń zaznaczone"), self.delete)

    def save_state(self):
        SETTINGS.set("large_count", self.count_var.get())
        SETTINGS.set("large_skip", self.skip_var.get())

    def scan_params(self):
        root = self.picker.get()
        return root and {"root": root, "limit": int(self.count_var.get()), "skip": self.skip_var.get()}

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
                    risk, effect = "careful", _("Ten plik leży w miejscu: {where}. Usunięcie może zepsuć program.").format(where=where)
                checkable = True
            self.list.add(name, (human(size), os.path.dirname(path), fmt_age(opened), kind),
                          {"paths": [path], "size": size, "title": path, "mode": "whole", "risk": risk,
                           "what": _("Plik: {kind}. Ostatnio otwierany: {age}, zmieniany: {date}.").format(kind=kind, age=fmt_age(opened), date=fmt_date(mtime)),
                           "effect": effect, "restore": restore, "last_used": opened},
                          checkable=checkable, keys=(name.lower(), size, os.path.dirname(path).lower(), opened, kind))
        self.list.set_empty(_("Nic nie znaleziono."))
        self.app.set_status(_("Największe pliki: pokazano {count}, razem {size}.").format(count=len(files), size=human(sum(f[0] for f in files))))

    def delete(self):
        self.app.delete_rows(self.list.checked_rows(), after=lambda _res: self.list.remove_missing(),
                             hidden=self.list.hidden_checked())
