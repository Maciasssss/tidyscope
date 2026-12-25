# TidyScope — disk cleanup for Windows

**English** | [Polski](README.pl.md)

A clear, readable program for freeing up disk space. It shows **what** takes up space, **what happens** if you
delete it, and **how to restore it** — and leaves the decision to you. Nothing is deleted without your confirmation.

Especially handy for developers: it finds old `venv`s, `node_modules`, build output, unused Python and npm packages,
Android emulators and tool caches — with a "last used" date next to every item.

The program is available in **English and Polish**. It picks the Windows display language on first start; you can
switch it at any time in the top bar.

> The program deletes files. By default it moves them to the Recycle Bin and records every operation in a log, but
> read the description of the selected items before you confirm a deletion.

![Summary: how much space you can free and where](docs/summary_en.png)

![Caches & tools: every item says what it is, what happens if you delete it and how to restore it](docs/caches_en.png)

![Where's the space: folders drawn as rectangles – the bigger, the more they take (example data)](docs/map_en.png)

![Updates: programs and drivers sorted by hardware, each with a state – recommended, no update needed or unnecessary](docs/updates_en.png)

![Empty folders and shortcuts: folders without a single file and shortcuts that lead nowhere (example data)](docs/clutter_en.png)

## Download

Get **`TidyScope.exe`** from the [latest release](https://github.com/Maciasssss/tidyscope/releases/latest) — a single
file, no installation and no Python needed. Windows SmartScreen may warn about an unknown publisher (the file isn't
code-signed); choose *More info → Run anyway*, or build the .exe yourself from source (see below).

## What it can do

| Tab | What it does |
|---|---|
| **Summary** | "Scan everything" in one click: how much space you can free, how much of it safely, and in which categories. "Select safe caches" ticks only the green items in *Caches & tools* – you still review them and click *Clean selected* yourself. |
| **Where's the space** | Folder tree sorted by size — from the drive down — or a **map** of rectangles, where bigger means heavier. In administrator mode a whole NTFS drive is read straight from its file table (like WizTree does, read-only), which takes a few to a dozen seconds. Show in Explorer or delete to the Recycle Bin. |
| **Caches & tools** | Temporary files, error reports and crash dumps, browser caches (Chrome, Edge, Brave, Firefox, Opera, Vivaldi), website data for working offline (yellow), app caches (Discord, VS Code, Steam and others built like a browser), Windows thumbnails, and tool caches: pip, uv, Poetry, Hugging Face, PyTorch, npm, Yarn, Pub (Flutter), Gradle, NuGet, Go, Playwright, Cypress, Conda, Docker. Plus old editor extension versions and data of old IDE versions, Android emulators and system images. **Game and graphics leftovers:** NVIDIA / AMD / Intel / DirectX / Steam shader caches (only files unused for 30+ days, so the games you play keep theirs), unpacked driver installers (`C:\NVIDIA`, `C:\AMD`) and unfinished Steam downloads. In administrator mode: Windows memory dumps after crashes (they can take several GB), downloaded Windows updates, Delivery Optimization, the hibernation file (turn it off, or just shrink it by half and keep fast startup), compacting WSL/Docker disks (`.vhdx`), the previous Windows installation (`Windows.old`, via Windows' own Disk Cleanup) and old system components (WinSxS, via the official DISM tool). **Old driver versions** Windows keeps after an update (never the one in use or the newest one), removed with Windows' own `pnputil`. |
| **Development** | Project folders: `venv`, `node_modules`, Flutter/Dart and Rust build output, Godot and Unity caches. Unused Python packages (checks the imports in your projects and when each package was last loaded), global npm packages, installed runtimes (Python, Node.js incl. nvm, Java, .NET, Rust, Flutter). |
| **Programs & games** | Installed programs and games in groups: **Games**, **Programs**, **Needed by other programs** (Visual C++, .NET, drivers – collapsed and marked red) and **Leftovers of uninstalled programs** – folders in AppData, ProgramData and Program Files that no installed program, service or shortcut uses and that haven't changed for 60+ days (yellow, or red when they hold programs or game saves; deleted to the Recycle Bin). Games come straight from Steam (every library, exact size and last-played date), Epic Games and Xbox, plus Battle.net, EA, Riot, Ubisoft and GOG games. Last use of other programs comes from Windows launch history. Filters: unused for 3 months / half a year / a year, no trace of a launch. Programs are removed with their own uninstaller; Steam games are handed over to Steam, which asks for confirmation. Instead of uninstalling, you can **compress** games and programs you rarely use: the files stay and keep working but take 10–50% less space (Windows' built-in compression, fully reversible with **Undo compression**). |
| **Startup** | Everything that starts by itself: programs (with what each one is and when you last ran it yourself), **background tasks** from Task Scheduler (updaters, notifiers – with when they run) and **other companies' services** that start automatically. Turning one off deletes nothing: programs use the same switch as Task Manager, tasks are disabled in Task Scheduler, services switch to “Manual” (they still start when a program needs them, and turning them back on restores the exact original setting). Antivirus, browser updaters (security fixes) and driver helpers (audio, graphics, wheels, pads) are marked red and never selected automatically. |
| **Updates** | Programs and drivers in clear sections – programs, graphics card, processor and chipset, audio and headsets, motherboard and BIOS, network, drives, devices, and Windows' own drivers (folded) – and a switch: **Everything / Recommended / No update needed / Unnecessary**. Every item has a coloured state, so you see at once what's worth doing. **Programs:** newer versions found by winget (Windows' official package manager) – tick them and click **Update selected programs**. **Drivers:** asks Windows Update which newer drivers are waiting and shows the official source for the rest (the NVIDIA / AMD / Intel apps, the motherboard maker's site). Windows Update offers that are *older* than what you have (common with NVIDIA) are marked as unnecessary. **Old driver copies** Windows keeps after updates (several GB with NVIDIA) are listed too and can be removed in *Caches & tools*. TidyScope never installs drivers itself – **Open Windows Update** takes you to Optional updates. The BIOS is shown with a warning to update it only by the maker's instructions. |
| **Duplicates** | Identical files (content comparison) or similar photos. Auto-select: "keep originals", the newest, the oldest, or copies in a chosen folder. Photo preview, replacing copies with hard links (the file stays in both places but takes up space once). |
| **Largest files** | The largest files on the drive (system folders, programs and development folders are skipped by default). |
| **Empty folders and shortcuts** | Folders without a single file and shortcuts that lead to programs that are gone. Right before deleting, the program checks again that the folder is still empty and the shortcut still broken. |
| **History** | A log of every deletion and a "total freed" counter. Restores files from the Recycle Bin exactly where they were and reinstalls uninstalled Python packages. |

Every list has a simple view by default – just what you need to decide: what it is, how much space it takes, when it was last used and what happens if you delete it. Turn on **Technical details** (Settings – the sliders icon at the bottom of the left rail) to also see paths, commands, versions, publishers and where each "last used" date comes from.

Right after opening you see the **results of the previous scan** with their date; they can be selected and deleted only once they are refreshed.

Also: a modern dark interface (glass panels, a “liquid” disk gauge on the Summary, smooth motion that respects
Windows' “reduce animations” setting), search in every list (Ctrl+F), a "Select" menu by risk or age, and an optional weekly reminder
(a notification only — it never deletes anything by itself), a copy of the settings in a file, and a **Copy report** button for
reporting problems (without your user name).

Once a day TidyScope asks GitHub for the number of the latest release and tells you when there is a newer one. It downloads
nothing and sends no data about you or your computer; you can switch it off in Settings.

## Safety

* Every item has a risk rating: **green** (programs will recreate it), **yellow** (read and decide),
  **red** (careful). The program never auto-selects red items.
* Every item explains *what it is*, *what happens if you delete it* and *how to restore it*.
* Before uninstalling programs, cleaning Windows or updating programs, TidyScope offers to create a **system
  restore point** (in administrator mode), so you can bring Windows back to how it was.
* Scanners skip the Windows folder, Program Files, AppData, git repositories and folders of installed programs.
* A **Protected** list — your folders, files and packages the program will never touch.
* A last line of defence inside the deletion code itself: a drive root, Windows, your account folder,
  Program Files and TidyScope itself can't be deleted even by mistake.
* **Recycle Bin** by default, a log of every operation, and restore in the History tab.

## Requirements

* Windows — tested on Windows 11
* [Python](https://www.python.org/downloads/) — tested on 3.13
* [pywebview](https://pypi.org/project/pywebview/) — the window; it uses Microsoft Edge WebView2, which is built into Windows 11
* optionally [Pillow](https://pypi.org/project/pillow/) — photo preview and finding similar photos
  (everything else works without it)

## How to run

### From source

```powershell
git clone https://github.com/Maciasssss/tidyscope.git
cd tidyscope
python -m pip install pywebview pillow    # pillow is optional
```

Then double-click **`Run TidyScope.bat`** (opens the program without a console window) or in a terminal:

```powershell
python -m tidyscope
```

Some items (Windows updates, the hibernation file, WSL disks) need administrator rights — the program has a
**"Run as administrator"** button for that.

### As a single `TidyScope.exe`

Double-click **`build_exe.bat`**. The script creates a separate `.venv-build` environment (it doesn't touch your
Python), checks the code, runs the tests and only if everything passes builds `TidyScope.exe` in the project folder.
The resulting file runs on computers without Python installed.

### Tests

```powershell
python -m unittest discover -s tests -t . -v
```

or double-click `run_tests.bat`. The tests work on temporary files — they don't touch your files, log or
Recycle Bin. One of them checks that every text in the program has an English translation.

## Where the program stores data

In its own folder (or in `%LOCALAPPDATA%\TidyScope` if the program folder isn't writable):

| File | Contents |
|---|---|
| `dziennik_usuniec.txt` | what was deleted, when and how |
| `odinstalowane_pakiety.txt` | uninstalled Python and npm packages (for reinstalling) |
| `ustawienia.json` | language, options, the Protected list, recently chosen folders |
| `ustawienia.kopia.json` | the previous version of the settings, used when the main file gets damaged |
| `bledy.log` | technical details of errors (appears only after one; never sent anywhere) |
| `poprzednie_wyniki.json` | the lists of the last scan, shown right after opening |
| `pamiec_pomiarow.json` | results of slow measurements and the number of the latest release |
| `ostatni_skan.json` | the last scan result for the Summary screen |

These files are in `.gitignore` — they are your data, not part of the code.

## How it's built

The code is split into layers (`ui` → `scanners` → `deletion` / `history` → `safety` → `utils`) and uses a few design
patterns: strategy + factory (ways of deleting), template method, a registry of cache sources, repository, facade.
Translations live in `tidyscope/i18n`. Details and how to add a new source or a new language:
[ARCHITECTURE.md](ARCHITECTURE.md).

## License

[MIT](LICENSE)
