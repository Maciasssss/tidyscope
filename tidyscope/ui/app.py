"""Main window: assembles the tabs, runs background tasks, shared deletion."""
from __future__ import annotations

import ctypes
import os
import queue
import shutil
import subprocess
import threading
import tkinter as tk
import tkinter.font as tkfont
import traceback
from tkinter import messagebox, ttk

from ..config import APP_DIR, APP_NAME, DELETE_LOG, ICON_FILE, PIP_RESTORE, launch_args
from ..deletion import DeletionService
from ..models import CleanupItem, Mode
from ..settings import SETTINGS
from ..ui.dialogs import ProtectedDialog
from ..ui.tabs.base import Tab
from ..ui.tabs.cache import CacheTab
from ..ui.tabs.dev import DevTab
from ..ui.tabs.drivers import DriversTab
from ..ui.tabs.startup import StartupTab
from ..ui.tabs.duplicates import DuplicatesTab
from ..ui.tabs.history import HistoryTab
from ..ui.tabs.large_files import LargeFilesTab
from ..ui.tabs.programs import ProgramsTab
from ..ui.tabs.space import SpaceTab
from ..ui.tabs.summary import SummaryTab
from ..ui.theme import PALETTES, THEME_NAMES, make_row_images, system_prefers_dark
from ..ui.widgets import CheckList, Tooltips
from ..utils.format import human, plural, shorten
from ..utils.winapi import is_admin, recycle_bin_info
from .. import i18n, restore_point
from ..i18n import LANGUAGES, _


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.scale = max(1.0, self.winfo_fpixels("1i") / 96.0)
        self.cancel_event = threading.Event()
        self.deletion = DeletionService()  # the single entry point for deleting (with the safety policy inside)
        self.busy = False
        self.task_title = ""
        self.task_critical = False
        self._progress_text = ""
        self._calls: queue.Queue = queue.Queue()
        self.checklists: list[CheckList] = []
        self._chain: list = []  # next scans for “Scan everything”
        self.disk_usage = None
        self.task_title, self.task_critical = "", False
        self.recycle_var = tk.BooleanVar(value=SETTINGS.data.get("recycle", True))
        self.detailed = bool(SETTINGS.data.get("detailed", False))  # “Technical details” – off = simple view
        self.pal = PALETTES["light"]
        self.tips = Tooltips(self)

        self.title(_("{APP_NAME} — porządki na dysku").format(APP_NAME=APP_NAME))
        self.geometry(f"{self.px(1320)}x{self.px(860)}")
        self.minsize(self.px(1000), self.px(640))
        if ICON_FILE.exists():
            try:
                self.iconbitmap(default=str(ICON_FILE))
            except tk.TclError:
                pass
        self.style = ttk.Style(self)
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
            tkfont.nametofont(name).configure(family="Segoe UI", size=10)
        self.bold = tkfont.Font(family="Segoe UI", size=10, weight="bold")
        self.title_font = tkfont.Font(family="Segoe UI Semibold", size=15)
        self.empty_font = tkfont.Font(family="Segoe UI", size=11)
        self.hero_font = tkfont.Font(family="Segoe UI Semibold", size=24)
        self.row_images = make_row_images(self.px(15))
        self.apply_theme(SETTINGS.data.get("theme", "system"), first=True)
        self._build()
        self.apply_theme(SETTINGS.data.get("theme", "system"))
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.bind_all("<Control-f>", self._focus_filter)
        self.bind_all("<F5>", lambda e: self.current_tab().refresh())
        self.nb.bind("<<NotebookTabChanged>>", self._tab_changed)
        self.after(80, self._pump)
        self.after(300, self.scan_all)
        self.refresh_disk_info()

    def px(self, n) -> int:
        return int(round(n * self.scale))

    # --- appearance ---
    def apply_theme(self, mode: str, first=False):
        dark = mode == "dark" or (mode == "system" and system_prefers_dark())
        p = self.pal = PALETTES["dark" if dark else "light"]
        s = self.style
        if dark:
            s.theme_use("clam")
            s.configure(".", background=p["bg"], foreground=p["fg"], fieldbackground=p["field"],
                        bordercolor=p["border"], lightcolor=p["surface"], darkcolor=p["surface"],
                        troughcolor=p["field"], selectbackground=p["select"], selectforeground="#ffffff",
                        insertcolor=p["fg"], arrowcolor=p["fg"], focuscolor=p["accent"])
            s.configure("TButton", background=p["surface"], padding=(self.px(10), self.px(4)))
            s.map("TButton", background=[("pressed", "#46494f"), ("active", p["hover"])],
                  foreground=[("disabled", "#6b7280")])
            s.configure("Accent.TButton", background=p["accent"], foreground="#ffffff")
            s.map("Accent.TButton", background=[("pressed", "#1d4ed8"), ("active", "#2563eb")])
            s.configure("Treeview", background=p["field"], fieldbackground=p["field"], foreground=p["fg"])
            s.map("Treeview", background=[("selected", p["select"])], foreground=[("selected", "#ffffff")])
            s.configure("Treeview.Heading", background=p["surface"], foreground=p["fg"], relief="flat")
            s.map("Treeview.Heading", background=[("active", p["hover"])])
            s.configure("TNotebook", background=p["bg"], bordercolor=p["border"])
            s.configure("TNotebook.Tab", background=p["surface"], foreground=p["muted"])
            s.map("TNotebook.Tab", background=[("selected", p["bg"])], foreground=[("selected", p["fg"])])
            s.configure("TEntry", fieldbackground=p["field"], foreground=p["fg"])
            s.configure("TCombobox", fieldbackground=p["field"], foreground=p["fg"], background=p["surface"])
            s.map("TCombobox", fieldbackground=[("readonly", p["field"])], foreground=[("readonly", p["fg"])],
                  selectbackground=[("readonly", p["field"])], selectforeground=[("readonly", p["fg"])])
            s.configure("TCheckbutton", background=p["bg"], foreground=p["fg"], indicatorbackground=p["field"],
                        indicatorforeground="#ffffff")
            s.map("TCheckbutton", background=[("active", p["bg"])], indicatorbackground=[("selected", p["accent"])])
            thumb = "#4a4d52"
            s.configure("Vertical.TScrollbar", background=thumb, troughcolor=p["field"], bordercolor=p["field"],
                        lightcolor=thumb, darkcolor=thumb, arrowcolor=p["muted"])
            s.map("Vertical.TScrollbar", background=[("active", "#5f6368")])
            s.configure("Horizontal.TProgressbar", background=p["accent"], troughcolor=p["field"])
            self.configure(bg=p["bg"])
        else:
            s.theme_use("vista" if "vista" in s.theme_names() else "default")
            self.configure(bg="SystemButtonFace")
        self.option_add("*TCombobox*Listbox.background", p["field"])
        self.option_add("*TCombobox*Listbox.foreground", p["fg"])
        s.configure("Treeview", rowheight=self.px(25))
        s.configure("Treeview.Heading", font=self.bold)
        s.configure("Accent.TButton", font=self.bold)
        s.configure("Intro.TLabel", foreground=p["muted"])
        s.configure("Empty.TLabel", background=p["field"], foreground=p["muted"], font=self.empty_font)
        s.configure("TNotebook.Tab", padding=(self.px(12), self.px(5)))
        s.configure("Hero.TLabel", font=self.hero_font)
        if first:
            return
        for cl in self.checklists:
            cl.apply_theme(p)
        self.space_tab.apply_theme(p)
        self.summary_tab.redraw()
        self.after(50, lambda: self._titlebar(dark))

    def _titlebar(self, dark: bool):
        """Dark window title bar (Windows 10/11)."""
        try:
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            value = ctypes.c_int(1 if dark else 0)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(value), ctypes.sizeof(value))
        except Exception:  # noqa: BLE001
            pass

    def _build(self):
        top = ttk.Frame(self, padding=(self.px(14), self.px(10), self.px(14), self.px(6)))
        top.pack(fill="x")
        ttk.Label(top, text=APP_NAME, font=self.title_font).pack(side="left")
        self.disk_var = tk.StringVar()
        ttk.Label(top, textvariable=self.disk_var).pack(side="left", padx=self.px(18))

        recycle = ttk.Checkbutton(top, text=_("Usuwaj do Kosza"), variable=self.recycle_var)
        recycle.pack(side="right")
        self.tips.attach(recycle, _("Włączone: usunięte pliki trafiają do Kosza i można je przywrócić.\n"
                                  "Cache i pliki tymczasowe są zawsze usuwane od razu (programy odtworzą je same)."))
        empty_bin = ttk.Button(top, text=_("Opróżnij Kosz…"), command=self.empty_bin)
        empty_bin.pack(side="right", padx=self.px(8))
        self.tips.attach(empty_bin, _("Dopiero opróżnienie Kosza naprawdę zwalnia miejsce. Windows zapyta o potwierdzenie."))
        self.bin_var = tk.StringVar()
        ttk.Label(top, textvariable=self.bin_var).pack(side="right")
        ttk.Separator(top, orient="vertical").pack(side="right", fill="y", padx=self.px(10))
        prot = ttk.Button(top, text=_("Chronione…"), command=lambda: ProtectedDialog(self))
        prot.pack(side="right")
        self.tips.attach(prot, _("Foldery, pliki i pakiety, których program nigdy nie zaznaczy ani nie usunie."))
        self.theme_var = tk.StringVar(value={v: k for k, v in THEME_NAMES.items()}.get(
            SETTINGS.data.get("theme", "system"), _("Systemowy")))
        theme = ttk.Combobox(top, textvariable=self.theme_var, values=list(THEME_NAMES), width=10, state="readonly")
        theme.pack(side="right", padx=self.px(8))
        theme.bind("<<ComboboxSelected>>", self._theme_changed)
        ttk.Label(top, text=_("Motyw:")).pack(side="right")
        self.lang_var = tk.StringVar(value=LANGUAGES[i18n.LANG])
        lang = ttk.Combobox(top, textvariable=self.lang_var, values=list(LANGUAGES.values()), width=8,
                            state="readonly")
        lang.pack(side="right", padx=(0, self.px(14)))
        lang.bind("<<ComboboxSelected>>", self._language_changed)
        self.tips.attach(lang, "Język programu / Program language")
        if is_admin():
            ttk.Label(top, text=_("Tryb administratora"), style="Intro.TLabel").pack(side="right", padx=self.px(10))
        else:
            admin = ttk.Button(top, text=_("Uruchom jako administrator"), command=self.relaunch_as_admin)
            admin.pack(side="right", padx=self.px(10))
            self.tips.attach(admin, _("Uruchamia program ponownie z uprawnieniami administratora — wtedy da się "
                                    "wyczyścić też pliki tymczasowe Windows. Windows zapyta o zgodę."))

        bottom = ttk.Frame(self, padding=(self.px(14), self.px(4), self.px(14), self.px(8)))
        bottom.pack(side="bottom", fill="x")
        self.cancel_btn = ttk.Button(bottom, text=_("Przerwij"), command=self.cancel_event.set, state="disabled")
        self.cancel_btn.pack(side="right")
        self.detail_var = tk.BooleanVar(value=self.detailed)
        details = ttk.Checkbutton(bottom, text=_("Szczegóły techniczne"), variable=self.detail_var,
                                  command=self._detail_changed)
        details.pack(side="right", padx=self.px(14))
        self.tips.attach(details, _("Wyłączone (zalecane): listy pokazują tylko to, co potrzebne do decyzji — co to jest, "
                                    "ile zajmuje, kiedy było używane i co się stanie po usunięciu.\nWłączone: także "
                                    "ścieżki, polecenia, wersje, wydawcy i skąd wiadomo, kiedy coś było używane."))
        self.pbar = ttk.Progressbar(bottom, mode="indeterminate", length=self.px(180))  # visible only while working
        self.status_var = tk.StringVar(value=_("Skróty: Ctrl+F – szukaj na liście, F5 – odśwież, Spacja – zaznacz, "
                                             "Delete – usuń zaznaczone."))
        ttk.Label(bottom, textvariable=self.status_var).pack(side="left")

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=self.px(14))
        self.summary_tab = SummaryTab(self.nb, self)
        self.space_tab = SpaceTab(self.nb, self)
        self.cache_tab = CacheTab(self.nb, self)
        self.dev_tab = DevTab(self.nb, self)
        self.programs_tab = ProgramsTab(self.nb, self)
        self.startup_tab = StartupTab(self.nb, self)
        self.drivers_tab = DriversTab(self.nb, self)
        self.dup_tab = DuplicatesTab(self.nb, self)
        self.large_tab = LargeFilesTab(self.nb, self)
        self.history_tab = HistoryTab(self.nb, self)
        self.tabs = [self.summary_tab, self.space_tab, self.cache_tab, self.dev_tab, self.programs_tab, self.startup_tab,
                     self.drivers_tab, self.dup_tab, self.large_tab, self.history_tab]
        titles = [_("Podsumowanie"), _("Gdzie jest miejsce"), _("Cache i narzędzia"), _("Programowanie"),
                  _("Programy i gry"), _("Autostart"), _("Aktualizacje"), _("Duplikaty"), _("Największe pliki"),
                  _("Historia")]
        for tab, text in zip(self.tabs, titles):
            self.nb.add(tab, text=text)

    def scan_all(self):
        """“Scan everything”: caches and tools → development (projects, packages, runtimes), one after another."""
        if self.busy:
            messagebox.showinfo(APP_NAME, _("Poczekaj, aż skończy się bieżące zadanie (albo kliknij „Przerwij”)."))
            return
        self._chain = [self.dev_tab.refresh, self.programs_tab.refresh]
        self.cache_tab.refresh()
        self.summary_tab.update_view()

    def _tab_changed(self, _event=None):
        tab = self.current_tab()
        if tab is self.history_tab:
            tab.refresh()
        elif tab is self.summary_tab:
            tab.update_view()
        elif tab in (self.drivers_tab, self.startup_tab) and not tab.scanned and not self.busy:
            tab.refresh()  # first visit: check right away (reading only, nothing is changed)

    def current_tab(self) -> Tab:
        return self.nametowidget(self.nb.select())

    def _focus_filter(self, _event=None):
        tab = self.current_tab()
        if hasattr(tab, "list"):
            tab.list.filter_entry.focus_set()
            tab.list.filter_entry.select_range(0, "end")
        return "break"

    def _theme_changed(self, _event=None):
        mode = THEME_NAMES.get(self.theme_var.get(), "system")
        SETTINGS.data["theme"] = mode
        SETTINGS.save()
        self.apply_theme(mode)

    def _detail_changed(self):
        self.detailed = bool(self.detail_var.get())
        SETTINGS.data["detailed"] = self.detailed
        SETTINGS.save()
        for cl in self.checklists:
            cl.set_detailed(self.detailed)

    def _language_changed(self, _event=None):
        code = {name: code for code, name in LANGUAGES.items()}.get(self.lang_var.get())
        if not code or code == i18n.LANG:
            return
        SETTINGS.data["language"] = code
        SETTINGS.save()
        # bilingual: someone who accidentally has the program in a foreign language will understand this question too
        if self.busy:
            messagebox.showinfo(APP_NAME, "Język zmieni się przy następnym uruchomieniu programu.\n\n"
                                          "The language will change the next time you start the program.")
        elif messagebox.askyesno(APP_NAME, "Język zmieni się po ponownym uruchomieniu. Uruchomić program teraz?\n\n"
                                           "The language will change after a restart. Restart now?"):
            self.restart()

    def restart(self):
        """Restarts the program. The new window waits until this one closes (single instance)."""
        self.save_settings()
        subprocess.Popen(launch_args("--restart"), cwd=str(APP_DIR))
        self.on_close()

    def save_settings(self):
        SETTINGS.data["recycle"] = self.recycle_var.get()
        for tab in self.tabs:
            tab.save_state()
        SETTINGS.save()

    def on_close(self):
        if self.busy:
            question = _("Trwa: {task_title}\n\nZamknąć mimo to? Zadanie zostanie przerwane (nic się nie zepsuje — "
                         "najwyżej część rzeczy nie zostanie usunięta).").format(task_title=self.task_title)
            if self.task_critical and not messagebox.askyesno(APP_NAME, question, icon="warning", default="no"):
                return
            self.cancel_event.set()
        # Closing must always work — an error while saving settings or tearing down the window must not leave
        # the program hanging with an error dialog. After the window loop ends, main() ends the whole process anyway.
        try:
            self.save_settings()
        except Exception:
            traceback.print_exc()
        try:
            self.destroy()
        except tk.TclError:
            self.quit()

    def relaunch_as_admin(self):
        exe, *params = launch_args("--restart")  # the new window will wait until this one closes
        self.save_settings()
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, subprocess.list2cmdline(params), str(APP_DIR), 1)
        if rc > 32:
            self.on_close()
        else:
            messagebox.showinfo(APP_NAME, _("Nie uruchomiono jako administrator (anulowano albo brak uprawnień)."))

    # --- protected ---
    def protect_rows(self, rows):
        added = []
        for r in rows:
            if r.get("pkg"):
                name = r["pkg"]["name"]
                if name not in SETTINGS.data["protected_packages"]:
                    SETTINGS.data["protected_packages"].append(name)
                    added.append(name)
            elif r.get("paths") and len(r["paths"]) <= 20:
                for p in r["paths"]:
                    if p not in SETTINGS.data["protected_paths"]:
                        SETTINGS.data["protected_paths"].append(p)
                        added.append(p)
        if not added:
            messagebox.showinfo(APP_NAME, _("Nie dodano nic nowego. (Zbiorczych pozycji, np. wszystkich __pycache__, "
                                          "nie da się chronić — dodaj konkretny folder w oknie „Chronione…”)."))
            return
        SETTINGS.save()
        self.refresh_protection()
        self.set_status(_("Dodano do chronionych: {text}").format(text=shorten(', '.join(added), 120)))

    def refresh_protection(self):
        for cl in self.checklists:
            cl.refresh_protection()

    # --- background tasks (so the window doesn't freeze) ---
    def post(self, fn, *args):
        self._calls.put((fn, args))

    def progress(self, text: str):
        self._progress_text = shorten(text)

    def set_status(self, text: str):
        self.status_var.set(text)

    def _pump(self):
        while True:
            try:
                fn, args = self._calls.get_nowait()
            except queue.Empty:
                break
            try:
                fn(*args)
            except Exception as exc:  # noqa: BLE001
                self.report_callback_exception(type(exc), exc, exc.__traceback__)
        if self.busy and self.status_var.get() != self._progress_text:
            self.status_var.set(self._progress_text)
        self.after(80, self._pump)

    def with_restore_point(self, reason: str, then):
        """Offers a System Restore point before a big change (admin only), then calls `then`."""
        if not is_admin():
            then()
            return
        if not messagebox.askyesno(APP_NAME, _("Utworzyć najpierw punkt przywracania systemu przed: {reason}?\n\n"
                                               "Zalecane — jeśli coś pójdzie nie tak, przywrócisz Windows do stanu sprzed "
                                               "zmian (Panel sterowania → Odzyskiwanie). Zajmuje to zwykle do minuty."
                                               ).format(reason=reason), icon="question"):
            then()
            return

        def done(result):
            ok, message = result
            self.set_status(message)
            if ok or messagebox.askyesno(APP_NAME, _("{message}\n\nKontynuować bez punktu przywracania?").format(
                    message=message), icon="warning", default="no"):
                then()

        self.run_task(_("Tworzę punkt przywracania systemu…"), restore_point.create, done)

    def run_task(self, title: str, work, done, critical=False):
        """critical=True: deleting/uninstalling – when the window is closed, the program asks whether to stop."""
        if self.busy:
            messagebox.showinfo(APP_NAME, _("Poczekaj, aż skończy się bieżące zadanie (albo kliknij „Przerwij”)."))
            return
        self.busy = True
        self.task_title = title
        self.task_critical = critical
        self.cancel_event.clear()
        self._progress_text = title
        self.status_var.set(title)
        self.pbar.pack(side="right", padx=self.px(8))
        self.pbar.start(12)
        self.cancel_btn.state(["!disabled"])

        def runner():
            try:
                result = work()
            except Exception as exc:  # noqa: BLE001
                self.post(self._task_finished)
                self.post(self._task_failed, exc)
            else:
                self.post(self._task_finished)
                self.post(done, result)

        threading.Thread(target=runner, daemon=True).start()

    def _task_finished(self):
        self.busy = False
        self.pbar.stop()
        self.pbar.pack_forget()
        self.cancel_btn.state(["disabled"])
        self.status_var.set(_("Przerwano — pokazuję to, co zdążyłem znaleźć.") if self.cancel_event.is_set() else _("Gotowe."))
        if self.cancel_event.is_set():
            self._chain = []
        if self._chain:  # the next “Scan everything” step (after this one's results are shown)
            self.after(250, self._run_next)
        self.after(150, self.summary_tab.update_view)

    def _run_next(self):
        if self._chain and not self.busy:
            self._chain.pop(0)()

    def _task_failed(self, exc):
        self.status_var.set(_("Wystąpił błąd."))
        messagebox.showerror(APP_NAME, _("Wystąpił błąd:\n\n{exc}").format(exc=exc))

    def report_callback_exception(self, exc_type, exc, tb):
        messagebox.showerror(APP_NAME, _("Błąd programu:\n\n") + "".join(traceback.format_exception(exc_type, exc, tb))[-2000:])

    # --- drive and Recycle Bin ---
    def refresh_disk_info(self):
        def work():
            drive = os.environ.get("SystemDrive", "C:") + "\\"
            try:
                du = shutil.disk_usage(drive)
                disk = _("Dysk {value} — wolne {size} z {size2}").format(value=drive[:2], size=human(du.free), size2=human(du.total))
            except OSError:
                du, disk = None, ""
            info = recycle_bin_info()
            in_bin = _("W Koszu: {size}").format(size=human(info[0])) if info else ""
            self.post(self.disk_var.set, disk)
            self.post(self.bin_var.set, in_bin)
            self.post(setattr, self, "disk_usage", du)
            self.post(self.summary_tab.redraw)

        threading.Thread(target=work, daemon=True).start()

    def empty_bin(self):
        info = recycle_bin_info()
        if info and info[1] == 0:
            messagebox.showinfo(APP_NAME, _("Kosz jest pusty."))
            return
        hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
        ctypes.windll.shell32.SHEmptyRecycleBinW(hwnd, None, 0)  # Windows asks for confirmation itself
        self.refresh_disk_info()

    # --- shared deletion ---
    def delete_rows(self, rows: list[dict], after, hidden: int = 0):
        if self.busy:  # check first, before asking for consent
            messagebox.showinfo(APP_NAME, _("Poczekaj, aż skończy się bieżące zadanie (albo kliknij „Przerwij”)."))
            return
        rows = [r for r in rows if r.get("mode") != "info" and
                (r.get("paths") or r.get("mode") in Mode.WITHOUT_PATHS)]
        if not rows:
            messagebox.showinfo(APP_NAME, _("Najpierw zaznacz, co chcesz usunąć (kliknij w kwadracik przy pozycji)."))
            return
        n, total = len(rows), sum(r.get("size") or 0 for r in rows)
        to_bin = self.recycle_var.get()
        modes = {r.get("mode", "whole") for r in rows}
        how = []
        if "contents" in modes:
            how.append(_("Cache i pliki tymczasowe zostaną usunięte od razu (bez Kosza) — programy odtworzą je same."))
        if "whole" in modes:
            how.append(_("Pliki i foldery trafią do Kosza — w razie pomyłki możesz je stamtąd przywrócić.") if to_bin else
                       _("UWAGA: opcja Kosza jest wyłączona — pliki i foldery zostaną usunięte NA ZAWSZE."))
        if "command" in modes:
            how.append(_("Uruchomię polecenia: ") + "; ".join(
                " ".join([os.path.basename(r["command"][0]), *r["command"][1:]]) for r in rows if r.get("command")))
        if any(r.get("mode") == Mode.UNINSTALL and not r.get("uninstall_url") for r in rows):
            how.append(_("Uruchomię deinstalatory programów — każdy może pokazać własne okno i zapytać o potwierdzenie. "
                       "Programów nie da się przywrócić z Kosza (trzeba je zainstalować ponownie)."))
        launchers = sorted({r.get("source") or "?" for r in rows if r.get("uninstall_url")})
        if launchers:
            how.append(_("Gry przekażę do odinstalowania aplikacji {names} — odinstalujesz je w jej oknie (zapyta o "
                         "potwierdzenie).").format(names=", ".join(launchers)))
        if modes & {"pip", "npm"}:
            how.append(_("Pakiety odinstaluję (pip / npm). Ich lista trafi do {name} — przywrócisz je jednym kliknięciem "
                  "w zakładce Historia.").format(name=PIP_RESTORE.name))
            needed = [r["pkg"] for r in rows if r.get("pkg", {}).get("required_by")]
            if needed:
                how.append(_("Potrzebują ich inne pakiety: ") + "; ".join(
                    f"{p['name']} ← {', '.join(p['required_by'][:2])}" for p in needed[:4]))
        # uninstalling programs and Windows commands can't be undone from the Recycle Bin → offer a restore point
        big_change = any((r.get("mode") == Mode.UNINSTALL and not r.get("uninstall_url")) or r.get("mode") == "command"
                         for r in rows)
        if big_change and not is_admin():
            how.append(_("Wskazówka: w trybie administratora TidyScope zaproponuje przed takimi zmianami punkt "
                         "przywracania systemu."))
        careful = [r for r in rows if r.get("risk") == "careful"]
        lines = [f"• {shorten(r['title'], 110)}" for r in rows[:10]]
        if n > 10:
            lines.append(_("… i jeszcze {value}").format(value=n - 10))
        msg = (_("Usunąć {n} {word} o łącznym rozmiarze {size}?\n\n").format(n=n, word=plural(n, 'pozycję', 'pozycje', 'pozycji'), size=human(total))
               + "\n".join(lines) + "\n\n" + "\n".join(how))
        if careful:
            msg += (_("\n\nUWAGA: {count} {word} na czerwono (Ostrożnie). Upewnij się, że ich nie potrzebujesz.").format(count=len(careful), word=plural(len(careful), 'pozycja jest oznaczona', 'pozycje są oznaczone', 'pozycji jest oznaczonych')))
        if hidden:
            msg += (_("\n\nUWAGA: {hidden} z zaznaczonych {word} przez wyszukiwanie — nie widzisz ich teraz na liście, a "
                  "też zostaną usunięte.").format(hidden=hidden, word=plural(hidden, 'pozycji jest ukryta', 'pozycji jest ukrytych', 'pozycji jest ukrytych')))
        if not messagebox.askyesno(APP_NAME, msg, icon="warning", default="no"):
            return

        def done(res):
            self.refresh_disk_info()
            failed = len(res.failed)
            if res.to_bin:
                text = _("Przeniesiono do Kosza. Miejsce zwolni się po opróżnieniu Kosza.")
            elif res.handed_over and not res.freed:
                text = _("Przekazano do odinstalowania — dokończ w oknie aplikacji.")
            else:
                text = _("Gotowe. Zwolniono {size}.").format(size=human(res.freed))
            if res.handed_over:
                text += _("\n\nPrzekazano do odinstalowania (dokończ w oknie aplikacji; miejsce zwolni się, gdy ona "
                          "skończy): ") + ", ".join(f"{name} ({src})" for name, src in res.handed_over[:6])
            if res.not_removed:
                text += _("\n\nDeinstalator się zakończył, ale te programy nadal są na dysku (może anulowano "
                          "deinstalację) — nie liczę ich jako usuniętych: ") + ", ".join(res.not_removed[:6])
            if failed:
                text += (_("\n\nPominięto {failed} {word} — były w użyciu albo brakowało uprawnień (to normalne np. dla "
                      "plików tymczasowych).").format(failed=failed, word=plural(failed, 'element', 'elementy', 'elementów')))
            if res.skipped:
                text += _("\n\nNie ruszyłem {count} chronionych elementów.").format(count=len(res.skipped))
            if res.critical:
                text += (_("\n\nNie ruszyłem {count} miejsc systemowych (dysk, Windows, folder konta, Program Files albo "
                      "pliki samego TidyScope) — tych program nie usuwa nigdy.").format(count=len(res.critical)))
            if res.backups:
                text += _("\n\nZapisałem listy pakietów usuniętych venv:\n") + "\n".join(res.backups[:5])
            if res.errors:
                text += _("\n\nNie udało się:\n") + "\n".join(res.errors[:3])
            text += _("\n\nWszystko zapisano w pliku {name}.").format(name=DELETE_LOG.name)
            self.set_status(text.split("\n")[0])
            messagebox.showinfo(APP_NAME, text)
            after(res)

        def start():
            self.run_task(_("Usuwam…"), lambda: self.deletion.delete(
                [CleanupItem.from_row(r) for r in rows], to_bin, self.cancel_event, self.progress), done, critical=True)

        if big_change:
            self.with_restore_point(_("odinstalowaniem programów albo sprzątaniem Windows"), start)
        else:
            start()
