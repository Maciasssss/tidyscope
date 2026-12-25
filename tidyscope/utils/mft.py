r"""Reads the list of all files straight from an NTFS drive (its “Master File Table”) – the way WizTree does it.

Asking Windows about every folder separately takes half a minute on a big drive; the table is one long file, so
reading it is several times faster. It needs administrator rights, because the drive is opened as raw data – and it
is opened FOR READING ONLY, so nothing on it can change. Anything unexpected raises MftError and the caller simply
goes back to the usual way.

A record (usually 1 KB) describes one file or folder with a list of attributes: 0x10 dates and flags, 0x30 its name
and the folder it is in, 0x80 its contents (we only need the length), 0xC0 a link's target. A file with many
attributes continues in further records that point back to the first one (“base”).
"""
from __future__ import annotations

import re
import struct
from array import array
from dataclasses import dataclass, field

ROOT = 5                  # the record of the drive's root folder
FIRST_NORMAL = 16         # records below are NTFS' own files ($MFT, $LogFile…)
LINK_TAGS = {0xA000000C, 0xA0000003}  # symbolic link, junction – not entered, not counted
REPARSE = 0x400
# OneDrive “online-only” files. Not the same as config.CLOUD_ONLY_ATTRS: on the disk itself 0x40000 means “has extended
# attributes” (most Windows and Xbox files), only folder listings use it for “not downloaded”.
ONLINE_ONLY = 0x1000 | 0x400000
CHUNK = 4 << 20
END = 0xFFFFFFFF

_HEAD = "<I16xHHIIQ"   # magic, first attribute, flags, used, allocated, base record
_ATTR = struct.Struct("<IIBB")          # type, length, non-resident, name length
_U16, _U32, _U64 = struct.Struct("<H"), struct.Struct("<I"), struct.Struct("<Q")
_FILE = 0x454C4946                      # b"FILE"
_REF = (1 << 48) - 1                    # a file reference without its sequence number


class MftError(RuntimeError):
    """This drive can't be read this way (not NTFS, no permission, an unusual layout)."""


@dataclass
class Table:
    """What the records say, before it is put together into folders."""
    dirs: dict = field(default_factory=dict)      # record → (parent record, name)
    size: array = field(default_factory=lambda: array("q"))   # record of a folder → bytes of the files right in it
    count: array = field(default_factory=lambda: array("q"))  # … and how many there are
    waiting: dict = field(default_factory=dict)   # record → [parent, size] of files continued in other records
    more: dict = field(default_factory=dict)      # base record → [parent, size, name] found in the further records

    def add(self, parent: int, size: int) -> None:
        if parent < len(self.size):
            self.size[parent] += size
            self.count[parent] += 1


def fix_up(buf: bytearray, record: int) -> None:
    """NTFS keeps the last 2 bytes of every sector at the record's beginning (to notice torn writes) – put them back.
    Done for the whole block at once: the table sits at the same place in every record of a drive."""
    for sector in range(record // 512):
        for byte in (0, 1):
            buf[sector * 512 + 510 + byte::record] = buf[50 + sector * 2 + byte::record]


def parse_block(buf, first: int, record: int, table: Table) -> None:
    """Reads the records in buf (after fix_up); first = the number of the first one."""
    head = struct.Struct(_HEAD + f"{record - 40}x")
    attr, u16, u32, u64 = _ATTR.unpack_from, _U16.unpack_from, _U32.unpack_from, _U64.unpack_from
    start = -record
    size_of, count_of, known = table.size, table.count, len(table.size)
    for number, (magic, at, flags, used, _alloc, base) in enumerate(head.iter_unpack(buf), first):
        start += record
        if magic != _FILE or not flags & 1:
            continue
        is_dir = flags & 2
        named_too = is_dir or base  # a file's name isn't needed (a further record doesn't say what it belongs to)
        pos, end = start + at, start + min(used, record)
        parent, length, name_at, name_len, skip, listed = None, None, 0, 0, False, False
        while pos + 16 <= end:
            kind, size, far, named = attr(buf, pos)
            if kind == END or size < 16:
                break
            if kind == 0x30:
                body = pos + u16(buf, pos + 20)[0]
                if parent is None or (named_too and buf[body + 65] != 2 and not name_len):
                    parent = u64(buf, body)[0] & _REF
                    if named_too and buf[body + 65] != 2:  # 2 = the short DOS name (PROGRA~1)
                        name_at, name_len = body + 66, buf[body + 64]
            elif kind == 0x80:
                if not named and length is None:
                    if not far:
                        length = u32(buf, pos + 16)[0]
                    elif u64(buf, pos + 16)[0] == 0:  # the attribute's first part holds the whole length
                        length = u64(buf, pos + 48)[0]
                if not is_dir:
                    break  # nothing needed comes after it (links are caught by their flag below)
            elif kind == 0x10:
                attrs = u32(buf, pos + u16(buf, pos + 20)[0] + 32)[0]
                if attrs & REPARSE and _is_link(buf, pos, end):
                    skip = True
                    break
                if attrs & ONLINE_ONLY:
                    length = 0  # OneDrive “online-only” – takes no disk space
            elif kind == 0x20:
                listed = True
            pos += size
        if skip:
            table.waiting.pop(number, None)
            continue
        if base:
            entry = table.more.setdefault(base & _REF, [None, None, None])
            entry[0] = entry[0] if entry[0] is not None else parent
            entry[1] = entry[1] if entry[1] is not None else length
            if name_len:
                entry[2] = entry[2] or bytes(buf[name_at:name_at + name_len * 2]).decode("utf-16-le", "replace")
        elif is_dir:
            name = bytes(buf[name_at:name_at + name_len * 2]).decode("utf-16-le", "replace") if name_len else ""
            table.dirs[number] = (parent, name)
        elif listed and (parent is None or length is None):
            table.waiting[number] = [parent, length]
        elif parent is not None and number >= FIRST_NORMAL and parent < known:
            size_of[parent] += length or 0
            count_of[parent] += 1


def _is_link(buf, pos: int, end: int) -> bool:
    while pos + 16 <= end:
        kind, size, far, _named = _ATTR.unpack_from(buf, pos)
        if kind == END or size < 16:
            return False
        if kind == 0xC0:
            return not far and _U32.unpack_from(buf, pos + _U16.unpack_from(buf, pos + 20)[0])[0] in LINK_TAGS
        pos += size
    return False


def assemble(table: Table, root: str) -> dict:
    """{"root", "sizes": {folder: [bytes, files]}, "children": {folder: [subfolders]}} – like scanners.space."""
    for number, (parent, length) in table.waiting.items():
        extra = table.more.get(number, (None, None, None))
        parent = parent if parent is not None else extra[0]
        if parent is not None:
            table.add(parent, (length if length is not None else extra[1]) or 0)
    kids: dict[int, list] = {}
    for number, (parent, name) in table.dirs.items():
        if not name or parent is None:
            extra = table.more.get(number, (None, None, None))
            parent, name = parent if parent is not None else extra[0], name or extra[2]
        if number >= FIRST_NORMAL and name and parent is not None:
            kids.setdefault(parent, []).append((number, name))
    sizes, children, order = {}, {}, [(ROOT, root)]
    base = root if root.endswith("\\") else root + "\\"
    for number, path in order:  # grows while we walk it: parents always come before their subfolders
        prefix = base if number == ROOT else path + "\\"
        subs = [(n, prefix + name) for n, name in kids.pop(number, ())]
        sizes[path] = [table.size[number], table.count[number]]
        children[path] = [p for _n, p in subs]
        order += subs
    for _number, path in reversed(order):
        total = sizes[path]
        for sub in children[path]:
            total[0] += sizes[sub][0]
            total[1] += sizes[sub][1]
    return {"root": root, "sizes": sizes, "children": children}


# ── the drive ─────────────────────────────────────────────────────────────────────────────────────────────────────
def data_runs(raw: bytes) -> list[tuple[int, int]]:
    """[(first cluster, number of clusters)] from the compact list NTFS keeps for contents spread over the drive."""
    out, pos, lcn = [], 0, 0
    while pos < len(raw) and raw[pos]:
        len_size, off_size = raw[pos] & 15, raw[pos] >> 4
        length = int.from_bytes(raw[pos + 1:pos + 1 + len_size], "little")
        if not off_size or not length:
            raise MftError("a hole in the file table")
        lcn += int.from_bytes(raw[pos + 1 + len_size:pos + 1 + len_size + off_size], "little", signed=True)
        out.append((lcn, length))
        pos += 1 + len_size + off_size
    return out


class Volume:
    """A drive opened as raw data, read-only."""

    def __init__(self, drive: str):
        if not re.fullmatch(r"[A-Za-z]:\\?", drive):
            raise MftError(f"not a drive: {drive}")
        try:
            self.file = open("\\\\.\\" + drive[:2], "rb", buffering=0)
        except OSError as exc:
            raise MftError(str(exc)) from exc
        try:
            boot = self.file.read(4096)
            if boot[3:11] != b"NTFS    ":
                raise MftError("not an NTFS drive")
            sector = _U16.unpack_from(boot, 11)[0]
            per_cluster = boot[13] if boot[13] <= 128 else 1 << (256 - boot[13])
            self.cluster = sector * per_cluster
            raw = struct.unpack_from("<b", boot, 64)[0]
            self.record = raw * self.cluster if raw > 0 else 1 << -raw
            self.start = _U64.unpack_from(boot, 48)[0] * self.cluster
            if self.record not in (1024, 2048, 4096) or self.cluster < 512:
                raise MftError("unusual sizes")
        except (OSError, struct.error, IndexError) as exc:
            self.close()
            raise MftError(str(exc)) from exc
        except MftError:
            self.close()
            raise

    def close(self) -> None:
        self.file.close()

    def read(self, offset: int, size: int) -> bytearray:
        """Raw reads must start and end on a whole sector – 4096 fits every drive."""
        first = offset & ~4095
        self.file.seek(first)
        want, out = (offset - first + size + 4095) & ~4095, bytearray()
        while len(out) < want:
            part = self.file.read(want - len(out))
            if not part:
                raise MftError("the drive ended too early")
            out += part
        return out[offset - first:offset - first + size]

    def _record_at(self, runs, number: int) -> bytearray:
        """One record of the table, found through the parts of it known so far."""
        offset = number * self.record
        for lcn, length in runs:
            if offset < length * self.cluster:
                buf = self.read(lcn * self.cluster + offset, self.record)
                fix_up(buf, self.record)
                return buf
            offset -= length * self.cluster
        raise MftError("a part of the file table is missing")

    @staticmethod
    def _attributes(buf):
        pos, used = _U16.unpack_from(buf, 20)[0], _U32.unpack_from(buf, 24)[0]
        while pos + 16 <= min(used, len(buf)):
            kind, size, far, named = _ATTR.unpack_from(buf, pos)
            if kind == END or size < 16:
                return
            yield kind, bytes(buf[pos:pos + size]), far, named
            pos += size

    def table_runs(self) -> tuple[list, int]:
        """Where the table lies: ([(cluster, clusters)…], its length in bytes)."""
        first = self.read(self.start, self.record)
        if first[:4] != b"FILE" or _U16.unpack_from(first, 4)[0] != 48:
            raise MftError("an unusual file table")
        fix_up(first, self.record)
        runs, length, parts = [], 0, b""
        for kind, raw, far, named in self._attributes(first):
            if kind == 0x80 and far and not named:
                runs = data_runs(raw[_U16.unpack_from(raw, 32)[0]:])
                length = _U64.unpack_from(raw, 48)[0]
            elif kind == 0x20:  # a table in very many pieces: their list continues in other records
                if far:
                    size = _U64.unpack_from(raw, 48)[0]
                    parts = b"".join(self.read(lcn * self.cluster, n * self.cluster)
                                     for lcn, n in data_runs(raw[_U16.unpack_from(raw, 32)[0]:]))[:size]
                else:
                    at = _U16.unpack_from(raw, 20)[0]
                    parts = raw[at:at + _U32.unpack_from(raw, 16)[0]]
        pos, seen = 0, {0}
        while pos + 26 <= len(parts):
            kind, size, _name_len, _name_at, _vcn, ref = struct.unpack_from("<IHBBQQ", parts, pos)
            if size < 26:
                break
            number = ref & _REF
            if kind == 0x80 and number not in seen:
                seen.add(number)
                for k, raw, far, named in self._attributes(self._record_at(runs, number)):
                    if k == 0x80 and far and not named:
                        runs += data_runs(raw[_U16.unpack_from(raw, 32)[0]:])
            pos += size
        if not length or sum(n for _lcn, n in runs) * self.cluster < length:
            raise MftError("the file table is incomplete")
        return runs, length


def scan_drive(drive: str, cancel=None, on_progress=None) -> dict:
    """Sizes of all folders of an NTFS drive (administrator only). Raises MftError when it can't be done."""
    root = drive[:2] + "\\"
    volume = Volume(drive)
    try:
        runs, length = volume.table_runs()
        records = length // volume.record
        table = Table(size=array("q", bytes(8 * records)), count=array("q", bytes(8 * records)))
        first, left = 0, records * volume.record
        for lcn, clusters in runs:
            offset, size = lcn * volume.cluster, min(clusters * volume.cluster, left)
            for at in range(0, size, CHUNK):
                if cancel is not None and cancel.is_set():
                    return assemble(table, root)
                buf = volume.read(offset + at, min(CHUNK, size - at))
                usable = len(buf) - len(buf) % volume.record
                if usable != len(buf):
                    raise MftError("a record split between two parts of the table")
                fix_up(buf, volume.record)
                parse_block(buf, first, volume.record, table)
                first += usable // volume.record
                if on_progress:
                    on_progress(first, records)
            left -= size
        result = assemble(table, root)
    except (OSError, struct.error, IndexError, ValueError, MemoryError) as exc:
        raise MftError(f"{type(exc).__name__}: {exc}") from exc
    finally:
        volume.close()
    if len(result["children"][root]) == 0:
        raise MftError("no folders found")
    return result
