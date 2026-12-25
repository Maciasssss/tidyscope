"""The “Where's the space” tab – a folder tree with sizes, loaded as the user opens folders."""
from __future__ import annotations

import os

from ...i18n import _
from ...safety import can_delete_manually
from ...scanners.space import describe_path, scan_sizes
from ...settings import SETTINGS
from ...utils.format import human, number
from ...utils.fs import is_cloud_only, is_link, show_in_explorer
from .base import ScanTab, action, control


LIST, MAP = "list", "map"
MAP_TILES, MAP_INNER = 40, 14  # rectangles on the map, and inside each of them – more would be too small to see


class SpaceTab(ScanTab):
    key, icon = "space", "space"
    title = _("Gdzie jest miejsce")
    intro = _("Które foldery zajmują najwięcej miejsca — jak w WizTree, ale z wyjaśnieniami. Rozwijaj foldery "
              "strzałką; pasek pokazuje, jaką część folderu wyżej zajmuje dany element. Przy znanych folderach "
              "piszę, co to jest i jak bezpiecznie odzyskać z nich miejsce. Widok „Mapa” rysuje to samo jako prostokąty: im "
              "większy, tym więcej zajmuje. Cały dysk liczy się ok. pół minuty, a w trybie administratora kilka–kilkanaście "
              "sekund (czytam wtedy spis plików wprost z dysku).")
    task_title = _("Liczę rozmiary folderów…")
    primary_action = "delete"

    def __init__(self, app):
        super().__init__(app)
        self.init_folder("space", os.environ.get("SystemDrive", "C:") + "\\")
        self.values["view"] = SETTINGS.get("space_view", LIST)
        self.result = None
        self.items: dict[str, dict] = {}
        self.root_id = None
        self.map_id = None  # the folder drawn on the map
        self.selected = None
        self.empty = _("Kliknij „Policz”, żeby zobaczyć, co zajmuje miejsce na dysku.")
        self._next = 0

    @property
    def kind(self):
        return "map" if self.values["view"] == MAP and self.root_id else "tree"

    def controls(self):
        return [self.folder_control("space"), control("button", "refresh", text=_("Policz"), primary=True),
                control("segments", "view", value=self.values["view"],
                        options=[{"value": LIST, "label": _("Lista")}, {"value": MAP, "label": _("Mapa")}])]

    def on_set(self, cid, value):
        if cid == "view":
            SETTINGS.set("space_view", value)

    def actions(self):
        return [action("explore_selected", _("Pokaż w Eksploratorze")),
                action("delete", _("Usuń do Kosza…"), primary=True,
                       tip=_("Ręcznie da się usuwać tylko rzeczy z Twojego folderu użytkownika. "
                             "Program zawsze zapyta o potwierdzenie."))]

    def signature(self):
        return self.version, self.app.detailed

    def extra_view(self):
        if self.kind == "map":
            return {"map": self._map(), "selected": self.items.get(self.selected or "", {}).get("path")}
        return {"columns": [{"title": _("Folder / plik"), "align": "w", "width": 440},
                            {"title": _("Rozmiar"), "align": "e", "width": 100},
                            {"title": _("Udział"), "align": "e", "width": 75},
                            {"title": _("Plików"), "align": "e", "width": 95},
                            {"title": _("Co to jest"), "align": "w", "width": 500}],
                "root": self._node(self.root_id) if self.root_id else None, "empty": self.empty,
                "selected": self.selected}

    def _node(self, iid) -> dict:
        it = self.items[iid]
        out = {"id": iid, "label": it["label"], "size": human(it["size"]),
               "share": it["share"], "shareText": f"{it['share'] * 100:.0f}%" if it["share"] >= 0.005 else "<1%",
               "files": number(it["files"]) if it["dir"] else "", "info": it["info"], "dir": it["dir"],
               "expandable": it["expandable"], "open": it["open"]}
        if it["loaded"]:
            out["kids"] = [self._node(k) for k in it["kids"]]
            if it.get("rest"):
                out["rest"] = it["rest"]
        return out

    # ── the map ──
    def _map(self) -> dict:
        """The folder on the map: its biggest parts, and inside each folder its own biggest parts."""
        iid = self.map_id if self.map_id in self.items else self.root_id
        item = self.items[iid]
        if not item["loaded"]:
            self._populate(iid)
        crumbs, up = [], iid
        while up:
            crumbs.insert(0, {"id": up, "label": self.items[up]["label"]})
            up = self.items[up]["parent"]
        kids = sorted((k for k in item["kids"] if self.items[k]["size"] > 0), key=lambda k: -self.items[k]["size"])
        tiles = [self._tile(k) for k in kids[:MAP_TILES]]
        rest = item["size"] - sum(t["bytes"] for t in tiles)
        return {"id": iid, "crumbs": crumbs, "size": human(item["size"]), "bytes": item["size"], "tiles": tiles,
                "rest": {"label": _("pozostałe, mniejsze"), "bytes": rest, "size": human(rest)} if rest > 0 else None}

    def _tile(self, iid) -> dict:
        it, sizes = self.items[iid], self.result["sizes"]
        subs = sorted(((sizes.get(d, [0])[0], d) for d in self.result["children"].get(it["path"], [])), reverse=True)
        # a smaller folder isn't in self.items yet: its id says where to look for it (see _resolve)
        kids = [{"id": f"{iid}|{d}", "label": os.path.basename(d), "bytes": size, "size": human(size), "path": d,
                 "dir": True} for size, d in subs[:MAP_INNER] if size > 0]
        return {"id": iid, "label": it["label"], "bytes": it["size"], "size": human(it["size"]), "path": it["path"],
                "dir": it["dir"], "expandable": it["expandable"], "info": it["info"], "kids": kids}

    def _resolve(self, iid: str) -> str | None:
        """The id of an item; a folder drawn inside another one on the map is loaded now ("parent's id|path")."""
        if iid in self.items:
            return iid
        parent, _sep, path = (iid or "").partition("|")
        if parent not in self.items or path not in self.result["children"].get(self.items[parent]["path"], ()):
            return None
        if not self.items[parent]["loaded"]:
            self._populate(parent)
        return next((k for k in self.items[parent]["kids"] if self.items[k]["path"] == path), None)

    # ── scanning ──
    def scan_params(self):
        root = self.folder_value("space")
        return root and {"root": root}

    def before_scan(self):
        self.items.clear()
        self.root_id = self.map_id = self.selected = None
        self.show_empty(_("Liczę… cały dysk to zwykle ok. pół minuty."))

    def show_empty(self, text):
        self.empty = text
        self.touch()

    def scan(self, p, cancel, progress):
        return scan_sizes(p["root"], cancel, progress)

    def show(self, result):
        self.scanned = True
        self.result = result
        self.items.clear()
        root = result["root"]
        size, files = result["sizes"].get(root, [0, 0])
        self.root_id = self._insert(root, size, files, True, size, label=root)
        self.items[self.root_id]["open"] = True
        self.map_id = self.root_id
        self._populate(self.root_id)
        self.selected = self.root_id
        self.touch()
        self.app.set_status(_("Policzono {root}: {size} w {files} plikach.").format(root=root, size=human(size),
                                                                                  files=number(files)) +
                            (" " + _("Odczytano wprost ze spisu plików dysku; plik widoczny w kilku miejscach liczę raz.")
                             if result.get("fast") else ""))

    def _insert(self, path, size, files, is_dir, parent_size, label=None):
        share = size / parent_size if parent_size else 0
        info, hint = describe_path(path)
        self._next += 1
        iid = f"s{self._next}"
        self.items[iid] = {"path": path, "size": size, "files": files, "dir": is_dir, "loaded": False, "kids": [],
                           "share": share, "info": info, "hint": hint, "open": False, "parent": None,
                           "label": label or os.path.basename(path.rstrip("\\")) or path,
                           "expandable": bool(is_dir and (self.result["children"].get(path) or files))}
        return iid

    def _populate(self, iid):
        item = self.items[iid]
        item["loaded"] = True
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
            kid = self._insert(path, size, count, is_dir, item["size"])
            self.items[kid]["parent"] = iid
            item["kids"].append(kid)
        if rest:
            item["rest"] = {"label": _("   … i jeszcze {count} mniejszych plików").format(count=len(rest)),
                            "size": human(sum(x[0] for x in rest))}

    # ── window actions ──
    def handle(self, name, data):
        if name == "map_go":  # step into a folder on the map, or back up
            iid = self._resolve(data["id"])
            if iid and self.items[iid]["dir"]:
                self.map_id = self.selected = iid
                self.touch()
            return
        if name == "open":
            item = self.items.get(data["id"])
            if item:
                item["open"] = bool(data.get("value"))
                if item["open"] and item["dir"] and not item["loaded"]:
                    self._populate(data["id"])
                self.touch()
            return
        super().handle(name, data)

    def details(self, iid):
        iid = self._resolve(iid)
        item = self.items.get(iid)
        if not item:
            return {"lines": []}
        self.selected = iid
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
        return {"lines": [{"label": a, "text": b} for a, b in lines], "path": item["path"], "deletable": ok}

    def do_explore_selected(self):
        item = self.items.get(self.selected or "")
        if item:
            show_in_explorer(item["path"])

    def do_delete(self):
        iid = self.selected
        item = self.items.get(iid or "")
        if not item:
            return
        ok, reason = can_delete_manually(item["path"])
        if not ok:
            self.app.bridge.inform(reason)
            return
        risky = "\\appdata\\" in os.path.normcase(item["path"]) or item["info"]
        row = {"paths": [item["path"]], "size": item["size"], "title": item["path"], "mode": "whole",
               "risk": "careful" if risky else "check"}
        self.app.delete_rows([row], after=lambda _res: self.after_delete(iid))

    def after_delete(self, iid):
        item = self.items.get(iid)
        if not item or os.path.lexists(item["path"]):
            return
        parent = item["parent"]
        if parent:
            self.items[parent]["kids"].remove(iid)
            siblings = self.result["children"].get(self.items[parent]["path"], [])
            if item["path"] in siblings:
                siblings.remove(item["path"])
        if self.map_id == iid:
            self.map_id = parent
        self.items.pop(iid, None)
        self.selected = parent
        while parent:  # subtract the size from every folder above
            up = self.items[parent]
            up["size"] = max(0, up["size"] - item["size"])
            self.result["sizes"].get(up["path"], [0])[0] = up["size"]
            parent = up["parent"]
        self.touch()
