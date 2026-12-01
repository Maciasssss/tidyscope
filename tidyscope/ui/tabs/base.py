"""Shared base for the tabs.

Tab – look and small helpers shared by all tabs.
ScanTab – the “refresh” template method: read settings → prepare the view → scan in the background → show the result.
A scanning tab only supplies these steps; the order, the background thread and cancelling live in one place.
"""
from __future__ import annotations

from tkinter import ttk

from ...i18n import _


class Tab(ttk.Frame):
    def __init__(self, nb, app, intro: str):
        super().__init__(nb, padding=app.px(10))
        self.app = app
        self.scanned = False  # whether the tab already has results (for the Summary)
        lbl = ttk.Label(self, text=intro, style="Intro.TLabel", justify="left")
        lbl.pack(fill="x", pady=(0, app.px(8)))
        lbl.bind("<Configure>", lambda e: lbl.configure(wraplength=max(200, e.width - 4)))

    def bar(self, pady=(0, 6)):
        f = ttk.Frame(self)
        f.pack(fill="x", pady=(self.app.px(pady[0]), self.app.px(pady[1])))
        return f

    def primary(self, checklist, text, command):
        """The tab's main button (also bound to the Delete key)."""
        ttk.Button(checklist.actions, text=text, style="Accent.TButton", command=command).pack(side="right")
        checklist.primary_action = command

    def refresh(self):  # F5
        pass

    def save_state(self):
        pass


class ScanTab(Tab):
    """A tab that scans in the background and shows the results in a list (self.list)."""
    task_title = _("Szukam…")     # status bar text while working
    waiting_text = _("Szukam…")   # empty-list text while working

    def refresh(self):
        params = self.scan_params()
        if params is None:  # e.g. the folder doesn't exist – the message has already been shown
            return
        self.before_scan()
        cancel, progress = self.app.cancel_event, self.app.progress
        self.app.run_task(self.task_title, lambda: self.scan(params, cancel, progress), self.show)

    # ── steps to override ──
    def scan_params(self):
        """Scan settings read from the window (main thread). None = don't scan."""
        return {}

    def before_scan(self) -> None:
        self.list.clear()
        self.list.set_empty(self.waiting_text)

    def scan(self, params, cancel, progress):
        """The actual scan – runs in a background thread and must NOT touch the window."""
        raise NotImplementedError

    def show(self, result) -> None:
        """Show the result (main thread)."""
        raise NotImplementedError
