"""The “Duplicates” tab."""
from __future__ import annotations

import datetime as dt
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from ...config import APP_NAME, HOME
from ...safety import risky_location
from ...scanners.duplicates import find_duplicates, keep_order_key, replace_with_hardlinks
from ...scanners.similar_photos import find_similar_photos
from ...settings import SETTINGS
from ...ui.tabs.base import ScanTab
from ...ui.widgets import CheckList, FolderPicker, default_details
from ...utils.format import decimal, human, plural
from ...i18n import _


class DuplicatesTab(ScanTab):
    task_title = _("Szukam duplikatów…")
    waiting_text = _("Szukam… przy dużych folderach może to chwilę potrwać.")
    SIZES = {"10 KB": 10 << 10, "100 KB": 100 << 10, "1 MB": 1 << 20, "10 MB": 10 << 20, "100 MB": 100 << 20}
    IDENTICAL, SIMILAR = _("Identyczne pliki"), _("Podobne zdjęcia")
    result_mode = IDENTICAL  # what the results in the list are about

    def __init__(self, nb, app):
        super().__init__(nb, app,
                         _("Szuka plików o identycznej zawartości (porównuje sumy kontrolne, więc nazwy nie mają znaczenia) "
                         "albo — po przełączeniu „Szukaj” — podobnych zdjęć (serie, przeskalowane kopie). Pomija foldery "
                         "programów, repozytoria git i ukryte foldery z danymi aplikacji. W każdej grupie musi zostać "
                         "co najmniej jeden plik."))
        bar = self.bar()
        self.picker = FolderPicker(bar, app, "duplicates", HOME)
        self.picker.pack(side="left", fill="x", expand=True)
        ttk.Label(bar, text=_("Szukaj:")).pack(side="left", padx=(app.px(10), app.px(4)))
        self.mode_var = tk.StringVar(value=SETTINGS.choice("dup_mode", (self.IDENTICAL, self.SIMILAR), self.IDENTICAL))
        mode_box = ttk.Combobox(bar, textvariable=self.mode_var, values=[self.IDENTICAL, self.SIMILAR], width=17,
                                state="readonly")
        mode_box.pack(side="left")
        app.tips.attach(mode_box, _("Identyczne pliki – ta sama zawartość co do bajtu.\n"
                                  "Podobne zdjęcia – zdjęcia seryjne, przeskalowane albo zapisane ponownie kopie "
                                  "(porównanie wyglądu). Obejrzyj podgląd, zanim usuniesz."))
        ttk.Label(bar, text=_("Min. rozmiar:")).pack(side="left", padx=(app.px(10), app.px(4)))
        self.size_var = tk.StringVar(value=SETTINGS.get("dup_min", "1 MB"))
        size_box = ttk.Combobox(bar, textvariable=self.size_var, values=list(self.SIZES), width=8, state="readonly")
        size_box.pack(side="left")
        app.tips.attach(size_box, _("Mniejsze pliki są pomijane — przyspiesza to szukanie."))
        ttk.Button(bar, text=_("Szukaj duplikatów"), style="Accent.TButton", command=self.refresh).pack(side="left",
                                                                                                   padx=app.px(8))
        bar2 = self.bar()
        self.skip_var = tk.BooleanVar(value=SETTINGS.get("dup_skip", True))
        skip = ttk.Checkbutton(bar2, text=_("Pomijaj foldery systemowe, programy i katalogi programistyczne"),
                               variable=self.skip_var)
        skip.pack(side="left")
        app.tips.attach(skip, _("Zalecane. Pomija m.in. Windows, Program Files, AppData, ukryte foldery w profilu "
                              "(.android, .vscode…), repozytoria git, foldery z plikami .dll oraz venv i node_modules."))
        b3 = ttk.Button(bar2, text=_("…w wybranym folderze"), command=self.select_in_folder)
        b3.pack(side="right")
        b2 = ttk.Button(bar2, text=_("…najnowszą"), command=lambda: self.auto_select("newest"))
        b2.pack(side="right", padx=app.px(4))
        b1 = ttk.Button(bar2, text=_("…najstarszą"), command=lambda: self.auto_select("oldest"))
        b1.pack(side="right")
        b0 = ttk.Button(bar2, text=_("…zostaw oryginały"), style="Accent.TButton",
                        command=lambda: self.auto_select("original"))
        b0.pack(side="right", padx=app.px(4))
        ttk.Label(bar2, text=_("Zaznacz automatycznie:")).pack(side="right", padx=app.px(6))
        app.tips.attach(b0, _("Polecane. W każdej grupie zostawia oryginał: plik bez „kopia”, „(1)”, „Copy of” w nazwie, "
                            "najlepiej z folderu Obrazy/Dokumenty (a nie z Pobranych), a przy remisie najstarszy."))
        app.tips.attach(b1, _("W każdej grupie zostawia najstarszy plik, resztę zaznacza do usunięcia."))
        app.tips.attach(b2, _("W każdej grupie zostawia najnowszy plik, resztę zaznacza do usunięcia."))
        app.tips.attach(b3, _("Zaznacza kopie leżące w wybranym folderze (np. Pobrane), o ile gdzieś indziej zostaje kopia."))
        self.list = CheckList(self, app, [(_("Plik"), 320, "w"), (_("Folder"), 470, "w"), (_("Rozmiar"), 90, "e"),
                                          (_("Zmodyfikowany"), 125, "w")], select_all=False, details=self.details,
                              preview=True,
                              empty=_("Wybierz folder (np. Pobrane albo Zdjęcia) i kliknij „Szukaj duplikatów”."))
        self.list.pack(fill="both", expand=True)
        self.primary(self.list, _("Usuń zaznaczone"), self.delete)
        link = ttk.Button(self.list.actions, text=_("Zamień na dowiązania"), command=self.to_hardlinks)
        link.pack(side="right", padx=app.px(6))
        app.tips.attach(link, _("Zamiast usuwać: zaznaczone kopie zostają na swoich miejscach i dalej się otwierają, "
                              "ale zajmują miejsce tylko raz (twarde dowiązanie NTFS). Uwaga: to wtedy jeden plik — "
                              "zmiana jednej „kopii” zmienia wszystkie."))

    def save_state(self):
        SETTINGS.set("dup_min", self.size_var.get())
        SETTINGS.set("dup_skip", self.skip_var.get())
        SETTINGS.set("dup_mode", self.mode_var.get())

    def scan_params(self):
        root = self.picker.get()
        return root and {"root": root, "min_size": self.SIZES[self.size_var.get()], "skip": self.skip_var.get(),
                         "mode": self.mode_var.get()}

    def scan(self, p, cancel, progress):
        if p["mode"] == self.SIMILAR:
            return p["mode"], find_similar_photos(p["root"], p["skip"], cancel, progress)
        return p["mode"], find_duplicates(p["root"], p["min_size"], p["skip"], cancel, progress)

    def _group_label(self, n, size):
        if self.result_mode == self.SIMILAR:  # size = total size of the photos in the group
            return (f"{n} {plural(n, 'podobne zdjęcie', 'podobne zdjęcia', 'podobnych zdjęć')}",
                    (_("obejrzyj podgląd i zostaw najlepsze"), human(size), ""))
        return (_("{n} {word} po {size}").format(n=n, word=plural(n, "kopia", "kopie", "kopii"), size=human(size)),
                (_("można odzyskać {size}").format(size=human(size * (n - 1))), human(size), ""))

    def details(self, d, iid):
        if not d.get("paths"):
            what = _("podobnych zdjęć") if self.result_mode == self.SIMILAR else _("identycznych plików")
            return [("title", _("Grupa {what}").format(what=what)),
                    (_("Wskazówka"), _("Zaznacz pliki do usunięcia — co najmniej jeden musi zostać. "
                                  "Pomogą przyciski „Zaznacz automatycznie”."))]
        parent = self.list.tree.parent(iid)
        others = [k for k in self.list.tree.get_children(parent) if k != iid]
        staying = [self.list.rows[k]["paths"][0] for k in others if k not in self.list.checked]
        lines = default_details(d)
        if staying:
            lines.append((_("Zostaje kopia"), staying[0] + (_("   (i jeszcze {value})").format(value=len(staying) - 1) if len(staying) > 1 else "")))
        else:
            lines.append((_("Uwaga"), _("Wszystkie inne kopie są zaznaczone — ten plik musi zostać.")))
        return lines

    def show(self, result):
        self.result_mode, groups = result
        if self.result_mode == self.SIMILAR:
            self.show_similar(groups)
            return
        self.scanned = True
        self.list.clear()
        info = {"risk": "safe", "mode": "whole",
                "what": _("Plik o identycznej zawartości jak pozostałe pliki w tej grupie."),
                "effect": _("Plik zniknie z tego folderu — identyczna kopia zostaje w innym miejscu."),
                "restore": _("Z Kosza (gdy włączona jest opcja „Usuwaj do Kosza”).")}
        for size, files in groups[:3000]:
            label, values = self._group_label(len(files), size)
            g = self.list.add(label, values, {"size": 0, "paths": [], "file_size": size}, checkable=False,
                              tags=("group",), keys=(len(files), size * (len(files) - 1), size, 0), open=True)
            for path, mtime in sorted(files, key=lambda f: self._keep_key(f[0], f[1])):
                data = {**info, "paths": [path], "size": size, "mtime": mtime, "title": path}
                where = risky_location(path)
                if where:  # a program/system file – it may be needed in this place despite copies elsewhere
                    data.update(risk="careful", effect=_("Ten plik leży w miejscu: {where}. Program może go potrzebować właśnie tutaj — usuwaj tylko, "
                          "jeśli wiesz, co to jest.").format(where=where))
                self.list.add(os.path.basename(path),
                              (os.path.dirname(path), human(size),
                               dt.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M")),
                              data, parent=g)
        wasted = sum(s * (len(f) - 1) for s, f in groups)
        more = _(" (pokazano 3000 największych)") if len(groups) > 3000 else ""
        self.list.set_empty(_("Nie znalazłem duplikatów — tu jest porządek."))
        self.app.set_status(_("Duplikaty: {count} {word}{more}, można odzyskać {size}.").format(
            count=len(groups), word=plural(len(groups), "grupa", "grupy", "grup"), more=more, size=human(wasted)))

    def show_similar(self, groups):
        """Similar (not identical!) photos: each one yellow, the best quality at the top of the group."""
        self.list.clear()
        info = {"risk": "check", "mode": "whole",
                "what": _("Zdjęcie podobne do innych w tej grupie (seria, przeskalowana albo ponownie zapisana kopia)."),
                "effect": _("Zniknie to zdjęcie. To NIE jest identyczny plik — obejrzyj podgląd, zanim usuniesz."),
                "restore": _("Z Kosza (gdy włączona jest opcja „Usuwaj do Kosza”).")}
        for total, files in groups[:2000]:
            label, values = self._group_label(len(files), total)
            g = self.list.add(label, values, {"size": 0, "paths": [], "file_size": total}, checkable=False,
                              tags=("group",), keys=(len(files), total, total, 0), open=True)
            for path, mtime, size, pixels in sorted(files, key=lambda f: (-f[3], -f[2], f[0].lower())):
                megapixels = f"{decimal(pixels / 1e6)} Mpx"
                data = {**info, "paths": [path], "size": size, "mtime": mtime, "pixels": pixels, "title": path,
                        "what": info["what"] + _(" Rozdzielczość: {megapixels}.").format(megapixels=megapixels)}
                if risky_location(path):
                    data["risk"] = "careful"
                self.list.add(os.path.basename(path), (os.path.dirname(path), human(size),
                                                       dt.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M")),
                              data, parent=g)
        self.scanned = True
        self.list.set_empty(_("Nie znalazłem podobnych zdjęć."))
        self.app.set_status(_("Podobne zdjęcia: {count} grup. Obejrzyj podgląd, zanim coś usuniesz.").format(count=len(groups)))

    def groups(self):
        return [(g, list(self.list.tree.get_children(g))) for g in self.list.top]

    _keep_key = staticmethod(keep_order_key)

    def _row_key(self, iid, mode="original"):
        r = self.list.rows[iid]
        if self.result_mode == self.SIMILAR and mode == "original":
            return (-r.get("pixels", 0), -r["size"], r["paths"][0].lower())  # the best-quality photo stays
        return keep_order_key(r["paths"][0], r["mtime"], mode)

    def auto_select(self, mode):
        rows = self.list.rows
        for _g, kids in self.groups():
            # protected files and program/system files stay first, then according to the chosen rule
            kids.sort(key=lambda i: (rows[i]["checkable"], rows[i].get("risk") != "careful", self._row_key(i, mode)))
            keep = kids[0]
            for k in kids:  # red ones (program files) are never selected automatically
                self.list.set_checked(k, k != keep and rows[k].get("risk") != "careful")
        self.list.changed()
        self.list.show_details()

    def to_hardlinks(self):
        if self.result_mode == self.SIMILAR:
            messagebox.showinfo(APP_NAME, _("Dowiązania działają tylko dla identycznych plików. Podobne zdjęcia się "
                                          "różnią — połączenie ich zastąpiłoby jedno zdjęcie drugim."))
            return
        pairs = []
        for g, kids in self.groups():
            chosen = [k for k in kids if k in self.list.checked]
            keep = [k for k in kids if k not in self.list.checked]
            if not chosen:
                continue
            if not keep:
                self.list.tree.see(g)
                self.list.tree.selection_set(g)
                messagebox.showwarning(APP_NAME, _("W jednej z grup zaznaczono wszystkie kopie (podświetliłem ją). "
                                                 "Zostaw niezaznaczony plik, który ma być oryginałem."))
                return
            orig = self.list.rows[keep[0]]["paths"][0]
            pairs += [(self.list.rows[k]["paths"][0], orig, self.list.rows[k]["size"]) for k in chosen]
        if not pairs:
            messagebox.showinfo(APP_NAME, _("Zaznacz kopie, które mają stać się dowiązaniami (np. przyciskiem "
                                          "„zostaw oryginały”)."))
            return
        total = sum(p[2] for p in pairs)
        if not messagebox.askyesno(APP_NAME, (
                _("Zamienić {count} {word} ({size}) na dowiązania do oryginałów?\n\nPliki zostaną na swoich "
                      "miejscach i dalej będą się otwierać, ale zajmą miejsce tylko raz.\n\nUwaga: to wtedy jeden i ten "
                      "sam plik — jeśli zmienisz jedną „kopię”, zmienią się wszystkie. Działa tylko na tym samym dysku.").format(count=len(pairs), word=plural(len(pairs), 'kopię', 'kopie', 'kopii'), size=human(total))), icon="question"):
            return

        def done(res):
            linked, errors = res
            by_path = {self.list.rows[i]["paths"][0]: i for i in self.list.all_iids() if self.list.rows[i].get("paths")}
            for path, _size in linked:
                if path in by_path:
                    self.list.remove(by_path[path])
            self._cleanup_groups()
            self.app.refresh_disk_info()
            text = _("Zamieniono {count} {word} na dowiązania — zwolniono ok. {size}.").format(count=len(linked), word=plural(len(linked), 'kopię', 'kopie', 'kopii'), size=human(sum(s for _p, s in linked)))
            if errors:
                text += _("\n\nPominięto:\n") + "\n".join(errors[:6])
            messagebox.showinfo(APP_NAME, text)

        self.app.run_task(_("Zamieniam kopie na dowiązania…"),
                          lambda: replace_with_hardlinks(pairs, self.app.cancel_event, self.app.progress), done,
                          critical=True)

    def select_in_folder(self):
        folder = filedialog.askdirectory(title=_("Zaznacz kopie leżące w tym folderze (np. Pobrane)"))
        if not folder:
            return
        folder = os.path.normcase(os.path.normpath(folder)) + os.sep
        for _g, kids in self.groups():
            inside = [k for k in kids if os.path.normcase(self.list.rows[k]["paths"][0]).startswith(folder)]
            if len(inside) == len(kids):  # all copies are in this folder – keep the oldest
                inside = sorted(inside, key=self._row_key)[1:]
            for k in inside:
                if self.list.rows[k].get("risk") != "careful":
                    self.list.set_checked(k, True)
        self.list.changed()

    def delete(self):
        for g, kids in self.groups():
            if kids and all(k in self.list.checked for k in kids):
                self.list.filter_var.set("")
                self.list.tree.see(g)
                self.list.tree.selection_set(g)
                messagebox.showwarning(APP_NAME, _("W jednej z grup zaznaczono WSZYSTKIE kopie (podświetliłem ją).\n"
                                                 "Zostaw przynajmniej jedną, żeby nie stracić pliku."))
                return
        self.app.delete_rows(self.list.checked_rows(), after=self.after_delete, hidden=self.list.hidden_checked())

    def after_delete(self, _res):
        self.list.remove_missing()
        self._cleanup_groups()

    def _cleanup_groups(self):
        for g, kids in self.groups():
            if len(kids) < 2:
                self.list.remove(g)
            else:
                size = (sum(self.list.rows[k]["size"] for k in kids) if self.result_mode == self.SIMILAR
                        else self.list.rows[g]["file_size"])
                label, values = self._group_label(len(kids), size)
                self.list.set_text(g, label, values)
        self.list.changed()
