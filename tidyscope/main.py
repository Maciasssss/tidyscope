"""Program entry point (the window or the weekly reminder)."""
from __future__ import annotations

import os
import sys

from .config import APP_NAME, INSTANCE_LOCK
from .i18n import _


def main():
    if sys.platform != "win32":
        print(_("Ten program działa tylko w Windows."))
        return
    if "--przypomnienie" in sys.argv:
        from .reminder import run_reminder  # no-window mode – don't load the UI
        run_reminder()
        os._exit(0)

    from .utils.winapi import acquire_single_instance, bring_window_to_front, enable_dpi_awareness
    # --restart: restarting (language change, administrator mode) – the old window is just closing
    wait = 15 if "--restart" in sys.argv else 0
    if not acquire_single_instance(INSTANCE_LOCK, wait=wait):
        # TidyScope is already running – show its window instead of opening a second one
        bring_window_to_front(_("{APP_NAME} — porządki na dysku").format(APP_NAME=APP_NAME))
        return
    enable_dpi_awareness()
    from .ui.app import App
    App().mainloop()
    # Window closed, settings saved. End the process right away so background work
    # (or a running command) doesn't keep the program alive.
    os._exit(0)
