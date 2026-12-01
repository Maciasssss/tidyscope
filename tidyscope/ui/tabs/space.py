"""The “Where's the space” tab."""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import messagebox, ttk

from ...config import APP_NAME
from ...safety import can_delete_manually
from ...scanners.space import describe_path, scan_sizes
from ...ui.tabs.base import ScanTab
from ...ui.theme import make_bar_images
from ...ui.widgets import FolderPicker
from ...utils.format import human, number
from ...utils.fs import is_cloud_only, is_link, show_in_explorer
from ...i18n import _


class SpaceTab(ScanTab):
    task_title = _("Liczę rozmiary folderów…")
    def __init__(self, nb, app):
        super().__init__(nb, app,
                         _("Które foldery zajmują najwięcej miejsca — jak w WizTree, ale z wyjaśnieniami. Rozwijaj foldery "
                         "strzałką; pasek pokazuje, jaką część folderu wyżej zajmuje dany element. Przy znanych folderach "
                         "piszę, co to jest i jak bezpiecznie odzyskać z nich miejsce. Cały dysk liczy się ok. pół minuty."))
        bar = self.bar()
        self.picker = FolderPicker(bar, app, "space", os.environ.get("SystemDrive", "C:") + "\\")
        self.picker.pack(side="left", fill="x", expand=True)
        ttk.Button(bar, text=_("Policz"), style="Accent.TButton", command=self.refresh).pack(side="left", padx=app.px(8))
        box = ttk.Frame(self)
        box.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(box, columns=("size", "share", "files", "info"), show="tree headings",
                                 selectmode="browse")
        for cid, title, width, anchor in (("#0", _("Folder / plik"), 440, "w"), ("size", _("Rozmiar"), 100, "e"),
                                          ("share", _("Udział"), 75, "e"), ("files", _("Plików"), 95, "e"),
                                          ("info", _("Co to jest"), 500, "w")):
            self.tree.heading(cid, text=title, anchor=anchor)
            self.tree.column(cid, width=app.px(width), minwidth=app.px(50), anchor=anchor, stretch=anchor == "w")
        vsb = ttk.Scrollbar(box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.empty_label = ttk.Label(box, text=_("Kliknij „Policz”, żeby zobaczyć, co zajmuje miejsce na dysku."),
                                     style="Empty.TLabel", justify="center")
        self.empty_label.place(relx=0.5, rely=0.42, anchor="center")
        self.details = tk.Text(self, height=4, wrap="word", relief="flat", borderwidth=0, cursor="arrow",
                               padx=app.px(10), pady=app.px(6), font="TkDefaultFont", takefocus=0)
        self.details.pack(fill="x", pady=(app.px(6), 0))
        self.details.tag_configure("title", font=app.bold)
        self.details.tag_configure("label", font=app.bold)
        bottom = ttk.Frame(self)
        bottom.pack(fill="x", pady=(app.px(6), 0))
        ttk.Button(bottom, text=_("Pokaż w Eksploratorze"), command=self.explore).pack(side="left")
        self.delete_btn = ttk.Button(bottom, text=_("Usuń do Kosza…"), command=self.delete_selected)
        self.delete_btn.pack(side="right")
        app.tips.attach(self.delete_btn, _("Ręcznie da się usuwać tylko rzeczy z Twojego folderu użytkownika. "
                                         "Program zawsze zapyta o potwierdzenie."))
        self.tree.bind("<<TreeviewOpen>>", self.on_open)
        self.tree.bind("<<TreeviewSelect>>", self.show_info)
        self.tree.bind("<Double-1>", lambda e: self.explore())
        self.tree.bind("<Delete>", lambda e: self.delete_selected())
        self.result = None
        self.items: dict[str, dict] = {}
        self.bars = make_bar_images(app.px(60), app.px(11))
        self.apply_theme(app.pal)
        self._write([])

    def apply_theme(self, pal):
        self.details.configure(bg=pal["details"], fg=pal["fg"], selectbackground=pal["select"])
        self.details.tag_configure("muted", foreground=pal["muted"])

    def _write(self, lines):
        t = self.details
        t.configure(state="normal")
        t.delete("1.0", "end")
        if not lines:
            t.insert("end", _("Kliknij folder albo plik, żeby zobaczyć, co to jest i czy można go usunąć."), "muted")
        for label, text in lines:
            if label == "title":
                t.insert("end", text + "\n", "title")
            else:
                t.insert("end", f"{label}: ", "label")
                t.insert("end", text + "\n")
        t.configure(state="disabled")

    def _clear(self):
        self.tree.delete(*self.tree.get_children(""))
        self.items.clear()
        self._write([])

    def scan_params(self):
        root = self.picker.get()
        return root and {"root": root}

    def before_scan(self):  # this tab has a tree instead of a checkbox list
        self._clear()
        self.empty_label.configure(text=_("Liczę… cały dysk to zwykle ok. pół minuty."))
        self.empty_label.place(relx=0.5, rely=0.42, anchor="center")

    def scan(self, p, cancel, progress):
        return scan_sizes(p["root"], cancel, progress)

    def show(self, result):
        self.scanned = True
        self.result = result
        self._clear()
        root = result["root"]
        size, files = result["sizes"].get(root, [0, 0])
        iid = self._insert("", root, size, files, True, size, label=root)
        self.tree.item(iid, open=True)
        self._populate(iid)
        self.empty_label.place_forget()
        self.tree.selection_set(iid)
        self.tree.focus(iid)
        self.app.set_status(_("Policzono {root}: {size} w {files} plikach.").format(root=root, size=human(size), files=number(files)))

    def _insert(self, parent, path, size, files, is_dir, parent_size, label=None):
        share = size / parent_size if parent_size else 0
        info, hint = describe_path(path)
        name = label or os.path.basename(path.rstrip("\\")) or path
        iid = self.tree.insert(parent, "end", text=" " + name, image=self.bars[min(20, round(share * 20))],
                               values=(human(size), f"{share * 100:.0f}%" if share >= 0.005 else "<1%",
                                       number(files) if is_dir else "", info))
        self.items[iid] = {"path": path, "size": size, "files": files, "dir": is_dir, "loaded": False,
                           "share": share, "info": info, "hint": hint}
        if is_dir and (self.result["children"].get(path) or files):
            self.tree.insert(iid, "end", text=" …")  # placeholder row so the expand arrow is shown
        return iid

    def _populate(self, iid):
        item = self.items[iid]
        item["loaded"] = True
        self.tree.delete(*self.tree.get_children(iid))
        sizes, children = self.result["sizes"], self.result["children"]
        entries = [(sizes.get(d, [0, 0])[0], d, True, sizes.get(d, [0, 0])[1]) for d in children.get(item["path"], [])]
        files = []
        try:
            with os.scandir(item["path"]) as it:
                for e in it:
                    try:
                        if not is_link(e) and not e.is_dir(follow_symlinks=False):
                            st = e.stat(follow_symlinks=False)
                            files.append((0 if is_cloud_only(st) else st.st_size, e.path, False, 0))
                    except OSError:
                        pass
        except OSError:
            pass
        files.sort(reverse=True)
        shown, rest = files[:60], files[60:]
        for size, path, is_dir, count in sorted(entries + shown, key=lambda x: -x[0]):
            self._insert(iid, path, size, count, is_dir, item["size"])
        if rest:
            self.tree.insert(iid, "end", text=_("   … i jeszcze {count} mniejszych plików").format(count=len(rest)),
                             values=(human(sum(x[0] for x in rest)), "", "", ""))

    def on_open(self, _event=None):
        iid = self.tree.focus()
        item = self.items.get(iid)
        if item and item["dir"] and not item["loaded"]:
            self._populate(iid)

    def _selected(self):
        sel = self.tree.selection()
        return (sel[0], self.items.get(sel[0])) if sel else (None, None)

    def show_info(self, _event=None):
        _iid, item = self._selected()
        if not item:
            self._write([])
            return
        ok, reason = can_delete_manually(item["path"])
        size_txt = _("{size} ({value:.0f}% folderu wyżej)").format(size=human(item['size']), value=item['share'] * 100)
        if item["dir"]:
            size_txt += _(", plików: {files}").format(files=number(item["files"]))
        lines = [("title", item["path"]), (_("Rozmiar"), size_txt)]
        if item["info"]:
            lines.append((_("Co to jest"), item["info"]))
        if item["hint"]:
            lines.append((_("Co możesz zrobić"), item["hint"]))
        lines.append((_("Usuwanie"), _("Możesz przenieść to do Kosza przyciskiem „Usuń do Kosza…”.") if ok else reason))
        self._write(lines)
        self.delete_btn.state(["!disabled"] if ok else ["disabled"])

    def explore(self):
        _iid, item = self._selected()
        if item:
            show_in_explorer(item["path"])

    def delete_selected(self):
        iid, item = self._selected()
        if not item:
            return
        ok, reason = can_delete_manually(item["path"])
        if not ok:
            messagebox.showinfo(APP_NAME, reason)
            return
        risky = "\\appdata\\" in os.path.normcase(item["path"]) or item["info"]
        row = {"paths": [item["path"]], "size": item["size"], "title": item["path"], "mode": "whole",
               "risk": "careful" if risky else "check"}
        self.app.delete_rows([row], after=lambda _res: self.after_delete(iid))

    def after_delete(self, iid):
        item = self.items.get(iid)
        if not item or os.path.lexists(item["path"]):
            return
        parent = self.tree.parent(iid)
        self.tree.delete(iid)
        self.items.pop(iid, None)
        while parent:  # subtract the size from every folder above
            up = self.items.get(parent)
            if up:
                up["size"] = max(0, up["size"] - item["size"])
                self.tree.set(parent, "size", human(up["size"]))
            parent = self.tree.parent(parent)
