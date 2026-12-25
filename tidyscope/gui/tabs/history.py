"""The “History” tab."""
from __future__ import annotations

import os
import shutil

from ...config import DELETE_LOG
from ...history import DELETION_LOG, DeletionLog, log_restored, read_history, recycle_bin_index, restore_from_bin
from ...i18n import _, plural
from ...utils.format import human, shorten
from ...utils.proc import run_command, run_python
from ..listmodel import ListModel
from .base import Tab, action, control


class HistoryTab(Tab):
    key, icon = "history", "history"
    title = _("Historia")
    intro = _("Wszystko, co usunął TidyScope. To, co trafiło do Kosza, przywrócisz na swoje miejsce, a "
              "odinstalowane pakiety Pythona zainstalujesz ponownie — zaznacz i kliknij „Przywróć "
              "zaznaczone”. Cache i pliki tymczasowe usunięte na stałe odtworzą się same, gdy będą potrzebne.")
    primary_action = "restore"
    HOW = {"KOSZ": _("do Kosza"), "TRWALE": _("na stałe"), "POLECENIE": _("polecenie"), "PRZYWRÓCONO": _("przywrócono"),
           "DOWIĄZANIE": _("dowiązanie"), "ODINSTALOWANO": _("deinstalator")}

    def __init__(self, app):
        super().__init__(app)
        self.list = ListModel([(_("Co"), 330, "w"), (_("Jak"), 105, "w"), (_("Rozmiar"), 90, "e"), (_("Stan"), 320, "w"),
                               (_("Gdzie"), 430, "w")], tech_columns=(4,), risk=False,
                              empty=_("Historia jest pusta — TidyScope jeszcze niczego nie usunął."))
        self.totals = ""

    def controls(self):
        return [control("note", "totals", text=self.totals),
                control("button", "open_log", text=_("Otwórz plik dziennika")),
                control("button", "refresh", text=_("Odśwież"))]

    def actions(self):
        return [action("restore", _("Przywróć zaznaczone"), primary=True)]

    def on_show(self):
        self.refresh()

    def do_refresh(self):
        self.refresh()

    def do_open_log(self):
        if DELETE_LOG.exists():
            os.startfile(str(DELETE_LOG))
        else:
            self.app.bridge.inform(_("Dziennik jeszcze nie istnieje."))

    def details_lines(self, d, iid):
        if d.get("kind") is None:
            return [("title", d.get("title", "")), (_("Wskazówka"), _("Rozwiń grupę, żeby zobaczyć, co wtedy usunięto."))]
        lines = [("title", d["title"]), (_("Kiedy"), d["when"]), (_("Jak"), d["how_txt"]), (_("Stan"), d["state"])]
        if d.get("hint"):
            lines.append((_("Co możesz zrobić"), d["hint"]))
        return lines

    def refresh(self):
        entries, packages = read_history()
        index = recycle_bin_index()
        self.list.clear()
        groups: dict[str, list] = {}
        for e in entries:
            groups.setdefault(e["when"], []).append(("file", e))
        for p in packages:
            groups.setdefault(p["when"], []).append(("pip", p))
        restorable = 0
        for n_group, when in enumerate(sorted(groups, reverse=True)):
            items = groups[when]
            size = sum(x.get("size", 0) for k, x in items if k == "file" and x["status"] in DeletionLog.FREED)
            n = len(items)
            g = self.list.add(when, (f"{n} {plural(n, 'pozycja', 'pozycje', 'pozycji')}", human(size) if size else "",
                                     "", ""),
                              {"paths": [], "size": 0, "title": _("Sprzątanie {when}").format(when=when)},
                              checkable=False, tags=("group",), keys=(when, "", size, "", ""), open=n_group < 3)
            for kind, x in items:
                row = self._file_row(x, index) if kind == "file" else self._pip_row(x)
                restorable += row[2]
                self.list.add(row[0], row[1], row[3], parent=g, checkable=row[2])
        self.scanned = True
        self.list.set_empty(_("Historia jest pusta — TidyScope jeszcze niczego nie usunął."))
        t = DELETION_LOG.totals()
        parts = [_("Łącznie odzyskano: {size}").format(size=human(t['permanent'] + t['links']))]
        if t["bin"]:
            parts.append(_("przeniesiono do Kosza łącznie {size}").format(size=human(t['bin'])))
        self.totals = " • ".join(parts)
        self.touch()
        self.app.set_status(_("Historia: {restorable} {word} można przywrócić.").format(
            restorable=restorable, word=plural(restorable, 'rzecz', 'rzeczy', 'rzeczy')))

    def _file_row(self, e, index):
        path, how, status = e["path"], e["how"], e["status"]
        contents = path.startswith("zawartość: ")
        real = path[len("zawartość: "):] if contents else path
        can, hint = False, ""
        if how == "POLECENIE":
            label, where = shorten(os.path.basename(real.split(" ")[0]) + " " + " ".join(real.split(" ")[1:]), 60), ""
            state = {DeletionLog.NIEUDANE: _("Polecenie się nie udało — niczego nie doliczam do odzyskanego miejsca"),
                     DeletionLog.PRZERWANE: _("Przerwane w trakcie")}.get(status, _("Wykonane polecenie"))
        elif how == "ODINSTALOWANO":
            label, where, state = real, "", _("Odinstalowany programem producenta")
            hint = _("Żeby go przywrócić, zainstaluj go ponownie ze strony producenta.")
        else:
            label, where = os.path.basename(real.rstrip("\\")) or real, os.path.dirname(real.rstrip("\\"))
            if status == DeletionLog.CZESCIOWO:
                state = _("Usunięty częściowo — reszta była w użyciu albo przerwano usuwanie")
            elif status == DeletionLog.PRZERWANE:
                state = _("Nie usunięty — przerwano")
            elif status == DeletionLog.NIEUDANE:
                state = _("Nie udało się usunąć (był w użyciu)")
            elif status == DeletionLog.CHRONIONE:
                state = _("Pominięty — był na liście chronionych")
            elif how == "PRZYWRÓCONO":
                state = _("Przywrócony na swoje miejsce")
            elif how == "DOWIĄZANIE":
                state = _("Zamieniony na dowiązanie do oryginału — plik jest na miejscu")
            elif how == "TRWALE":
                state = _("Cache — odtworzy się samo") if contents else _("Usunięty na stałe")
                hint = _("Programy odtworzą te pliki same.") if contents else ""
            elif os.path.lexists(real):
                state = _("Jest na swoim miejscu")
            elif os.path.normcase(real) in index:
                state, can = _("W Koszu — można przywrócić"), True
                hint = _("Zaznacz i kliknij „Przywróć zaznaczone” — wróci dokładnie tam, skąd został usunięty.")
            else:
                state = _("Kosz został opróżniony — nie da się przywrócić")
        data = {"kind": "file", "paths": [real], "size": e["size"], "title": real, "when": e["when"],
                "how_txt": self.HOW.get(how, how.lower()) + (_(" (zawartość folderu)") if contents else ""),
                "state": state, "hint": hint}
        return label, (self.HOW.get(how, how.lower()), human(e["size"]) if e["size"] else "", state, where), can, data

    def _pip_row(self, p):
        npm = p["python"] == "npm"
        exists = bool(shutil.which("npm")) if npm else os.path.isfile(p["python"])
        if exists:
            state = _("Odinstalowany — można zainstalować ponownie")
        else:
            state = _("Brak npm — nie da się zainstalować") if npm else _("Ten Python już nie istnieje")
        spec = f"{p['name']}@{p['version']}" if npm else f"{p['name']}=={p['version']}"
        data = {"kind": "pip", "paths": [], "size": 0, "title": _("Pakiet {spec}").format(spec=spec), "when": p["when"],
                "how_txt": _("odinstalowany przez ") + ("npm" if npm else "pip"), "state": state, "python": p["python"],
                "spec": spec,
                "hint": _("Zaznacz i kliknij „Przywróć zaznaczone” — zainstaluję tę samą wersję (potrzebny internet).")
                if exists else ""}
        where = "npm install -g" if npm else p["python"]
        return (f"{p['name']} {p['version']}", (_("pakiet npm") if npm else _("pakiet Pythona"), "", state, where),
                exists, data)

    def do_restore(self):
        rows = self.list.checked_rows()
        if not rows:
            self.app.bridge.inform(_("Zaznacz rzeczy do przywrócenia (kliknij w kwadracik przy pozycji)."))
            return
        files = [r for r in rows if r["kind"] == "file"]
        pkgs = [r for r in rows if r["kind"] == "pip"]
        parts = []
        # Each sentence is complete (we don't glue “Czy ” + … + “?”) – otherwise it couldn't be translated.
        if files:
            parts.append(_("Przywrócić z Kosza {count} {word} ({size}) na ich dawne miejsce?").format(
                count=len(files), word=plural(len(files), "element", "elementy", "elementów"),
                size=human(sum(r["size"] for r in files))))
        if pkgs:
            parts.append(_("Zainstalować ponownie {count} {word} Pythona? (potrzebny internet)").format(
                count=len(pkgs), word=plural(len(pkgs), "pakiet", "pakiety", "pakietów")))
        if not self.app.bridge.ask("\n\n".join(parts)):
            return
        app = self.app

        def work():
            index = recycle_bin_index()
            ok, problems = [], []
            for r in files:
                path = r["paths"][0]
                app.progress(_("Przywracam: {path}").format(path=path))
                err = restore_from_bin(path, index)
                if err:
                    problems.append(f"{os.path.basename(path)}: {err}")
                else:
                    ok.append((path, r["size"]))
            log_restored(ok)
            by_python: dict[str, list] = {}
            for r in pkgs:
                by_python.setdefault(r["python"], []).append(r["spec"])
            installed, pip_errors = 0, []

            def finishing():  # half an installed package would be worse than waiting a moment
                app.progress(_("Kończę instalować bieżące pakiety — następnych już nie zacznę."))

            for py, specs in by_python.items():
                app.progress(_("Instaluję ponownie {count} pakietów ({py})…").format(count=len(specs), py=py))
                if app.cancel_event.is_set():
                    break
                if py == "npm":
                    res = run_command([shutil.which("npm") or "npm", "install", "-g", *specs], 3600,
                                      app.cancel_event, finishing)
                else:
                    res = run_python(py, ["-m", "pip", "install", *specs], 3600, app.cancel_event, finishing)
                if res.returncode == 0:
                    installed += len(specs)
                else:
                    pip_errors.append((res.stderr or res.stdout).strip()[-400:])
            return ok, problems, installed, pip_errors

        def done(res):
            ok, problems, installed, pip_errors = res
            text = []
            if ok:
                text.append(_("Przywrócono z Kosza: {count} {word}.").format(
                    count=len(ok), word=plural(len(ok), 'element', 'elementy', 'elementów')))
            if installed:
                text.append(_("Zainstalowano ponownie: {installed} {word}.").format(
                    installed=installed, word=plural(installed, 'pakiet', 'pakiety', 'pakietów')))
            if problems:
                text.append(_("Nie udało się:\n") + "\n".join(problems[:6]))
            if pip_errors:
                text.append(_("pip zgłosił błąd:\n") + "\n".join(pip_errors[:2]))
            app.bridge.inform("\n\n".join(text) or _("Nic nie zostało zrobione."), "done")
            app.refresh_disk_info()
            self.refresh()

        app.run_task(_("Przywracam…"), work, done, critical=True)
