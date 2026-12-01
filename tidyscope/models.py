"""Data model: risk levels, deletion modes and CleanupItem – “something that can be deleted”.

CleanupItem is the domain model (scanners create it, deletion consumes it). The list in the window keeps its
dict form (to_row) – the “view model”, with extra fields used only by the UI.
"""
from __future__ import annotations

from dataclasses import dataclass, field, fields

from .i18n import _


class Risk:
    """How safe a deletion is. Plain strings – easy to store in JSON and compare."""
    SAFE = "safe"            # programs will recreate it themselves
    CHECK = "check"          # read the description and decide
    CAREFUL = "careful"      # your data or something hard to recreate
    PROTECTED = "protected"  # on the protected list – cannot be selected


class Mode:
    """How to delete – each mode has its own strategy in deletion.py."""
    WHOLE = "whole"          # a whole file/folder (to the Recycle Bin or permanently)
    CONTENTS = "contents"    # only a folder's contents (cache, Temp) – always permanently
    COMMAND = "command"      # a program's own command (conda clean, docker prune, nvm uninstall…)
    PIP = "pip"              # uninstalling a Python package
    NPM = "npm"              # uninstalling a global npm package
    UNINSTALL = "uninstall"  # uninstalling a program with its own uninstaller
    INFO = "info"            # preview only – cannot be deleted from the program

    WITHOUT_PATHS = (COMMAND, PIP, NPM, UNINSTALL)  # modes that don't delete paths themselves


# (label, dot colour, sort order)
RISKS = {
    Risk.SAFE: (_("Bezpieczne"), "#16a34a", 0),
    Risk.CHECK: (_("Sprawdź"), "#d97706", 1),
    Risk.CAREFUL: (_("Ostrożnie"), "#dc2626", 2),
    Risk.PROTECTED: (_("Chronione"), "#6b7280", 3),
}
RISK_TIP = (_("Zielone – bezpieczne: program odtworzy to sam.\n"
            "Żółte – sprawdź opis, zanim usuniesz.\n"
            "Czerwone – Twoje dane albo coś trudnego do odtworzenia.\n"
            "Szare – na Twojej liście chronionych, nie da się zaznaczyć."))
RESTORE_AUTO = _("Nie trzeba nic robić — odtworzy się samo, gdy będzie potrzebne.")


@dataclass
class CleanupItem:
    """Something that can be deleted, together with a human-readable description."""
    name: str
    paths: list = field(default_factory=list)
    what: str = ""                     # what it is
    effect: str = ""                   # what happens if it's deleted
    restore: str = RESTORE_AUTO        # how to restore it
    risk: str = Risk.SAFE
    mode: str = Mode.CONTENTS
    min_age: float = 0                 # CONTENTS mode: delete only things older than this many days
    size: int = 0
    last_used: float | None = None
    command: list | None = None        # COMMAND mode
    estimate: bool = False             # the size is an upper limit (“up to 2 GB”)
    used_glob: str | None = None       # files whose last-open date = “last used”
    title: str = ""                    # full description for confirmation dialogs
    meta: dict = field(default_factory=dict)  # data specific to the kind of item (package, Python venv…)

    def __post_init__(self):
        self.paths = [str(p) for p in self.paths]
        self.title = self.title or self.name

    def to_row(self) -> dict:
        """Dict for the list in the window (view model)."""
        row = {f.name: getattr(self, f.name) for f in fields(self) if f.name not in ("meta", "name")}
        row.update(self.meta)
        return row

    @classmethod
    def from_row(cls, row: dict) -> "CleanupItem":
        """The inverse of to_row – the list hands back the selected rows, deletion works on the model."""
        known = {f.name for f in fields(cls)} - {"meta", "name"}
        values = {k: row[k] for k in known if row.get(k) is not None}
        values.setdefault("mode", Mode.WHOLE)
        meta = {k: v for k, v in row.items() if k not in known}
        return cls(name=row.get("title", ""), meta=meta, **values)
