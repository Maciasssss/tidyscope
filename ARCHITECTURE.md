# TidyScope — how the program is built

**English** | [Polski](ARCHITEKTURA.md)

The program is split into layers. Dependencies only go **down** — the UI uses the scanners and the deletion code,
but the scanners and deletion know nothing about the window (so they can be tested without a UI).

```
gui/web/       the page: HTML, CSS, JS (no logic, no texts)  ← shows what gui/ sends
gui/          window (pywebview), tab controllers, list model  ← uses everything below
scanners/      "what takes up space" (each source separately)
deletion.py    "how to delete" (strategies)  history.py  log, Recycle Bin, restore
safety.py      "what must never be touched"  reminder.py  weekly reminder
models.py  settings.py  utils/ (formatting, files, Windows API, processes)
i18n/          languages: the _() function and English translations
config.py      paths and constants                       ← depends on nothing
```

Code, comments and docstrings are in English. The source texts of the UI are written in Polish (the program was
written in Polish first) and every one of them has an English translation — see [Languages](#languages).

## Key files

| File | Responsible for |
|---|---|
| `config.py` | program paths, data folder (next to the program or in AppData), constants |
| `models.py` | `CleanupItem` – "something that can be deleted" (what it is, what happens, how to restore), `Risk`, `Mode` |
| `safety.py` | `SafetyPolicy` and `is_critical_path` – what the program will **never** delete; detecting program folders |
| `deletion.py` | `DeletionService` – the single entry point for deleting |
| `history.py` | `DeletionLog`, `PackageLog`, `RecycleBin` – history and restore |
| `scanners/catalog.py` | collects all "Caches & tools" sources |
| `scanners/games.py` | games straight from the launchers (Steam libraries and manifests, Epic, Xbox) and recognising games among Windows programs |
| `scanners/drivers.py` | installed drivers by category, driver updates offered by Windows Update (read-only search) and the official source for each device |
| `scanners/update_advisor.py` | the “Updates” tab's decisions without any window or system call: which section (graphics card, processor and chipset, audio and headsets, motherboard and BIOS, network, drives, devices, system) and which state (recommended, check, careful, up to date, automatic, unnecessary) each program and driver gets |
| `scanners/driver_store.py` | old versions of drivers that Windows keeps after an update (e.g. NVIDIA, ~1–3 GB each): only third-party packages, never the newest version of a driver, never one a device uses; removal goes through Windows' own `pnputil /delete-driver` (without `/force`) |
| `scanners/gpu_game_caches.py` | shader caches (NVIDIA, AMD, Intel, DirectX, Steam), driver installer leftovers, unfinished Steam downloads |
| `scanners/startup.py` | what starts by itself: Run keys and Startup folders (Task Manager's own switch, StartupApproved), Task Scheduler tasks outside `\Microsoft\` (schtasks) and other companies' automatic services (Automatic ↔ Manual via `sc config`, the original start type remembered in the settings) |
| `scanners/leftovers.py` | folders left by uninstalled programs: a folder is listed only if its name matches nothing installed, no known path (programs, services, startup entries, Start-menu shortcuts, running programs, PATH) points inside it and nothing in it changed for 60 days; driver packages are never listed |
| `scanners/winget.py` | program updates through winget (listing, and updating only what the user confirmed) |
| `compression.py` | reversible Windows compression (compact.exe /EXE) of rarely used games and programs |
| `restore_point.py` | a System Restore point before uninstalling programs, cleaning Windows or updating programs |
| `utils/safe_file.py` | writes a data file in one step (temporary file → swap), so a crash never leaves half of it |
| `errorlog.py` | unexpected errors with technical details (`bledy.log`); `report()` for errors that are skipped on purpose – the status line then says that something couldn't be checked |
| `utils/scan_cache.py` | remembers slow measurements between runs (the DISM component-store analysis, ~30 s) for a day; forgotten after cleaning |
| `utils/mft.py` | reads the file table of an NTFS drive straight from the drive (read-only, administrator); anything unusual = `MftError` and the ordinary walk through the folders |
| `utils/shortcuts.py` | a reader of `.lnk` shortcuts: says “broken” only when that is certain (a local, connected drive and the file really isn't there) |
| `scanners/browsers.py` | browsers and apps built like one: a single description of Chromium's folder layout for all of them |
| `scanners/clutter.py` | empty folders and broken shortcuts |
| `gui/results.py` | `ResultStore` – the lists of the previous scan, shown right after opening |
| `releases.py` | is there a newer version (once a day, a notice only) |
| `support.py` | the report for asking for help, without the names of the user and the computer |
| `utils/vdf.py` | reader for Steam's KeyValues files (libraryfolders.vdf, appmanifest_*.acf) |
| `gui/app.py` | the controller: tabs, background tasks, “Scan everything” (the scans run at the same time) – no window code; talks to the window through a `Bridge` |
| `gui/confirm.py` | the texts of the shared delete confirmation and its report (what goes where, the restore-point offer) |
| `gui/listmodel.py` | `ListModel` – rows, groups, risk, checkboxes, search, sorting (what the old checkbox list did, without Tk) |
| `gui/tabs/` | one controller per tab: toolbar controls, actions (`do_<action>`), details; `ScanTab` = scan in the background → show |
| `gui/window.py` | the pywebview window: `WebBridge` (the page long-polls for views and questions; only the newest view of each tab is kept) and `Api` (what the page may call) |
| `gui/web/` | the page itself: virtualised lists, the Summary's liquid gauge, dialogs, menus; `?mock` shows sample data in a browser |
| `i18n/__init__.py` | language selection, `_()` and `plural()` |

## Patterns and principles

* **Strategy + Factory** (`deletion.py`) – each deletion mode (Recycle Bin, permanent, folder contents, command,
  pip, npm, uninstaller) is its own class; `strategy_for()` picks one for the mode. A new mode = a new class.
* **Template method** – `PathStrategy.run()` (targets → safety check → delete → log) and `ScanTab.refresh()`
  in the tabs (settings → prepare the view → scan in the background → show the result).
* **Registry** (`scanners/registry.py`) – cache sources register themselves with the `@cache_source` decorator;
  adding a source needs no change to the code that collects them (open–closed principle).
* **Repository** (`history.py`) – the rest of the program doesn't know the format of the log or the Recycle Bin.
* **Facade** (`scanners/dev_environment.py`) – the "Development" tab calls one function instead of five scanners.
* **Model / view model** – scanners return `CleanupItem`; the list in the window keeps its dict form (`to_row`).
* **Dependency inversion** – `DeletionService` receives the safety policy and the logs in its constructor, so tests
  pass their own (temporary files instead of your real log).
* **Chain of responsibility** (`scanners/update_advisor.py`) – `DRIVER_RULES` is a list of small rules; the first one
  that knows a driver decides its state. A new case = a new rule in the list, nothing else changes.
* **Memento** – `ListModel.dump()/load()` save and bring back the list of the previous scan. The rows that come back (`stale`)
  hold no commands and can't be selected, and `App.delete_rows` would reject them anyway.
* **“The old one now, the new one from the background”** (`SlowMeasure` in `utils/scan_cache.py`) – a slow measurement (DISM)
  shows its last answer and gets a new one in the background; it is stopped before every deletion and on closing.
* **Composite** – “Scan everything” runs the tabs' own scans side by side and shows each result as it arrives.
* **Speed** – a click on a checkbox sends the page only the selection (`checks`), not the whole list again; the whole
  view is sent only when the rows change (`ListModel.shape`). The page keeps its animations running between updates.
* **Single responsibility** – each module does one thing; the page (`gui/web/app.js`) only draws what Python sends and reports clicks back.

## Safety (layers of protection)

1. Scanners skip system folders, AppData, git repositories and program folders.
2. Every item has a risk rating; nothing auto-selects red items.
3. The user's "Protected" list.
4. `is_critical_path` – the last line of defence inside deletion itself (drive root, Windows, recovery and boot files,
   every account's folder, Desktop/Documents/OneDrive wherever they really are, Program Files, the program itself, and
   any folder that contains one of them). It checks the path as written and where it really leads (junctions).
   `still_unneeded` checks right before deleting that a folder is still empty and a shortcut still broken.
   In the Windows folder only temporary files, downloaded updates and `*.dmp` memory dumps (`is_crash_dump`) may be deleted.
   Duplicates: `copy_survives` checks right before deleting that a copy that should stay is still there, unchanged.
5. Recycle Bin by default, a log of every operation, and restore in the History tab.

## Adding a new "Caches & tools" source

```python
from ..i18n import _
from ..models import CleanupItem, Risk
from .registry import cache_source

@cache_source
def my_source(cancel, progress):
    yield CleanupItem(_("Nazwa"), [folder], _("Co to jest"), _("Co się stanie"), risk=Risk.SAFE, size=size)
```
…add the module to `SOURCE_MODULES` in `scanners/catalog.py` and the English texts to `i18n/en_scanners.py`.

## Languages

UI texts are written in Polish in the code and marked with `_()` – just like standard `gettext`:

```python
from ..i18n import _
action("delete", _("Usuń zaznaczone"), primary=True)
_("Zaznaczono {count} {word}").format(count=n, word=plural(n, "pozycja", "pozycje", "pozycji"))
```

* Translations live in `tidyscope/i18n/en_core.py`, `en_scanners.py` and `en_ui.py` as a dict
  `{Polish text: English text}`. Plurals: `plural()` and the `PLURALS` dict (Polish has three forms, English two).
* Format numbers and dates through `utils/format.py` (`human`, `number`, `decimal`, `fmt_age`) – they pick the
  decimal comma or point by language.
* Data files (log, settings) store language-neutral markers; labels are translated only in the window. A log written
  by the Polish version reads fine in the English one and vice versa.
* The language is chosen at startup (`TIDYSCOPE_LANG` variable → the choice saved from the window → the Windows
  display language); changing it in the window restarts the program.
* `tests/test_i18n.py` checks that every text has a translation, that `{name}` fields match, and that the dicts
  don't keep translations of texts that no longer exist.

**New text:** write it in Polish inside `_()` and add the translation to the matching `en_*.py` file (the test tells
you which one is missing). **New language:** add it to `LANGUAGES` in `i18n/__init__.py` and load its translation
file(s) in `set_language()`.

## Running

* from source: `Run TidyScope.bat` (or `pythonw TidyScope.pyw`, or `python -m tidyscope`)
* tests: `run_tests.bat` (or `python -m unittest discover -s tests -t .`)
* a new `TidyScope.exe`: `build_exe.bat` (lints and tests first)
