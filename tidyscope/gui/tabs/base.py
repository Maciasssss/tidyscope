"""Shared base for the tab controllers.

Tab – a tab's description for the window (controls, buttons, list) and the generic list actions
(selecting, search, sorting, details, “show in Explorer”, “protect”).
ScanTab – the “refresh” template method: read settings → prepare the view → scan in the background → show the result.
A scanning tab only supplies these steps; the order, the background thread and cancelling live in one place.
"""
from __future__ import annotations

import base64
import io
import os
import re
import time

from ...config import ERROR_LOG, IMAGE_EXTS
from ...i18n import _, plural
from ...settings import SETTINGS
from ...utils.format import fmt_age, human
from ...utils.fs import show_in_explorer
from ...utils.proc import Cancelled
from ..listmodel import TECH, ListModel, default_details

try:  # photo previews next to the details – optional
    from PIL import Image, ImageOps
except ImportError:  # pragma: no cover
    Image = ImageOps = None


def control(kind: str, cid: str, **kw) -> dict:
    """A toolbar element: folder, select, toggle, button, python (editable list + “…”), note."""
    return {"kind": kind, "id": cid, **kw}


def action(aid: str, text: str, primary: bool = False, tip: str = "") -> dict:
    """A button next to the selection summary at the bottom of a list."""
    return {"id": aid, "text": text, "primary": primary, "tip": tip}


FAILED_TEXT = _("Nie udało się tego sprawdzić — wystąpił błąd. Szczegóły są w pliku {name}.").format(name=ERROR_LOG.name)


class Tab:
    key = ""
    icon = ""
    title = ""
    intro = ""
    kind = "list"
    primary_action = ""  # the action bound to the Delete key

    def __init__(self, app):
        self.app = app
        self.scanned = False  # whether the tab already has results (for the Summary)
        self.version = 0
        self.list: ListModel | None = None
        self.values: dict = {}
        self.info = ""

    # ── what the window shows ──
    def touch(self):
        self.version += 1

    def signature(self):
        return self.version, self.list.version if self.list else 0, self.app.detailed

    def shape(self):
        """Like signature(), but blind to the selection: equal shapes + different signatures = only checks moved."""
        return self.version, self.list.shape if self.list else 0, self.app.detailed

    def controls(self) -> list:
        return []

    def actions(self) -> list:
        return []

    def extra_view(self):
        return None

    def view(self) -> dict:
        out = {"id": self.key, "title": self.title, "intro": self.intro, "kind": self.kind,
               "controls": self.controls(), "actions": self.actions(), "info": self.info,
               "primary": self.primary_action, "extra": self.extra_view(), "scanned": self.scanned}
        if self.list is not None:
            snap = self.list.snapshot()
            snap["columns"] = [dict(c, index=i) for i, c in enumerate(snap["columns"])]  # the model's index (sorting)
            if not self.app.detailed:
                hidden = [i for i, c in enumerate(snap["columns"]) if c["tech"]]
                snap["columns"] = [c for i, c in enumerate(snap["columns"]) if i not in hidden]
                for row in snap["rows"]:
                    self._drop(row, hidden)
            out["list"] = snap
        return out

    @staticmethod
    def _drop(row, hidden):
        # values hold the columns after the first one (the label) – column i is values[i - 1]
        row["values"] = [v for i, v in enumerate(row["values"], 1) if i not in hidden]
        for kid in row.get("kids", []):
            Tab._drop(kid, hidden)

    # ── lifecycle ──
    def on_show(self):
        pass

    def refresh(self):  # F5
        pass

    def save_state(self):
        pass

    # ── details panel ──
    def details_lines(self, d: dict, iid: str) -> list:
        if self.list is not None and self.list.is_group(iid):
            return [("title", d.get("title", ""))]
        return default_details(d)

    @staticmethod
    def stale_lines(d: dict) -> list:
        """A row remembered from the previous scan holds only its descriptions."""
        if not (d.get("what") or d.get("status") or d.get("risk")):
            return [("title", d.get("title", ""))]
        lines = default_details(d)
        if d.get("status"):
            lines.append((_("Stan"), d["status"]))
        if d.get("advice"):
            lines.append((_("Co zrobić"), d["advice"]))
        if d.get("last_used"):
            lines.insert(1, (_("Ostatnio używane"), fmt_age(d["last_used"])))
        lines.append((_("Uwaga"), _("To wynik z poprzedniego skanu — zaznaczysz go, gdy lista się odświeży.")))
        return lines

    def details(self, iid: str) -> dict:
        d = self.list.rows.get(iid) if self.list is not None else None
        if not d:
            return {"lines": []}
        self.list.selected = iid
        source = self.stale_lines(d) if d.get("stale") else self.details_lines(d, iid)
        lines = [{"label": label, "text": str(text)} for label, text, *kind in source
                 if not (kind and kind[0] == TECH and not self.app.detailed)]
        out = {"lines": lines, "path": (d.get("paths") or [""])[0], "risk": d.get("risk")}
        if self.list.preview:
            out["preview"] = self.preview(out["path"])
        return out

    @staticmethod
    def preview(path: str) -> str | None:
        """A small JPEG thumbnail as a data: URI (the window can't open files from disk itself)."""
        if not path or Image is None or os.path.splitext(path)[1].lower() not in IMAGE_EXTS:
            return None
        try:
            with Image.open(path) as im:
                im.draft("RGB", (640, 640))
                im = ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((480, 320))
                buf = io.BytesIO()
                im.save(buf, "JPEG", quality=82)
            return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
        except Exception:  # noqa: BLE001 – a damaged or unusual file: just no preview
            return None

    # ── actions from the window ──
    def handle(self, name: str, data: dict):
        lst = self.list
        if name == "check" and lst is not None:
            lst.toggle(data.get("ids") or [], data.get("value"))
        elif name == "check_all" and lst is not None:
            lst.check_all(bool(data.get("value")))
        elif name == "select_by" and lst is not None:
            risks = set(data["risks"]) if data.get("risks") else None
            n, size = lst.select_by(risks, data.get("days"))
            self.app.set_status(_("Zaznaczono {n} {word} ({size}). Przejrzyj listę, zanim usuniesz.").format(
                n=n, word=plural(n, 'pozycję', 'pozycje', 'pozycji'), size=human(size)) if n
                else _("Nic na liście nie pasuje do tego wyboru."))
        elif name == "filter" and lst is not None:
            lst.set_filter(data.get("text", ""))
        elif name == "sort" and lst is not None:
            lst.sort_by(int(data["col"]))
        elif name == "open" and lst is not None:
            lst.set_open(data["id"], bool(data.get("value")))
        elif name == "explore":
            row = lst.rows.get(data.get("id")) if lst is not None else None
            if row and row.get("paths"):
                show_in_explorer(row["paths"][0])
        elif name == "protect" and lst is not None:
            rows = [lst.rows[i] for i in data.get("ids") or [] if i in lst.rows]
            self.app.protect_rows(rows)
        elif name == "set":
            self.values[data["id"]] = data.get("value")
            self.on_set(data["id"], data.get("value"))
            self.touch()
        elif name == "pick":
            self.pick(data["id"])
        elif name == "primary" and self.primary_action:
            self.handle(self.primary_action, data)
        else:
            fn = getattr(self, "do_" + name, None)
            if fn is None:
                raise ValueError(f"{self.key}: unknown action {name}")
            fn()

    def on_set(self, cid: str, value):
        """A toolbar value changed (a select, a toggle, a typed folder)."""

    def pick(self, cid: str):
        """The “Choose…” button next to a folder field."""
        path = self.app.bridge.pick_folder(_("Wybierz folder do przeszukania"), self.values.get(cid) or "")
        if path:
            self.values[cid] = os.path.normpath(path)
            self.touch()

    # ── folders typed or picked in the toolbar ──
    def folder_control(self, cid: str, tip: str = "") -> dict:
        return control("folder", cid, label=_("Folder:"), value=self.values.get(cid, ""), button=_("Wybierz…"), tip=tip)

    def init_folder(self, cid: str, initial) -> None:
        self.values[cid] = SETTINGS.get(f"folder_{cid}", str(initial))

    def folder_value(self, cid: str) -> str | None:
        p = str(self.values.get(cid) or "").strip().strip('"')
        if re.fullmatch(r"[A-Za-z]:", p):
            p += "\\"
        if not os.path.isdir(p):
            self.app.bridge.inform(_("Taki folder nie istnieje:\n{p}").format(p=p), "error")
            return None
        SETTINGS.set(f"folder_{cid}", os.path.normpath(p))
        return os.path.normpath(p)


class ScanTab(Tab):
    """A tab that scans in the background and shows the results in a list (self.list)."""
    task_title = _("Szukam…")     # status bar text while working
    waiting_text = _("Szukam…")   # empty-list text while working
    remembers = False             # show the previous results at once at the next start (see gui/results.py)
    previous: float | None = None  # when the remembered rows on the list were found
    partial = False               # the last scan was stopped, so the results are incomplete

    def refresh(self):
        params = self.scan_params()
        if params is None:  # e.g. the folder doesn't exist – the message has already been shown
            return
        if self.app.busy:
            self.app.bridge.inform(_("Poczekaj, aż skończy się bieżące zadanie (albo kliknij „Przerwij”)."))
            return
        self.before_scan()
        cancel, progress = self.app.cancel_event, self.app.progress
        self.app.run_task(self.task_title, lambda: self.scan(params, cancel, progress), self.finish_scan,
                          failed=self.scan_failed)

    def finish_scan(self, result):
        """Shows the results; after “Stop” it must never look as if everything had been checked."""
        self.partial = self.app.cancel_event.is_set()
        self.show(result)
        if self.partial:
            self.app.set_status(_("Przerwano — pokazuję to, co zdążyłem znaleźć."))
        elif self.remembers:
            self.app.remember(self.key, self.list.dump())
        if self.list is not None and self.list.stale:
            self.list.set_note(self.previous_note(_("odświeżanie przerwano, więc nie da się ich zaznaczyć")))

    # ── the previous scan ──
    def show_previous(self, when: float, rows: list):
        self.previous = when
        self.list.load(rows)
        self.list.set_note(self.previous_note(_("zaznaczysz je po odświeżeniu")))

    def previous_note(self, text: str) -> str:
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(self.previous or 0))
        return _("Wyniki z poprzedniego skanu ({when}) — {text}.").format(when=when, text=text)

    def scan_failed(self, exc):
        """No results at all – stopped too early, or an unexpected error: say so where they would have been."""
        self.partial = isinstance(exc, Cancelled)
        if self.list is not None and self.list.stale:
            self.list.set_note(self.previous_note(_("nie udało się ich odświeżyć, więc nie da się ich zaznaczyć")))
        self.show_empty(self.empty_text(FAILED_TEXT))

    def show_empty(self, text: str):
        self.list.set_empty(text)

    def empty_text(self, text: str) -> str:
        """What an empty list says: `text`, unless the scan was stopped halfway."""
        return _("Przerwano przed końcem — tu może jeszcze coś być. Uruchom szukanie jeszcze raz.") if self.partial else text

    def do_refresh(self):
        self.refresh()

    # ── steps to override ──
    def scan_params(self):
        """Scan settings read from the toolbar (UI thread). None = don't scan."""
        return {}

    def before_scan(self) -> None:
        if self.list.stale:  # the previous results stay on the screen until the new ones arrive
            self.list.set_note(self.previous_note(_("odświeżam… za chwilę będzie można je zaznaczać")))
        else:
            self.list.clear()
        self.list.set_empty(self.waiting_text)

    def scan(self, params, cancel, progress):
        """The actual scan – runs in a background thread and must NOT touch the view."""
        raise NotImplementedError

    def show(self, result) -> None:
        """Show the result (UI thread)."""
        raise NotImplementedError
