"""Closing the window: tooltips must not leave anything that blocks the program from exiting."""
from __future__ import annotations

import tkinter as tk
import unittest

from tidyscope.ui.widgets import Tooltips

# tooltips are drawn far off-screen, so running the tests never flashes anything on the user's screen
OFFSCREEN = (-20000, -20000)


class FakeApp(tk.Tk):
    """A minimal window with what the tooltips need (colours and scaling)."""

    pal = {"tip_bg": "#ffffe0", "tip_fg": "#000000"}

    def px(self, n):
        return n


class TooltipCloseTest(unittest.TestCase):
    def setUp(self):
        try:
            self.app = FakeApp()
        except tk.TclError as e:  # no display (e.g. a server without a desktop)
            self.skipTest(f"brak okien: {e}")
        self.app.withdraw()
        self.button = tk.Button(self.app, text="x")
        self.button.pack()
        self.tips = Tooltips(self.app)

    def tearDown(self):
        try:
            self.app.destroy()
        except tk.TclError:
            pass

    def test_hover_then_leave_then_close(self):
        # Bug from November 2026: hovering in and out with the mouse, then closing → “can't delete Tcl command”
        # and an error dialog that stopped the program from closing.
        self.tips.schedule(self.button, "podpowiedź", *OFFSCREEN)
        self.tips.hide()
        self.button.destroy()
        self.app.destroy()  # must not raise an exception

    def test_tooltip_shown_then_closed(self):
        self.tips.schedule(self.button, "podpowiedź", *OFFSCREEN)
        self.app.after(500, self.app.quit)
        self.app.mainloop()
        self.assertIsNotNone(self.tips.tip)
        self.tips.hide()
        self.assertIsNone(self.tips.tip)

    def test_widget_gone_before_tooltip(self):
        self.tips.schedule(self.button, "podpowiedź", *OFFSCREEN)
        self.button.destroy()
        self.app.after(500, self.app.quit)
        self.app.mainloop()  # showing a tooltip for an element that no longer exists must not cause an error
        self.assertIsNone(self.tips.tip)


if __name__ == "__main__":
    unittest.main()
