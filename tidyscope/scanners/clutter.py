"""Empty folders and shortcuts that lead nowhere – they take no space, they are just in the way."""
from __future__ import annotations

import os
import stat
import time
from pathlib import Path

from ..config import HOME, PROGRAMDATA, ROAMING
from ..i18n import _
from ..models import CleanupItem, Mode, Risk
from ..safety import EMPTY, NO_TARGET, is_critical_path, looks_like_program_dir, should_skip
from ..utils.format import number
from ..utils.fs import is_link, is_link_path
from ..utils.shortcuts import broken_target
from ..utils.winapi import is_admin

EMPTY_MIN_AGE = 7  # days – a folder made this week is probably waiting for something
# Folders programs keep for themselves among your documents – their empty subfolders are meant to be there
KEPT_BY_PROGRAMS = {"my games", "saved games", "ebwebview", "user pinned"}
HIDDEN = stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM
SHARED = (PROGRAMDATA / "Microsoft" / "Windows" / "Start Menu", Path(os.environ.get("PUBLIC") or HOME.parent / "Public"))


def shortcut_places() -> list[Path]:
    return [ROAMING / "Microsoft" / "Windows" / "Start Menu", SHARED[0], SHARED[1] / "Desktop",
            ROAMING / "Microsoft" / "Internet Explorer" / "Quick Launch"]


def empty_folders(root: str, cancel, progress) -> tuple[list[str], list[str]]:
    """(the topmost folders with not a single file inside, the shortcuts met on the way). Folders of programs, git
    repositories, hidden ones, links and anything that can't be read count as “not empty”."""
    order, parent_of, full, links, looked = [], {}, set(), [], 0
    stack = [root]
    while stack:
        if cancel.is_set():
            return [], links
        cur = stack.pop()
        order.append(cur)
        try:
            with os.scandir(cur) as it:
                entries = list(it)
        except OSError:
            full.add(cur)
            continue
        if cur != root and looks_like_program_dir(cur, entries):
            full.add(cur)
            continue
        for e in entries:
            try:
                inside = e.is_dir(follow_symlinks=False) and not is_link(e) and not should_skip(cur, e.name) \
                    and not e.name.startswith(".") and e.name.lower() not in KEPT_BY_PROGRAMS and not e.stat(follow_symlinks=False).st_file_attributes & HIDDEN
            except OSError:
                inside = False
            if inside:
                parent_of[e.path] = cur
                stack.append(e.path)
            else:
                full.add(cur)
                if e.name.lower().endswith(".lnk"):
                    links.append(e.path)
        looked += len(entries)
        progress(_("Szukam pustych folderów: {count} elementów…  {cur}").format(count=number(looked), cur=cur))
    for folder in reversed(order):  # from the deepest: a folder with something in it fills everything above
        if folder in full and folder in parent_of:
            full.add(parent_of[folder])
    limit = time.time() - EMPTY_MIN_AGE * 86400
    out = []
    for folder in order[1:]:
        if folder in full or parent_of[folder] not in full and parent_of[folder] != root:
            continue
        try:
            fresh = os.stat(folder).st_mtime > limit
        except OSError:
            continue
        if not fresh and not is_critical_path(folder):
            out.append(folder)
    return sorted(out, key=str.lower), links


def _shortcuts(folders, cancel) -> list[str]:
    out = []
    for folder in folders:
        for base, dirs, files in os.walk(folder):
            if cancel.is_set():
                return out
            # the same menu often appears twice, under its name in the language of Windows (a link)
            dirs[:] = [d for d in dirs if d.lower() not in KEPT_BY_PROGRAMS and not is_link_path(os.path.join(base, d))]
            out += [os.path.join(base, f) for f in files if f.lower().endswith(".lnk")]
    return out


def scan_clutter(root: str, cancel, progress) -> dict:
    folders, links = empty_folders(root, cancel, progress)
    progress(_("Sprawdzam skróty…"))
    links += _shortcuts(shortcut_places(), cancel)
    out = {"folders": [], "shortcuts": []}
    for path in folders:
        out["folders"].append(CleanupItem(
            os.path.basename(path), [path], _("Pusty folder — nie ma w nim ani jednego pliku (także w podfolderach)."),
            _("Zniknie sam folder. Niektóre programy oczekują swoich pustych folderów, ale zwykle tworzą je od nowa. Tuż "
              "przed usunięciem sprawdzę jeszcze raz, czy nadal jest pusty."),
            _("Z Kosza (gdy włączona jest opcja „Usuwaj do Kosza”) — albo po prostu utwórz go ponownie."),
            risk=Risk.CHECK, mode=Mode.WHOLE, title=path, meta={"only_if": EMPTY}))
    unique = {os.path.normcase(os.path.realpath(p)): p for p in links}
    for path in sorted(unique.values(), key=str.lower):
        if cancel.is_set():
            break
        target = broken_target(path)
        if target is None:
            continue
        item = CleanupItem(
            os.path.splitext(os.path.basename(path))[0], [path], _("Skrót do czegoś, czego już nie ma: {target}").format(
                target=target),
            _("Zniknie sam skrót — i tak do niczego nie prowadzi. Jeśli program został tylko przeniesiony, utwórz nowy "
              "skrót."), _("Z Kosza (gdy włączona jest opcja „Usuwaj do Kosza”)."),
            risk=Risk.CHECK, mode=Mode.WHOLE, title=path, meta={"only_if": NO_TARGET, "target": target})
        if any(os.path.normcase(path).startswith(os.path.normcase(str(s)) + "\\") for s in SHARED) and not is_admin():
            item.meta["admin"] = True
        out["shortcuts"].append(item)
    return out
