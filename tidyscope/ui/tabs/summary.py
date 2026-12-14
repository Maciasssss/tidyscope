"""The “Summary” tab."""
from __future__ import annotations

import datetime as dt
import json
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from ...config import APP_NAME, SUMMARY_CACHE
from ...models import RISKS
from ...reminder import reminder_enabled, set_reminder
from ...ui.tabs.base import Tab
from ...utils.format import human
from ...i18n import _


class SummaryTab(Tab):
    CATEGORIES = [
        ("cache", _("Cache i pliki tymczasowe"), _("pliki tymczasowe, cache pip, npm, Gradle i przeglądarek")),
        ("tools", _("Narzędzia programistyczne"), _("emulatory i obrazy Androida, stare wersje IDE i rozszerzeń, Docker")),
        ("dev", _("Programowanie"), _("projekty (venv, node_modules, build), nieużywane pakiety Pythona i npm")),
        ("programs", _("Nieużywane programy i gry"), _("programy i gry nieuruchamiane od ponad pół roku (bez czerwonych)")),
        ("dups", _("Duplikaty"), _("identyczne kopie plików")),
    ]

    def __init__(self, nb, app):
        super().__init__(nb, app,
                         _("Ile miejsca możesz odzyskać i gdzie. Zielone = bezpieczne (programy odtworzą to same), "
                         "żółte = przeczytaj opis i zdecyduj, czerwone = ostrożnie. „Pokaż” prowadzi do szczegółów — "
                         "nic nie zostanie usunięte bez Twojego potwierdzenia."))
        self.data: dict = {k: None for k, *_rest in self.CATEGORIES}
        hero = ttk.Frame(self)
        hero.pack(fill="x", pady=(app.px(4), app.px(12)))
        left = ttk.Frame(hero)
        left.pack(side="left", fill="x", expand=True)
        self.big_var = tk.StringVar(value=_("Sprawdzam Twój dysk…"))
        ttk.Label(left, textvariable=self.big_var, style="Hero.TLabel").pack(anchor="w")
        self.sub_var = tk.StringVar()
        ttk.Label(left, textvariable=self.sub_var, style="Intro.TLabel").pack(anchor="w", pady=(app.px(2), 0))
        right = ttk.Frame(hero)
        right.pack(side="right")
        scan = ttk.Button(right, text=_("Skanuj wszystko"), style="Accent.TButton", command=app.scan_all)
        scan.pack(fill="x")
        app.tips.attach(scan, _("Liczy cache i narzędzia, szuka projektów i sprawdza pakiety Pythona (F5). "
                              "Duplikaty szuka się osobno w ich zakładce, bo to trwa dłużej."))
        self.quick_var = tk.StringVar(value=_("Zaznacz wszystko, co bezpieczne"))
        quick = ttk.Button(right, textvariable=self.quick_var, command=self.quick_select)
        quick.pack(fill="x", pady=(app.px(6), 0))
        app.tips.attach(quick, _("Zaznacza zielone pozycje w zakładce „Cache i narzędzia” i ją otwiera. "
                               "Przejrzysz listę i sam klikniesz „Wyczyść zaznaczone”."))
        self.remind_var = tk.BooleanVar(value=False)
        remind = ttk.Checkbutton(right, text=_("Przypominaj co tydzień"), variable=self.remind_var,
                                 command=self.toggle_reminder)
        remind.pack(anchor="w", pady=(app.px(8), 0))
        app.tips.attach(remind, _("W każdą niedzielę o 18:00 TidyScope sprawdzi dysk w tle. Jeśli znajdzie co najmniej "
                                "2 GB bezpiecznych śmieci, zapyta, czy go otworzyć. Nigdy niczego nie usuwa sam."))
        threading.Thread(target=lambda: app.post(self.remind_var.set, reminder_enabled()), daemon=True).start()
        self.cached = self._load_cache()
        self.from_cache: set = set()

        ttk.Label(self, text=_("Dysk systemowy"), font=app.bold).pack(anchor="w")
        self.disk_canvas = tk.Canvas(self, height=app.px(24), highlightthickness=0, bd=0)
        self.disk_canvas.pack(fill="x", pady=(app.px(4), app.px(2)))
        self.disk_canvas.bind("<Configure>", lambda e: self.redraw())
        self.disk_var = tk.StringVar()
        ttk.Label(self, textvariable=self.disk_var, style="Intro.TLabel").pack(anchor="w")

        ttk.Label(self, text=_("Gdzie możesz odzyskać miejsce"), font=app.bold).pack(anchor="w",
                                                                              pady=(app.px(18), app.px(4)))
        grid = ttk.Frame(self)
        grid.pack(fill="x")
        grid.columnconfigure(1, weight=1)
        self.cards = {}
        for row, (key, title, desc) in enumerate(self.CATEGORIES):
            box = ttk.Frame(grid)
            box.grid(row=row, column=0, sticky="w", pady=app.px(8), padx=(0, app.px(18)))
            ttk.Label(box, text=title, font=app.bold).pack(anchor="w")
            note = tk.StringVar(value=desc)
            ttk.Label(box, textvariable=note, style="Intro.TLabel", width=62, wraplength=app.px(470)).pack(anchor="w")
            canvas = tk.Canvas(grid, height=app.px(22), highlightthickness=0, bd=0)
            canvas.grid(row=row, column=1, sticky="ew")
            canvas.bind("<Configure>", lambda e: self.redraw())
            size = tk.StringVar(value="—")
            ttk.Label(grid, textvariable=size, font=app.bold, width=10, anchor="e").grid(row=row, column=2,
                                                                                        padx=app.px(12))
            ttk.Button(grid, text=_("Pokaż →"), command=lambda k=key: self.open(k)).grid(row=row, column=3)
            self.cards[key] = {"canvas": canvas, "size": size, "note": note, "desc": desc}

        legend = ttk.Frame(self)
        legend.pack(anchor="w", pady=(app.px(16), 0))
        self.legend = []
        for risk in ("safe", "check", "careful"):
            c = tk.Canvas(legend, width=app.px(12), height=app.px(12), highlightthickness=0, bd=0)
            c.pack(side="left")
            c.create_oval(1, 1, app.px(11), app.px(11), fill=RISKS[risk][1], outline="")
            self.legend.append(c)
            ttk.Label(legend, text=f" {RISKS[risk][0]}      ").pack(side="left")

    def refresh(self):  # F5
        self.app.scan_all()

    @staticmethod
    def _load_cache():
        try:
            with open(SUMMARY_CACHE, encoding="utf-8") as f:
                cached = json.load(f)
            return cached if isinstance(cached.get("data"), dict) else None
        except (OSError, ValueError, AttributeError):
            return None

    def _save_cache(self, fresh: dict):
        merged = dict((self.cached or {}).get("data", {}))
        merged.update(fresh)
        self.cached = {"when": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "data": merged}
        try:
            with open(SUMMARY_CACHE, "w", encoding="utf-8") as f:
                json.dump(self.cached, f)
        except OSError:
            pass

    def toggle_reminder(self):
        on = self.remind_var.get()
        ok, msg = set_reminder(on)
        if not ok:
            self.remind_var.set(not on)
            text = _("Nie udało się włączyć przypomnienia:") if on else _("Nie udało się wyłączyć przypomnienia:")
            messagebox.showerror(APP_NAME, f"{text}\n\n{msg}")
            return
        self.app.set_status(_("Przypomnienie włączone: w każdą niedzielę o 18:00 TidyScope tylko zapyta — nic nie usunie.")
                            if on else _("Przypomnienie wyłączone."))

    def open(self, key):
        app = self.app
        tab = {"cache": app.cache_tab, "tools": app.cache_tab, "dev": app.dev_tab, "programs": app.programs_tab,
               "dups": app.dup_tab}[key]
        app.nb.select(tab)

    def quick_select(self):
        cl = self.app.cache_tab.list
        n = 0
        for iid in cl.top:
            d = cl.rows[iid]
            if d.get("risk") == "safe" and d["checkable"]:
                cl.set_checked(iid, True)
                n += 1
        cl.changed()
        self.app.nb.select(self.app.cache_tab)
        self.app.set_status(_("Zaznaczyłem {n} bezpiecznych pozycji. Przejrzyj listę i kliknij „Wyczyść zaznaczone”.").format(n=n))

    def collect(self) -> dict:
        app = self.app
        data: dict = {k: None for k, *_rest in self.CATEGORIES}

        def bucket(key):
            if data[key] is None:
                data[key] = {"safe": 0, "check": 0, "careful": 0}
            return data[key]

        def add(key, risk, size):
            if risk in ("safe", "check", "careful"):
                bucket(key)[risk] += size or 0

        if app.cache_tab.scanned or app.cache_tab.list.top:
            bucket("cache"), bucket("tools")
            for iid in app.cache_tab.list.top:
                d = app.cache_tab.list.rows[iid]
                if d.get("estimate"):
                    continue  # “up to X GB” is an upper limit (e.g. a WSL disk) – it isn't added to the total
                add("cache" if d.get("mode") == "contents" else "tools", d.get("risk"), d.get("size"))
        if app.dev_tab.scanned:
            bucket("dev")
            for risk, size in app.dev_tab.candidates():
                add("dev", risk, size)
        if app.programs_tab.scanned:
            bucket("programs")
            for risk, size in app.programs_tab.candidates():
                add("programs", risk, size)
        if app.dup_tab.scanned:
            bucket("dups")
            for g, kids in app.dup_tab.groups():
                if len(kids) > 1:
                    add("dups", "safe", app.dup_tab.list.rows[g]["file_size"] * (len(kids) - 1))
        self.from_cache = set()
        for key, value in ((self.cached or {}).get("data") or {}).items():
            if key in data and data[key] is None and isinstance(value, dict):
                data[key] = value  # not measured yet in this session – show the result of the last scan
                self.from_cache.add(key)
        return data

    def update_view(self):
        self.data = self.collect()
        known = {k: v for k, v in self.data.items() if v is not None}
        total = sum(sum(v.values()) for v in known.values())
        safe = sum(v["safe"] for v in known.values())
        if not known:
            self.big_var.set(_("Sprawdzam Twój dysk…") if self.app.busy else _("Kliknij „Skanuj wszystko”"))
            self.sub_var.set(_("Policzę, ile miejsca zajmują rzeczy, których nie potrzebujesz."))
        else:
            fresh = {k: v for k, v in known.items() if k not in self.from_cache}
            if not fresh:
                prefix = _("Ostatnio:")
            else:
                prefix = _("Na razie znalazłem") if self.app.busy else _("Możesz odzyskać do")
            self.big_var.set(f"{prefix} {human(total)}")
            sub = _("Bezpiecznie, od ręki: {size} (zielone).   Sprawdzone kategorie: {count} z {count2}.").format(size=human(safe), count=len(known), count2=len(self.data))
            if self.from_cache:
                sub += _("   Część wyników z ostatniego skanu ({when})").format(when=self.cached['when']) + \
                       (_(" — odświeżam…") if self.app.busy else ".")
            self.sub_var.set(sub)
            if fresh and not self.app.busy:
                self._save_cache(fresh)
        for key, card in self.cards.items():
            v = self.data[key]
            if v is None:
                card["size"].set("—")
                card["note"].set(card["desc"] + (_(" — szukasz ich w zakładce Duplikaty") if key == "dups"
                                                 else _(" — jeszcze nie sprawdzone")))
            else:
                card["size"].set(human(sum(v.values())))
                card["note"].set(card["desc"] + (_(" — z ostatniego skanu ({when})").format(when=self.cached['when'])
                                                 if key in self.from_cache else ""))
        cl = self.app.cache_tab.list
        quick = sum(cl.rows[i].get("size") or 0 for i in cl.top
                    if cl.rows[i].get("risk") == "safe" and cl.rows[i]["checkable"])
        self.quick_var.set(_("Zaznacz bezpieczne ({size})").format(size=human(quick)) if quick else _("Zaznacz wszystko, co bezpieczne"))
        self.redraw()

    def redraw(self):
        pal = self.app.pal
        bg = pal["bg"] or self.app.cget("bg")
        trough = pal["hover"]
        values = [sum(v.values()) for v in self.data.values() if v]
        top = max(values + [1])
        for c in self.legend:
            c.configure(bg=bg)
        for key, card in self.cards.items():
            c = card["canvas"]
            c.configure(bg=bg)
            c.delete("all")
            w, h = c.winfo_width(), c.winfo_height()
            if w < 10:
                continue
            c.create_rectangle(0, 3, w, h - 3, fill=trough, outline="")
            v = self.data.get(key)
            x = 0.0
            for risk in ("safe", "check", "careful"):
                seg = w * (v[risk] if v else 0) / top
                if seg >= 1:
                    c.create_rectangle(x, 3, x + seg, h - 3, fill=RISKS[risk][1], outline="")
                    x += seg
        dc = self.disk_canvas
        dc.configure(bg=bg)
        dc.delete("all")
        w, h = dc.winfo_width(), dc.winfo_height()
        du = self.app.disk_usage
        if du and w > 10:
            used_w = w * du.used / du.total
            recover = min(sum(values) if self.data else 0, du.used)
            rec_w = w * recover / du.total
            dc.create_rectangle(0, 2, w, h - 2, fill=trough, outline="")
            dc.create_rectangle(0, 2, used_w, h - 2, fill=pal["accent"], outline="")
            if rec_w >= 1:
                dc.create_rectangle(used_w - rec_w, 2, used_w, h - 2, fill=RISKS["safe"][1], outline="")
            text = _("Zajęte {size}  •  wolne {size2} z {size3}").format(size=human(du.used), size2=human(du.free), size3=human(du.total))
            if recover:
                text += _("  •  po sprzątaniu wolne może być nawet {size} (zielony fragment paska)").format(size=human(du.free + recover))
            self.disk_var.set(text)
