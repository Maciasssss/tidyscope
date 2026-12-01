"""Dialogs (the protected list)."""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, ttk

from ..config import ICON_FILE
from ..settings import SETTINGS
from ..i18n import _


class ProtectedDialog(tk.Toplevel):
    """List of things the program will never select or delete."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        pal = app.pal
        self.title(_("Chronione — nigdy nie usuwaj"))
        self.transient(app)
        self.geometry(f"{app.px(680)}x{app.px(560)}")
        if pal["bg"]:
            self.configure(bg=pal["bg"])
        if ICON_FILE.exists():
            try:
                self.iconbitmap(str(ICON_FILE))
            except tk.TclError:
                pass
        f = ttk.Frame(self, padding=app.px(14))
        f.pack(fill="both", expand=True)
        ttk.Label(f, text=_("Rzeczy z tej listy nigdy nie zostaną zaznaczone ani usunięte — także wtedy, gdy leżą w "
                          "środku czyszczonego folderu. Szybciej: kliknij prawym przyciskiem wiersz na liście i wybierz "
                          "„Chroń — nigdy nie usuwaj”."), style="Intro.TLabel", wraplength=app.px(640),
                  justify="left").pack(fill="x")
        ttk.Label(f, text=_("Foldery i pliki"), font=app.bold).pack(anchor="w", pady=(app.px(12), app.px(4)))
        self.paths = self._listbox(f, SETTINGS.data["protected_paths"], 8)
        bar = ttk.Frame(f)
        bar.pack(fill="x", pady=app.px(4))
        ttk.Button(bar, text=_("Dodaj folder…"), command=self.add_folder).pack(side="left")
        ttk.Button(bar, text=_("Dodaj plik…"), command=self.add_file).pack(side="left", padx=app.px(6))
        ttk.Button(bar, text=_("Usuń z listy"), command=lambda: self.remove(self.paths, "protected_paths")).pack(side="left")
        ttk.Label(f, text=_("Pakiety Pythona"), font=app.bold).pack(anchor="w", pady=(app.px(14), app.px(4)))
        self.pkgs = self._listbox(f, SETTINGS.data["protected_packages"], 4)
        bar2 = ttk.Frame(f)
        bar2.pack(fill="x", pady=app.px(4))
        self.pkg_var = tk.StringVar()
        entry = ttk.Entry(bar2, textvariable=self.pkg_var, width=28)
        entry.pack(side="left")
        entry.bind("<Return>", lambda e: self.add_package())
        ttk.Button(bar2, text=_("Dodaj pakiet"), command=self.add_package).pack(side="left", padx=app.px(6))
        ttk.Button(bar2, text=_("Usuń z listy"), command=lambda: self.remove(self.pkgs, "protected_packages")).pack(
            side="left")
        ttk.Button(f, text=_("Gotowe"), style="Accent.TButton", command=self.destroy).pack(anchor="e", pady=(app.px(14), 0))

    def _listbox(self, parent, items, height):
        pal = self.app.pal
        lb = tk.Listbox(parent, height=height, selectmode="extended", relief="flat", highlightthickness=1,
                        bg=pal["field"], fg=pal["fg"], selectbackground=pal["accent"], selectforeground="#ffffff",
                        highlightbackground=pal["border"], highlightcolor=pal["accent"], activestyle="none")
        lb.pack(fill="x")
        for item in items:
            lb.insert("end", item)
        return lb

    def _add(self, lb, key, value):
        if value and value not in SETTINGS.data[key]:
            SETTINGS.data[key].append(value)
            lb.insert("end", value)
            self.changed()

    def add_folder(self):
        d = filedialog.askdirectory(parent=self, title=_("Folder, którego nigdy nie usuwać"))
        if d:
            self._add(self.paths, "protected_paths", os.path.normpath(d))

    def add_file(self):
        p = filedialog.askopenfilename(parent=self, title=_("Plik, którego nigdy nie usuwać"))
        if p:
            self._add(self.paths, "protected_paths", os.path.normpath(p))

    def add_package(self):
        self._add(self.pkgs, "protected_packages", self.pkg_var.get().strip())
        self.pkg_var.set("")

    def remove(self, lb, key):
        for idx in reversed(lb.curselection()):
            value = lb.get(idx)
            if value in SETTINGS.data[key]:
                SETTINGS.data[key].remove(value)
            lb.delete(idx)
        self.changed()

    def changed(self):
        SETTINGS.save()
        self.app.refresh_protection()
