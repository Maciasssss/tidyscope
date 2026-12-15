"""Reusable widgets: the checkbox list, tooltips, the folder picker."""
from __future__ import annotations

import os
import re
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

try:  # optional – only for the photo preview (it's bundled in TidyScope.exe)
    from PIL import Image, ImageOps, ImageTk
except Exception:  # noqa: BLE001
    Image = ImageOps = ImageTk = None

from ..config import APP_NAME, HOME, IMAGE_EXTS
from ..models import RISKS, RISK_TIP
from ..settings import SETTINGS
from ..utils.format import human, plural
from ..utils.fs import show_in_explorer
from ..i18n import _


class Tooltips:
    """Tooltips shown when hovering with the mouse."""

    def __init__(self, app):
        self.app = app
        self.tip = None
        self.after_id = None

    def attach(self, widget, text):
        widget.bind("<Enter>", lambda e: self.schedule(widget, text), add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")

    def schedule(self, widget, text, x=None, y=None):
        self.hide()
        # The timer is set and cancelled through THE SAME window (self.app). If `widget` set it and the main window
        # cancelled it, tkinter would leave a dead command in the widget and closing the program would end in an error.
        self.after_id = self.app.after(450, lambda: self.show(widget, text, x, y))

    def show(self, widget, text, x=None, y=None):
        self.after_id = None  # the timer has already fired
        self.hide()
        if not widget.winfo_exists():  # the element disappeared (e.g. the list was refreshed) before 450 ms passed
            return
        pal = self.app.pal
        tw = tk.Toplevel(widget)
        tw.wm_overrideredirect(True)
        tw.attributes("-topmost", True)
        tk.Label(tw, text=text, justify="left", wraplength=self.app.px(380), bg=pal["tip_bg"], fg=pal["tip_fg"],
                 relief="solid", bd=1, padx=self.app.px(8), pady=self.app.px(5)).pack()
        if x is None:
            x, y = widget.winfo_rootx() + self.app.px(8), widget.winfo_rooty() + widget.winfo_height() + self.app.px(4)
        tw.geometry(f"+{x}+{y}")
        self.tip = tw

    def hide(self, _event=None):
        if self.after_id:
            try:
                self.app.after_cancel(self.after_id)
            except tk.TclError:
                pass
            self.after_id = None
        if self.tip is not None:
            self.tip.destroy()
            self.tip = None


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


class CheckList(ttk.Frame):
    """A list with checkboxes, risk rating, a filter and a details panel.
    Click the first column to select; Space selects the highlighted rows."""

    def __init__(self, master, app, columns, select_all=True, empty="", details=None, risk=True, preview=False,
                 details_height=5, tech_columns=(), selectable=True):
        """tech_columns: indexes (in `columns`) of technical columns – shown only in the detailed view.
        selectable=False: a read-only list (no checkboxes and no selection summary), e.g. drivers."""
        super().__init__(master)
        self.app = app
        self.detailed = app.detailed
        self.risk = risk
        self.preview_on = preview and Image is not None
        self._preview_img = None
        self.details_fn = details
        self.rows: dict[str, dict] = {}
        self.top: list[str] = []
        self.checked: set[str] = set()
        self._sort_desc: dict[int, bool] = {}
        self._tip_col = None
        self._filter_text = None
        self.primary_action = None
        self.empty_text = empty
        app.checklists.append(self)
        if risk:
            columns = [columns[0], (_("Ryzyko"), 105, "w", RISK_TIP), *columns[1:]]

        fbar = ttk.Frame(self)
        fbar.pack(fill="x", pady=(0, app.px(4)))
        ttk.Label(fbar, text=_("Szukaj na liście:")).pack(side="left")
        self.filter_var = tk.StringVar()
        self.filter_entry = ttk.Entry(fbar, textvariable=self.filter_var, width=36)
        self.filter_entry.pack(side="left", padx=app.px(6))
        clear_btn = ttk.Button(fbar, text="×", width=3, command=lambda: self.filter_var.set(""))
        clear_btn.pack(side="left")
        app.tips.attach(self.filter_entry, _("Wpisz fragment nazwy, folderu albo opisu (skrót: Ctrl+F)."))
        app.tips.attach(clear_btn, _("Wyczyść wyszukiwanie"))
        self.filter_var.trace_add("write", lambda *_args: self.apply_filter())
        self.extra = ttk.Frame(fbar)  # room for the tab's extra controls
        self.extra.pack(side="right")

        box = ttk.Frame(self)
        box.pack(fill="both", expand=True)
        ids = [f"c{i}" for i in range(1, len(columns))]
        self.tree = ttk.Treeview(box, columns=ids, show="tree headings", selectmode="extended")
        self.col_tips = {}
        for i, (cid, spec) in enumerate(zip(["#0", *ids], columns)):
            title, width, anchor = spec[:3]
            if len(spec) > 3:
                self.col_tips[f"#{i}"] = spec[3]
            self.tree.heading(cid, text=title, anchor=anchor, command=lambda i=i: self.sort_by(i))
            self.tree.column(cid, width=app.px(width), minwidth=app.px(50), anchor=anchor, stretch=anchor == "w")
        shift = 1 if risk else 0  # the risk column was inserted after the first one
        self.tech_ids = {f"c{i + shift}" for i in tech_columns if i > 0}
        self.all_ids = ids
        vsb = ttk.Scrollbar(box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.empty_label = ttk.Label(box, text=empty, style="Empty.TLabel", justify="center", anchor="center")
        self._empty_shown = False

        drow = ttk.Frame(self)
        drow.pack(fill="x", pady=(app.px(6), 0))
        self.details = tk.Text(drow, height=details_height, wrap="word", relief="flat", borderwidth=0, cursor="arrow",
                               padx=app.px(10), pady=app.px(6), font="TkDefaultFont", takefocus=0)
        self.details.pack(side="left", fill="x", expand=True)
        self.preview_label = tk.Label(drow, bd=0) if self.preview_on else None
        if self.preview_label:
            self.preview_label.pack(side="right", padx=(app.px(6), 0))
        self.details.tag_configure("title", font=app.bold)
        self.details.tag_configure("label", font=app.bold)
        self._write_details([])

        bottom = ttk.Frame(self)
        bottom.pack(fill="x", pady=(app.px(6), 0))
        if select_all:
            mb = ttk.Menubutton(bottom, text=_("Zaznacz"))
            menu = tk.Menu(mb, tearoff=False)
            if risk:
                menu.add_command(label=_("Bezpieczne (zielone)"), command=lambda: self.select_by({"safe"}))
                menu.add_command(label=_("Bezpieczne i do sprawdzenia (zielone + żółte)"),
                                 command=lambda: self.select_by({"safe", "check"}))
                menu.add_separator()
                for days, txt in ((90, _("3 miesięcy")), (180, _("pół roku")), (365, _("roku"))):
                    menu.add_command(label=_("Nieużywane od ponad {txt} (bez czerwonych)").format(txt=txt),
                                     command=lambda d=days: self.select_by(older_days=d))
                menu.add_separator()
            menu.add_command(label=_("Wszystko, co widać na liście"), command=lambda: self.check_all(True))
            mb["menu"] = menu
            mb.pack(side="left")
            app.tips.attach(mb, _("Zaznacza za Ciebie według koloru ryzyka albo według tego, jak dawno coś było "
                                "używane. Czerwone pozycje zaznaczasz zawsze sam, klikając w kwadracik."))
        self.summary = tk.StringVar(value=_("Nic nie zaznaczono"))
        if selectable:
            ttk.Button(bottom, text=_("Odznacz wszystko"), command=lambda: self.check_all(False)).pack(
                side="left", padx=app.px(6))
            ttk.Label(bottom, textvariable=self.summary, font=app.bold).pack(side="left", padx=app.px(12))
        self.actions = ttk.Frame(bottom)
        self.actions.pack(side="right")

        self.menu = tk.Menu(self, tearoff=False)
        self.menu.add_command(label=_("Pokaż w Eksploratorze"), command=self._explore_selected)
        self.menu.add_command(label=_("Kopiuj ścieżkę"), command=self._copy_path)
        self.menu.add_separator()
        self.menu.add_command(label=_("Zaznacz podświetlone"), command=lambda: self._check_selected(True))
        self.menu.add_command(label=_("Odznacz podświetlone"), command=lambda: self._check_selected(False))
        self.menu.add_separator()
        self.menu.add_command(label=_("Chroń — nigdy nie usuwaj"), command=self._protect_selected)

        self.tree.bind("<Button-1>", self._on_click)
        self.tree.bind("<space>", self._on_space)
        self.tree.bind("<Double-1>", lambda e: self._explore_selected())
        self.tree.bind("<Button-3>", self._on_right_click)
        self.tree.bind("<Delete>", lambda e: self.primary_action() if self.primary_action else None)
        self.tree.bind("<<TreeviewSelect>>", self.show_details)
        self.tree.bind("<Motion>", self._on_motion)
        self.tree.bind("<Leave>", lambda e: self._hide_tip())
        self.apply_theme(app.pal)
        self.set_detailed(app.detailed)
        self._update_empty()

    # --- appearance ---
    def set_detailed(self, on: bool):
        """Simple view: only what you need to decide. Detailed view: also paths, versions, data sources."""
        self.detailed = on
        self.tree["displaycolumns"] = [c for c in self.all_ids if on or c not in self.tech_ids] or self.all_ids
        self.show_details()

    def apply_theme(self, pal):
        self.tree.tag_configure("group", font=self.app.bold, background=pal["group"])
        self.tree.tag_configure("muted", foreground=pal["muted"])
        self.details.configure(bg=pal["details"], fg=pal["fg"], insertbackground=pal["fg"],
                               selectbackground=pal["select"])
        self.details.tag_configure("muted", foreground=pal["muted"])
        if self.preview_label:
            self.preview_label.configure(bg=pal["details"])

    def set_empty(self, text):
        self.empty_text = text
        self.empty_label.configure(text=text)
        self._update_empty(force=True)

    def _update_empty(self, force=False):
        empty = not self.tree.get_children("")
        if empty and (force or not self._empty_shown):
            text = self.empty_text
            if self.top and self.filter_var.get().strip():
                text = _("Nic nie pasuje do „{strip}”.").format(strip=self.filter_var.get().strip())
            self.empty_label.configure(text=text)
            self.empty_label.place(relx=0.5, rely=0.42, anchor="center")
            self._empty_shown = True
        elif not empty and self._empty_shown:
            self.empty_label.place_forget()
            self._empty_shown = False

    # --- data ---
    def _is_protected(self, data) -> bool:
        if data.get("pkg"):
            return SETTINGS.is_protected_package(data["pkg"]["name"])
        return any(SETTINGS.is_protected_path(p) for p in (data.get("paths") or [])[:200])

    def _image(self, data, checked, tags=()):
        if "group" in tags:
            return ""
        state = ("on" if checked else "off") if data["checkable"] else "none"
        return self.app.row_images[(state, data.get("risk") if self.risk else None)]

    def add(self, label, values, data, parent="", checkable=True, tags=(), keys=None, open=False):
        """values and keys describe the tab's columns – the list adds the “Risk” column itself."""
        data = dict(data)
        data.setdefault("title", label)
        is_group = "group" in tags
        if self.risk and not is_group and self._is_protected(data):
            data["risk_orig"], data["checkable_orig"] = data.get("risk"), checkable
            data["risk"], checkable = "protected", False
        risk = None if is_group else data.get("risk")
        data["risk"] = risk
        data["checkable"] = checkable
        keys = keys if keys is not None else (label, *values)
        if self.risk:
            values = (RISKS[risk][0] if risk else "", *values)
            keys = (keys[0], RISKS[risk][2] if risk else 9, *keys[1:])
        data["keys"] = keys
        data["search"] = " ".join(str(v) for v in (label, *values)).lower()
        iid = self.tree.insert(parent, "end", text=" " + label, values=values, image=self._image(data, False, tags),
                               tags=tags, open=open)
        self.rows[iid] = data
        if parent:
            self.rows[parent]["search"] += " " + data["search"]
        else:
            self.top.append(iid)
            self._update_empty()
        return iid

    def set_text(self, iid, label, values=None):
        self.tree.item(iid, text=" " + label)
        if values is not None:
            if self.risk:
                values = (self.tree.item(iid, "values")[0], *values)
            self.tree.item(iid, values=values)

    def clear(self):
        for iid in self.top:
            if self.tree.exists(iid):
                self.tree.delete(iid)
        self.rows.clear()
        self.top.clear()
        self.checked.clear()
        self._write_details([])
        self._show_preview(None)
        self._update_empty(force=True)
        self.changed()

    def remove(self, iid):
        for child in self.tree.get_children(iid):
            self.remove(child)
        self.rows.pop(iid, None)
        self.checked.discard(iid)
        if iid in self.top:
            self.top.remove(iid)
        if self.tree.exists(iid):
            self.tree.delete(iid)

    def remove_missing(self):
        """Removes items that no longer exist on disk from the list."""
        for iid in list(self.all_iids()):
            r = self.rows.get(iid)
            if r and r.get("paths") and r.get("mode", "whole") == "whole" \
                    and not any(os.path.lexists(p) for p in r["paths"]):
                self.remove(iid)
        self._update_empty(force=True)
        self.changed()

    def all_iids(self):
        for iid in self.top:
            yield iid
            yield from self.tree.get_children(iid)

    def checked_rows(self):
        return [self.rows[i] for i in self.all_iids() if i in self.checked]

    def hidden_checked(self) -> int:
        """How many selected items are currently hidden by the search."""
        visible = set(self.tree.get_children(""))
        return sum(1 for i in self.checked if (self.tree.parent(i) or i) not in visible)

    def refresh_protection(self):
        """After the protected list changes: locks or unlocks items."""
        if not self.risk:
            return
        for iid, d in self.rows.items():
            if "group" in self.tree.item(iid, "tags") or d.get("risk") is None:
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
            vals = list(self.tree.item(iid, "values"))
            vals[0] = RISKS[d["risk"]][0]
            self.tree.item(iid, values=vals, image=self._image(d, iid in self.checked))
        self.changed()

    # --- filter and sorting ---
    def apply_filter(self, force=False):
        text = self.filter_var.get().strip().lower()
        if text == self._filter_text and not force:
            return
        self._filter_text = text
        idx = 0
        for iid in self.top:
            if not text or text in self.rows[iid]["search"]:
                self.tree.move(iid, "", idx)
                idx += 1
            else:
                self.tree.detach(iid)
        self._update_empty(force=True)
        self.changed()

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
            for n, child in enumerate(ordered(self.tree.get_children(group))):
                self.tree.move(child, group, n)
        self.apply_filter(force=True)

    # --- selection ---
    def set_checked(self, iid, value: bool):
        r = self.rows.get(iid)
        if not r or not r["checkable"]:
            return
        if value:
            self.checked.add(iid)
        else:
            self.checked.discard(iid)
        self.tree.item(iid, image=self._image(r, value))

    def select_by(self, risks=None, older_days=None):
        """Selects visible items with the given risk or unused for older_days days (never red ones)."""
        visible = set(self.tree.get_children(""))
        cutoff = time.time() - older_days * 86400 if older_days else None
        n = size = 0
        for iid in self.all_iids():
            d = self.rows[iid]
            ok = bool(d["checkable"]) and (self.tree.parent(iid) or iid) in visible
            if ok and risks is not None:
                ok = d.get("risk") in risks
            if ok and cutoff is not None:
                ok = d.get("risk") != "careful" and bool(
                    d.get("never_used") or (d.get("last_used") and d["last_used"] < cutoff))
            self.set_checked(iid, ok)
            if ok:
                n, size = n + 1, size + (d.get("size") or 0)
        self.changed()
        self.app.set_status(_("Zaznaczono {n} {word} ({size}). Przejrzyj listę, zanim usuniesz.").format(n=n, word=plural(n, 'pozycję', 'pozycje', 'pozycji'), size=human(size)) if n else _("Nic na liście nie pasuje do tego wyboru."))

    def check_all(self, value: bool):
        visible = set(self.tree.get_children(""))
        for iid in self.all_iids():
            top = self.tree.parent(iid) or iid
            if not value or top in visible:  # “select all” only applies to what's visible after filtering
                self.set_checked(iid, value)
        self.changed()

    def changed(self):
        rows = [self.rows[i] for i in self.checked if i in self.rows]
        if not rows:
            self.summary.set(_("Nic nie zaznaczono"))
            return
        size = sum(r.get("size") or 0 for r in rows)
        n = len(rows)
        visible = set(self.tree.get_children(""))
        hidden = sum(1 for i in self.checked if (self.tree.parent(i) or i) not in visible)
        extra = _("  (w tym {hidden} ukrytych przez wyszukiwanie)").format(hidden=hidden) if hidden else ""
        self.summary.set(_("Zaznaczono: {n} {word} — {size}{extra}").format(n=n, word=plural(n, 'pozycja', 'pozycje', 'pozycji'), size=human(size), extra=extra))

    # --- details ---
    def show_details(self, _event=None):
        sel = self.tree.selection()
        d = self.rows.get(sel[0]) if sel else None
        self._show_preview(d)
        if not d:
            self._write_details([])
            return
        self._write_details(self.details_fn(d, sel[0]) if self.details_fn else default_details(d))

    def _show_preview(self, d):
        """Photo thumbnail next to the details (when Pillow is available)."""
        if not self.preview_label:
            return
        img = None
        path = d["paths"][0] if d and d.get("paths") else None
        if path and os.path.splitext(path)[1].lower() in IMAGE_EXTS:
            try:
                h = max(self.details.winfo_height(), self.app.px(100))
                with Image.open(path) as im:
                    im.draft("RGB", (h * 2, h * 2))
                    im = ImageOps.exif_transpose(im).convert("RGB")
                    im.thumbnail((int(h * 1.7), h))
                    img = ImageTk.PhotoImage(im)
            except Exception:  # noqa: BLE001 – a damaged or unusual file: just no preview
                img = None
        self._preview_img = img
        self.preview_label.configure(image=img or "")

    def _write_details(self, lines):
        t = self.details
        t.configure(state="normal")
        t.delete("1.0", "end")
        if not lines:
            t.insert("end", _("Kliknij wiersz, żeby zobaczyć: co to jest, co się stanie po usunięciu i jak to przywrócić."),
                     "muted")
        for label, text, *kind in lines:
            if kind and kind[0] == TECH and not self.detailed:
                continue
            if label == "title":
                t.insert("end", text + "\n", "title")
            else:
                t.insert("end", f"{label}: ", "label")
                t.insert("end", f"{text}\n")
        t.configure(state="disabled")

    # --- events ---
    def _on_click(self, ev):
        """ONLY a click on the box (the image) selects. A click on the name only shows the details –
        otherwise just reading the description would add the item to the deletion."""
        if self.tree.identify_region(ev.x, ev.y) != "tree":
            return
        iid = self.tree.identify_row(ev.y)
        if not iid or "image" not in self.tree.identify_element(ev.x, ev.y):
            return
        if self.rows.get(iid, {}).get("checkable"):
            self.set_checked(iid, iid not in self.checked)
            self.changed()

    def _check_selected(self, value):
        for iid in self.tree.selection():
            self.set_checked(iid, value)
        self.changed()

    def _on_space(self, _ev):
        sel = [i for i in self.tree.selection() if self.rows.get(i, {}).get("checkable")]
        self._check_selected(any(i not in self.checked for i in sel))
        return "break"

    def _on_right_click(self, ev):
        iid = self.tree.identify_row(ev.y)
        if iid and iid not in self.tree.selection():
            self.tree.selection_set(iid)
        self.menu.tk_popup(ev.x_root, ev.y_root)

    def _on_motion(self, ev):
        if self.tree.identify_region(ev.x, ev.y) == "heading":
            col = self.tree.identify_column(ev.x)
            if col != self._tip_col:
                self._tip_col = col
                tip = self.col_tips.get(col)
                if tip:
                    self.app.tips.schedule(self.tree, tip, ev.x_root + self.app.px(12), ev.y_root + self.app.px(18))
                else:
                    self.app.tips.hide()
        elif self._tip_col is not None:
            self._hide_tip()

    def _hide_tip(self):
        self._tip_col = None
        self.app.tips.hide()

    def _selected_rows(self):
        return [self.rows[i] for i in self.tree.selection() if i in self.rows]

    def _selected_path(self):
        for r in self._selected_rows():
            if r.get("paths"):
                return r["paths"][0]
        return None

    def _explore_selected(self):
        path = self._selected_path()
        if path:
            show_in_explorer(path)

    def _copy_path(self):
        path = self._selected_path()
        if path:
            self.clipboard_clear()
            self.clipboard_append(path)

    def _protect_selected(self):
        self.app.protect_rows(self._selected_rows())


class FolderPicker(ttk.Frame):
    def __init__(self, master, app, key, initial):
        super().__init__(master)
        self.key = key
        ttk.Label(self, text=_("Folder:")).pack(side="left")
        self.var = tk.StringVar(value=SETTINGS.get(f"folder_{key}", str(initial)))
        ttk.Entry(self, textvariable=self.var, width=50).pack(side="left", padx=app.px(4), fill="x", expand=True)
        ttk.Button(self, text=_("Wybierz…"), command=self.pick).pack(side="left")

    def pick(self):
        d = filedialog.askdirectory(initialdir=self.var.get() or str(HOME), title=_("Wybierz folder do przeszukania"))
        if d:
            self.var.set(os.path.normpath(d))

    def get(self):
        p = self.var.get().strip().strip('"')
        if re.fullmatch(r"[A-Za-z]:", p):
            p += "\\"
        if not os.path.isdir(p):
            messagebox.showerror(APP_NAME, _("Taki folder nie istnieje:\n{p}").format(p=p))
            return None
        SETTINGS.set(f"folder_{self.key}", os.path.normpath(p))
        return os.path.normpath(p)
