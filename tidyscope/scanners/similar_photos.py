"""Similar photos (not just identical files): burst shots, resized copies, re-saved JPEGs.

Every photo gets a 64-bit “fingerprint” (dHash): we shrink it to 9×8 greyscale pixels and for every pair of
neighbouring pixels record whether the left one is brighter. Similar photos have similar fingerprints (they
differ by a few bits). For grouping, the fingerprint is split into 8 bytes: two fingerprints that differ by fewer
than 8 bits must share at least one byte, so we only compare photos that have the same byte.
"""
from __future__ import annotations

import importlib.util
import os
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from ..config import IMAGE_EXTS
from .walk import walk_files
from ..i18n import _

MIN_PHOTO_SIZE = 20 * 1024
MAX_DISTANCE = 6  # how many differing bits still count as “the same photo”


def dhash(path: str):
    """(fingerprint, pixel count) or None if the file isn't a readable image."""
    from PIL import Image, ImageOps  # Pillow – bundled with TidyScope.exe
    try:
        with Image.open(path) as im:
            pixels = im.width * im.height
            im.draft("L", (64, 64))  # JPEG: decode straight at a low resolution (much faster)
            small = ImageOps.exif_transpose(im).convert("L").resize((9, 8), Image.BILINEAR)
            px = list(small.tobytes())  # mode "L": one byte per pixel, row by row (getdata() is deprecated)
    except Exception:  # noqa: BLE001 – a damaged or unusual file
        return None
    bits = 0
    for row in range(8):
        for col in range(8):
            bits = (bits << 1) | (px[row * 9 + col] > px[row * 9 + col + 1])
    return bits, pixels


def group_similar(hashes: list[int], max_distance: int = MAX_DISTANCE) -> list[list[int]]:
    """Indexes of similar fingerprints collected into groups (at least 2 per group)."""
    parent = list(range(len(hashes)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    buckets = defaultdict(list)
    for i, h in enumerate(hashes):
        for band in range(8):
            buckets[(band, (h >> (band * 8)) & 0xFF)].append(i)
    for members in buckets.values():
        if len(members) > 400:  # a very common byte (e.g. a plain background) – another byte will catch the neighbours anyway
            continue
        for a in range(len(members)):
            for b in range(a + 1, len(members)):
                i, j = members[a], members[b]
                if (hashes[i] ^ hashes[j]).bit_count() <= max_distance:
                    parent[find(i)] = find(j)
    groups = defaultdict(list)
    for i in range(len(hashes)):
        groups[find(i)].append(i)
    return [g for g in groups.values() if len(g) > 1]


def find_similar_photos(root: str, skip_system: bool, cancel, progress):
    """[(total size, [(path, modified time, size, pixels)…])] – largest groups first."""
    if importlib.util.find_spec("PIL") is None:
        raise RuntimeError(_("Do szukania podobnych zdjęć potrzebna jest biblioteka Pillow "
                           "(jest dołączona do TidyScope.exe; w Pythonie: pip install pillow)."))
    photos = [(path, st.st_mtime, st.st_size) for path, st in walk_files(root, skip_system, cancel, progress,
                                                                          _("Szukam zdjęć"))
              if os.path.splitext(path)[1].lower() in IMAGE_EXTS and st.st_size >= MIN_PHOTO_SIZE]
    done = [0]

    def compute(photo):
        if cancel.is_set():
            return None
        done[0] += 1
        if done[0] % 25 == 0:
            progress(_("Porównuję wygląd zdjęć: {value}/{count}").format(value=done[0], count=len(photos)))
        return dhash(photo[0])

    with ThreadPoolExecutor(max_workers=6) as pool:
        hashed = [(photo, h) for photo, h in zip(photos, pool.map(compute, photos)) if h]
    # plain images (e.g. black frames) have an almost empty fingerprint – they would match each other for no reason
    hashed = [(photo, h) for photo, h in hashed if 4 <= h[0].bit_count() <= 60]
    groups = []
    for members in group_similar([h[0] for _p, h in hashed]):
        files = [(*hashed[i][0], hashed[i][1][1]) for i in members]
        groups.append((sum(f[2] for f in files), files))
    return sorted(groups, key=lambda g: -g[0])
