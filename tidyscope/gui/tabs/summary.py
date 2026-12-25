"""The “Summary” tab: how much space can be recovered and where, plus the state of the other tabs."""
from __future__ import annotations

import datetime as dt
import json
import threading

from ...config import SUMMARY_CACHE
from ...i18n import _
from ...reminder import reminder_enabled, set_reminder
from ...scanners.leftovers import GROUP_LEFTOVER
from ...scanners.update_advisor import counts as update_counts
from ...utils.format import human
from ...utils.safe_file import write_text
from .base import Tab


class SummaryTab(Tab):
    key, icon = "summary", "home"
    kind = "summary"
    title = _("Podsumowanie")
    intro = _("Ile miejsca możesz odzyskać i gdzie. Zielone = bezpieczne (programy odtworzą to same), "
              "żółte = przeczytaj opis i zdecyduj, czerwone = ostrożnie. „Pokaż” prowadzi do szczegółów — "
              "nic nie zostanie usunięte bez Twojego potwierdzenia.")
    CATEGORIES = [
        ("cache", _("Cache i pliki tymczasowe"), _("pliki tymczasowe, cache pip, npm, Gradle i przeglądarek")),
        ("tools", _("Narzędzia programistyczne"), _("emulatory i obrazy Androida, stare wersje IDE i rozszerzeń, Docker")),
        ("dev", _("Programowanie"), _("projekty (venv, node_modules, build), nieużywane pakiety Pythona i npm")),
        ("programs", _("Nieużywane programy i gry"), _("programy i gry nieuruchamiane od ponad pół roku (bez czerwonych)")),
        ("dups", _("Duplikaty"), _("identyczne kopie plików")),
    ]
    OPENS = {"cache": "cache", "tools": "cache", "dev": "dev", "programs": "programs", "dups": "dups"}

    def __init__(self, app):
        super().__init__(app)
        self.data: dict = {k: None for k, *_rest in self.CATEGORIES}
        self.cached = self._load_cache()
        self.from_cache: set = set()
        self.remind = False
        threading.Thread(target=lambda: app.post(self._set_remind, reminder_enabled()), daemon=True).start()

    def _set_remind(self, value):
        self.remind = bool(value)
        self.touch()

    def signature(self):
        # the summary depends on the other tabs' rows (not on what is ticked) – rebuilt when any of them changed
        return (self.version, self.app.busy, self.app.disk_text,
                tuple(t.list.shape for t in self.app.tabs if t.list is not None))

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
            write_text(SUMMARY_CACHE, json.dumps(self.cached))
        except OSError:
            pass

    # ── actions ──
    def do_refresh(self):
        self.app.scan_all()

    def do_scan_all(self):
        self.app.scan_all()

    def do_remind(self):
        on = not self.remind
        ok, msg = set_reminder(on)
        if not ok:
            text = _("Nie udało się włączyć przypomnienia:") if on else _("Nie udało się wyłączyć przypomnienia:")
            self.app.bridge.inform(f"{text}\n\n{msg}", "error")
            return
        self.remind = on
        self.touch()
        self.app.set_status(_("Przypomnienie włączone: w każdą niedzielę o 18:00 TidyScope tylko zapyta — nic nie usunie.")
                            if on else _("Przypomnienie wyłączone."))

    def do_quick_select(self):
        cl = self.app.by_key["cache"].list
        n = 0
        for iid in cl.top:
            d = cl.rows[iid]
            if d.get("risk") == "safe" and d["checkable"]:
                cl.set_checked(iid, True)
                n += 1
        self.app.select_tab("cache")
        if not n and cl.stale:
            self.app.set_status(_("Lista jeszcze się odświeża — spróbuj za chwilę."))
            return
        self.app.set_status(_("Zaznaczyłem {n} bezpiecznych pozycji. Przejrzyj listę i kliknij „Wyczyść zaznaczone”.").format(n=n))

    def handle(self, name, data):
        if name == "go":
            self.app.select_tab(self.OPENS.get(data.get("key"), data.get("key")))
            return
        super().handle(name, data)

    # ── numbers ──
    def collect(self) -> dict:
        tabs = self.app.by_key
        data: dict = {k: None for k, *_rest in self.CATEGORIES}

        def bucket(key):
            if data[key] is None:
                data[key] = {"safe": 0, "check": 0, "careful": 0}
            return data[key]

        def add(key, risk, size):
            if risk in ("safe", "check", "careful"):
                bucket(key)[risk] += size or 0

        cache = tabs["cache"]
        fresh = [iid for iid in cache.list.top if iid not in cache.list.stale]
        # while the scan runs its partial sums are shown only if there is nothing better (the previous result)
        if cache.scanned or (fresh and "cache" not in ((self.cached or {}).get("data") or {})):
            bucket("cache"), bucket("tools")
            for iid in fresh:
                d = cache.list.rows[iid]
                if d.get("estimate"):
                    continue  # “up to X GB” is an upper limit (e.g. a WSL disk) – it isn't added to the total
                add("cache" if d.get("mode") == "contents" else "tools", d.get("risk"), d.get("size"))
        if tabs["dev"].scanned:
            bucket("dev")
            for risk, size in tabs["dev"].candidates():
                add("dev", risk, size)
        if tabs["programs"].scanned:
            bucket("programs")
            for risk, size in tabs["programs"].candidates():
                add("programs", risk, size)
        dups = tabs["dups"]
        if dups.scanned:
            bucket("dups")
            for g, kids in dups.groups():
                if len(kids) > 1:
                    add("dups", "safe", dups.list.rows[g]["file_size"] * (len(kids) - 1))
        self.from_cache = set()
        for key, value in ((self.cached or {}).get("data") or {}).items():
            if key in data and data[key] is None and isinstance(value, dict):
                data[key] = value  # not measured yet in this session – show the result of the last scan
                self.from_cache.add(key)
        return data

    def extra_view(self):
        app = self.app
        self.data = self.collect()
        known = {k: v for k, v in self.data.items() if v is not None}
        total = sum(sum(v.values()) for v in known.values())
        safe = sum(v["safe"] for v in known.values())
        if not known:
            big = _("Sprawdzam Twój dysk…") if app.busy else _("Kliknij „Skanuj wszystko”")
            sub = _("Policzę, ile miejsca zajmują rzeczy, których nie potrzebujesz.")
            prefix = ""
        else:
            fresh = {k: v for k, v in known.items() if k not in self.from_cache}
            if not fresh:
                prefix = _("Ostatnio:")
            else:
                prefix = _("Na razie znalazłem") if app.busy else _("Możesz odzyskać do")
            big = f"{prefix} {human(total)}"
            sub = _("Bezpiecznie, od ręki: {size} (zielone).   Sprawdzone kategorie: {count} z {count2}.").format(
                size=human(safe), count=len(known), count2=len(self.data))
            if self.from_cache:
                sub += _("   Część wyników z ostatniego skanu ({when})").format(when=self.cached['when']) + \
                       (_(" — odświeżam…") if app.busy else ".")
            partial = {k for k in fresh if app.by_key[self.OPENS[k]].partial}
            if partial:
                sub += "   " + _("Skanowanie przerwano — te liczby są niepełne.")
            complete = {k: v for k, v in fresh.items() if k not in partial}
            if complete and not app.busy:
                self._save_cache(complete)
        cards = []
        for key, title, desc in self.CATEGORIES:
            v = self.data[key]
            if v is None:
                note = desc + (_(" — szukasz ich w zakładce Duplikaty") if key == "dups" else _(" — jeszcze nie sprawdzone"))
            else:
                note = desc + (_(" — z ostatniego skanu ({when})").format(when=self.cached['when'])
                               if key in self.from_cache else "")
            cards.append({"key": key, "title": title, "note": note, "parts": v, "size": human(sum(v.values())) if v else "—",
                          "bytes": sum(v.values()) if v else 0})
        cl = app.by_key["cache"].list
        quick = sum(cl.rows[i].get("size") or 0 for i in cl.top
                    if cl.rows[i].get("risk") == "safe" and cl.rows[i]["checkable"])
        du = app.disk_usage
        disk = None
        if du:
            recover = min(total, du.used)
            text = _("Zajęte {size}  •  wolne {size2} z {size3}").format(size=human(du.used), size2=human(du.free),
                                                                       size3=human(du.total))
            disk = {"used": du.used, "free": du.free, "total": du.total, "recover": recover, "text": text,
                    "after": _("po sprzątaniu wolne może być nawet {size}").format(size=human(du.free + recover))
                    if recover else ""}
        return {"big": big, "prefix": prefix, "total": total, "totalText": human(total), "safe": safe,
                "safeText": human(safe), "sub": sub, "cards": cards, "disk": disk,
                "quick": _("Zaznacz bezpieczny cache ({size})").format(size=human(quick)) if quick
                else _("Zaznacz bezpieczny cache"),
                "remind": self.remind, "busy": app.busy, "tiles": self._tiles()}

    def _tiles(self) -> list:
        """Small cards with the state of the other tabs (only what is already known)."""
        tabs, tiles = self.app.by_key, []
        st = tabs["startup"]
        if st.scanned:
            on = [e for e in st.entries if e.enabled]
            easy = sum(1 for e in on if not e.keep)
            tiles.append({"key": "startup", "title": _("Autostart"), "value": f"{len(on)} / {len(st.entries)}",
                          "note": _("startuje samo — {count} można wyłączyć bez usuwania").format(count=easy)})
        up = tabs["updates"]
        if up.scanned and up.entries:
            counts = update_counts(up.entries)
            old = sum(e.size for e in up.entries if e.go_tab)
            note = _("zalecanych aktualizacji programów i sterowników")
            if old:
                note += " · " + _("zbędne kopie sterowników: {size}").format(size=human(old))
            tiles.append({"key": "updates", "title": _("Aktualizacje"), "value": str(counts["recommended"]), "note": note})
        pr = tabs["programs"]
        if pr.scanned:
            left = [i for i in pr.items if i.meta.get("group") == GROUP_LEFTOVER]
            tiles.append({"key": "programs", "title": _("Pozostałości"), "value": str(len(left)),
                          "note": _("folderów po odinstalowanych programach · {size}").format(
                              size=human(sum(i.size for i in left)))})
        return tiles
