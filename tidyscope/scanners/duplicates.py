"""Duplicate files and replacing copies with links."""
from __future__ import annotations

import os
import re
from pathlib import Path

from ..config import PARTIAL
from ..history import DELETION_LOG, DeletionLog
from ..safety import risky_location
from ..scanners.walk import walk_files
from ..utils.fs import file_hash
from ..i18n import _


def drop_hardlinks(files):
    """Hard links are the same file under two names – deleting one gains nothing."""
    seen, out = set(), []
    for path, mtime in files:
        try:
            st = os.stat(path)
        except OSError:
            continue
        key = (st.st_dev, st.st_ino)
        if st.st_ino and key in seen:
            continue
        seen.add(key)
        out.append((path, mtime))
    return out


def find_duplicates(root: str, min_size: int, skip_system: bool, cancel, progress):
    by_size: dict[int, list] = {}
    for path, st in walk_files(root, skip_system, cancel, progress, _("Przeglądam")):
        if st.st_size >= min_size:
            by_size.setdefault(st.st_size, []).append((path, st.st_mtime))
    candidates = sorted(((s, f) for s, f in by_size.items() if len(f) > 1), key=lambda x: -x[0])
    total, done, groups = sum(len(f) for _key, f in candidates), 0, []
    for size, files in candidates:
        if cancel.is_set():
            break
        progress(_("Porównuję zawartość plików: {done}/{total}").format(done=done, total=total))
        done += len(files)
        files = drop_hardlinks(files)
        if len(files) < 2:
            continue
        buckets: dict[bytes, list] = {}
        for path, mtime in files:
            h = file_hash(path, partial=True)
            if h is not None:
                buckets.setdefault(h, []).append((path, mtime))
        for same in buckets.values():
            if len(same) < 2:
                continue
            if size <= 2 * PARTIAL:  # the whole file has already been compared
                groups.append((size, same))
                continue
            full: dict[bytes, list] = {}
            for path, mtime in same:
                progress(_("Porównuję zawartość plików: {done}/{total} — {basename}").format(done=done, total=total, basename=os.path.basename(path)))
                h = file_hash(path, cancel=cancel)
                if h is not None:
                    full.setdefault(h, []).append((path, mtime))
            groups.extend((size, g) for g in full.values() if len(g) > 1)
    groups.sort(key=lambda g: g[0] * (len(g[1]) - 1), reverse=True)
    return groups


COPY_NAME = re.compile(r"(\s[-—–]\s?kopia|\bkopia\b|\bcopy\b|\(\d+\)\s*$|^copy of\s|^kopia\s)", re.I)


GOOD_FOLDERS = ("pictures", "obrazy", "documents", "dokumenty", "music", "muzyka", "videos", "wideo", "onedrive")


POOR_FOLDERS = ("downloads", "pobrane", "temp", "tmp", "kopia", "backup", "kopie")


def is_copy_name(path: str) -> bool:
    return bool(COPY_NAME.search(os.path.splitext(os.path.basename(path))[0]))


def folder_rank(path: str) -> int:
    """0 = a folder where originals usually live (Pictures, Documents…), 2 = Downloads/Temp, 1 = everything else.
    The nearest known folder above the file decides (Downloads\\Pictures\\x.jpg counts as “Pictures”)."""
    for part in reversed(Path(path).parts[:-1]):
        p = part.lower()
        if p in POOR_FOLDERS:
            return 2
        if p in GOOD_FOLDERS:
            return 0
    return 1


def keep_order_key(path: str, mtime: float, mode: str = "original"):
    """Order of “which file to keep” – the first after sorting stays, the rest can be deleted.
    original: a name without “copy/(1)/Copy of”, then the folder (Pictures > others > Downloads), then the oldest."""
    copy, rank, name_len = is_copy_name(path), folder_rank(path), len(os.path.basename(path))
    if mode == "newest":
        return (-round(mtime), copy, name_len, path.lower())
    if mode == "oldest":
        return (round(mtime), copy, name_len, path.lower())
    return (copy, rank, round(mtime), name_len, path.lower())


def replace_with_hardlinks(pairs, cancel, progress, log: DeletionLog = DELETION_LOG):
    """pairs: [(copy, original, size)]. The copy is replaced with a hard link to the original:
    both files stay where they are, but take up space only once."""
    done, errors = [], []
    for i, (copy, orig, size) in enumerate(pairs):
        if cancel.is_set():
            break
        progress(_("Zamieniam na dowiązania: {value}/{count}  {copy}").format(value=i + 1, count=len(pairs), copy=copy))
        try:
            if os.path.splitdrive(copy)[0].lower() != os.path.splitdrive(orig)[0].lower():
                errors.append(_("{basename}: leży na innym dysku niż oryginał").format(basename=os.path.basename(copy)))
                continue
            if any(part.lower().startswith("onedrive") for part in (*Path(copy).parts, *Path(orig).parts)):
                errors.append(_("{basename}: OneDrive nie obsługuje dowiązań — pominięto").format(basename=os.path.basename(copy)))
                continue
            if risky_location(copy) or risky_location(orig):
                errors.append(_("{basename}: plik programu albo systemu — nie łączę go z innymi").format(basename=os.path.basename(copy)))
                continue
            st_c, st_o = os.stat(copy), os.stat(orig)
            if st_c.st_ino and (st_c.st_dev, st_c.st_ino) == (st_o.st_dev, st_o.st_ino):
                continue  # already a link
            if st_c.st_size != st_o.st_size or file_hash(copy) != file_hash(orig):
                errors.append(_("{basename}: plik zmienił się od czasu szukania").format(basename=os.path.basename(copy)))
                continue
            tmp = copy + ".tidyscope-link"
            os.link(orig, tmp)
            try:
                os.replace(tmp, copy)
            except OSError:
                os.remove(tmp)
                raise
            done.append((copy, size))
        except OSError as exc:
            errors.append(f"{os.path.basename(copy)}: {exc}")
    log.record(DeletionLog.DOWIAZANIE, done)
    return done, errors
