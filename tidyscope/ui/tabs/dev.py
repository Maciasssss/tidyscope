"""The “Development” tab."""
from __future__ import annotations

import os
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from ...config import APP_NAME, HOME
from ...scanners.dev_environment import scan_dev_environment
from ...scanners.python_packages import only_in_stale_code, package_info
from ...scanners.toolchains import find_pythons
from ...settings import SETTINGS
from ...ui.tabs.base import ScanTab
from ...ui.widgets import CheckList, FolderPicker, default_details
from ...utils.format import age_days, fmt_age, fmt_date, human, plural
from ...utils.fs import atime_enabled
from ...i18n import _


USED_TIP = (_("Kiedy coś było naprawdę używane:\n"
            "• pakiety Pythona – kiedy Python ostatnio je ładował,\n"
            "• venv – kiedy ostatnio uruchomiono jego Pythona,\n"
            "• node_modules – kiedy Node.js ostatnio wczytywał paczki,\n"
            "• pliki budowania – ostatnia kompilacja,\n"
            "• pakiety npm i środowiska – ostatnie uruchomienie."))


class DevTab(ScanTab):
    """Everything related to programming in one place: projects, Python packages, npm packages, runtimes and SDKs."""
    task_title = _("Szukam projektów, pakietów i narzędzi…")
    waiting_text = _("Szukam projektów, pakietów i narzędzi… zwykle kilkanaście sekund.")
    FILTERS = {_("Wszystko"): None, _("Nieużywane od 3 miesięcy"): 90, _("Nieużywane od pół roku"): 180,
               _("Nieużywane od roku"): 365}

    def __init__(self, nb, app):
        super().__init__(nb, app,
                         _("Wszystko, co zostawia programowanie, w jednym miejscu: projekty (venv, node_modules, pliki "
                         "budowania), pakiety Pythona, globalne pakiety Node.js i zainstalowane środowiska (Python, "
                         "Node.js, Java…). Kolumna „Ostatnio używane” mówi, kiedy coś było naprawdę uruchamiane — "
                         "rzeczy nieużywane od miesięcy zaznaczysz przyciskiem „Zaznacz” na dole."))
        bar = self.bar()
        self.picker = FolderPicker(bar, app, "projects", HOME)
        self.picker.pack(side="left", fill="x", expand=True)
        app.tips.attach(self.picker, _("W tym folderze szukam projektów i Twojego kodu (żeby sprawdzić, które pakiety "
                                     "naprawdę importujesz)."))
        ttk.Label(bar, text=_("Python:")).pack(side="left", padx=(app.px(12), app.px(4)))
        self.py_var = tk.StringVar()
        self.combo = ttk.Combobox(bar, textvariable=self.py_var, width=44)
        self.combo.pack(side="left")
        app.tips.attach(self.combo, _("Python, którego pakiety sprawdzić. Możesz też wskazać python.exe z venv."))
        ttk.Button(bar, text="…", width=3, command=self.pick).pack(side="left", padx=(app.px(4), 0))
        ttk.Button(bar, text=_("Szukaj"), style="Accent.TButton", command=self.refresh).pack(side="left", padx=app.px(8))
        self.list = CheckList(self, app, [
            (_("Co to jest"), 290, "w"), (_("Rozmiar"), 90, "e"), (_("Ostatnio używane"), 205, "w", USED_TIP),
            (_("Status / uwagi"), 390, "w"), (_("Gdzie / opis"), 320, "w")], tech_columns=(4,), details=self.details, details_height=6,
            empty=_("Kliknij „Szukaj”.\nZnajdę projekty, pakiety Pythona i Node.js oraz zainstalowane środowiska."))
        self.filter_var = tk.StringVar(value=SETTINGS.choice("dev_filter", self.FILTERS, _("Wszystko")))
        flt = ttk.Combobox(self.list.extra, textvariable=self.filter_var, values=list(self.FILTERS), width=24,
                           state="readonly")
        flt.pack(side="right")
        flt.bind("<<ComboboxSelected>>", lambda e: self.render())
        ttk.Label(self.list.extra, text=_("Pokaż:")).pack(side="right", padx=(app.px(16), app.px(4)))
        self.info_var = tk.StringVar()
        ttk.Label(self.list.extra, textvariable=self.info_var, style="Intro.TLabel").pack(side="right")
        self.list.pack(fill="both", expand=True)
        self.primary(self.list, _("Usuń / odinstaluj zaznaczone"), self.delete)
        venv_btn = ttk.Button(self.list.actions, text=_("Pakiety tego venv"), command=self.show_venv_packages)
        venv_btn.pack(side="right", padx=app.px(6))
        app.tips.attach(venv_btn, _("Podświetl wiersz ze środowiskiem venv i kliknij, żeby sprawdzić jego pakiety."))
        self.data = None
        pythons = find_pythons()
        self.combo["values"] = pythons
        last = SETTINGS.get("python")
        self.py_var.set(last if last and os.path.isfile(last) else (pythons[0] if pythons else ""))

    def save_state(self):
        SETTINGS.set("python", self.py_var.get())
        SETTINGS.set("dev_filter", self.filter_var.get())

    def pick(self):
        p = filedialog.askopenfilename(title=_("Wskaż python.exe (np. z folderu venv\\Scripts)"),
                                       filetypes=[("Python", "python.exe"), (_("Programy"), "*.exe")])
        if p:
            self.py_var.set(os.path.normpath(p))

    def show_venv_packages(self):
        rows = [r for r in self.list._selected_rows() if r.get("venv_python")]
        if not rows:
            messagebox.showinfo(APP_NAME, _("Najpierw kliknij (podświetl) wiersz ze środowiskiem venv."))
            return
        py = rows[0]["venv_python"]
        if py not in self.combo["values"]:
            self.combo["values"] = [py, *self.combo["values"]]
        self.py_var.set(py)
        self.refresh()

    def scan_params(self):
        root = self.picker.get()
        return root and {"root": root, "python": self.py_var.get().strip().strip('"')}

    def scan(self, p, cancel, progress):
        return scan_dev_environment(p["root"], p["python"], cancel, progress)

    def show(self, out):
        self.scanned = True
        self.data = out
        self.render()
        self.app.set_status(_("Programowanie: gotowe. Kolumna „Ostatnio używane” pokazuje, czego od dawna nie używasz."))

    def build(self) -> list:
        """[(group title, [(label, values, data, selectable, sort keys)…])]"""
        out, groups = self.data, []
        rows = []
        for r in out["projects"]:
            used = r.get("used")
            rows.append((r["kind"], (human(r["size"]), fmt_age(used), r["note"], r["project"]),
                         {"paths": r["paths"], "size": r["size"], "mode": "whole", "venv_python": r.get("python"),
                          "title": r["kind"] + (f" — {r['paths'][0]}" if len(r["paths"]) == 1 else ""),
                          "risk": r.get("risk", "safe"), "what": r.get("what"), "effect": r.get("effect"),
                          "restore": r.get("restore"), "freeze_python": r.get("freeze_python"),
                          "project": r["project"], "last_used": used, "used_how": r.get("used_how"),
                          "touched": r.get("last"), "candidate": True},
                         True, (r["kind"], r["size"], used or 0, r["note"], r["project"].lower())))
        groups.append((_("Projekty — rzeczy, które odtworzysz jednym poleceniem"), rows))

        py = out.get("python")
        if py:
            rows = []
            for p in py["packages"]:
                status, risk, checkable, effect = package_info(p, True)
                last = p.get("last_run")
                unused = risk != "protected" and (risk == "safe" or not p.get("used") or only_in_stale_code(p))
                rows.append((p["name"], (human(p["size"]) if p["size"] else "?", fmt_age(last, p.get("never_run")),
                                         status, p["summary"]),
                             {"pkg": p, "python": py["exe"], "mode": "pip", "size": p["size"], "paths": [],
                              "risk": risk, "effect": effect, "what": p["summary"] or _("Pakiet Pythona (brak opisu)."),
                              "restore": _("pip install {name}=={version}  (przywrócisz też w zakładce Historia)").format(name=p['name'], version=p['version']),
                              "title": f"{p['name']} {p['version']}", "last_used": last,
                              "never_used": p.get("never_run"), "candidate": unused,
                              "used_how": _("ostatnie załadowanie przez Pythona")},
                             checkable, (p["name"].lower(), p["size"], last or 0, status, p["summary"].lower())))
            groups.append((_("Pakiety Pythona {version} — {exe}").format(version=py['version'], exe=py['exe']), rows))

        if out["npm"]:
            rows = []
            for n in out["npm"]:
                protected = n["name"] in ("npm", "corepack")
                cmds = ", ".join(n["commands"]) or n["name"]
                rows.append((n["name"], (human(n["size"]), fmt_age(n["used"]),
                                         _("Narzędzie samego npm — zostaw") if protected else _("Polecenie w terminalu: {cmds}").format(cmds=cmds),
                                         n["path"]),
                             {"paths": [n["path"]], "mode": "npm", "npm_name": n["name"], "version": n["version"],
                              "size": n["size"], "risk": "protected" if protected else "check",
                              "what": _("Globalny pakiet Node.js {name} {version} (npm install -g).").format(name=n['name'], version=n['version']),
                              "effect": _("Przestanie działać polecenie: {cmds}.").format(cmds=cmds),
                              "restore": _("npm install -g {name}@{version}  (przywrócisz też w Historii)").format(name=n['name'], version=n['version']),
                              "title": f"{n['name']} {n['version']}", "last_used": n["used"],
                              "used_how": _("ostatnie uruchomienie polecenia"),
                              "candidate": not protected and age_days(n["used"]) > 90},
                             not protected, (n["name"].lower(), n["size"], n["used"] or 0, "", n["path"].lower())))
            groups.append((_("Globalne pakiety Node.js (npm install -g)"), rows))

        if out["sdk"]:
            rows = []
            for s in out["sdk"]:
                can = bool(s.get("command"))
                rows.append((s["name"], (human(s["size"]), fmt_age(s["used"]), s["how"], s["path"]),
                             {"paths": [s["path"]], "mode": "command" if can else "info", "command": s.get("command"),
                              "size": s["size"], "risk": "check", "what": _("Zainstalowane środowisko: {name}.").format(name=s['name']),
                              "effect": _("Programy i projekty, które go używają, przestaną działać."),
                              "restore": _("Zainstaluj ponownie ze strony producenta."),
                              "title": f"{s['name']} — {s['path']}", "last_used": s["used"],
                              "used_how": _("ostatnie uruchomienie"), "candidate": False},
                             can, (s["name"].lower(), s["size"], s["used"] or 0, s["how"], s["path"].lower())))
            groups.append((_("Zainstalowane środowiska i SDK"), rows))
        return groups

    def render(self):
        if not self.data:
            return
        days = self.FILTERS.get(self.filter_var.get())
        cutoff = time.time() - days * 86400 if days else None
        self.list.clear()
        for title, rows in self.build():
            if cutoff:
                rows = [r for r in rows if r[2].get("never_used") or (r[2].get("last_used") and r[2]["last_used"] < cutoff)]
            if not rows:
                continue
            rows.sort(key=lambda r: -(r[2].get("size") or 0))
            total = sum(r[2].get("size") or 0 for r in rows)
            n = len(rows)
            g = self.list.add(title, (human(total), "", f"{n} {plural(n, 'pozycja', 'pozycje', 'pozycji')}", ""),
                              {"paths": [], "size": 0, "title": title}, checkable=False, tags=("group",),
                              keys=(title, total, 0, "", ""), open=True)
            for label, values, data, checkable, keys in rows:
                self.list.add(label, values, data, parent=g, checkable=checkable, keys=keys,
                              tags=("muted",) if data.get("risk") in ("careful", "protected") else ())
        self.list.set_empty(_("Nic nie pasuje do wybranego filtra.") if cutoff else _("Nic nie znaleziono."))
        info = []
        py = self.data.get("python")
        if py:
            info.append(_("sprawdzono {files} plików Twojego kodu").format(files=py['files']))
        if self.data.get("python_error"):
            info.append(_("nie udało się wczytać pakietów Pythona"))
        if not atime_enabled():
            info.append(_("Windows nie zapisuje dat otwarcia plików – daty są przybliżone"))
        self.info_var.set(" • ".join(info))

    def details(self, d, _iid):
        if not d.get("risk") and not d.get("pkg") and not d.get("paths"):
            return [("title", d.get("title", "")), (_("Wskazówka"), _("Kliknij strzałkę przy grupie, żeby ją zwinąć."))]
        lines = default_details(d)
        if d.get("last_used") or d.get("never_used"):
            how = f"  ({d['used_how']})" if d.get("used_how") else ""
            lines.insert(2, (_("Ostatnio używane"), fmt_age(d.get("last_used"), d.get("never_used")) + how))
        if d.get("touched"):
            lines.append((_("Projekt ostatnio zmieniany"), fmt_date(d["touched"])))
        p = d.get("pkg") or {}
        if p.get("imported_in"):
            lines.append((_("Importowany w"), "; ".join(p["imported_in"][:3])))
        if p.get("scripts"):
            lines.append((_("Polecenia w terminalu"), ", ".join(p["scripts"][:6])))
        return lines

    def candidates(self) -> list:
        """(risk, size) of reclaimable things – for the Summary (ignoring the list filter)."""
        out = []
        if not self.data:
            return out
        for _title, rows in self.build():
            for _label, _values, d, checkable, _keys in rows:
                protected = (d.get("pkg") and SETTINGS.is_protected_package(d["pkg"]["name"])) or \
                    any(SETTINGS.is_protected_path(p) for p in (d.get("paths") or [])[:50])
                if d.get("candidate") and checkable and not protected:
                    out.append((d.get("risk"), d.get("size") or 0))
        return out

    def delete(self):
        self.app.delete_rows(self.list.checked_rows(), after=lambda _res: self.refresh(), hidden=self.list.hidden_checked())
