"""Walking through files while skipping system and program folders."""
from __future__ import annotations

import os
import threading

from ..safety import looks_like_program_dir, should_skip
from ..utils.fs import is_cloud_only, is_link
from ..i18n import _
from ..utils.format import number


def walk_files(root: str, skip_system: bool, cancel: threading.Event, progress, label: str):
    """Yields (path, stat) for every file under root. Skips shortcuts/junctions and online-only files.
    With skip_system it also skips system folders, program data, git repositories and installed programs."""
    stack, count = [root], 0
    while stack:
        if cancel.is_set():
            return
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                entries = list(it)
        except OSError:
            continue
        if skip_system and cur != root and looks_like_program_dir(cur, entries):
            continue
        for e in entries:
            try:
                if is_link(e):
                    continue
                if e.is_dir(follow_symlinks=False):
                    if not (skip_system and should_skip(cur, e.name)):
                        stack.append(e.path)
                elif e.is_file(follow_symlinks=False):
                    st = e.stat(follow_symlinks=False)
                    if not is_cloud_only(st):
                        count += 1
                        yield e.path, st
            except OSError:
                continue
        progress(_("{label}: {count} plików…  {cur}").format(label=label, count=number(count), cur=cur))
