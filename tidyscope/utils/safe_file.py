"""Writing small data files so that a crash or a power cut can never leave half a file behind."""
from __future__ import annotations

import os
from pathlib import Path


def write_text(path: Path, text: str) -> None:
    """Writes a temporary file next to the target, makes sure it is on the disk, then swaps it in one step –
    at every moment the file is either the complete old version or the complete new one. Raises OSError."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
