# TidyScope — how the program is built

**English** | [Polski](ARCHITEKTURA.md)

The program is split into layers. Dependencies only go **down** — the UI uses the scanners and the deletion code,
but the scanners and deletion know nothing about the window (so they can be tested without a UI).

```
ui/            window, tabs, widgets                     ← uses everything below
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
| `scanners/gpu_game_caches.py` | shader caches (NVIDIA, AMD, Intel, DirectX, Steam), driver installer leftovers, unfinished Steam downloads |
| `scanners/startup.py` | what starts by itself: Run keys and Startup folders (Task Manager's own switch, StartupApproved), Task Scheduler tasks outside `\Microsoft\` (schtasks) and other companies' automatic services (Automatic ↔ Manual via `sc config`, the original start type remembered in the settings) |
| `scanners/leftovers.py` | folders left by uninstalled programs: a folder is listed only if its name matches nothing installed, no known path (programs, services, startup entries, Start-menu shortcuts, running programs, PATH) points inside it and nothing in it changed for 60 days; driver packages are never listed |
| `scanners/winget.py` | program updates through winget (listing, and updating only what the user confirmed) |
| `compression.py` | reversible Windows compression (compact.exe /EXE) of rarely used games and programs |
| `restore_point.py` | a System Restore point before uninstalling programs, cleaning Windows or updating programs |
| `utils/vdf.py` | reader for Steam's KeyValues files (libraryfolders.vdf, appmanifest_*.acf) |
| `ui/app.py` | main window, background tasks, the shared delete confirmation |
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
* **Single responsibility** – each module does one thing; the longest file is the checkbox list widget.

## Safety (layers of protection)

1. Scanners skip system folders, AppData, git repositories and program folders.
2. Every item has a risk rating; nothing auto-selects red items.
3. The user's "Protected" list.
4. `is_critical_path` – the last line of defence inside deletion itself (drive root, Windows, account folder,
   Program Files, the program itself).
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
ttk.Button(bar, text=_("Usuń zaznaczone"))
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
