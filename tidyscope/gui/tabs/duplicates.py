"""The “Duplicates” tab."""
from __future__ import annotations

import datetime as dt
import os

from ...config import HOME
from ...i18n import _
from ...safety import risky_location
from ...scanners.duplicates import find_duplicates, keep_order_key, replace_with_hardlinks
from ...scanners.similar_photos import find_similar_photos
from ...settings import SETTINGS
from ...utils.format import decimal, human, plural
from ..listmodel import ListModel, default_details
from .base import ScanTab, action, control


class DuplicatesTab(ScanTab):
    key, icon = "dups", "dups"
    title = _("Duplikaty")
    intro = _("Szuka plików o identycznej zawartości (porównuje sumy kontrolne, więc nazwy nie mają znaczenia) "
              "albo — po przełączeniu „Szukaj” — podobnych zdjęć (serie, przeskalowane kopie). Pomija foldery "
              "programów, repozytoria git i ukryte foldery z danymi aplikacji. W każdej grupie musi zostać "
              "co najmniej jeden plik.")
    task_title = _("Szukam duplikatów…")
    waiting_text = _("Szukam… przy dużych folderach może to chwilę potrwać.")
    primary_action = "delete"
    SIZES = {"10 KB": 10 << 10, "100 KB": 100 << 10, "1 MB": 1 << 20, "10 MB": 10 << 20, "100 MB": 100 << 20}
    IDENTICAL, SIMILAR = _("Identyczne pliki"), _("Podobne zdjęcia")
    result_mode = IDENTICAL  # what the results in the list are about

    def __init__(self, app):
        super().__init__(app)
        self.init_folder("duplicates", HOME)
        self.values["mode"] = SETTINGS.choice("dup_mode", (self.IDENTICAL, self.SIMILAR), self.IDENTICAL)
        self.values["min"] = SETTINGS.get("dup_min", "1 MB")
        self.values["skip"] = SETTINGS.get("dup_skip", True)
        self.list = ListModel([(_("Plik"), 320, "w"), (_("Folder"), 470, "w"), (_("Rozmiar"), 90, "e"),
                               (_("Zmodyfikowany"), 125, "w")], select_all=False, preview=True,
                              empty=_("Wybierz folder (np. Pobrane albo Zdjęcia) i kliknij „Szukaj duplikatów”."))

    def controls(self):
        return [self.folder_control("duplicates"),
                control("select", "mode", label=_("Szukaj:"), value=self.values["mode"],
                        options=[self.IDENTICAL, self.SIMILAR],
                        tip=_("Identyczne pliki – ta sama zawartość co do bajtu.\n"
                              "Podobne zdjęcia – zdjęcia seryjne, przeskalowane albo zapisane ponownie kopie "
                              "(porównanie wyglądu). Obejrzyj podgląd, zanim usuniesz.")),
                control("select", "min", label=_("Min. rozmiar:"), value=self.values["min"], options=list(self.SIZES),
                        tip=_("Mniejsze pliki są pomijane — przyspiesza to szukanie.")),
                control("button", "refresh", text=_("Szukaj duplikatów"), primary=True),
                control("toggle", "skip", label=_("Pomijaj foldery systemowe, programy i katalogi programistyczne"),
                        value=self.values["skip"],
                        tip=_("Zalecane. Pomija m.in. Windows, Program Files, AppData, ukryte foldery w profilu "
                              "(.android, .vscode…), repozytoria git, foldery z plikami .dll oraz venv i node_modules.")),
                control("label", "auto", text=_("Zaznacz automatycznie:")),
                control("button", "keep_original", text=_("…zostaw oryginały"), primary=True,
                        tip=_("Polecane. W każdej grupie zostawia oryginał: plik bez „kopia”, „(1)”, „Copy of” w "
                              "nazwie, najlepiej z folderu Obrazy/Dokumenty (a nie z Pobranych), a przy remisie "
                              "najstarszy.")),
                control("button", "keep_oldest", text=_("…najstarszą"),
                        tip=_("W każdej grupie zostawia najstarszy plik, resztę zaznacza do usunięcia.")),
                control("button", "keep_newest", text=_("…najnowszą"),
                        tip=_("W każdej grupie zostawia najnowszy plik, resztę zaznacza do usunięcia.")),
                control("button", "in_folder", text=_("…w wybranym folderze"),
                        tip=_("Zaznacza kopie leżące w wybranym folderze (np. Pobrane), o ile gdzieś indziej zostaje "
                              "kopia."))]

    def actions(self):
        return [action("hardlinks", _("Zamień na dowiązania"),
                       tip=_("Zamiast usuwać: zaznaczone kopie zostają na swoich miejscach i dalej się otwierają, "
                             "ale zajmują miejsce tylko raz (twarde dowiązanie NTFS). Uwaga: to wtedy jeden plik — "
                             "zmiana jednej „kopii” zmienia wszystkie.")),
                action("delete", _("Usuń zaznaczone"), primary=True)]

    def save_state(self):
        SETTINGS.set("dup_min", self.values["min"])
        SETTINGS.set("dup_skip", bool(self.values["skip"]))
        SETTINGS.set("dup_mode", self.values["mode"])

    def scan_params(self):
        root = self.folder_value("duplicates")
        return root and {"root": root, "min_size": self.SIZES.get(self.values["min"], 1 << 20),
                         "skip": bool(self.values["skip"]), "mode": self.values["mode"]}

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

    def details_lines(self, d, iid):
        if not d.get("paths"):
            what = _("podobnych zdjęć") if self.result_mode == self.SIMILAR else _("identycznych plików")
            return [("title", _("Grupa {what}").format(what=what)),
                    (_("Wskazówka"), _("Zaznacz pliki do usunięcia — co najmniej jeden musi zostać. "
                                       "Pomogą przyciski „Zaznacz automatycznie”."))]
        others = [k for k in self.list.children(self.list.parent(iid)) if k != iid]
        staying = [self.list.rows[k]["paths"][0] for k in others if k not in self.list.checked]
        lines = default_details(d)
        if staying:
            lines.append((_("Zostaje kopia"), staying[0] + (_("   (i jeszcze {value})").format(value=len(staying) - 1)
                                                           if len(staying) > 1 else "")))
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
            for path, mtime in sorted(files, key=lambda f: keep_order_key(f[0], f[1])):
                data = {**info, "paths": [path], "size": size, "mtime": mtime, "title": path}
                where = risky_location(path)
                if where:  # a program/system file – it may be needed in this place despite copies elsewhere
                    data.update(risk="careful", effect=_("Ten plik leży w miejscu: {where}. Program może go potrzebować "
                                                         "właśnie tutaj — usuwaj tylko, jeśli wiesz, co to jest.").format(
                        where=where))
                self.list.add(os.path.basename(path),
                              (os.path.dirname(path), human(size),
                               dt.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M")),
                              data, parent=g)
        wasted = sum(s * (len(f) - 1) for s, f in groups)
        more = _(" (pokazano 3000 największych)") if len(groups) > 3000 else ""
        self.list.set_empty(self.empty_text(_("Nie znalazłem duplikatów — tu jest porządek.")))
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
        self.list.set_empty(self.empty_text(_("Nie znalazłem podobnych zdjęć.")))
        self.app.set_status(_("Podobne zdjęcia: {count} grup. Obejrzyj podgląd, zanim coś usuniesz.").format(
            count=len(groups)))

    def groups(self):
        return [(g, self.list.children(g)) for g in self.list.top]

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
        self.list.touch()

    def do_keep_original(self):
        self.auto_select("original")

    def do_keep_oldest(self):
        self.auto_select("oldest")

    def do_keep_newest(self):
        self.auto_select("newest")

    def _point_at(self, group):
        """Shows a group the user must look at (clears the search and highlights it)."""
        self.list.set_filter("")
        self.list.selected = group
        self.list.set_open(group, True)
        self.list.touch()
        self.app.flush()

    def do_hardlinks(self):
        app = self.app
        if self.result_mode == self.SIMILAR:
            app.bridge.inform(_("Dowiązania działają tylko dla identycznych plików. Podobne zdjęcia się "
                                "różnią — połączenie ich zastąpiłoby jedno zdjęcie drugim."))
            return
        pairs = []
        for g, kids in self.groups():
            chosen = [k for k in kids if k in self.list.checked]
            keep = [k for k in kids if k not in self.list.checked]
            if not chosen:
                continue
            if not keep:
                self._point_at(g)
                app.bridge.inform(_("W jednej z grup zaznaczono wszystkie kopie (podświetliłem ją). "
                                    "Zostaw niezaznaczony plik, który ma być oryginałem."), "warning")
                return
            orig = self.list.rows[keep[0]]["paths"][0]
            pairs += [(self.list.rows[k]["paths"][0], orig, self.list.rows[k]["size"]) for k in chosen]
        if not pairs:
            app.bridge.inform(_("Zaznacz kopie, które mają stać się dowiązaniami (np. przyciskiem "
                                "„zostaw oryginały”)."))
            return
        total = sum(p[2] for p in pairs)
        if not app.bridge.ask(_("Zamienić {count} {word} ({size}) na dowiązania do oryginałów?\n\nPliki zostaną na swoich "
                                "miejscach i dalej będą się otwierać, ale zajmą miejsce tylko raz.\n\nUwaga: to wtedy "
                                "jeden i ten sam plik — jeśli zmienisz jedną „kopię”, zmienią się wszystkie. Działa tylko "
                                "na tym samym dysku.").format(count=len(pairs), word=plural(len(pairs), 'kopię', 'kopie',
                                                                                             'kopii'),
                                                              size=human(total))):
            return

        def done(res):
            linked, errors = res
            by_path = {self.list.rows[i]["paths"][0]: i for i in self.list.all_iids() if self.list.rows[i].get("paths")}
            for path, _size in linked:
                if path in by_path:
                    self.list.remove(by_path[path])
            self._cleanup_groups()
            app.refresh_disk_info()
            text = _("Zamieniono {count} {word} na dowiązania — zwolniono ok. {size}.").format(
                count=len(linked), word=plural(len(linked), 'kopię', 'kopie', 'kopii'),
                size=human(sum(s for _p, s in linked)))
            if errors:
                text += _("\n\nPominięto:\n") + "\n".join(errors[:6])
            app.bridge.inform(text, "done")

        app.run_task(_("Zamieniam kopie na dowiązania…"),
                     lambda: replace_with_hardlinks(pairs, app.cancel_event, app.progress), done, critical=True)

    def do_in_folder(self):
        folder = self.app.bridge.pick_folder(_("Zaznacz kopie leżące w tym folderze (np. Pobrane)"))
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
        self.list.touch()

    def do_delete(self):
        for g, kids in self.groups():
            if kids and all(k in self.list.checked for k in kids):
                self._point_at(g)
                self.app.bridge.inform(_("W jednej z grup zaznaczono WSZYSTKIE kopie (podświetliłem ją).\n"
                                         "Zostaw przynajmniej jedną, żeby nie stracić pliku."), "warning")
                return
        self.app.delete_rows(self.rows_to_delete(), after=self.after_delete, hidden=self.list.hidden_checked())

    def rows_to_delete(self) -> list[dict]:
        """The ticked copies, each knowing which copies of its group stay – deletion checks right before removing
        a file that one of them is really still there (see safety.copy_survives)."""
        rows, out = self.list.rows, []
        for _g, kids in self.groups():
            kept = [(rows[k]["paths"][0], rows[k]["size"], rows[k]["mtime"]) for k in kids if k not in self.list.checked]
            out += [{**rows[k], "kept_copies": kept, "identical": self.result_mode == self.IDENTICAL}
                    for k in kids if k in self.list.checked]
        return out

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
        self.list.touch()
