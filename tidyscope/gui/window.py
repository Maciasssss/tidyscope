"""The window: Edge WebView2 (through pywebview) showing gui/web, connected to the controller.

Python → page: the page long-polls `api.poll()`; push() only queues a message (never touches the window's thread,
so nothing can deadlock). Page → Python: the methods of `Api`. Questions (ask/inform) are glass dialogs in the
page; the controller's UI thread waits for the answer, just as it waited for a message box before.
"""
from __future__ import annotations

import ctypes
import gc
import itertools
import os
import queue
import threading
from ctypes import wintypes
from pathlib import Path

from .. import errorlog
from ..config import APP_NAME, ICON_FILE, RESULTS_FILE
from ..i18n import _
from .app import App
from .results import ResultStore

WEB_DIR = Path(__file__).with_name("web")
WEBVIEW2_URL = "https://developer.microsoft.com/microsoft-edge/webview2/"
BG = (0x0B, 0x0E, 0x17)  # the page's darkest background colour – also the title bar and the first frame


class WebBridge:
    def __init__(self):
        self.window = None
        self.app: App | None = None
        self.closed = threading.Event()
        self._out: queue.Queue = queue.Queue()
        self._answers: dict[int, list] = {}
        self._ids = itertools.count(1)

    # ── to the page ──
    def push(self, kind: str, data) -> None:
        self._out.put({"kind": kind, "data": data})

    def poll(self, wait: float) -> list:
        """Waits for messages; returns them all at once, keeping only the newest view of each tab."""
        try:
            msgs = [self._out.get(timeout=wait)]
        except queue.Empty:
            return []
        while True:
            try:
                msgs.append(self._out.get_nowait())
            except queue.Empty:
                break
        newest: dict = {}
        for i, m in enumerate(msgs):
            if m["kind"] == "state":
                newest["state"] = i
            elif m["kind"] in ("tab", "checks"):
                newest[m["kind"] + ":" + m["data"]["id"]] = i
        keep = set(newest.values())
        return [m for i, m in enumerate(msgs) if m["kind"] not in ("state", "tab", "checks") or i in keep]

    # ── questions (block the controller's UI thread until the page answers) ──
    def _dialog(self, kind: str, **kw):
        if self.closed.is_set():
            return None
        if self.app is not None:
            try:
                self.app.flush()  # the page should show the current state behind the question
            except Exception as exc:  # noqa: BLE001
                errorlog.report("refreshing the window", exc)
        did = next(self._ids)
        slot = [threading.Event(), None]
        self._answers[did] = slot
        self.push("dialog", {"id": did, "kind": kind, **kw})
        while not slot[0].wait(0.5):
            if self.closed.is_set():
                break
        self._answers.pop(did, None)
        return slot[1]

    def answer(self, did: int, value) -> None:
        slot = self._answers.get(did)
        if slot:
            slot[1] = value
            slot[0].set()

    def ask(self, text: str, icon: str = "question", default_no: bool = False) -> bool:
        return bool(self._dialog("ask", text=text, icon=icon, defaultNo=default_no))

    def inform(self, text: str, icon: str = "info") -> None:
        self._dialog("inform", text=text, icon=icon)

    # ── system dialogs ──
    def pick_folder(self, title: str, initial: str = "") -> str | None:
        import webview
        try:
            res = self.window.create_file_dialog(webview.FileDialog.FOLDER, directory=initial or "")
        except Exception as exc:  # noqa: BLE001
            errorlog.report("a window operation", exc)
            return None
        return (res[0] if isinstance(res, (list, tuple)) else res) or None

    def pick_file(self, title: str, filters: tuple = ()) -> str | None:
        import webview
        from webview.util import parse_file_type
        types = []
        for f in filters:
            try:
                parse_file_type(f)
                types.append(f)
            except ValueError:
                pass
        try:
            res = self.window.create_file_dialog(webview.FileDialog.OPEN, file_types=tuple(types))
        except Exception as exc:  # noqa: BLE001
            errorlog.report("a window operation", exc)
            return None
        return (res[0] if isinstance(res, (list, tuple)) else res) or None

    def save_file(self, title: str, name: str) -> str | None:
        import webview
        try:
            res = self.window.create_file_dialog(webview.FileDialog.SAVE, save_filename=name, file_types=("JSON (*.json)",))
        except Exception as exc:  # noqa: BLE001
            errorlog.report("a window operation", exc)
            return None
        return (res[0] if isinstance(res, (list, tuple)) else res) or None

    def hwnd(self) -> int:
        try:
            return int(self.window.native.Handle.ToInt64())
        except Exception:  # noqa: BLE001
            return 0

    def close(self) -> None:
        if self.window is not None:
            self.window.destroy()


class Api:
    """What the page may call (window.pywebview.api.*). Each call runs in its own thread."""

    def __init__(self, app: App, bridge: WebBridge):
        self._app = app
        self._bridge = bridge

    def init(self):
        info = self._app.call_sync(self._app.describe)
        self._app.post(self._app.flush, True)
        return info

    def poll(self):
        return self._bridge.poll(20)

    def call(self, tab, action, payload=None):
        t = self._app.by_key.get(tab)
        if t is not None:
            self._app.post(t.handle, action, payload or {})

    def details(self, tab, iid):
        t = self._app.by_key.get(tab)
        return self._app.call_sync(t.details, iid) if t is not None else {"lines": []}

    def answer(self, did, value=None):
        self._bridge.answer(int(did), value)

    def option(self, name, value):
        self._app.post(self._app.set_option, name, value)

    def select_tab(self, key):
        self._app.post(self._app.select_tab, key)

    def language(self, code):
        self._app.post(self._app.set_language, code)

    def cancel(self):
        self._app.cancel()

    def protected(self):
        return self._app.call_sync(self._app.protected_lists)

    def protected_change(self, key, op, value=""):
        return self._app.call_sync(self._app.change_protected, key, op, value, timeout=3600)

    def empty_bin(self):
        self._app.post(self._app.empty_bin)

    def report(self):
        return self._app.report_text()

    def open_release(self):
        self._app.post(self._app.open_release)

    def export_settings(self):
        self._app.post(self._app.export_settings)

    def import_settings(self):
        self._app.post(self._app.import_settings)

    def admin(self):
        self._app.post(self._app.relaunch_as_admin)

    def scan_all(self):
        self._app.post(self._app.scan_all)


# ── Windows helpers ──
def message_box(text: str, yes_no: bool = False, hwnd: int = 0) -> bool:
    MB_YESNO, MB_ICONWARNING, MB_ICONINFORMATION, MB_DEFBUTTON2 = 0x4, 0x30, 0x40, 0x100
    style = (MB_YESNO | MB_ICONWARNING | MB_DEFBUTTON2) if yes_no else MB_ICONINFORMATION
    return ctypes.windll.user32.MessageBoxW(hwnd, text, APP_NAME, style) == 6  # IDYES


def style_title_bar(hwnd: int) -> None:
    """Dark title bar in the page's colour (Windows 11; older systems just ignore it)."""
    if not hwnd:
        return
    dwm = ctypes.windll.dwmapi
    dark = ctypes.c_int(1)
    dwm.DwmSetWindowAttribute(wintypes.HWND(hwnd), 20, ctypes.byref(dark), ctypes.sizeof(dark))  # immersive dark mode
    r, g, b = BG
    color = ctypes.c_uint(r | g << 8 | b << 16)
    dwm.DwmSetWindowAttribute(wintypes.HWND(hwnd), 35, ctypes.byref(color), ctypes.sizeof(color))  # caption colour


def webview2_available() -> bool:
    try:
        from webview.platforms.winforms import _is_chromium
        return bool(_is_chromium())
    except Exception:  # noqa: BLE001 – can't tell: let pywebview try
        return True


def before_exit() -> None:
    """The window's library looks through every object several times while closing. After reading a whole drive there
    are over a million of them, and the program stayed in memory for a dozen seconds – so they are set aside first."""
    gc.freeze()


def create(start_scan: bool = True):
    """Builds the window and the controller (not shown until webview.start). Returns (window, app, bridge)."""
    import webview

    bridge = WebBridge()
    app = App(bridge, start_scan=start_scan, results=ResultStore(RESULTS_FILE))
    bridge.app = app
    window = webview.create_window(
        _("{APP_NAME} — porządki na dysku").format(APP_NAME=APP_NAME), url=str(WEB_DIR / "index.html"),
        js_api=Api(app, bridge), width=1360, height=880, min_size=(860, 600),
        background_color="#%02x%02x%02x" % BG, text_select=True)
    bridge.window = window

    def on_shown():
        try:
            style_title_bar(bridge.hwnd())
        except Exception as exc:  # noqa: BLE001
            errorlog.report("a window operation", exc)

    def on_closing():
        question = app.close_question()
        if question and not message_box(question, yes_no=True, hwnd=bridge.hwnd()):
            return False
        bridge.closed.set()  # releases a question the page will never answer now
        try:
            app.call_sync(app.on_close, timeout=3)
        except Exception:  # noqa: BLE001 – the UI thread is stuck: save from here
            app.on_close()
        return None

    window.events.shown += on_shown
    window.events.closing += on_closing
    return window, app, bridge


def run() -> None:
    """Opens the window and returns when it is closed."""
    errorlog.setup()
    try:
        import webview
    except ImportError:  # running from source without the package
        message_box(_("TidyScope potrzebuje pakietu pywebview, żeby pokazać okno. Zainstaluj go raz poleceniem:\n\n"
                      "py -m pip install pywebview pillow\n\n(albo użyj gotowego TidyScope.exe)."))
        return
    if not webview2_available():
        if message_box(_("Do wyświetlenia okna TidyScope potrzebny jest składnik Microsoft Edge WebView2 Runtime "
                         "(w Windows 11 jest wbudowany). Nie znalazłem go na tym komputerze.\n\n"
                         "Otworzyć stronę Microsoft, z której go pobierzesz?"), yes_no=True):
            os.startfile(WEBVIEW2_URL)
        return
    _window, app, _bridge = create()
    app.start()
    webview.start(gui="edgechromium", debug=bool(os.environ.get("TIDYSCOPE_DEVTOOLS")), private_mode=True,
                  icon=str(ICON_FILE) if ICON_FILE.exists() else None)
    before_exit()
