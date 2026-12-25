"""Tłumaczenia na angielski: skanery (nazwy pozycji, „co to jest”, „co się stanie”, „jak przywrócić”)."""

TEXTS: dict[str, str] = {
    # scanners/caches.py
    "Następnym razem trzeba będzie pobrać to ponownie (potrzebny internet, chwilę dłużej).":
        "It will have to be downloaded again next time (needs internet, takes a bit longer).",
    "Pliki tymczasowe (Twoje konto)": "Temporary files (your account)",
    "Śmieci po instalatorach i programach, nieruszane od ponad {TEMP_MIN_AGE_DAYS} dni.":
        "Leftovers from installers and programs, untouched for over {TEMP_MIN_AGE_DAYS} days.",
    "Nic — programy tworzą takie pliki na bieżąco. Pliki w użyciu zostaną pominięte.":
        "Nothing — programs create these files as they go. Files in use will be skipped.",
    "Pliki tymczasowe Windows": "Windows temporary files",
    "Pliki tymczasowe systemu, nieruszane od ponad {TEMP_MIN_AGE_DAYS} dni.":
        "System temporary files, untouched for over {TEMP_MIN_AGE_DAYS} days.",
    "Nic. Bez uprawnień administratora część plików zostanie pominięta.":
        "Nothing. Without administrator rights some files will be skipped.",
    "Cache pip (Python)": "pip cache (Python)",
    "Paczki Pythona pobrane przez pip install.": "Python packages downloaded by pip install.",
    "Cache uv (Python)": "uv cache (Python)",
    "Paczki pobrane przez menedżer pakietów uv.": "Packages downloaded by the uv package manager.",
    "Cache Poetry (Python)": "Poetry cache (Python)",
    "Paczki pobrane przez Poetry.": "Packages downloaded by Poetry.",
    "Modele i dane Hugging Face": "Hugging Face models and data",
    "Pobrane modele AI i zbiory danych.": "Downloaded AI models and datasets.",
    "Programy, które z nich korzystają, pobiorą je ponownie — to mogą być gigabajty.":
        "Programs that use them will download them again — this can be gigabytes.",
    "Pobiorą się automatycznie przy następnym użyciu modelu (potrzebny internet).":
        "They will be downloaded automatically the next time the model is used (needs internet).",
    "Cache PyTorch": "PyTorch cache",
    "Pobrane wagi modeli PyTorch.": "Downloaded PyTorch model weights.",
    "Skrypty pobiorą wagi ponownie przy następnym uruchomieniu.":
        "Scripts will download the weights again the next time they run.",
    "Cache pre-commit": "pre-commit cache",
    "Środowiska narzędzia pre-commit.": "Environments of the pre-commit tool.",
    "Cache npm (Node.js)": "npm cache (Node.js)",
    "Paczki pobrane przez npm install.": "Packages downloaded by npm install.",
    "Cache Yarn (Node.js)": "Yarn cache (Node.js)",
    "Paczki pobrane przez Yarn.": "Packages downloaded by Yarn.",
    "Cache Cypress": "Cypress cache",
    "Programy testowe pobrane przez Cypress.": "Test runner binaries downloaded by Cypress.",
    "Testy Cypress nie ruszą, dopóki nie pobierzesz go ponownie.":
        "Cypress tests won't run until you download it again.",
    "Cache Pub (Dart/Flutter)": "Pub cache (Dart/Flutter)",
    "Paczki Dart/Flutter pobrane przez flutter pub get.": "Dart/Flutter packages downloaded by flutter pub get.",
    "Projekty Fluttera trzeba będzie odświeżyć poleceniem „flutter pub get”. Narzędzia zainstalowane przez "
    "„dart pub global activate” znikną.":
        "Flutter projects will need a “flutter pub get”. Tools installed with “dart pub global activate” "
        "will be removed.",
    "flutter pub get w każdym projekcie.": "flutter pub get in each project.",
    "Cache Gradle (Android/Java)": "Gradle cache (Android/Java)",
    "Biblioteki Androida/Javy pobrane przez Gradle.": "Android/Java libraries downloaded by Gradle.",
    "Następna kompilacja projektu Android/Flutter pobierze je od nowa i potrwa dłużej.":
        "The next Android/Flutter build will download them again and take longer.",
    "Pobrane wersje Gradle": "Downloaded Gradle versions",
    "Pełne wersje programu Gradle (np. gradle-9.3.1).": "Full Gradle distributions (e.g. gradle-9.3.1).",
    "Projekt pobierze swoją wersję Gradle przy następnej kompilacji (ok. 150 MB na wersję).":
        "A project will download its Gradle version on the next build (about 150 MB per version).",
    "Logi Gradle": "Gradle logs",
    "Dzienniki działania procesów Gradle.": "Logs of Gradle daemon processes.",
    "Nic — to tylko logi.": "Nothing — these are just logs.",
    "Cache NuGet (.NET)": "NuGet cache (.NET)",
    "Paczki .NET.": ".NET packages.",
    "Cache Go": "Go cache",
    "Cache kompilatora Go.": "Go compiler cache.",
    "Następna kompilacja potrwa dłużej.": "The next build will take longer.",
    "Przeglądarki Playwright": "Playwright browsers",
    "Przeglądarki (Chromium itp.) pobrane przez Playwright do automatyzacji i testów.":
        "Browsers (Chromium etc.) downloaded by Playwright for automation and testing.",
    "Skrypty Playwright nie ruszą, dopóki nie pobierzesz przeglądarek ponownie.":
        "Playwright scripts won't run until you download the browsers again.",
    "python -m playwright install  (albo: npx playwright install)":
        "python -m playwright install  (or: npx playwright install)",
    "Zrzuty awarii programów": "Program crash dumps",
    "Pliki .dmp tworzone, gdy program się wysypie.": ".dmp files created when a program crashes.",
    "Nic — przydają się tylko twórcom tych programów.": "Nothing — they are only useful to the program's developers.",
    "Raporty błędów Windows": "Windows error reports",
    "Archiwum raportów o awariach.": "Archive of crash reports.",
    "Nic — Windows już je wysłał albo nie są potrzebne.": "Nothing — Windows has already sent them or doesn't need them.",
    "Zapisane kawałki stron internetowych.": "Saved pieces of websites.",
    "Liczę: {name}…": "Measuring: {name}…",

    # scanners/dev_environment.py
    "Wczytuję pakiety Pythona: {python}": "Loading Python packages: {python}",
    "nieznany błąd": "unknown error",

    # scanners/devtools.py
    "Liczę stare rozszerzenia {editor}…": "Measuring old {editor} extensions…",
    "Stare wersje rozszerzeń {editor} ({count})": "Old {editor} extension versions ({count})",
    "Starsze wersje rozszerzeń, które {editor} zostawił po aktualizacji: {names}":
        "Older extension versions that {editor} left behind after updating: {names}",
    "Nic — {editor} używa nowszych wersji. Najlepiej zamknij {editor2} przed usuwaniem.":
        "Nothing — {editor} uses the newer versions. Best to close {editor2} before deleting.",
    "Nie trzeba — używane wersje zostają.": "No need — the versions in use stay.",
    "Liczę: {nice} {v}…": "Measuring: {nice} {v}…",
    "Dane starej wersji {nice} {v}": "Data of the old version {nice} {v}",
    "Ustawienia, logi i cache wersji {v}. Masz już nowszą wersję {nv}, która ma własne dane.":
        "Settings, logs and cache of version {v}. You already have the newer version {nv}, which has its own data.",
    "Jeśli nadal uruchamiasz {nice} {v}, straci swoje ustawienia. Nowsza wersja {nv} działa dalej.":
        "If you still run {nice} {v}, it will lose its settings. The newer version {nv} keeps working.",
    "Nie da się odtworzyć ustawień starej wersji (nowsza ma swoje).":
        "The old version's settings cannot be restored (the newer one has its own).",
    "Liczę emulator: {name}": "Measuring emulator: {name}",
    "Wirtualny telefon do testowania aplikacji ({value}).": "Virtual phone for testing apps ({value}).",
    " Od dawna nieużywany — prawdopodobnie zbędny.": " Not used for a long time — probably unnecessary.",
    "Emulator zniknie razem z zainstalowanymi w nim aplikacjami i danymi. Zamknij go przed usuwaniem.":
        "The emulator will be removed together with the apps and data installed in it. Close it before deleting.",
    "Android Studio → Device Manager → Create Virtual Device (utworzysz nowy, pusty).":
        "Android Studio → Device Manager → Create Virtual Device (creates a new, empty one).",
    "Liczę obraz systemu: {label}": "Measuring system image: {label}",
    "Przestaną się uruchamiać emulatory: {join}.": "These emulators will stop starting: {join}.",
    "Nic — żaden z Twoich emulatorów z niego nie korzysta.": "Nothing — none of your emulators uses it.",
    "Obraz systemu {label}": "System image {label}",
    "Obraz systemu Android, z którego Android Studio buduje emulatory.":
        "Android system image that Android Studio builds emulators from.",
    "Android Studio → SDK Manager → SDK Platforms → „Show Package Details” → zaznacz obraz systemu.":
        "Android Studio → SDK Manager → SDK Platforms → “Show Package Details” → tick the system image.",
    "Liczę cache Conda…": "Measuring the Conda cache…",
    "Cache pakietów Conda": "Conda package cache",
    "Pobrane archiwa i pakiety Conda (rozmiar to górna granica).":
        "Downloaded Conda archives and packages (the size is an upper limit).",
    "conda usunie tylko to, czego nie używa żadne środowisko (polecenie: conda clean --all).":
        "conda will only remove what no environment uses (command: conda clean --all).",
    "Pobierze się przy następnej instalacji.": "It will be downloaded on the next install.",
    "Pytam Dockera o zajęte miejsce…": "Asking Docker how much space it uses…",
    " Uwaga: Docker Desktop trzyma dane w pliku dysku WSL — Windows może pokazać wolne miejsce dopiero po jego "
    "zmniejszeniu (Docker Desktop → Troubleshoot → Clean / Purge data).":
        " Note: Docker Desktop keeps its data in a WSL disk file — Windows may only show the free space after that "
        "file is compacted (Docker Desktop → Troubleshoot → Clean / Purge data).",
    "Cache budowania Docker": "Docker build cache",
    "Warstwy pośrednie zapisane podczas budowania obrazów (docker build).":
        "Intermediate layers saved while building images (docker build).",
    "Odtworzy się przy następnym docker build.": "It will be recreated on the next docker build.",
    "Następne budowanie obrazów potrwa dłużej.": "The next image build will take longer.",
    "Nieużywane obrazy Docker": "Unused Docker images",
    "Obrazy, z których nie korzysta żaden kontener.": "Images not used by any container.",
    "docker pull <nazwa obrazu>": "docker pull <image name>",
    "Trzeba będzie je ponownie pobrać (docker pull) albo zbudować.":
        "They will have to be pulled (docker pull) or built again.",

    # scanners/duplicates.py
    "Przeglądam": "Scanning",
    "Porównuję zawartość plików: {done}/{total}": "Comparing file contents: {done}/{total}",
    "Porównuję zawartość plików: {done}/{total} — {basename}": "Comparing file contents: {done}/{total} — {basename}",
    "Zamieniam na dowiązania: {value}/{count}  {copy}": "Replacing with links: {value}/{count}  {copy}",
    "{basename}: leży na innym dysku niż oryginał": "{basename}: is on a different drive than the original",
    "{basename}: OneDrive nie obsługuje dowiązań — pominięto": "{basename}: OneDrive doesn't support links — skipped",
    "{basename}: plik programu albo systemu — nie łączę go z innymi":
        "{basename}: a program or system file — not linking it with others",
    "{basename}: plik zmienił się od czasu szukania": "{basename}: the file changed since the search",

    # scanners/large_files.py
    "obraz płyty": "disc image",
    "instalator / program": "installer / program",
    "archiwum": "archive",
    "wideo": "video",
    "audio": "audio",
    "zdjęcie / grafika": "photo / image",
    "dysk maszyny wirtualnej": "virtual machine disk",
    "model AI": "AI model",
    "kopia zapasowa": "backup",
    "zrzut pamięci": "memory dump",
    "log": "log",
    "dokument": "document",
    "poczta Outlook": "Outlook mail",
    "Nic ważnego — to zapis pamięci po awarii programu, potrzebny tylko do diagnozy.":
        "Nothing important — it's a memory snapshot after a program crash, only needed for diagnostics.",
    "Nic ważnego — to dziennik działania programu.": "Nothing important — it's a program's activity log.",
    "Jeśli program jest już zainstalowany, instalator nie jest potrzebny. Jeśli to program „przenośny” "
    "(bez instalacji), przestanie działać.":
        "If the program is already installed, the installer isn't needed. If it's a “portable” program "
        "(no installation), it will stop working.",
    "Zniknie obraz płyty (np. instalacja systemu albo gry). Zwykle da się go pobrać ponownie.":
        "The disc image will be gone (e.g. an OS or game installer). It can usually be downloaded again.",
    "Zniknie archiwum. Sprawdź, czy masz jego zawartość rozpakowaną.":
        "The archive will be gone. Check that you have its contents extracted.",
    "Zniknie model AI. Zwykle da się go pobrać ponownie, ale bywa duży.":
        "The AI model will be gone. It can usually be downloaded again, but it may be large.",
    "Zniknie kopia zapasowa — upewnij się, że już jej nie potrzebujesz.":
        "The backup will be gone — make sure you no longer need it.",

    # scanners/programs.py
    "Czytam listę zainstalowanych programów…": "Reading the list of installed programs…",
    "Liczę rozmiar: {name}": "Measuring size: {name}",
    "Nieznany wydawca": "Unknown publisher",
    "data instalacji nieznana": "install date unknown",
    "Inne programy mogą go potrzebować — usuwaj tylko, jeśli wiesz, że jest zbędny. ":
        "Other programs may need it — remove it only if you know it's unnecessary. ",
    "Program zostanie odinstalowany jego własnym deinstalatorem (to on zapyta o potwierdzenie).":
        "The program will be removed by its own uninstaller (which will ask for confirmation).",
    "Zainstaluj ponownie ze strony producenta albo ze sklepu Microsoft Store.":
        "Reinstall it from the vendor's website or from the Microsoft Store.",

    # scanners/projects.py
    "Środowisko Python (venv)": "Python environment (venv)",
    "Osobna instalacja Pythona {version} z pakietami dla tego projektu.":
        "A separate Python {version} installation with packages for this project.",
    "Python {version} — ZEPSUTE: Python, z którego powstało, już nie istnieje":
        "Python {version} — BROKEN: the Python it was created from no longer exists",
    "Nic — to środowisko i tak już nie działa.": "Nothing — this environment doesn't work anyway.",
    "python -m venv .venv, potem pip install -r requirements.txt":
        "python -m venv .venv, then pip install -r requirements.txt",
    "Python {version} — projekt ma listę pakietów": "Python {version} — the project has a package list",
    "Projekt nie uruchomi się, dopóki nie odtworzysz środowiska. Na wszelki wypadek zapiszę listę pakietów do "
    "requirements_tidyscope_backup.txt.":
        "The project won't run until you recreate the environment. Just in case, I'll save the package list to "
        "requirements_tidyscope_backup.txt.",
    "python -m venv .venv, potem .venv\\Scripts\\pip install -r requirements.txt":
        "python -m venv .venv, then .venv\\Scripts\\pip install -r requirements.txt",
    "Python {version} — brak pliku requirements.txt": "Python {version} — no requirements.txt file",
    "Projekt nie uruchomi się bez środowiska, a nie ma listy jego pakietów. Przed usunięciem zapiszę ją do "
    "requirements_tidyscope_backup.txt w folderze projektu.":
        "The project won't run without the environment, and it has no package list. Before deleting, I'll save "
        "one to requirements_tidyscope_backup.txt in the project folder.",
    "python -m venv .venv, potem .venv\\Scripts\\pip install -r requirements_tidyscope_backup.txt":
        "python -m venv .venv, then .venv\\Scripts\\pip install -r requirements_tidyscope_backup.txt",
    "ostatnie uruchomienie Pythona z tego środowiska": "last time Python from this environment ran",
    " — nieużywane od {value}": " — unused since {value}",
    "Przeszukuję: {cur}": "Searching: {cur}",
    "ostatnie wczytanie paczek przez Node.js": "last time Node.js loaded these packages",
    "ostatnia kompilacja / zmiana tych plików": "last build / change of these files",
    "Paczki Node.js (node_modules)": "Node.js packages (node_modules)",
    "Odtworzysz poleceniem: npm install": "Restore with: npm install",
    " (brak pliku package-lock)": " (no package-lock file)",
    "Biblioteki JavaScript pobrane dla tego projektu.": "JavaScript libraries downloaded for this project.",
    "Projekt nie uruchomi się, dopóki nie wpiszesz „npm install”.": "The project won't run until you type “npm install”.",
    " Bez pliku package-lock.json mogą się pobrać trochę inne wersje.":
        " Without a package-lock.json file, slightly different versions may be downloaded.",
    "npm install  (w folderze projektu)": "npm install  (in the project folder)",
    "Pliki budowania Flutter/Dart": "Flutter/Dart build files",
    "Odtworzą się przy: flutter pub get / flutter run": "Recreated by: flutter pub get / flutter run",
    "Skompilowane wersje aplikacji (np. pliki .apk) i pliki pośrednie.":
        "Compiled app builds (e.g. .apk files) and intermediate files.",
    "Następne uruchomienie projektu skompiluje go od nowa (pierwszy raz potrwa dłużej).":
        "The next run will rebuild the project from scratch (the first time takes longer).",
    "flutter pub get, potem flutter run — odtworzą się same.": "flutter pub get, then flutter run — they come back by themselves.",
    "Pliki budowania Rust (target)": "Rust build files (target)",
    "Odtworzą się przy: cargo build": "Recreated by: cargo build",
    "Skompilowane pliki projektu Rust.": "Compiled files of a Rust project.",
    "Cache importu Godot (.godot)": "Godot import cache (.godot)",
    "Godot odtworzy go przy otwarciu projektu": "Godot recreates it when the project is opened",
    "Zaimportowane zasoby gry.": "Imported game assets.",
    "Pierwsze otwarcie projektu w Godocie potrwa dłużej.": "The first time you open the project in Godot will take longer.",
    "Otwórz projekt w Godocie — odtworzy się sam.": "Open the project in Godot — it will be recreated.",
    "Cache Unity (Library, Temp, obj)": "Unity cache (Library, Temp, obj)",
    "Unity odtworzy je przy otwarciu projektu": "Unity recreates them when the project is opened",
    "Zaimportowane zasoby i pliki pośrednie Unity.": "Imported assets and intermediate Unity files.",
    "Pierwsze otwarcie projektu w Unity może potrwać nawet kilkadziesiąt minut.":
        "The first time you open the project in Unity may take tens of minutes.",
    "Otwórz projekt w Unity — odtworzy się sam.": "Open the project in Unity — it will be recreated.",
    "Liczę rozmiar: {value}": "Measuring size: {value}",
    "(w całym przeszukanym folderze)": "(across the whole searched folder)",
    "Liczę rozmiar folderów __pycache__…": "Measuring __pycache__ folders…",
    "Foldery __pycache__ ({count} szt.)": "__pycache__ folders ({count})",
    "Skompilowany Python – odtworzy się sam": "Compiled Python – recreated automatically",
    "Skompilowane wersje skryptów Pythona, tworzone automatycznie.":
        "Compiled versions of Python scripts, created automatically.",
    "Nic — Python utworzy je ponownie przy uruchomieniu skryptów.":
        "Nothing — Python recreates them when the scripts run.",
    "Cache narzędzi Python ({count} szt.)": "Python tool caches ({count})",
    "Pamięć podręczna narzędzi do testów i sprawdzania kodu.": "Caches of testing and code-checking tools.",
    "Nic — następne uruchomienie testów potrwa odrobinę dłużej.": "Nothing — the next test run will take a little longer.",

    # scanners/python_packages.py
    "Szukam importów w Twoim kodzie: {count} plików…  {cur}": "Looking for imports in your code: {count} files…  {cur}",
    "Narzędzie do instalowania pakietów — zostaw": "Package installer tool — keep it",
    "Bez niego nie zainstalujesz ani nie usuniesz żadnego pakietu.":
        "Without it you can't install or remove any package.",
    "W starym kodzie ({where}) — Python nie ładował go: {when}": "In old code ({where}) — Python hasn't loaded it: {when}",
    "Importują go Twoje pliki (np. {file}), ale Python nie ładował go: {when}. Jeśli tych skryptów już nie "
    "uruchamiasz, możesz go usunąć.":
        "Your files import it (e.g. {file}), but Python hasn't loaded it: {when}. If you no longer run those "
        "scripts, you can remove it.",
    "Używany w Twoim kodzie: {where}": "Used in your code: {where}",
    "Przestaną działać Twoje pliki, które go importują, np. {file}": "Your files that import it will stop working, e.g. {file}",
    "Kod go nie importuje, ale Python ładował go {when}": "Not imported by your code, but Python loaded it {when}",
    "Żaden Twój plik go nie importuje, a mimo to Python ładował go {when} — może go używać jakieś narzędzie albo "
    "skrypt spoza przeszukanego folderu. Sprawdź, zanim usuniesz.":
        "None of your files import it, yet Python loaded it {when} — some tool or a script outside the searched "
        "folder may use it. Check before removing.",
    "NIEUŻYWANY — potrzebny tylko nieużywanym: {short}": "UNUSED — needed only by unused: {short}",
    "Twój kod z niego nie korzysta. Przestaną działać tylko pakiety, których też nie używasz: {short}.":
        "Your code doesn't use it. Only packages you don't use either will stop working: {short}.",
    "NIEUŻYWANY w kodzie — ma też polecenie „{command}”": "UNUSED in code — it also has the “{command}” command",
    "Żaden Twój plik go nie importuje. Przestaną działać jego polecenia w terminalu: {commands}.":
        "None of your files import it. Its terminal commands will stop working: {commands}.",
    "OSIEROCONY i nieużywany": "ORPHANED and unused",
    "Nic — żaden pakiet go nie potrzebuje i żaden Twój plik go nie importuje.":
        "Nothing — no package needs it and none of your files import it.",
    "NIEUŻYWANY — żaden Twój plik go nie importuje": "UNUSED — none of your files import it",
    "W przeszukanym folderze nic go nie importuje. Jeśli używasz go w skryptach gdzie indziej, przestaną działać.":
        "Nothing in the searched folder imports it. If you use it in scripts elsewhere, they will stop working.",
    "Potrzebny dla: {short}": "Needed by: {short}",
    "Przestaną działać pakiety, które go potrzebują: {names}.": "Packages that need it will stop working: {names}.",
    "Zainstalowany przez Ciebie — nic od niego nie zależy": "Installed by you — nothing depends on it",
    "Przestaną działać Twoje skrypty, które go importują (inne pakiety go nie potrzebują).":
        "Your scripts that import it will stop working (other packages don't need it).",
    "OSIEROCONY — była to zależność, ale nic już go nie używa": "ORPHANED — it was a dependency, but nothing uses it now",
    "Nic — żaden inny pakiet go nie używa, a Ty nie instalowałeś go bezpośrednio.":
        "Nothing — no other package uses it and you didn't install it directly.",
    "Nic od niego nie zależy": "Nothing depends on it",
    "Przestaną działać skrypty, które go importują.": "Scripts that import it will stop working.",

    # scanners/similar_photos.py
    "Do szukania podobnych zdjęć potrzebna jest biblioteka Pillow (jest dołączona do TidyScope.exe; w Pythonie: "
    "pip install pillow).":
        "Finding similar photos needs the Pillow library (it is bundled with TidyScope.exe; in Python: "
        "pip install pillow).",
    "Szukam zdjęć": "Looking for photos",
    "Porównuję wygląd zdjęć: {value}/{count}": "Comparing how photos look: {value}/{count}",

    # scanners/space.py
    "Nie usuwaj ręcznie. Miejsce odzyskasz w Ustawienia → System → Magazyn → Pliki tymczasowe.":
        "Don't delete by hand. Free up space in Settings → System → Storage → Temporary files.",
    "Magazyn składników Windows (kopie plików systemowych).": "Windows component store (copies of system files).",
    "Nie usuwaj ręcznie — zmniejsza go Oczyszczanie dysku → „Oczyść pliki systemowe”.":
        "Don't delete by hand — Disk Cleanup → “Clean up system files” shrinks it.",
    "Pobrane aktualizacje Windows.": "Downloaded Windows updates.",
    "Wyczyścisz w Ustawienia → System → Magazyn → Pliki tymczasowe → Oczyszczanie Windows Update.":
        "Clean it in Settings → System → Storage → Temporary files → Windows Update Cleanup.",
    "Instalatory zainstalowanych programów.": "Installers of installed programs.",
    "Nie usuwaj ręcznie — programy mogłyby przestać się aktualizować i odinstalowywać.":
        "Don't delete by hand — programs could stop updating and uninstalling.",
    "Zainstalowane programy.": "Installed programs.",
    "Niepotrzebne programy odinstaluj w Ustawienia → Aplikacje.": "Uninstall programs you don't need in Settings → Apps.",
    "Zainstalowane programy (32-bitowe).": "Installed programs (32-bit).",
    "Wspólne dane programów.": "Shared program data.",
    "Nie usuwaj ręcznie.": "Don't delete by hand.",
    "Konta użytkowników.": "User accounts.",
    "Rozwiń swój folder, żeby zobaczyć, co w nim zajmuje miejsce.": "Expand your folder to see what takes up space in it.",
    "Dane i ustawienia programów na Twoim koncie.": "Program data and settings in your account.",
    "Cache z AppData wyczyścisz w zakładce „Cache i narzędzia”.": "Clean AppData caches in the “Caches & tools” tab.",
    "Kosz.": "Recycle Bin.",
    "Opróżnisz go przyciskiem „Opróżnij Kosz…” na górze okna.":
        "Empty it with the “Empty Recycle Bin…” button at the top of the window.",
    "Punkty przywracania systemu.": "System restore points.",
    "Ich rozmiar ustawisz w: Panel sterowania → Ochrona systemu → Konfiguruj.":
        "Set their size in: Control Panel → System Protection → Configure.",
    "Pliki tymczasowe.": "Temporary files.",
    "Wyczyścisz je w zakładce „Cache i narzędzia”.": "Clean them in the “Caches & tools” tab.",
    "Pobrane pliki.": "Downloaded files.",
    "Często leżą tu zapomniane instalatory — zobacz zakładkę „Największe pliki”.":
        "Forgotten installers often sit here — see the “Largest files” tab.",
    "Pulpit.": "Desktop.",
    "Dokumenty.": "Documents.",
    "Muzyka.": "Music.",
    "Wideo.": "Videos.",
    "Obrazy i zdjęcia.": "Pictures and photos.",
    "Sprawdź powtórzone zdjęcia w zakładce „Duplikaty”.": "Check for repeated photos in the “Duplicates” tab.",
    "Pliki OneDrive.": "OneDrive files.",
    "UWAGA: ten deinstalator nie pyta o potwierdzenie — zacznie usuwać od razu, gdy klikniesz „Tak” w TidyScope.":
        "WARNING: this uninstaller doesn't ask for confirmation — it starts removing as soon as you click “Yes” in "
        "TidyScope.",
    "Pliki „tylko w chmurze” nie zajmują dysku i nie są tu liczone.":
        "“Online-only” files don't take up disk space and aren't counted here.",
    "Emulatory Androida.": "Android emulators.",
    "Pojedyncze emulatory usuniesz w zakładce „Cache i narzędzia”.": "Remove individual emulators in the “Caches & tools” tab.",
    "Cache i pobrane wersje Gradle (Android/Java).": "Gradle cache and downloaded versions (Android/Java).",
    "Wyczyścisz w zakładce „Cache i narzędzia”.": "Clean it in the “Caches & tools” tab.",
    "Cache różnych narzędzi (np. modele AI).": "Caches of various tools (e.g. AI models).",
    "Zobacz zakładkę „Cache i narzędzia”.": "See the “Caches & tools” tab.",
    "Rozszerzenia edytora VS Code.": "VS Code extensions.",
    "Stare wersje rozszerzeń pokaże zakładka „Cache i narzędzia”.": "The “Caches & tools” tab shows old extension versions.",
    "Paczki Node.js projektu.": "The project's Node.js packages.",
    "Usuniesz je w zakładce „Programowanie” (odtworzysz: npm install).":
        "Remove them in the “Development” tab (restore with: npm install).",
    "Środowisko Pythona projektu.": "The project's Python environment.",
    "Usuniesz je w zakładce „Programowanie”.": "Remove it in the “Development” tab.",
    "Prawdopodobnie Flutter SDK.": "Probably the Flutter SDK.",
    "Nie usuwaj, jeśli robisz aplikacje we Flutterze.": "Don't delete it if you build Flutter apps.",
    "Prawdopodobnie Android SDK.": "Probably the Android SDK.",
    "Obrazy emulatorów usuniesz w zakładce „Cache i narzędzia”.": "Remove emulator images in the “Caches & tools” tab.",
    "Przeglądarki Playwright.": "Playwright browsers.",
    "Cache pip (Python).": "pip cache (Python).",
    "Cache npm (Node.js).": "npm cache (Node.js).",
    "Dane Dockera.": "Docker data.",
    "Nieużywane obrazy usuniesz w zakładce „Cache i narzędzia” (gdy Docker działa).":
        "Remove unused images in the “Caches & tools” tab (while Docker is running).",
    "Zrzuty awarii programów.": "Program crash dumps.",
    "Gry ze Steam.": "Steam games.",
    "Gry odinstalujesz w Steamie.": "Uninstall games in Steam.",
    "Gry z aplikacji Xbox / Microsoft Store.": "Games from the Xbox app / Microsoft Store.",
    "Gry odinstalujesz w aplikacji Xbox albo w Ustawienia → Aplikacje.": "Uninstall games in the Xbox app or in Settings → Apps.",
    "Dyski Linuksa (WSL) albo Dockera.": "Linux (WSL) or Docker disks.",
    "Usuwaj przez Docker Desktop (Troubleshoot → Clean / Purge data) albo polecenia wsl — nie ręcznie.":
        "Remove through Docker Desktop (Troubleshoot → Clean / Purge data) or wsl commands — not by hand.",
    "Plik wymiany pamięci Windows.": "Windows page file.",
    "Nie usuwaj — Windows go potrzebuje.": "Don't delete — Windows needs it.",
    "Plik hibernacji.": "Hibernation file.",
    "Ustawienia i cache środowiska programistycznego.": "Settings and cache of a development environment.",
    "Stare wersje pokaże zakładka „Cache i narzędzia”.": "The “Caches & tools” tab shows old versions.",
    "Liczę rozmiary folderów: {count} plików…  {cur}": "Measuring folder sizes: {count} files…  {cur}",

    # scanners/toolchains.py
    "Pakiety npm: {d}": "npm packages: {d}",
    "Odinstalujesz w Ustawienia → Aplikacje → Zainstalowane aplikacje.":
        "Uninstall in Settings → Apps → Installed apps.",
    "Liczę: {name}": "Measuring: {name}",
    "nvm uninstall — usunie tę wersję Node.js.": "nvm uninstall — removes this Node.js version.",
    "rustup toolchain uninstall — usunie tę wersję Rusta.": "rustup toolchain uninstall — removes this Rust version.",
    "Usuń folder ręcznie tylko wtedy, gdy nie robisz już aplikacji we Flutterze.":
        "Delete the folder by hand only if you no longer build Flutter apps.",

    # scanners/walk.py
    "{label}: {count} plików…  {cur}": "{label}: {count} files…  {cur}",

    # scanners/windows_cleanup.py
    " Wymaga uruchomienia TidyScope jako administrator.": " Requires running TidyScope as administrator.",
    "Liczę pobrane aktualizacje Windows…": "Measuring downloaded Windows updates…",
    "Pobrane aktualizacje Windows": "Downloaded Windows updates",
    "Pliki instalacyjne aktualizacji, które Windows już zainstalował.":
        "Installation files of updates that Windows has already installed.",
    "Nic — Windows pobierze ponownie to, czego jeszcze potrzebuje.":
        "Nothing — Windows will download again whatever it still needs.",
    "Liczę cache Delivery Optimization…": "Measuring the Delivery Optimization cache…",
    "Cache Delivery Optimization": "Delivery Optimization cache",
    "Kawałki aktualizacji, które Windows trzyma, żeby dzielić się nimi z innymi komputerami.":
        "Pieces of updates that Windows keeps to share with other computers.",
    "Nic ważnego — aktualizacje po prostu pobiorą się z internetu.":
        "Nothing important — updates will simply download from the internet.",
    "Plik hibernacji (hiberfil.sys)": "Hibernation file (hiberfil.sys)",
    "Zapis pamięci RAM na dysku — do hibernacji i szybkiego uruchamiania.":
        "A copy of RAM on disk — used for hibernation and Fast Startup.",
    "Wyłączy hibernację i „szybkie uruchamianie”. Komputer po wyłączeniu będzie startował odrobinę wolniej.":
        "Turns off hibernation and “Fast Startup”. After a shutdown the computer will start a little slower.",
    "W terminalu administratora: powercfg /hibernate on": "In an administrator terminal: powercfg /hibernate on",
    "Linux (WSL)": "Linux (WSL)",
    "Dysk {owner}: {name}": "{owner} disk: {name}",
    "Plik dysku {owner}. Rośnie, gdy coś zapisujesz, ale sam się nie zmniejsza po usunięciu danych — zmniejszenie "
    "odzyska tylko to puste miejsce (rozmiar to górna granica).":
        "The {owner} disk file. It grows as you write data but doesn't shrink by itself when data is deleted — "
        "compacting only reclaims that empty space (the size is an upper limit).",
    "Na chwilę zamknę WSL i {owner}; Twoje dane w środku zostają. Zamknij Docker Desktop przed startem.":
        "I'll briefly shut down WSL and {owner}; your data inside stays. Close Docker Desktop before starting.",
    "Nic nie znika — to tylko zmniejszenie pliku.": "Nothing is removed — the file is only compacted.",

    # scanners/programs.py – programs and games
    "Czytam gry ze Steam, Epic Games i Xbox…": "Reading games from Steam, Epic Games and Xbox…",
    "Wydawca": "Publisher",
    "Wersja": "Version",
    "Biblioteka albo sterownik, z którego korzystają inne programy.":
        "A library or driver that other programs use.",
    "Gra ({publisher}).": "A game ({publisher}).",
    "Gra.": "A game.",
    "Program ({publisher}).": "A program ({publisher}).",
    "Program.": "A program.",
    "Gra": "Game",
    "Gra zostanie odinstalowana jej własnym deinstalatorem (on zapyta o potwierdzenie). Zapisy gier są zwykle w "
    "chmurze albo w folderze Dokumenty — sprawdź, zanim usuniesz. ":
        "The game will be removed by its own uninstaller (which will ask for confirmation). Game saves are usually "
        "in the cloud or in the Documents folder — check before deleting. ",
    "Wspólne pliki, których potrzebują gry ze Steam.": "Shared files that Steam games need.",
    "Steam zarządza nimi sam — nie usuwaj ich ręcznie.": "Steam manages them itself — don't delete them by hand.",
    "Steam pobierze je, gdy będą potrzebne.": "Steam downloads them when they're needed.",
    "Przekażę ją do odinstalowania aplikacji {source} — to ona zapyta o potwierdzenie. Zapisy gier są zwykle w "
    "chmurze albo w folderze Dokumenty.":
        "I'll hand it over to {source} to uninstall — it will ask for confirmation. Game saves are usually in the "
        "cloud or in the Documents folder.",
    "Tę grę odinstalujesz w aplikacji {source} — TidyScope pokazuje, ile zajmuje i kiedy w nią grano.":
        "Uninstall this game in the {source} app — TidyScope shows how much space it takes and when it was played.",
    "Źródło": "Source",
    "Ostatnia aktualizacja": "Last updated",
    "Uruchomienia": "Launches",
    "{source} nie zapisał żadnego uruchomienia": "{source} has no record of it being launched",
    "Gra z aplikacji {source}.": "A game from {source}.",
    "Zainstaluj ją ponownie w aplikacji {source} (pobierze się tyle danych, ile zajmuje teraz).":
        "Reinstall it in {source} (it will download as much data as it takes now).",
    "Gra: {name}": "Game: {name}",

    # scanners/drivers.py
    "Karta graficzna": "Graphics card",
    "Bluetooth": "Bluetooth",
    "Inne urządzenia": "Other devices",

    # scanners/gpu_game_caches.py
    "Skompilowane shadery gier zapisane przez {vendor} — przyspieszają ładowanie gier.":
        "Compiled game shaders saved by {vendor} — they make games load faster.",
    "Usuwam tylko pliki nieużywane od ponad {days} dni — gry, w które grasz teraz, zachowają swój cache. Dawno "
    "nieuruchamiane gry przy następnym starcie przygotują shadery od nowa (pierwsze uruchomienie potrwa dłużej).":
        "I only delete files unused for over {days} days — the games you play now keep their cache. Games you haven't "
        "run for a long time rebuild their shaders on the next start (the first launch takes longer).",
    "Cache shaderów NVIDIA (DirectX)": "NVIDIA shader cache (DirectX)",
    "sterownik NVIDIA": "the NVIDIA driver",
    "Cache shaderów NVIDIA (OpenGL/Vulkan)": "NVIDIA shader cache (OpenGL/Vulkan)",
    "Cache shaderów AMD": "AMD shader cache",
    "sterownik AMD": "the AMD driver",
    "Cache shaderów Intel": "Intel shader cache",
    "sterownik Intel": "the Intel driver",
    "Cache shaderów DirectX (Windows)": "DirectX shader cache (Windows)",
    "Windows (DirectX)": "Windows (DirectX)",
    "Cache shaderów Steam": "Steam shader cache",
    "Pozostałości instalatorów sterowników": "Driver installer leftovers",
    "Rozpakowane pliki instalacyjne sterowników NVIDIA i AMD (C:\\NVIDIA, C:\\AMD) — zostają po instalacji.":
        "Unpacked NVIDIA and AMD driver installer files (C:\\NVIDIA, C:\\AMD) — left behind after installing.",
    "Nic — zainstalowane sterowniki działają dalej. Nowy instalator rozpakuje się sam, gdy będzie potrzebny.":
        "Nothing — the installed drivers keep working. A new installer unpacks itself when it's needed.",
    "Pobrane sterowniki NVIDIA": "Downloaded NVIDIA drivers",
    "Sterowniki pobrane przez aplikację NVIDIA — już zainstalowane albo czekające na instalację.":
        "Drivers downloaded by the NVIDIA app — already installed or waiting to be installed.",
    "Aplikacja NVIDIA pobierze sterownik ponownie, jeśli będzie potrzebny.":
        "The NVIDIA app will download the driver again if it's needed.",
    "Niedokończone pobierania Steam": "Unfinished Steam downloads",
    "Pliki pobierania i aktualizacji gier, które Steam zostawił (np. po przerwanej aktualizacji).":
        "Game download and update files Steam left behind (e.g. after an interrupted update).",
    "Usuwam tylko pliki nieruszane od tygodnia. Jeśli wstrzymałeś pobieranie gry, Steam zacznie je od nowa. Najlepiej "
    "zamknij Steam przed czyszczeniem.":
        "I only delete files untouched for a week. If you paused a game download, Steam will start it again. Best to "
        "close Steam before cleaning.",
    "Steam pobierze brakujące pliki przy następnej aktualizacji.": "Steam downloads the missing files on the next update.",

    # scanners/windows_cleanup.py – Windows.old and the component store
    "Liczę poprzednią instalację Windows (Windows.old)…": "Measuring the previous Windows installation (Windows.old)…",
    "Poprzednia instalacja Windows (Windows.old)": "Previous Windows installation (Windows.old)",
    "Kopia poprzedniej wersji Windows, zostawiona po dużej aktualizacji, żeby dało się do niej wrócić.":
        "A copy of the previous Windows version, kept after a big update so you can go back to it.",
    "Nie da się już cofnąć ostatniej dużej aktualizacji Windows (Windows i tak usuwa ten folder sam po ok. 10 dniach). "
    "Usuwa go oficjalne Oczyszczanie dysku Windows.":
        "You can no longer roll back the last big Windows update (Windows removes this folder itself after about 10 "
        "days anyway). It's removed by Windows' own Disk Cleanup.",
    "Nie da się — po usunięciu powrót do poprzedniej wersji Windows nie będzie możliwy.":
        "It can't be — once removed, going back to the previous Windows version won't be possible.",
    "Stare składniki systemu Windows (WinSxS)": "Old Windows components (WinSxS)",
    "Starsze wersje plików systemowych, które Windows trzyma po aktualizacjach.":
        "Older versions of system files that Windows keeps after updates.",
    "Windows usunie wersje zastąpione przez nowsze (oficjalne narzędzie DISM, potrwa kilka minut). Zainstalowanych już "
    "aktualizacji nie da się potem odinstalować.":
        "Windows removes versions replaced by newer ones (the official DISM tool, takes a few minutes). Updates that "
        "are already installed can't be uninstalled afterwards.",
    "Nie trzeba — działająca wersja systemu zostaje.": "No need — the working version of the system stays.",

    # scanners/startup.py, scanners/winget.py
    "Czytam programy uruchamiane razem z Windows…": "Reading programs that start with Windows…",
    "winget nie jest zainstalowany (aplikacja „Instalator aplikacji” ze sklepu Microsoft).":
        "winget isn't installed (the “App Installer” app from the Microsoft Store).",
    # scanners/leftovers.py, startup.py (tasks, services), windows_cleanup.py (hibernation)
    "Folder trafi do Kosza. Mogą w nim być ustawienia albo zapisy gier — jeśli planujesz wrócić do tego programu, zostaw go.":
        "The folder goes to the Recycle Bin. It may hold settings or game saves – if you plan to come back to this program, keep it.",
    "Folder z plikami programu w {where}, którego nie ma na liście zainstalowanych programów. Może to pozostałość po odinstalowanym programie albo program bez instalatora (przenośny).":
        "A folder with program files in {where} that isn't on the list of installed programs. It may be left over from an uninstalled program, or a program without an installer (portable).",
    "Folder w {where}, z którego nie korzysta żaden zainstalowany program — zwykle zostaje po odinstalowaniu (ustawienia, dane, logi).":
        "A folder in {where} that no installed program uses – it's usually left behind after uninstalling (settings, data, logs).",
    "W środku są zapisy gry — po usunięciu stracisz postępy, jeśli gra nie trzyma ich w chmurze. Folder trafi do Kosza.":
        "It contains game saves – deleting it loses your progress unless the game keeps saves in the cloud. The folder goes to the Recycle Bin.",
    "Przywróć go z Kosza.":
        "Restore it from the Recycle Bin.",
    "Pozostałość: {name}":
        "Leftover: {name}",
    "Szukam pozostałości po odinstalowanych programach…":
        "Looking for leftovers of uninstalled programs…",
    "Nie usuwaj — Windows go potrzebuje. Rozmiar dobiera sam (zależy od pamięci RAM); zmienić go można w Ustawieniach zaawansowanych systemu → Wydajność → Pamięć wirtualna, ale zwykle lepiej zostawić ustawienie automatyczne.":
        "Don't delete it – Windows needs it. Windows picks its size (it depends on RAM); you can change it in Advanced system settings → Performance → Virtual memory, but the automatic setting is usually best.",
    "Zmniejszysz go albo wyłączysz w zakładce „Cache i narzędzia” (tryb administratora).":
        "You can shrink or turn it off in the “Caches & tools” tab (administrator mode).",
    "przy logowaniu":
        "at sign-in",
    "przy starcie Windows":
        "when Windows starts",
    "codziennie":
        "every day",
    "co tydzień":
        "every week",
    "co miesiąc":
        "every month",
    "o ustalonej porze":
        "at a set time",
    "gdy komputer nic nie robi":
        "when the computer is idle",
    "po zdarzeniu w systemie":
        "after a system event",
    "po zalogowaniu albo odblokowaniu":
        "after sign-in or unlock",
    "po zainstalowaniu":
        "after installation",
    "Czytam zadania w tle i usługi…":
        "Reading background tasks and services…",
    "Zmniejszenie pliku hibernacji (szybkie uruchamianie zostaje)":
        "Shrink the hibernation file (fast startup stays)",
    "Plik hibernacji o połowę mniejszy: Windows dalej uruchamia się szybko, znika tylko opcja „Hibernuj” w menu zasilania.":
        "A hibernation file half the size: Windows still starts fast, only the “Hibernate” option disappears from the power menu.",
    "Nie da się hibernować komputera (rzadko używane na komputerach stacjonarnych). Szybkie uruchamianie działa jak dotąd.":
        "The computer can't hibernate (rarely used on desktop PCs). Fast startup works as before.",
    "W terminalu administratora: powercfg /hibernate /type full":
        "In an administrator terminal: powercfg /hibernate /type full",
    # scanners/startup.py (readable task names)
    "Brave — aktualizacje przeglądarki":
        "Brave – browser updates",
    "Microsoft Edge — aktualizacje przeglądarki":
        "Microsoft Edge – browser updates",
    "Google — aktualizacje (Chrome i inne programy Google)":
        "Google – updates (Chrome and other Google programs)",
    "NVIDIA — sprawdzanie nowych sterowników":
        "NVIDIA – checking for new drivers",
    "NVIDIA App — aktualizacje":
        "NVIDIA App – updates",
    "OneDrive — aktualizacje":
        "OneDrive – updates",
    "OneDrive — raporty o działaniu":
        "OneDrive – usage reports",
    "OneDrive — uruchamianie przy logowaniu":
        "OneDrive – start at sign-in",
    "{vendor} — aktualizacje":
        "{vendor} – updates",
    "karta graficzna":
        "graphics card",
    "dźwięk":
        "audio",
    "sieć":
        "network",
    "urządzenie (mysz, klawiatura, pad)":
        "device (mouse, keyboard, gamepad)",
    "USB":
        "USB",
    "płyta główna i chipset":
        "motherboard and chipset",
    "dodatek do sterownika":
        "driver extension",
    "składnik sterownika":
        "driver component",
    "efekty dźwięku":
        "audio effects",
    "kamera":
        "camera",
    "drukarka":
        "printer",
    "Windows usunie tę wersję ze swojego magazynu sterowników (oficjalne narzędzie pnputil). Sterownika, którego używa jakieś urządzenie, Windows nie pozwoli usunąć. Stracisz tylko możliwość cofnięcia sterownika do tej wersji.":
        "Windows removes this version from its driver store (the official pnputil tool). Windows won't let a driver that a device is using be removed. You only lose the option to roll the driver back to this version.",
    "Starszą wersję pobierzesz w razie potrzeby ze strony producenta (np. archiwum sterowników NVIDIA).":
        "If you ever need the older version, download it from the maker's site (e.g. NVIDIA's driver archive).",
    "Szukam starych wersji sterowników…":
        "Looking for old driver versions…",
    "Stara wersja sterownika: {label} {version}":
        "Old driver version: {label} {version}",
    "Kopia starszej wersji sterownika z {date}, którą Windows trzyma po aktualizacji. Żadne urządzenie jej nie używa — działa nowsza wersja.":
        "A copy of an older driver version from {date} that Windows keeps after an update. No device uses it – a newer version is running.",
    "Zalecana":
        "Recommended",
    "Nie sprawdzono":
        "Not checked",
    "Aktualny":
        "Up to date",
    "Automatycznie":
        "Automatic",
    "Zbędne":
        "Unnecessary",
    "Zalecane":
        "Recommended",
    "Nie wymaga aktualizacji":
        "No update needed",
    "Procesor i chipset":
        "Processor and chipset",
    "Dźwięk i słuchawki":
        "Audio and headsets",
    "Płyta główna i BIOS":
        "Motherboard and BIOS",
    "Sieć i Bluetooth":
        "Network and Bluetooth",
    "Dyski":
        "Drives",
    "Mysz, klawiatura, pady, kamera i USB":
        "Mouse, keyboard, gamepads, camera and USB",
    "Systemowe (sterowniki Windows)":
        "System (Windows drivers)",
    "Jeśli urządzenie działa dobrze, nie musisz nic robić.":
        "If the device works well, there's nothing you need to do.",
    "Aktualny — Windows Update nie ma nowszej wersji":
        "Up to date – Windows Update has no newer version",
    "Kliknij „Sprawdź aktualizacje”, gdy będziesz mieć internet.":
        "Click “Check for updates” when you're online.",
    "Urządzenie wirtualne — nie wymaga aktualizacji":
        "Virtual device – no update needed",
    "To nie jest sprzęt, tylko część Windows albo programu (VPN, maszyny wirtualne). Aktualizuje się razem z nimi.":
        "This isn't hardware but part of Windows or of a program (VPN, virtual machines). It's updated together with them.",
    "Stary, ale Windows Update nie ma nowszego (z {year})":
        "Old, but Windows Update has nothing newer (from {year})",
    "Procesor nie ma osobnego sterownika — poprawki dostarczają Windows Update i BIOS płyty głównej. Sterowniki chipsetu znajdziesz w tej samej sekcji.":
        "A processor has no driver of its own – fixes come through Windows Update and the motherboard's BIOS. Chipset drivers are in the same section.",
    "Żadne urządzenie jej nie używa — działa nowsza wersja. Usuniesz ją w zakładce „Cache i narzędzia” (w trybie administratora) — przycisk „Pokaż, gdzie usunąć stare kopie”.":
        "No device uses it – a newer version is running. You can remove it in the “Caches & tools” tab (in administrator mode) – the “Show where to remove old copies” button.",
    "Proponowana przez Windows Update":
        "Offered by Windows Update",
    "Nie instaluj — masz już tę albo nowszą wersję (zwykle od producenta). Windows Update proponuje ją, bo nie zna sterownika producenta.":
        "Don't install it – you already have this or a newer version (usually from the maker). Windows Update offers it because it doesn't know the maker's driver.",
    "Stara kopia sterownika: {label}":
        "Old driver copy: {label}",
    "Zbędna kopia w magazynie sterowników — {size}":
        "Unneeded copy in the driver store – {size}",
    "Zbędna — nie nowsza niż zainstalowana ({version})":
        "Unnecessary – not newer than the installed one ({version})",
    # 1.4
    "Strony załadują się raz trochę wolniej. Hasła, historia i zakładki ZOSTAJĄ. Najlepiej zamknij {name}.":
        "Pages will load a bit slower once. Passwords, history and bookmarks STAY. It's best to close {name} first.",
    "Pliki, które strony (np. YouTube, dokumenty online, komunikatory) zapisały, żeby szybciej się otwierać i działać bez internetu.":
        "Files that websites (e.g. YouTube, online documents, messengers) saved to open faster and work without the internet.",
    "Otwórz stronę z włączonym internetem — zapisze te pliki od nowa.":
        "Open the page with the internet on – it will save these files again.",
    "Cache przeglądarki {name}":
        "{name} browser cache",
    "Aplikacja uruchomi się raz trochę wolniej i pobierze je ponownie. Konto, ustawienia i rozmowy ZOSTAJĄ. Najlepiej ją wcześniej zamknij.":
        "The app will start a bit slower once and download them again. Your account, settings and conversations STAY. It's best to close it first.",
    "Dane stron do pracy bez internetu ({name})":
        "Website data for working offline ({name})",
    "Strony pobiorą je ponownie przy następnej wizycie. Rzeczy zapisane do użycia bez internetu (np. dokumenty offline) trzeba będzie pobrać jeszcze raz — zrób to, zanim stracisz dostęp do sieci. Hasła i zakładki ZOSTAJĄ. Zamknij {name} przed czyszczeniem.":
        "Websites will download them again on your next visit. Things saved for use without the internet (e.g. offline documents) will have to be downloaded once more – do that before you lose your connection. Passwords and bookmarks STAY. Close {name} before cleaning.",
    "Cache aplikacji {name}":
        "{name} app cache",
    "Obrazki i inne pliki, które {name} pobiera z internetu i trzyma, żeby szybciej działać.":
        "Pictures and other files that {name} downloads from the internet and keeps to work faster.",
    "Miniatury i ikony Windows":
        "Windows thumbnails and icons",
    "Małe podglądy zdjęć, filmów i ikony, które Eksplorator zapisuje, żeby szybciej pokazywać foldery.":
        "Small previews of photos and videos, and icons, that Explorer saves to show folders faster.",
    "Eksplorator utworzy je od nowa — foldery ze zdjęciami otworzą się raz trochę wolniej. Część miejsca zwolni się dopiero po ponownym zalogowaniu do Windows.":
        "Explorer will create them again – folders with photos will open a bit slower once. Some of the space is only freed after you sign in to Windows again.",
    "Sprawdzam skróty…":
        "Checking the shortcuts…",
    "Zniknie sam skrót — i tak do niczego nie prowadzi. Jeśli program został tylko przeniesiony, utwórz nowy skrót.":
        "Only the shortcut goes away – it leads nowhere anyway. If the program was just moved, create a new shortcut.",
    "Pusty folder — nie ma w nim ani jednego pliku (także w podfolderach).":
        "An empty folder – there isn't a single file in it (nor in its subfolders).",
    "Zniknie sam folder. Niektóre programy oczekują swoich pustych folderów, ale zwykle tworzą je od nowa. Tuż przed usunięciem sprawdzę jeszcze raz, czy nadal jest pusty.":
        "Only the folder goes away. Some programs expect their empty folders, but they usually create them again. Right before deleting I check once more that it is still empty.",
    "Z Kosza (gdy włączona jest opcja „Usuwaj do Kosza”) — albo po prostu utwórz go ponownie.":
        "From the Recycle Bin (when “Delete to Recycle Bin” is on) – or simply create it again.",
    "Szukam pustych folderów: {count} elementów…  {cur}":
        "Looking for empty folders: {count} items…  {cur}",
    "Skrót do czegoś, czego już nie ma: {target}":
        "A shortcut to something that is gone: {target}",
    "Czytam sterowniki i pytam Windows Update o nowsze… (zwykle do minuty, potrzebny internet)":
        "Reading the drivers and asking Windows Update for newer ones… (usually up to a minute, needs internet)",
    "System Windows (bez trybu administratora rozmiar jest trochę zawyżony — pliki widoczne w kilku miejscach liczą się kilka razy).":
        "Windows itself (without administrator mode the size is a bit too high – files visible in several places are counted several times).",
    "Czytam spis plików dysku {drive}…":
        "Reading the file list of drive {drive}…",
    "Czytam spis plików dysku {drive}… {percent}%":
        "Reading the file list of drive {drive}… {percent}%",
    "Szukam zrzutów pamięci Windows…":
        "Looking for Windows memory dumps…",
    "Nic się nie zepsuje. Nie da się już tylko zbadać przyczyny tamtych awarii — jeśli właśnie szukasz powodu zawieszania się komputera, zostaw je.":
        "Nothing breaks. You just can't look into the cause of those crashes any more – if you are trying to find out why the computer freezes, keep them.",
    "Nie da się ich odtworzyć — nowe powstaną dopiero przy kolejnej awarii.":
        "They can't be recreated – new ones appear only after another crash.",
    "Zrzuty pamięci Windows po awariach":
        "Windows memory dumps after crashes",
    "Pełny zrzut pamięci Windows (MEMORY.DMP)":
        "Full Windows memory dump (MEMORY.DMP)",
    "Zapis pamięci komputera z chwili, gdy zawiesił się Windows albo sterownik (np. karty graficznej). Plików: {count}, najnowszy z {date}.":
        "The computer's memory from the moment Windows or a driver (e.g. the graphics card's) crashed. Files: {count}, the newest from {date}.",
    "Zmierzone {date}.":
        "Measured {date}.",
}
