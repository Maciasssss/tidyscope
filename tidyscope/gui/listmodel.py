"""The list of things to delete: rows, groups, selection, search and sorting – without any window code.

The window only draws snapshot() and sends back what the user clicked. All the rules live here, in one place:
red (careful) items are never selected automatically, protected items can't be selected at all, and the selection
summary always says how many selected items the search is hiding.
"""
from __future__ import annotations

import os
import time

from ..i18n import _, plural
from ..models import RISKS, RISK_TIP
from ..settings import SETTINGS
from ..utils.format import human

STALE_FIELDS = ("title", "size", "risk", "what", "effect", "restore", "last_used", "never_used", "used_how", "estimate",
                "tone", "status", "advice", "paths")  # what a remembered row keeps – nothing that could be run
TECH = "tech"  # third element of a details line: shown only with “Technical details” switched on


def default_details(d: dict) -> list:
    """Lines of the details panel: (label, text) – always shown – or (label, text, TECH) – detailed view only."""
    out = [("title", d.get("title", ""))]
    if d.get("risk"):
        extra = _(" — jest na Twojej liście chronionych") if d["risk"] == "protected" and d.get("risk_orig") else ""
        out.append((_("Ryzyko"), RISKS[d["risk"]][0] + extra))
    for key, label in (("what", _("Co to jest")), ("effect", _("Co się stanie, gdy usunę")), ("restore", _("Jak przywrócić"))):
        if d.get(key):
            out.append((label, d[key]))
    if d.get("command"):
        out.append((_("Polecenie"), " ".join(os.path.basename(c) if i == 0 else c for i, c in enumerate(d["command"])),
                    TECH))
    elif d.get("paths"):
        paths = d["paths"]
        out.append((_("Ścieżka"), paths[0] + (_("   (i jeszcze {value})").format(value=len(paths) - 1) if len(paths) > 1 else ""),
                    TECH))
    return out


class ListModel:
    """Rows with checkboxes, a risk rating, groups, a search filter and sorting.

    columns: [(title, width, align[, tip])] – width is relative (the window shares the space in that proportion).
    tech_columns: indexes (in `columns`) shown only in the detailed view.
    """

    def __init__(self, columns, risk=True, tech_columns=(), select_all=True, selectable=True, empty="",
                 preview=False):
        self.risk = risk
        if risk:
            columns = [columns[0], (_("Ryzyko"), 105, "w", RISK_TIP), *columns[1:]]
        shift = 1 if risk else 0
        self.columns = [{"title": c[0], "width": c[1], "align": c[2], "tip": c[3] if len(c) > 3 else "",
                         "tech": (i - shift) in tech_columns and i > shift} for i, c in enumerate(columns)]
        self.select_all = select_all
        self.selectable = selectable
        self.preview = preview
        self.empty_text = empty
        self.rows: dict[str, dict] = {}
        self.labels: dict[str, str] = {}
        self.values: dict[str, list] = {}
        self.kids: dict[str, list[str]] = {}
        self.parents: dict[str, str] = {}
        self.groups: set[str] = set()
        self.muted: set[str] = set()
        self.opened: set[str] = set()
        self.top: list[str] = []
        self.checked: set[str] = set()
        self.filter_text = ""
        self.selected: str | None = None
        self._sort_desc: dict[int, bool] = {}
        self._next = 0
        self.stale: set[str] = set()  # rows remembered from the previous scan: to look at, never to delete
        self.note = ""                # a line above the list, e.g. when the remembered rows were found
        self.version = 0  # bumped on every change – the window redraws only when it moved
        self.shape = 0    # bumped when rows, order, search or texts change (not when only the selection does)

    # ── changes ──
    def touch(self):
        self.version += 1
        self.shape += 1

    def checks_changed(self):
        """Only the selection moved – the window gets the selected ids, not every row again."""
        self.version += 1

    def checks(self) -> dict:
        return {"checked": sorted(self.checked), "summary": self.summary()}

    def _is_protected(self, data) -> bool:
        if data.get("pkg"):
            return SETTINGS.is_protected_package(data["pkg"]["name"])
        return any(SETTINGS.is_protected_path(p) for p in (data.get("paths") or [])[:200])

    def add(self, label, values, data, parent="", checkable=True, tags=(), keys=None, open=False):
        """values and keys describe the tab's columns – the model adds the “Risk” column itself."""
        data = dict(data)
        data.setdefault("title", label)
        is_group = "group" in tags
        if self.risk and not is_group and self._is_protected(data):
            data["risk_orig"], data["checkable_orig"] = data.get("risk"), checkable
            data["risk"], checkable = "protected", False
        risk = None if is_group else data.get("risk")
        data["risk"] = risk
        data["checkable"] = bool(checkable) and not is_group and self.selectable
        values = [str(v) for v in values]
        keys = keys if keys is not None else (label, *values)
        if self.risk:
            values = [RISKS[risk][0] if risk else "", *values]
            keys = (keys[0], RISKS[risk][2] if risk else 9, *keys[1:])
        data["keys"] = keys
        data["search"] = " ".join(str(v) for v in (label, *values)).lower()
        self._next += 1
        iid = f"r{self._next}"
        self.rows[iid], self.labels[iid], self.values[iid] = data, label, values
        self.kids[iid] = []
        if is_group:
            self.groups.add(iid)
        if "muted" in tags:
            self.muted.add(iid)
        if open:
            self.opened.add(iid)
        if parent:
            self.parents[iid] = parent
            self.kids[parent].append(iid)
            self.rows[parent]["search"] += " " + data["search"]
        else:
            self.top.append(iid)
        self.touch()
        return iid

    def set_text(self, iid, label, values=None):
        self.labels[iid] = label
        if values is not None:
            values = [str(v) for v in values]
            self.values[iid] = [self.values[iid][0], *values] if self.risk else values
        self.touch()

    def clear(self):
        self.rows.clear()
        self.labels.clear()
        self.values.clear()
        self.kids.clear()
        self.parents.clear()
        self.groups.clear()
        self.muted.clear()
        self.opened.clear()
        self.top.clear()
        self.checked.clear()
        self.stale.clear()
        self.note = ""
        self.selected = None
        self.touch()

    # ── the previous scan ──
    def dump(self) -> list:
        """The rows as plain data, for gui/results.py."""
        def one(iid):
            d = self.rows[iid]
            data = {k: d[k] for k in STALE_FIELDS if d.get(k) is not None}
            data["paths"] = [str(p) for p in (d.get("paths") or [])[:20]]
            if "risk_orig" in d:
                data["risk"] = d["risk_orig"]
            shift = 1 if self.risk else 0  # add() puts the risk column back itself
            keys = d["keys"]
            return {"label": self.labels[iid], "values": self.values[iid][shift:], "data": data,
                    "keys": [keys[0], *keys[1 + shift:]], "group": iid in self.groups, "open": iid in self.opened,
                    "muted": iid in self.muted, "kids": [one(k) for k in self.kids[iid]]}

        return [one(iid) for iid in self.top if iid not in self.stale]

    def load(self, rows: list) -> None:
        """Shows what dump() saved. The rows are locked: they only tell what was there the last time."""
        self.clear()

        def put(row, parent=""):
            tags = [t for t in ("group", "muted") if row.get(t)]
            iid = self.add(row["label"], row["values"], {**row["data"], "stale": True, "mode": "info"}, parent=parent,
                           checkable=False, tags=tags, keys=tuple(row["keys"]), open=bool(row.get("open")))
            self.stale.add(iid)
            for kid in row.get("kids") or []:
                put(kid, iid)

        for row in rows:
            put(row)

    def drop_stale(self) -> None:
        for iid in list(self.stale):
            if iid in self.rows:
                self.remove(iid)
        self.stale.clear()
        self.set_note("")

    def set_note(self, text: str) -> None:
        if text != self.note:
            self.note = text
            self.touch()

    def remove(self, iid):
        for child in list(self.kids.get(iid, [])):
            self.remove(child)
        parent = self.parents.pop(iid, None)
        if parent and iid in self.kids.get(parent, []):
            self.kids[parent].remove(iid)
        for store in (self.rows, self.labels, self.values, self.kids):
            store.pop(iid, None)
        self.groups.discard(iid)
        self.stale.discard(iid)
        self.checked.discard(iid)
        self.opened.discard(iid)
        if iid in self.top:
            self.top.remove(iid)
        if self.selected == iid:
            self.selected = None
        self.touch()

    def remove_missing(self):
        """Removes items that no longer exist on disk from the list."""
        for iid in list(self.all_iids()):
            r = self.rows.get(iid)
            if r and r.get("paths") and r.get("mode", "whole") == "whole" \
                    and not any(os.path.lexists(p) for p in r["paths"]):
                self.remove(iid)
        self.touch()

    def set_empty(self, text):
        self.empty_text = text
        self.touch()

    def set_open(self, iid, value: bool):
        (self.opened.add if value else self.opened.discard)(iid)

    # ── reading ──
    def all_iids(self):
        for iid in self.top:
            yield iid
            yield from self.kids.get(iid, [])

    def children(self, iid) -> list[str]:
        return list(self.kids.get(iid, []))

    def parent(self, iid) -> str:
        return self.parents.get(iid, "")

    def is_group(self, iid) -> bool:
        return iid in self.groups

    def visible_top(self) -> list[str]:
        text = self.filter_text
        return [i for i in self.top if not text or text in self.rows[i]["search"]]

    def checked_rows(self):
        return [self.rows[i] for i in self.all_iids() if i in self.checked]

    def hidden_checked(self) -> int:
        """How many selected items are currently hidden by the search."""
        visible = set(self.visible_top())
        return sum(1 for i in self.checked if (self.parent(i) or i) not in visible)

    def selected_row(self) -> dict | None:
        return self.rows.get(self.selected) if self.selected else None

    # ── protection ──
    def refresh_protection(self):
        """After the protected list changes: locks or unlocks items."""
        if not self.risk:
            return
        for iid, d in self.rows.items():
            if iid in self.groups or d.get("risk") is None:
                continue
            prot = self._is_protected(d)
            if prot and d["risk"] != "protected":
                d["risk_orig"], d["checkable_orig"] = d["risk"], d["checkable"]
                d["risk"], d["checkable"] = "protected", False
                self.checked.discard(iid)
            elif not prot and d["risk"] == "protected" and "risk_orig" in d:
                d["risk"], d["checkable"] = d.pop("risk_orig"), d.pop("checkable_orig", True)
            else:
                continue
            self.values[iid][0] = RISKS[d["risk"]][0]
        self.touch()

    # ── search and sorting ──
    def set_filter(self, text: str):
        text = (text or "").strip().lower()
        if text != self.filter_text:
            self.filter_text = text
            self.touch()

    def sort_by(self, col: int, desc=None):
        if not self.top:
            return
        sample = self.rows[self.top[0]]["keys"][col]
        if desc is None:
            desc = self._sort_desc.get(col, isinstance(sample, (int, float)))
            self._sort_desc[col] = not desc

        def ordered(items):
            try:
                return sorted(items, key=lambda i: self.rows[i]["keys"][col], reverse=desc)
            except TypeError:
                return sorted(items, key=lambda i: str(self.rows[i]["keys"][col]), reverse=desc)

        self.top[:] = ordered(self.top)
        for group in self.top:  # in grouped lists we also sort inside each group
            self.kids[group] = ordered(self.kids[group])
        self.touch()

    # ── selection ──
    def set_checked(self, iid, value: bool):
        r = self.rows.get(iid)
        if not r or not r["checkable"]:
            return
        (self.checked.add if value else self.checked.discard)(iid)
        self.checks_changed()

    def toggle(self, iids: list[str], value: bool | None = None):
        """A click on a box (value None = flip) or Space / the menu on highlighted rows."""
        iids = [i for i in iids if self.rows.get(i, {}).get("checkable")]
        if value is None:
            value = any(i not in self.checked for i in iids)
        for i in iids:
            self.set_checked(i, value)

    def select_by(self, risks=None, older_days=None) -> tuple[int, int]:
        """Selects visible items with the given risk or unused for older_days days (never red ones)."""
        visible = set(self.visible_top())
        cutoff = time.time() - older_days * 86400 if older_days else None
        n = size = 0
        for iid in list(self.all_iids()):
            d = self.rows[iid]
            ok = bool(d["checkable"]) and (self.parent(iid) or iid) in visible
            if ok and risks is not None:
                ok = d.get("risk") in risks
            if ok and cutoff is not None:
                ok = d.get("risk") != "careful" and bool(
                    d.get("never_used") or (d.get("last_used") and d["last_used"] < cutoff))
            self.set_checked(iid, ok)
            if ok:
                n, size = n + 1, size + (d.get("size") or 0)
        self.checks_changed()
        return n, size

    def check_all(self, value: bool):
        visible = set(self.visible_top())
        for iid in list(self.all_iids()):
            if not value or (self.parent(iid) or iid) in visible:  # “select all” only applies to what's visible
                self.set_checked(iid, value)
        self.checks_changed()

    def summary(self) -> dict:
        rows = [self.rows[i] for i in self.checked if i in self.rows]
        if not rows:
            return {"count": 0, "size": 0, "text": _("Nic nie zaznaczono")}
        size = sum(r.get("size") or 0 for r in rows)
        n, hidden = len(rows), self.hidden_checked()
        extra = _("  (w tym {hidden} ukrytych przez wyszukiwanie)").format(hidden=hidden) if hidden else ""
        return {"count": n, "size": size, "hidden": hidden,
                "text": _("Zaznaczono: {n} {word} — {size}{extra}").format(
                    n=n, word=plural(n, 'pozycja', 'pozycje', 'pozycji'), size=human(size), extra=extra)}

    # ── for the window ──
    def _row(self, iid) -> dict:
        d = self.rows[iid]
        out = {"id": iid, "label": self.labels[iid], "values": self.values[iid], "risk": d.get("risk"),
               "checkable": d["checkable"], "checked": iid in self.checked}
        if iid in self.groups:
            out["group"] = True
            out["open"] = iid in self.opened
            out["kids"] = [self._row(k) for k in self.kids[iid]]
        if iid in self.muted:
            out["muted"] = True
        if iid in self.stale:
            out["stale"] = True
        if d.get("tone"):  # a coloured state dot next to the first value (lists without the risk column)
            out["tone"] = d["tone"]
        return out

    def snapshot(self) -> dict:
        top = self.visible_top()
        empty = self.empty_text
        if not top and self.top and self.filter_text:
            empty = _("Nic nie pasuje do „{strip}”.").format(strip=self.filter_text)
        return {"columns": self.columns, "risk": self.risk, "selectAll": self.select_all and self.selectable,
                "selectable": self.selectable, "rows": [self._row(i) for i in top], "empty": empty,
                "summary": self.summary(), "filter": self.filter_text, "selected": self.selected, "note": self.note,
                "total": len(self.top)}
