"""Tłumaczenia na angielski: okno, zakładki, okna dialogowe i komunikaty."""

TEXTS: dict[str, str] = {
    # ui/app.py
    "Usuwaj do Kosza": "Delete to Recycle Bin",
    "Włączone: usunięte pliki trafiają do Kosza i można je przywrócić.\nCache i pliki tymczasowe są zawsze usuwane "
    "od razu (programy odtworzą je same).":
        "On: deleted files go to the Recycle Bin and can be restored.\nCaches and temporary files are always deleted "
        "right away (programs will recreate them).",
    "Opróżnij Kosz…": "Empty Recycle Bin…",
    "Dopiero opróżnienie Kosza naprawdę zwalnia miejsce. Windows zapyta o potwierdzenie.":
        "Space is only really freed once the Recycle Bin is emptied. Windows will ask for confirmation.",
    "Chronione…": "Protected…",
    "Foldery, pliki i pakiety, których program nigdy nie zaznaczy ani nie usunie.":
        "Folders, files and packages the program will never select or delete.",
    "Tryb administratora": "Administrator mode",
    "Uruchom jako administrator": "Run as administrator",
    "Uruchamia program ponownie z uprawnieniami administratora — wtedy da się wyczyścić też pliki tymczasowe "
    "Windows. Windows zapyta o zgodę.":
        "Restarts the program with administrator rights — then Windows temporary files can be cleaned too. "
        "Windows will ask for permission.",
    "Przerwij": "Stop",
    "Skróty: Ctrl+F – szukaj na liście, F5 – odśwież, Spacja – zaznacz, Delete – usuń zaznaczone.":
        "Shortcuts: Ctrl+F – search the list, F5 – refresh, Space – select, Delete – delete selected.",
    "Podsumowanie": "Summary",
    "Gdzie jest miejsce": "Where's the space",
    "Cache i narzędzia": "Caches & tools",
    "Programowanie": "Development",
    "Programy": "Programs",
    "Duplikaty": "Duplicates",
    "Największe pliki": "Largest files",
    "Historia": "History",
    "Poczekaj, aż skończy się bieżące zadanie (albo kliknij „Przerwij”).":
        "Wait until the current task finishes (or click “Stop”).",
    "Trwa: {task_title}\n\nZamknąć mimo to? Zadanie zostanie przerwane (nic się nie zepsuje — najwyżej część rzeczy "
    "nie zostanie usunięta).":
        "In progress: {task_title}\n\nClose anyway? The task will be stopped (nothing will break — at most some "
        "items won't be deleted).",
    "Nie uruchomiono jako administrator (anulowano albo brak uprawnień).":
        "Not started as administrator (cancelled or no permission).",
    "Nie dodano nic nowego. (Zbiorczych pozycji, np. wszystkich __pycache__, nie da się chronić — dodaj konkretny "
    "folder w oknie „Chronione…”).":
        "Nothing new was added. (Grouped items, e.g. all __pycache__ folders, can't be protected — add a specific "
        "folder in the “Protected…” window.)",
    "Dodano do chronionych: {text}": "Added to protected: {text}",
    "Przerwano — pokazuję to, co zdążyłem znaleźć.": "Stopped — showing what I found so far.",
    "Gotowe.": "Done.",
    "Wystąpił błąd.": "An error occurred.",
    "Wystąpił błąd:\n\n{exc}": "An error occurred:\n\n{exc}",
    "Szczegóły zapisałem w pliku {name} (obok ustawień programu).":
        "The details are in the file {name} (next to the program's settings).",
    "Części miejsc nie udało się sprawdzić — szczegóły w pliku {name}.":
        "Some places couldn't be checked — details in the file {name}.",
    "Nie udało się sprawdzić: {names}.\n\nPozostałe zakładki są gotowe. Szczegóły błędu zapisałem w pliku {name}.":
        "Couldn't check: {names}.\n\nThe other tabs are ready. The details of the error are in the file {name}.",
    "Nie udało się tego sprawdzić — wystąpił błąd. Szczegóły są w pliku {name}.":
        "This couldn't be checked — an error occurred. The details are in the file {name}.",
    "Przerwano przed końcem — tu może jeszcze coś być. Uruchom szukanie jeszcze raz.":
        "Stopped before the end — there may be more here. Run the search again.",
    "Skanowanie przerwano — te liczby są niepełne.": "The scan was stopped — these numbers are incomplete.",
    "Plik ustawień był uszkodzony (np. przez nagłe wyłączenie komputera). Wczytałem jego poprzednią kopię, więc "
    "prawie nic nie przepadło.\n\nSprawdź tylko, czy ostatnio dodane rzeczy są w oknie „Chronione…”.":
        "The settings file was damaged (e.g. by a sudden power-off). I loaded its previous copy, so almost nothing was "
        "lost.\n\nJust check that the things you added recently are in the “Protected…” window.",
    "Plik ustawień był uszkodzony i nie mam jego kopii, więc zaczynam od ustawień domyślnych.\n\nWAŻNE: lista "
    "„Chronione…” jest teraz pusta — dodaj do niej swoje foldery, zanim zaczniesz sprzątać. Usługi wyłączone "
    "wcześniej w TidyScope włączysz w Windows (services.msc).\n\nUszkodzony plik zachowałem jako {name}.":
        "The settings file was damaged and there is no copy of it, so I'm starting with the defaults.\n\nIMPORTANT: the "
        "“Protected…” list is empty now — add your folders to it before you clean anything. Services you switched off "
        "in TidyScope can be turned on in Windows (services.msc).\n\nThe damaged file was kept as {name}.",
    "UWAGA: te deinstalatory nie pytają o nic — zaczną usuwać od razu: ":
        "WARNING: these uninstallers don't ask anything — they start removing at once: ",
    "Przerwano na Twoją prośbę.": "Stopped as you asked.",
    "\n\nNie zacząłem usuwać: {count} {word}.": "\n\nNot started: {count} {word}.",
    "\n\nPrzerwane w połowie: ": "\n\nStopped halfway: ",
    "\n\nPrzestałem czekać, ale te deinstalatory nadal działają — dokończ albo anuluj w ich oknie: ":
        "\n\nI stopped waiting, but these uninstallers are still running — finish or cancel them in their window: ",
    "\n\nZostawiłem {count} {word}, bo kopia, która miała zostać, zniknęła albo się zmieniła:\n":
        "\n\nI left {count} {word} alone, because the copy that was supposed to stay is gone or has changed:\n",
    "Polecenie się nie udało — niczego nie doliczam do odzyskanego miejsca":
        "The command failed — not counted as recovered space",
    "Przerwane w trakcie": "Stopped halfway",
    "Usunięty częściowo — reszta była w użyciu albo przerwano usuwanie":
        "Deleted in part — the rest was in use or the deletion was stopped",
    "Nie usunięty — przerwano": "Not deleted — stopped",
    "Kończę instalować bieżące pakiety — następnych już nie zacznę.":
        "Finishing the current packages — I won't start the next ones.",
    "Dysk {value} — wolne {size} z {size2}": "Drive {value} — {size} free of {size2}",
    "W Koszu: {size}": "In Recycle Bin: {size}",
    "Kosz jest pusty.": "The Recycle Bin is empty.",
    "Najpierw zaznacz, co chcesz usunąć (kliknij w kwadracik przy pozycji).":
        "First select what you want to delete (click the box next to an item).",
    "Cache i pliki tymczasowe zostaną usunięte od razu (bez Kosza) — programy odtworzą je same.":
        "Caches and temporary files will be deleted right away (not to the Recycle Bin) — programs will recreate them.",
    "Pliki i foldery trafią do Kosza — w razie pomyłki możesz je stamtąd przywrócić.":
        "Files and folders will go to the Recycle Bin — you can restore them from there if you make a mistake.",
    "UWAGA: opcja Kosza jest wyłączona — pliki i foldery zostaną usunięte NA ZAWSZE.":
        "WARNING: the Recycle Bin option is off — files and folders will be deleted FOREVER.",
    "Uruchomię polecenia: ": "I'll run these commands: ",
    "Uruchomię deinstalatory programów — każdy może pokazać własne okno i zapytać o potwierdzenie. Programów nie "
    "da się przywrócić z Kosza (trzeba je zainstalować ponownie).":
        "I'll run the programs' uninstallers — each may show its own window and ask for confirmation. Programs "
        "can't be restored from the Recycle Bin (they have to be reinstalled).",
    "Pakiety odinstaluję (pip / npm). Ich lista trafi do {name} — przywrócisz je jednym kliknięciem w zakładce "
    "Historia.":
        "I'll uninstall the packages (pip / npm). Their list will be saved to {name} — you can restore them with "
        "one click in the History tab.",
    "Potrzebują ich inne pakiety: ": "Other packages need them: ",
    "… i jeszcze {value}": "… and {value} more",
    "Usunąć {n} {word} o łącznym rozmiarze {size}?\n\n": "Delete {n} {word} with a total size of {size}?\n\n",
    "\n\nUWAGA: {count} {word} na czerwono (Ostrożnie). Upewnij się, że ich nie potrzebujesz.":
        "\n\nWARNING: {count} {word} red (Careful). Make sure you don't need them.",
    "\n\nUWAGA: {hidden} z zaznaczonych {word} przez wyszukiwanie — nie widzisz ich teraz na liście, a też zostaną "
    "usunięte.":
        "\n\nWARNING: {hidden} of the selected {word} by the search — you can't see them in the list right now, "
        "but they will be deleted too.",
    "Przeniesiono do Kosza. Miejsce zwolni się po opróżnieniu Kosza.":
        "Moved to the Recycle Bin. The space will be freed once the Recycle Bin is emptied.",
    "Gotowe. Zwolniono {size}.": "Done. Freed {size}.",
    "\n\nPominięto {failed} {word} — były w użyciu albo brakowało uprawnień (to normalne np. dla plików "
    "tymczasowych).":
        "\n\nSkipped {failed} {word} — they were in use or permissions were missing (normal e.g. for temporary "
        "files).",
    "\n\nNie ruszyłem {count} chronionych elementów.": "\n\nLeft {count} protected item(s) untouched.",
    "\n\nNie ruszyłem {count} miejsc systemowych (dysk, Windows, folder konta, Program Files albo pliki samego "
    "TidyScope) — tych program nie usuwa nigdy.":
        "\n\nLeft {count} system location(s) untouched (a drive, Windows, your account folder, Program Files or "
        "TidyScope's own files) — the program never deletes those.",
    "\n\nZapisałem listy pakietów usuniętych venv:\n": "\n\nSaved package lists of the deleted venvs:\n",
    "\n\nNie udało się:\n": "\n\nFailed:\n",
    "\n\nWszystko zapisano w pliku {name}.": "\n\nEverything was recorded in {name}.",
    "Usuwam…": "Deleting…",

    # ui/dialogs.py
    "Chronione — nigdy nie usuwaj": "Protected — never delete",
    "Rzeczy z tej listy nigdy nie zostaną zaznaczone ani usunięte — także wtedy, gdy leżą w środku czyszczonego "
    "folderu. Szybciej: kliknij prawym przyciskiem wiersz na liście i wybierz „Chroń — nigdy nie usuwaj”.":
        "Items on this list will never be selected or deleted — even when they are inside a folder being cleaned. "
        "Quicker: right-click a row in a list and choose “Protect — never delete”.",
    "Foldery i pliki": "Folders and files",
    "Dodaj folder…": "Add folder…",
    "Dodaj plik…": "Add file…",
    "Usuń z listy": "Remove from list",
    "Pakiety Pythona": "Python packages",
    "Dodaj pakiet": "Add package",
    "Gotowe": "Done",
    "Folder, którego nigdy nie usuwać": "Folder that must never be deleted",
    "Plik, którego nigdy nie usuwać": "File that must never be deleted",

    # ui/tabs/base.py
    "Szukam…": "Searching…",

    # ui/tabs/cache.py
    "Liczę rozmiary folderów…": "Measuring folder sizes…",
    "Liczę… wyniki pojawią się tu na bieżąco.": "Measuring… results will appear here as they come in.",
    "Pliki, które programy odtworzą same: pliki tymczasowe, pobrane paczki, cache przeglądarek, a także rzeczy "
    "programistów — emulatory Androida, stare wersje rozszerzeń VS Code i Android Studio, Docker, Conda. Kliknij "
    "wiersz, żeby przeczytać, co się stanie po usunięciu. Cache i pliki tymczasowe są usuwane od razu, reszta "
    "trafia do Kosza.":
        "Files that programs will recreate themselves: temporary files, downloaded packages, browser caches, and "
        "developer leftovers — Android emulators, old VS Code and Android Studio versions, Docker, Conda. Click a "
        "row to read what happens when it's deleted. Caches and temporary files are deleted right away, the rest "
        "goes to the Recycle Bin.",
    "Co to jest": "What it is",
    "Rozmiar": "Size",
    "Ostatnio używane": "Last used",
    "Kiedy ostatnio używano emulatora, obrazu systemu, starej wersji IDE albo przeglądarek Playwright. Przy cache "
    "nie ma to znaczenia — tam jest „—”.":
        "When an emulator, system image, old IDE version or Playwright browsers were last used. It doesn't matter "
        "for caches — they show “—”.",
    "Opis": "Description",
    "Ścieżka / polecenie": "Path / command",
    "do {size}": "up to {size}",
    "Status / uwagi": "Status / notes",
    "Gdzie / opis": "Where / description",
    "Co": "What",
    "Folder / plik": "Folder / file",
    "Przelicz ponownie": "Recalculate",
    "Wyczyść zaznaczone": "Clean selected",
    "Wszystko czyste — nie ma tu nic do usunięcia.": "All clean — nothing to delete here.",
    "Cache i narzędzia: razem {size} w {count} miejscach.": "Caches & tools: {size} in total in {count} places.",

    # ui/tabs/dev.py
    "Kiedy coś było naprawdę używane:\n• pakiety Pythona – kiedy Python ostatnio je ładował,\n• venv – kiedy "
    "ostatnio uruchomiono jego Pythona,\n• node_modules – kiedy Node.js ostatnio wczytywał paczki,\n• pliki "
    "budowania – ostatnia kompilacja,\n• pakiety npm i środowiska – ostatnie uruchomienie.":
        "When something was really used:\n• Python packages – when Python last loaded them,\n• venv – when its "
        "Python last ran,\n• node_modules – when Node.js last loaded the packages,\n• build files – the last "
        "build,\n• npm packages and runtimes – the last run.",
    "Szukam projektów, pakietów i narzędzi…": "Looking for projects, packages and tools…",
    "Szukam projektów, pakietów i narzędzi… zwykle kilkanaście sekund.":
        "Looking for projects, packages and tools… usually takes a few seconds.",
    "Wszystko": "Everything",
    "Nieużywane od 3 miesięcy": "Unused for 3 months",
    "Nieużywane od pół roku": "Unused for half a year",
    "Nieużywane od roku": "Unused for a year",
    "Wszystko, co zostawia programowanie, w jednym miejscu: projekty (venv, node_modules, pliki budowania), "
    "pakiety Pythona, globalne pakiety Node.js i zainstalowane środowiska (Python, Node.js, Java…). Kolumna "
    "„Ostatnio używane” mówi, kiedy coś było naprawdę uruchamiane — rzeczy nieużywane od miesięcy zaznaczysz "
    "przyciskiem „Zaznacz” na dole.":
        "Everything programming leaves behind, in one place: projects (venv, node_modules, build files), Python "
        "packages, global Node.js packages and installed runtimes (Python, Node.js, Java…). The “Last used” "
        "column tells when something really ran — select things unused for months with the “Select” button "
        "at the bottom.",
    "W tym folderze szukam projektów i Twojego kodu (żeby sprawdzić, które pakiety naprawdę importujesz).":
        "I look for projects and your code in this folder (to check which packages you really import).",
    "Python:": "Python:",
    "Python, którego pakiety sprawdzić. Możesz też wskazać python.exe z venv.":
        "The Python whose packages to check. You can also pick python.exe from a venv.",
    "Szukaj": "Search",
    "Kliknij „Szukaj”.\nZnajdę projekty, pakiety Pythona i Node.js oraz zainstalowane środowiska.":
        "Click “Search”.\nI'll find projects, Python and Node.js packages, and installed runtimes.",
    "Pokaż:": "Show:",
    "Usuń / odinstaluj zaznaczone": "Delete / uninstall selected",
    "Pakiety tego venv": "Packages of this venv",
    "Podświetl wiersz ze środowiskiem venv i kliknij, żeby sprawdzić jego pakiety.":
        "Highlight a venv row and click to check its packages.",
    "Wskaż python.exe (np. z folderu venv\\Scripts)": "Choose python.exe (e.g. from the venv\\Scripts folder)",
    "Najpierw kliknij (podświetl) wiersz ze środowiskiem venv.": "First click (highlight) a venv row.",
    "Programowanie: gotowe. Kolumna „Ostatnio używane” pokazuje, czego od dawna nie używasz.":
        "Development: done. The “Last used” column shows what you haven't used for a long time.",
    "Projekty — rzeczy, które odtworzysz jednym poleceniem": "Projects — things you can recreate with one command",
    "Pakiet Pythona (brak opisu).": "Python package (no description).",
    "pip install {name}=={version}  (przywrócisz też w zakładce Historia)":
        "pip install {name}=={version}  (you can also restore it in the History tab)",
    "ostatnie załadowanie przez Pythona": "last loaded by Python",
    "Pakiety Pythona {version} — {exe}": "Python {version} packages — {exe}",
    "Narzędzie samego npm — zostaw": "npm's own tool — keep it",
    "Polecenie w terminalu: {cmds}": "Terminal command: {cmds}",
    "Globalny pakiet Node.js {name} {version} (npm install -g).": "Global Node.js package {name} {version} (npm install -g).",
    "Przestanie działać polecenie: {cmds}.": "This command will stop working: {cmds}.",
    "npm install -g {name}@{version}  (przywrócisz też w Historii)":
        "npm install -g {name}@{version}  (you can also restore it in History)",
    "ostatnie uruchomienie polecenia": "last time the command ran",
    "Globalne pakiety Node.js (npm install -g)": "Global Node.js packages (npm install -g)",
    "Zainstalowane środowisko: {name}.": "Installed runtime: {name}.",
    "Programy i projekty, które go używają, przestaną działać.": "Programs and projects that use it will stop working.",
    "Zainstaluj ponownie ze strony producenta.": "Reinstall it from the vendor's website.",
    "ostatnie uruchomienie": "last run",
    "Zainstalowane środowiska i SDK": "Installed runtimes and SDKs",
    "Nic nie pasuje do wybranego filtra.": "Nothing matches the selected filter.",
    "Nic nie znaleziono.": "Nothing found.",
    "sprawdzono {files} plików Twojego kodu": "checked {files} files of your code",
    "nie udało się wczytać pakietów Pythona": "couldn't load Python packages",
    "Windows nie zapisuje dat otwarcia plików – daty są przybliżone":
        "Windows doesn't record when files are opened – dates are approximate",
    "Wskazówka": "Tip",
    "Kliknij strzałkę przy grupie, żeby ją zwinąć.": "Click the arrow next to a group to collapse it.",
    "Projekt ostatnio zmieniany": "Project last changed",
    "Importowany w": "Imported in",
    "Polecenia w terminalu": "Terminal commands",

    # ui/tabs/duplicates.py
    "Szukam duplikatów…": "Looking for duplicates…",
    "Szukam… przy dużych folderach może to chwilę potrwać.": "Searching… this may take a while for large folders.",
    "Identyczne pliki": "Identical files",
    "Podobne zdjęcia": "Similar photos",
    "Szuka plików o identycznej zawartości (porównuje sumy kontrolne, więc nazwy nie mają znaczenia) albo — po "
    "przełączeniu „Szukaj” — podobnych zdjęć (serie, przeskalowane kopie). Pomija foldery programów, repozytoria "
    "git i ukryte foldery z danymi aplikacji. W każdej grupie musi zostać co najmniej jeden plik.":
        "Finds files with identical content (compares checksums, so names don't matter) or — after switching "
        "“Find” — similar photos (bursts, resized copies). Skips program folders, git repositories and hidden "
        "app data folders. At least one file must remain in each group.",
    "Szukaj:": "Find:",
    "Identyczne pliki – ta sama zawartość co do bajtu.\nPodobne zdjęcia – zdjęcia seryjne, przeskalowane albo "
    "zapisane ponownie kopie (porównanie wyglądu). Obejrzyj podgląd, zanim usuniesz.":
        "Identical files – the same content down to the byte.\nSimilar photos – burst shots, resized or re-saved "
        "copies (compares how they look). Look at the preview before deleting.",
    "Min. rozmiar:": "Min. size:",
    "Mniejsze pliki są pomijane — przyspiesza to szukanie.": "Smaller files are skipped — this speeds up the search.",
    "Szukaj duplikatów": "Find duplicates",
    "Pomijaj foldery systemowe, programy i katalogi programistyczne":
        "Skip system folders, programs and development folders",
    "Zalecane. Pomija m.in. Windows, Program Files, AppData, ukryte foldery w profilu (.android, .vscode…), "
    "repozytoria git, foldery z plikami .dll oraz venv i node_modules.":
        "Recommended. Skips Windows, Program Files, AppData, hidden profile folders (.android, .vscode…), git "
        "repositories, folders with .dll files, and venv and node_modules, among others.",
    "…w wybranym folderze": "…in a chosen folder",
    "…najnowszą": "…the newest",
    "…najstarszą": "…the oldest",
    "…zostaw oryginały": "…keep originals",
    "Zaznacz automatycznie:": "Auto-select:",
    "Polecane. W każdej grupie zostawia oryginał: plik bez „kopia”, „(1)”, „Copy of” w nazwie, najlepiej z "
    "folderu Obrazy/Dokumenty (a nie z Pobranych), a przy remisie najstarszy.":
        "Recommended. Keeps the original in each group: a file without “copy”, “(1)”, “Copy of” in its name, "
        "preferably from Pictures/Documents (not Downloads), and the oldest one on a tie.",
    "W każdej grupie zostawia najstarszy plik, resztę zaznacza do usunięcia.":
        "Keeps the oldest file in each group and selects the rest for deletion.",
    "W każdej grupie zostawia najnowszy plik, resztę zaznacza do usunięcia.":
        "Keeps the newest file in each group and selects the rest for deletion.",
    "Zaznacza kopie leżące w wybranym folderze (np. Pobrane), o ile gdzieś indziej zostaje kopia.":
        "Selects copies in a chosen folder (e.g. Downloads), as long as a copy remains somewhere else.",
    "Plik": "File",
    "Folder": "Folder",
    "Zmodyfikowany": "Modified",
    "Wybierz folder (np. Pobrane albo Zdjęcia) i kliknij „Szukaj duplikatów”.":
        "Choose a folder (e.g. Downloads or Pictures) and click “Find duplicates”.",
    "Usuń zaznaczone": "Delete selected",
    "Zamień na dowiązania": "Replace with links",
    "Zamiast usuwać: zaznaczone kopie zostają na swoich miejscach i dalej się otwierają, ale zajmują miejsce "
    "tylko raz (twarde dowiązanie NTFS). Uwaga: to wtedy jeden plik — zmiana jednej „kopii” zmienia wszystkie.":
        "Instead of deleting: the selected copies stay where they are and still open, but take up space only once "
        "(NTFS hard link). Note: they then become one file — changing one “copy” changes all of them.",
    "obejrzyj podgląd i zostaw najlepsze": "look at the preview and keep the best",
    "{n} {word} po {size}": "{n} {word} of {size} each",
    "można odzyskać {size}": "{size} can be freed",
    "podobnych zdjęć": "similar photos",
    "identycznych plików": "identical files",
    "Grupa {what}": "Group of {what}",
    "Zaznacz pliki do usunięcia — co najmniej jeden musi zostać. Pomogą przyciski „Zaznacz automatycznie”.":
        "Select files to delete — at least one must remain. The “Auto-select” buttons can help.",
    "Zostaje kopia": "A copy remains",
    "   (i jeszcze {value})": "   (and {value} more)",
    "Uwaga": "Warning",
    "Wszystkie inne kopie są zaznaczone — ten plik musi zostać.": "All other copies are selected — this file must stay.",
    "Plik o identycznej zawartości jak pozostałe pliki w tej grupie.":
        "A file with the same content as the other files in this group.",
    "Plik zniknie z tego folderu — identyczna kopia zostaje w innym miejscu.":
        "The file will disappear from this folder — an identical copy remains elsewhere.",
    "Z Kosza (gdy włączona jest opcja „Usuwaj do Kosza”).": "From the Recycle Bin (when “Delete to Recycle Bin” is on).",
    "Ten plik leży w miejscu: {where}. Program może go potrzebować właśnie tutaj — usuwaj tylko, jeśli wiesz, co "
    "to jest.":
        "This file is in: {where}. A program may need it right here — delete it only if you know what it is.",
    " (pokazano 3000 największych)": " (showing the 3000 largest)",
    "Nie znalazłem duplikatów — tu jest porządek.": "No duplicates found — everything's tidy here.",
    "Duplikaty: {count} {word}{more}, można odzyskać {size}.": "Duplicates: {count} {word}{more}, {size} can be freed.",
    "Zdjęcie podobne do innych w tej grupie (seria, przeskalowana albo ponownie zapisana kopia).":
        "A photo similar to the others in this group (a burst, resized or re-saved copy).",
    "Zniknie to zdjęcie. To NIE jest identyczny plik — obejrzyj podgląd, zanim usuniesz.":
        "This photo will be gone. It is NOT an identical file — look at the preview before deleting.",
    " Rozdzielczość: {megapixels}.": " Resolution: {megapixels}.",
    "Nie znalazłem podobnych zdjęć.": "No similar photos found.",
    "Podobne zdjęcia: {count} grup. Obejrzyj podgląd, zanim coś usuniesz.":
        "Similar photos: {count} groups. Look at the preview before deleting anything.",
    "Dowiązania działają tylko dla identycznych plików. Podobne zdjęcia się różnią — połączenie ich zastąpiłoby "
    "jedno zdjęcie drugim.":
        "Links only work for identical files. Similar photos differ — linking them would replace one photo with "
        "another.",
    "W jednej z grup zaznaczono wszystkie kopie (podświetliłem ją). Zostaw niezaznaczony plik, który ma być "
    "oryginałem.":
        "In one of the groups all copies are selected (I highlighted it). Leave the file that should be the "
        "original unselected.",
    "Zaznacz kopie, które mają stać się dowiązaniami (np. przyciskiem „zostaw oryginały”).":
        "Select the copies that should become links (e.g. with the “keep originals” button).",
    "Zamienić {count} {word} ({size}) na dowiązania do oryginałów?\n\nPliki zostaną na swoich miejscach i dalej "
    "będą się otwierać, ale zajmą miejsce tylko raz.\n\nUwaga: to wtedy jeden i ten sam plik — jeśli zmienisz "
    "jedną „kopię”, zmienią się wszystkie. Działa tylko na tym samym dysku.":
        "Replace {count} {word} ({size}) with links to the originals?\n\nThe files will stay where they are and "
        "still open, but take up space only once.\n\nNote: they then become one and the same file — if you change "
        "one “copy”, all of them change. Works only on the same drive.",
    "Zamieniono {count} {word} na dowiązania — zwolniono ok. {size}.":
        "Replaced {count} {word} with links — freed about {size}.",
    "\n\nPominięto:\n": "\n\nSkipped:\n",
    "Zamieniam kopie na dowiązania…": "Replacing copies with links…",
    "Zaznacz kopie leżące w tym folderze (np. Pobrane)": "Select copies in this folder (e.g. Downloads)",
    "W jednej z grup zaznaczono WSZYSTKIE kopie (podświetliłem ją).\nZostaw przynajmniej jedną, żeby nie stracić "
    "pliku.":
        "In one of the groups ALL copies are selected (I highlighted it).\nLeave at least one so you don't lose "
        "the file.",

    # ui/tabs/history.py
    "do Kosza": "to Recycle Bin",
    "na stałe": "permanently",
    "polecenie": "command",
    "przywrócono": "restored",
    "dowiązanie": "link",
    "deinstalator": "uninstaller",
    "Wszystko, co usunął TidyScope. To, co trafiło do Kosza, przywrócisz na swoje miejsce, a odinstalowane pakiety "
    "Pythona zainstalujesz ponownie — zaznacz i kliknij „Przywróć zaznaczone”. Cache i pliki tymczasowe usunięte "
    "na stałe odtworzą się same, gdy będą potrzebne.":
        "Everything TidyScope deleted. Things in the Recycle Bin can be put back where they were, and uninstalled "
        "Python packages can be reinstalled — select them and click “Restore selected”. Caches and temporary files "
        "deleted permanently will be recreated when needed.",
    "Jak": "How",
    "Stan": "Status",
    "Gdzie": "Where",
    "Historia jest pusta — TidyScope jeszcze niczego nie usunął.": "The history is empty — TidyScope hasn't deleted anything yet.",
    "Odśwież": "Refresh",
    "Otwórz plik dziennika": "Open log file",
    "Przywróć zaznaczone": "Restore selected",
    "Dziennik jeszcze nie istnieje.": "The log doesn't exist yet.",
    "Rozwiń grupę, żeby zobaczyć, co wtedy usunięto.": "Expand a group to see what was deleted then.",
    "Kiedy": "When",
    "Co możesz zrobić": "What you can do",
    "Sprzątanie {when}": "Cleanup {when}",
    "Łącznie odzyskano: {size}": "Total freed: {size}",
    "przeniesiono do Kosza łącznie {size}": "moved to the Recycle Bin in total: {size}",
    "Historia: {restorable} {word} można przywrócić.": "History: {restorable} {word} can be restored.",
    "Wykonane polecenie": "Command run",
    "Odinstalowany programem producenta": "Uninstalled with the vendor's uninstaller",
    "Żeby go przywrócić, zainstaluj go ponownie ze strony producenta.":
        "To restore it, reinstall it from the vendor's website.",
    "Nie udało się usunąć (był w użyciu)": "Couldn't delete (it was in use)",
    "Pominięty — był na liście chronionych": "Skipped — it was on the protected list",
    "Przywrócony na swoje miejsce": "Restored to its place",
    "Zamieniony na dowiązanie do oryginału — plik jest na miejscu": "Replaced with a link to the original — the file is in place",
    "Cache — odtworzy się samo": "Cache — will be recreated automatically",
    "Usunięty na stałe": "Deleted permanently",
    "Programy odtworzą te pliki same.": "Programs will recreate these files themselves.",
    "Jest na swoim miejscu": "It's in its place",
    "W Koszu — można przywrócić": "In the Recycle Bin — can be restored",
    "Zaznacz i kliknij „Przywróć zaznaczone” — wróci dokładnie tam, skąd został usunięty.":
        "Select it and click “Restore selected” — it will go back exactly where it was deleted from.",
    "Kosz został opróżniony — nie da się przywrócić": "The Recycle Bin was emptied — can't be restored",
    " (zawartość folderu)": " (folder contents)",
    "Odinstalowany — można zainstalować ponownie": "Uninstalled — can be reinstalled",
    "Brak npm — nie da się zainstalować": "npm is missing — can't reinstall",
    "Ten Python już nie istnieje": "This Python no longer exists",
    "Pakiet {spec}": "Package {spec}",
    "odinstalowany przez ": "uninstalled by ",
    "Zaznacz i kliknij „Przywróć zaznaczone” — zainstaluję tę samą wersję (potrzebny internet).":
        "Select it and click “Restore selected” — I'll install the same version (needs internet).",
    "pakiet npm": "npm package",
    "pakiet Pythona": "Python package",
    "Zaznacz rzeczy do przywrócenia (kliknij w kwadracik przy pozycji).":
        "Select what to restore (click the box next to an item).",
    "Przywrócić z Kosza {count} {word} ({size}) na ich dawne miejsce?":
        "Restore {count} {word} ({size}) from the Recycle Bin to where they were?",
    "Zainstalować ponownie {count} {word} Pythona? (potrzebny internet)":
        "Reinstall {count} Python {word}? (needs internet)",
    "Przywracam: {path}": "Restoring: {path}",
    "Instaluję ponownie {count} pakietów ({py})…": "Reinstalling {count} package(s) ({py})…",
    "Przywrócono z Kosza: {count} {word}.": "Restored from the Recycle Bin: {count} {word}.",
    "Zainstalowano ponownie: {installed} {word}.": "Reinstalled: {installed} {word}.",
    "Nie udało się:\n": "Failed:\n",
    "pip zgłosił błąd:\n": "pip reported an error:\n",
    "Nic nie zostało zrobione.": "Nothing was done.",
    "Przywracam…": "Restoring…",

    # ui/tabs/large_files.py
    "Szukam największych plików…": "Looking for the largest files…",
    "Lista największych plików w wybranym folderze — często to zapomniane instalatory, obrazy płyt, filmy czy "
    "stare kopie zapasowe. Żeby przeszukać cały dysk, wpisz C:\\  (pliki systemowe są oznaczone i nie da się ich "
    "zaznaczyć).":
        "The largest files in the chosen folder — often forgotten installers, disc images, videos or old backups. "
        "To search the whole drive, type C:\\  (system files are marked and can't be selected).",
    "Ile pokazać:": "How many:",
    "Zalecane. Pliki w środku zainstalowanych programów są im potrzebne. Całe foldery venv/node_modules "
    "znajdziesz w zakładce Programowanie.":
        "Recommended. Files inside installed programs are needed by them. Whole venv/node_modules folders are in "
        "the Development tab.",
    "Ostatnio otwierany": "Last opened",
    "Kiedy plik był ostatnio otwierany (np. film oglądany, instalator uruchamiany). Pliki nieotwierane od lat to "
    "dobrzy kandydaci do usunięcia.":
        "When the file was last opened (e.g. a video watched, an installer run). Files not opened for years are "
        "good candidates for deletion.",
    "Rodzaj": "Type",
    "Wybierz folder i kliknij „Szukaj”.\nŻeby przeszukać cały dysk, wpisz C:\\":
        "Choose a folder and click “Search”.\nTo search the whole drive, type C:\\",
    "plik systemowy Windows": "Windows system file",
    "Windows go potrzebuje.": "Windows needs it.",
    "Zniknie plik — może to być Twoje zdjęcie, film, dokument albo część programu. Sprawdź, zanim usuniesz.":
        "The file will be gone — it may be your photo, video, document or part of a program. Check before deleting.",
    "Ten plik leży w miejscu: {where}. Usunięcie może zepsuć program.":
        "This file is in: {where}. Deleting it may break a program.",
    "Plik: {kind}. Ostatnio otwierany: {age}, zmieniany: {date}.": "File: {kind}. Last opened: {age}, modified: {date}.",
    "Największe pliki: pokazano {count}, razem {size}.": "Largest files: showing {count}, {size} in total.",

    # ui/tabs/programs.py
    "Wszystkie": "All",
    "Bez śladu uruchomienia": "No trace of a launch",
    "Program": "Program",
    "Zainstalowany": "Installed",
    "Lista pojawi się po kliknięciu „Wczytaj programy” (albo „Skanuj wszystko”).":
        "The list appears after clicking “Load programs” (or “Scan everything”).",
    "Wczytaj programy": "Load programs",
    "Nie znaleziono programów.": "No programs found.",
    "Deinstalator": "Uninstaller",

    # ui/tabs/space.py
    "Policz": "Calculate",
    "Udział": "Share",
    "Plików": "Files",
    "Kliknij „Policz”, żeby zobaczyć, co zajmuje miejsce na dysku.": "Click “Calculate” to see what takes up disk space.",
    "Pokaż w Eksploratorze": "Show in Explorer",
    "Usuń do Kosza…": "Delete to Recycle Bin…",
    "Ręcznie da się usuwać tylko rzeczy z Twojego folderu użytkownika. Program zawsze zapyta o potwierdzenie.":
        "Only things from your user folder can be deleted by hand. The program always asks for confirmation.",
    "Liczę… cały dysk to zwykle ok. pół minuty.": "Calculating… the whole drive usually takes about half a minute.",
    "Policzono {root}: {size} w {files} plikach.": "Calculated {root}: {size} in {files} files.",
    "   … i jeszcze {count} mniejszych plików": "   … and {count} more smaller files",
    "{size} ({value:.0f}% folderu wyżej)": "{size} ({value:.0f}% of the parent folder)",
    ", plików: {files}": ", files: {files}",
    "Usuwanie": "Deleting",
    "Możesz przenieść to do Kosza przyciskiem „Usuń do Kosza…”.":
        "You can move it to the Recycle Bin with the “Delete to Recycle Bin…” button.",

    # ui/tabs/summary.py
    "Cache i pliki tymczasowe": "Caches and temporary files",
    "pliki tymczasowe, cache pip, npm, Gradle i przeglądarek": "temporary files, pip, npm, Gradle and browser caches",
    "Narzędzia programistyczne": "Developer tools",
    "emulatory i obrazy Androida, stare wersje IDE i rozszerzeń, Docker":
        "Android emulators and images, old IDE and extension versions, Docker",
    "projekty (venv, node_modules, build), nieużywane pakiety Pythona i npm":
        "projects (venv, node_modules, build), unused Python and npm packages",
    "identyczne kopie plików": "identical copies of files",
    "Ile miejsca możesz odzyskać i gdzie. Zielone = bezpieczne (programy odtworzą to same), żółte = przeczytaj "
    "opis i zdecyduj, czerwone = ostrożnie. „Pokaż” prowadzi do szczegółów — nic nie zostanie usunięte bez Twojego "
    "potwierdzenia.":
        "How much space you can free and where. Green = safe (programs will recreate it), yellow = read the "
        "description and decide, red = careful. “Show” leads to the details — nothing is deleted without your "
        "confirmation.",
    "Sprawdzam Twój dysk…": "Checking your drive…",
    "Skanuj wszystko": "Scan everything",
    "Zaznacz bezpieczny cache": "Select safe caches",
    "Zaznacza zielone pozycje w zakładce „Cache i narzędzia” i ją otwiera. Przejrzysz listę i sam klikniesz "
    "„Wyczyść zaznaczone”.":
        "Selects the green items in the “Caches & tools” tab and opens it. You review the list and click “Clean "
        "selected” yourself.",
    "Przypominaj co tydzień": "Remind me weekly",
    "W każdą niedzielę o 18:00 TidyScope sprawdzi dysk w tle. Jeśli znajdzie co najmniej 2 GB bezpiecznych "
    "śmieci, zapyta, czy go otworzyć. Nigdy niczego nie usuwa sam.":
        "Every Sunday at 18:00 TidyScope checks the drive in the background. If it finds at least 2 GB of safe "
        "junk, it asks whether to open. It never deletes anything by itself.",
    "Dysk systemowy": "System drive",
    "Gdzie możesz odzyskać miejsce": "Where you can free up space",
    "Pokaż →": "Show →",
    "Nie udało się włączyć przypomnienia:": "Couldn't turn on the reminder:",
    "Nie udało się wyłączyć przypomnienia:": "Couldn't turn off the reminder:",
    "Przypomnienie włączone: w każdą niedzielę o 18:00 TidyScope tylko zapyta — nic nie usunie.":
        "Reminder on: every Sunday at 18:00 TidyScope will only ask — it won't delete anything.",
    "Przypomnienie wyłączone.": "Reminder off.",
    "Zaznaczyłem {n} bezpiecznych pozycji. Przejrzyj listę i kliknij „Wyczyść zaznaczone”.":
        "I selected {n} safe item(s). Review the list and click “Clean selected”.",
    "Kliknij „Skanuj wszystko”": "Click “Scan everything”",
    "Policzę, ile miejsca zajmują rzeczy, których nie potrzebujesz.":
        "I'll calculate how much space is taken by things you don't need.",
    "Ostatnio:": "Last time:",
    "Na razie znalazłem": "Found so far",
    "Możesz odzyskać do": "You can free up to",
    "Bezpiecznie, od ręki: {size} (zielone).   Sprawdzone kategorie: {count} z {count2}.":
        "Safe, right away: {size} (green).   Categories checked: {count} of {count2}.",
    "   Część wyników z ostatniego skanu ({when})": "   Some results are from the last scan ({when})",
    " — odświeżam…": " — refreshing…",
    " — szukasz ich w zakładce Duplikaty": " — search for them in the Duplicates tab",
    " — jeszcze nie sprawdzone": " — not checked yet",
    " — z ostatniego skanu ({when})": " — from the last scan ({when})",
    "Zaznacz bezpieczny cache ({size})": "Select safe caches ({size})",
    "Zajęte {size}  •  wolne {size2} z {size3}": "Used {size}  •  {size2} free of {size3}",

    # ui/theme.py

    # ui/widgets.py
    " — jest na Twojej liście chronionych": " — it's on your protected list",
    "Ryzyko": "Risk",
    "Co się stanie, gdy usunę": "What happens if I delete it",
    "Jak przywrócić": "How to restore",
    "Polecenie": "Command",
    "Ścieżka": "Path",
    "Szukaj na liście:": "Search the list:",
    "Wpisz fragment nazwy, folderu albo opisu (skrót: Ctrl+F).": "Type part of a name, folder or description (shortcut: Ctrl+F).",
    "Wyczyść wyszukiwanie": "Clear search",
    "Zaznacz": "Select",
    "Bezpieczne (zielone)": "Safe (green)",
    "Bezpieczne i do sprawdzenia (zielone + żółte)": "Safe and to check (green + yellow)",
    "3 miesięcy": "3 months",
    "pół roku": "half a year",
    "Nieużywane od ponad {txt} (bez czerwonych)": "Unused for over {txt} (excluding red)",
    "Wszystko, co widać na liście": "Everything visible in the list",
    "Zaznacza za Ciebie według koloru ryzyka albo według tego, jak dawno coś było używane. Czerwone pozycje "
    "zaznaczasz zawsze sam, klikając w kwadracik.":
        "Selects for you by risk colour or by how long ago something was used. You always select red items "
        "yourself, by clicking the box.",
    "Odznacz wszystko": "Deselect all",
    "Nic nie zaznaczono": "Nothing selected",
    "Kopiuj ścieżkę": "Copy path",
    "Zaznacz podświetlone": "Select highlighted",
    "Odznacz podświetlone": "Deselect highlighted",
    "Chroń — nigdy nie usuwaj": "Protect — never delete",
    "Nic nie pasuje do „{strip}”.": "Nothing matches “{strip}”.",
    "Nic na liście nie pasuje do tego wyboru.": "Nothing in the list matches this choice.",
    "Zaznaczono {n} {word} ({size}). Przejrzyj listę, zanim usuniesz.":
        "Selected {n} {word} ({size}). Review the list before deleting.",
    "  (w tym {hidden} ukrytych przez wyszukiwanie)": "  (including {hidden} hidden by the search)",
    "Zaznaczono: {n} {word} — {size}{extra}": "Selected: {n} {word} — {size}{extra}",
    "Kliknij wiersz, żeby zobaczyć: co to jest, co się stanie po usunięciu i jak to przywrócić.":
        "Click a row to see what it is, what happens if you delete it, and how to restore it.",
    "Folder:": "Folder:",
    "Wybierz…": "Browse…",
    "Wybierz folder do przeszukania": "Choose a folder to search",
    "Taki folder nie istnieje:\n{p}": "This folder doesn't exist:\n{p}",
    "roku": "a year",

    # simple / detailed view
    "Szczegóły techniczne": "Technical details",
    "Wyłączone (zalecane): listy pokazują tylko to, co potrzebne do decyzji — co to jest, ile zajmuje, kiedy było "
    "używane i co się stanie po usunięciu.\nWłączone: także ścieżki, polecenia, wersje, wydawcy i skąd wiadomo, "
    "kiedy coś było używane.":
        "Off (recommended): the lists show only what you need to decide — what it is, how much space it takes, when "
        "it was used and what happens if you delete it.\nOn: also paths, commands, versions, publishers and how we "
        "know when something was used.",

    # uninstalling through launchers
    "Gry przekażę do odinstalowania aplikacji {names} — odinstalujesz je w jej oknie (zapyta o potwierdzenie).":
        "I'll hand the games over to {names} to uninstall — you finish it in that app's window (it will ask for "
        "confirmation).",
    "Przekazano do odinstalowania — dokończ w oknie aplikacji.": "Handed over for uninstalling — finish it in the app's window.",
    "\n\nPrzekazano do odinstalowania (dokończ w oknie aplikacji; miejsce zwolni się, gdy ona skończy): ":
        "\n\nHanded over for uninstalling (finish it in the app's window; the space is freed when it's done): ",
    "\n\nDeinstalator się zakończył, ale te programy nadal są na dysku (może anulowano deinstalację) — nie liczę ich "
    "jako usuniętych: ":
        "\n\nThe uninstaller finished, but these programs are still on disk (maybe the uninstall was cancelled) — "
        "I don't count them as removed: ",

    # ui/tabs/programs.py – Programs & games
    "Programy i gry": "Programs & games",
    "Kiedy program albo gra były ostatnio uruchamiane. Gry ze Steam – dokładna data ostatniej gry\nzapisana przez "
    "Steam. Inne – z historii uruchomień Windows (Prefetch, gdy masz uprawnienia\nadministratora, oraz lista "
    "uruchomień z menu Start/Eksploratora).\n„—” = brak śladu uruchomienia: zwykle coś nieużywanego od dawna (albo "
    "działającego jako usługa).":
        "When the program or game was last run. Steam games – the exact date of the last session\nrecorded by Steam. "
        "Others – from Windows launch history (Prefetch, when you have administrator\nrights, and the Start "
        "menu/Explorer launch list).\n“—” = no trace of a launch: usually something unused for a long time (or "
        "running as a service).",
    "Gry": "Games",
    "Potrzebne innym programom (biblioteki, sterowniki)": "Needed by other programs (libraries, drivers)",
    "Steam — dokładna data ostatniej gry": "Steam — exact date of the last session",
    "historia uruchomień Windows (Prefetch)": "Windows launch history (Prefetch)",
    "historia uruchomień z menu Start i Eksploratora": "Start menu and Explorer launch history",
    "jeszcze nie uruchamiana": "not launched yet",
    "Czytam listę programów i gier…": "Reading the list of programs and games…",
    "Czytam listę zainstalowanych programów i gier…": "Reading the list of installed programs and games…",
    "Program / gra": "Program / game",
    "Źródło / wydawca / wersja": "Source / publisher / version",
    "Programy i gry: {count} pozycji, razem {size} (w tym gry: {games}).":
        "Programs & games: {count} items, {size} in total (games: {games}).",
    "nieużywane od pół roku: {count} ({size})": "unused for half a year: {count} ({size})",
    "Skąd ta data": "Where this date comes from",
    "Windows nie ma śladu uruchomienia — program mógł działać jako usługa albo był uruchamiany bardzo dawno":
        "Windows has no trace of a launch — the program may run as a service or was last used very long ago",
    "Odinstalowanie": "Uninstall",
    "Nieużywane programy i gry": "Unused programs & games",

    # ui/tabs/drivers.py – Drivers
    "Urządzenie": "Device",
    "Data sterownika": "Driver date",
    "Dostawca sterownika": "Driver provider",
    "Identyfikator sprzętu": "Hardware ID",
    "Otwórz Windows Update": "Open Windows Update",
    "Otwiera Ustawienia → Windows Update → Aktualizacje opcjonalne. Tam zaznaczasz sterowniki do zainstalowania — "
    "Windows pobiera je i instaluje bezpiecznie.":
        "Opens Settings → Windows Update → Optional updates. Tick the drivers to install there — Windows downloads "
        "and installs them safely.",
    "Strona producenta": "Maker's website",
    "Otwiera w przeglądarce oficjalną stronę ze sterownikami dla podświetlonego urządzenia (np. aplikacja NVIDIA, "
    "strona AMD albo producenta płyty głównej).":
        "Opens the official driver page for the highlighted device in your browser (e.g. the NVIDIA app, AMD's site "
        "or the motherboard maker's site).",
    "Sterowniki wczytane, ale nie udało się zapytać Windows Update (brak internetu?).":
        "Drivers loaded, but Windows Update couldn't be asked (no internet?).",
    "Brak sterownika producenta karty": "The card maker's driver is missing",
    "Karta działa na zastępczym sterowniku Windows — gry i filmy będą działać słabo. Zainstaluj sterownik producenta "
    "karty (przycisk „Strona producenta”).":
        "The card runs on Windows' fallback driver — games and video will run poorly. Install the card maker's "
        "driver (the “Maker's website” button).",
    "Nowsza wersja w Windows Update: {version}": "Newer version in Windows Update: {version}",
    "Zainstaluj ją w Ustawienia → Windows Update → Aktualizacje opcjonalne (przycisk „Otwórz Windows Update”).":
        "Install it in Settings → Windows Update → Optional updates (the “Open Windows Update” button).",
    "Aktualizowany automatycznie przez Windows": "Updated automatically by Windows",
    "Nic — Windows aktualizuje te sterowniki sam.": "Nothing — Windows keeps these drivers up to date itself.",
    "Najnowszy sprawdzisz w aplikacji {vendor}": "Check the latest in the {vendor} app",
    "Producent karty wydaje nowe sterowniki częściej niż Windows Update. Sprawdź w aplikacji {vendor} albo na jego "
    "stronie (przycisk „Strona producenta”).":
        "The card maker releases new drivers more often than Windows Update does. Check in the {vendor} app or on "
        "its website (the “Maker's website” button).",
    "Stary sterownik (z {year}) — sprawdź u producenta": "Old driver (from {year}) — check with the maker",
    "Windows Update nie ma nowszego. Sprawdź stronę {vendor} (przycisk „Strona producenta”).":
        "Windows Update has nothing newer. Check {vendor}'s website (the “Maker's website” button).",
    "Nic pilnego. Najnowsze wersje sterowników płyty, dźwięku i sieci są na stronie {vendor}.":
        "Nothing urgent. The latest motherboard, audio and network drivers are on {vendor}'s website.",
    "Ten sterownik instaluje program producenta urządzenia (np. aplikacja myszy, słuchawek, kierownicy) — "
    "aktualizuje się razem z nim.":
        "This driver comes with the device maker's app (e.g. for a mouse, headset or wheel) — it updates together "
        "with that app.",
    "Nie sprawdzono (brak połączenia z Windows Update)": "Not checked (no connection to Windows Update)",
    "Producent urządzenia": "Device maker",
    "Plik INF": "INF file",
    "Wersja w Windows Update": "Version in Windows Update",
    "BIOS płyty głównej {model}": "Motherboard BIOS {model}",
    "Aktualizuj tylko według instrukcji producenta": "Update only following the maker's instructions",
    "Aktualizacja BIOS-u bywa ryzykowna (np. zanik prądu w trakcie może uszkodzić płytę). Rób ją tylko, jeśli masz "
    "problem, który nowa wersja naprawia, i dokładnie według instrukcji producenta płyty.":
        "A BIOS update can be risky (e.g. a power cut during it can damage the motherboard). Do it only if you have "
        "a problem the new version fixes, and exactly as the motherboard maker instructs.",
    "Wersja BIOS-u": "BIOS version",
    "Data BIOS-u": "BIOS date",
    "Producent płyty": "Motherboard maker",
    "Nie potrzebuje osobnego sterownika": "Doesn't need a separate driver",
    "Zainstaluj w Ustawienia → Windows Update → Aktualizacje opcjonalne (przycisk „Otwórz Windows Update”).":
        "Install it in Settings → Windows Update → Optional updates (the “Open Windows Update” button).",
    "Klasa": "Class",
    "Rozmiar pobierania": "Download size",
    "Nie znaleziono sterowników.": "No drivers found.",
    "Co zrobić": "What to do",
    "Oficjalne źródło": "Official source",
    "Najpierw podświetl urządzenie, które ma oficjalną stronę producenta (np. karta graficzna albo płyta główna). "
    "Sterowniki wbudowane w Windows i te instalowane przez aplikacje urządzeń nie mają osobnej strony.":
        "First highlight a device that has an official maker's website (e.g. the graphics card or the motherboard). "
        "Built-in Windows drivers and those installed by device apps don't have a separate page.",
    "programy i gry nieuruchamiane od ponad pół roku (bez czerwonych)":
        "programs and games not run for over half a year (excluding red)",

    # tabs
    "Autostart": "Startup",
    "Aktualizacje": "Updates",

    # restore point (ui/app.py)
    "Utworzyć najpierw punkt przywracania systemu przed: {reason}?\n\nZalecane — jeśli coś pójdzie nie tak, przywrócisz "
    "Windows do stanu sprzed zmian (Panel sterowania → Odzyskiwanie). Zajmuje to zwykle do minuty.":
        "Create a system restore point first, before: {reason}?\n\nRecommended — if something goes wrong, you can "
        "bring Windows back to how it was before the changes (Control Panel → Recovery). It usually takes under a "
        "minute.",
    "{message}\n\nKontynuować bez punktu przywracania?": "{message}\n\nContinue without a restore point?",
    "Tworzę punkt przywracania systemu…": "Creating a system restore point…",
    "Wskazówka: w trybie administratora TidyScope zaproponuje przed takimi zmianami punkt przywracania systemu.":
        "Tip: in administrator mode TidyScope offers a system restore point before changes like these.",
    "odinstalowaniem programów albo sprzątaniem Windows": "uninstalling programs or cleaning up Windows",

    # ui/tabs/drivers.py – Updates
    "Sprawdzam aktualizacje…": "Checking for updates…",
    "Sprawdzam programy (winget) i sterowniki (Windows Update)… (zwykle do minuty)":
        "Checking programs (winget) and drivers (Windows Update)… (usually under a minute)",
    "Program / urządzenie": "Program / device",
    "Dostawca / identyfikator": "Provider / ID",
    "Kliknij „Sprawdź aktualizacje”.": "Click “Check for updates”.",
    "Sprawdź aktualizacje": "Check for updates",
    "Aktualizuj zaznaczone programy": "Update selected programs",
    "Pobiera i instaluje nowsze wersje zaznaczonych programów przez winget (oficjalne narzędzie Windows). Instalator "
    "może pokazać własne okno albo pytanie o uprawnienia.":
        "Downloads and installs newer versions of the selected programs through winget (Windows' official tool). "
        "An installer may show its own window or a permission prompt.",
    "Nie udało się zapytać winget o programy.": "Couldn't ask winget about programs.",
    "winget nie odpowiedział": "winget didn't answer",
    "Jeśli winget prosi o zgodę na warunki źródła, uruchom raz w terminalu: winget upgrade — i zaakceptuj je sam. "
    "Potem kliknij „Sprawdź aktualizacje”.":
        "If winget asks you to agree to its source terms, run it once in a terminal: winget upgrade — and accept them "
        "yourself. Then click “Check for updates”.",
    "Nowa wersja: {version}": "New version: {version}",
    "Zaznacz i kliknij „Aktualizuj zaznaczone programy” — winget pobierze nową wersję od producenta i zainstaluje ją. "
    "Twoje ustawienia w programie zostają.":
        "Tick it and click “Update selected programs” — winget downloads the new version from the maker and installs "
        "it. Your settings in the program stay.",
    "Zainstalowana wersja": "Installed version",
    "Nowa wersja": "New version",
    "Identyfikator winget": "winget ID",
    "\n… i jeszcze {value}": "\n… and {value} more",
    "Zaktualizować {count} {word}?\n\n{names}\n\nwinget pobierze nowe wersje od producentów i je zainstaluje. "
    "Instalatory mogą pokazać własne okno albo pytanie Windows o uprawnienia. Aktualizując, akceptujesz warunki "
    "licencji tych programów — tak jak przy ręcznej instalacji. Zamknij te programy przed aktualizacją.":
        "Update {count} {word}?\n\n{names}\n\nwinget downloads the new versions from their makers and installs them. "
        "Installers may show their own window or a Windows permission prompt. By updating, you accept these "
        "programs' licence terms — just like when installing them by hand. Close these programs before updating.",
    "Aktualizuję: {name}…": "Updating: {name}…",
    "Zaktualizowano: {count}.": "Updated: {count}.",
    "aktualizacją programów": "updating programs",
    "Aktualizuję programy…": "Updating programs…",

    # ui/tabs/programs.py – compression
    "Cofnij kompresję": "Undo compression",
    "Skompresuj zaznaczone": "Compress selected",
    "Zamiast usuwać: pliki zostają na miejscu i działają normalnie, ale zajmują mniej (wbudowana kompresja Windows, "
    "zwykle 10–50% mniej). Najlepsze dla dawno nieużywanych gier i programów. W pełni odwracalne.":
        "Instead of deleting: the files stay where they are and work normally, but take less space (Windows' built-in "
        "compression, usually 10–50% less). Best for games and programs you haven't used for a long time. Fully "
        "reversible.",
    "Kompresja": "Compression",
    "skompresowany {date} — zaoszczędzono {saved} (cofniesz przyciskiem „Cofnij kompresję”)":
        "compressed {date} — saved {saved} (undo with the “Undo compression” button)",
    "możliwa — zwykle 10–50% mniej, pliki działają dalej (przycisk „Skompresuj zaznaczone”).":
        "possible — usually 10–50% less, the files keep working (the “Compress selected” button).",
    "Zaznacz gry albo programy do kompresji — co najmniej 200 MB, z folderem na dysku i jeszcze nieskompresowane "
    "(biblioteki z grupy „Potrzebne innym programom” są pomijane).":
        "Tick games or programs to compress — at least 200 MB, with a folder on disk and not compressed yet "
        "(libraries in the “Needed by other programs” group are skipped).",
    "Skompresować {count} {word} ({size})?\n\n{names}\n\nPliki zostają na miejscu i działają normalnie — Windows "
    "rozpakowuje je w locie przy odczycie. Zwykle oszczędza to 10–50% miejsca (gry z już spakowanymi plikami mniej). "
    "Trwa kilka minut na każde kilka GB. Cofniesz to przyciskiem „Cofnij kompresję”. Zamknij te programy przed "
    "kompresją.":
        "Compress {count} {word} ({size})?\n\n{names}\n\nThe files stay where they are and work normally — Windows "
        "decompresses them on the fly when they're read. This usually saves 10–50% (less for games whose files are "
        "already packed). It takes a few minutes per few GB. Undo it with the “Undo compression” button. Close these "
        "programs before compressing.",
    "\n\nUwaga: {count} z nich używasz na bieżąco — kompresja najlepiej sprawdza się dla rzeczy dawno nieużywanych.":
        "\n\nNote: you use {count} of them currently — compression works best for things you haven't used for a long "
        "time.",
    "\n\nPominę (za małe, bez folderu, już skompresowane albo biblioteki): {count}.":
        "\n\nI'll skip (too small, no folder, already compressed or libraries): {count}.",
    "Kompresuję: {name}… (może to potrwać kilka minut)": "Compressing: {name}… (this may take a few minutes)",
    "Skompresowano: {count}. Zaoszczędzono {size}.": "Compressed: {count}. Saved {size}.",
    "\n\nZaoszczędzono niewiele — część plików (np. w Program Files) wymaga trybu administratora, albo pliki były już "
    "spakowane przez grę.":
        "\n\nNot much was saved — some files (e.g. in Program Files) need administrator mode, or the game had already "
        "packed its files.",
    "Kompresuję…": "Compressing…",
    "Zaznacz skompresowane gry albo programy (w szczegółach widać „Kompresja: skompresowany”).":
        "Tick compressed games or programs (the details show “Compression: compressed”).",
    "Cofnąć kompresję {count} {word}?\n\nPliki znów zajmą pełne miejsce — potrzeba ok. {size} wolnego miejsca.":
        "Undo compression of {count} {word}?\n\nThe files will take their full space again — about {size} of free "
        "space is needed.",
    "Cofam kompresję: {name}…": "Undoing compression: {name}…",
    "Cofnięto kompresję: {count}.": "Compression undone: {count}.",
    "Cofam kompresję…": "Undoing compression…",

    # ui/tabs/startup.py – Startup
    "rejestr, Twoje konto (Run)": "registry, your account (Run)",
    "rejestr, wszyscy użytkownicy (Run)": "registry, all users (Run)",
    "rejestr, wszyscy użytkownicy (Run, 32-bit)": "registry, all users (Run, 32-bit)",
    "folder Autostart, Twoje konto": "Startup folder, your account",
    "folder Autostart, wszyscy użytkownicy": "Startup folder, all users",
    "Czytam autostart…": "Reading startup programs…",
    "Czytam programy uruchamiane razem z Windows…": "Reading programs that start with Windows…",
    "Ostatnio uruchamiany": "Last run",
    "Skąd startuje": "Starts from",
    "Kliknij „Wczytaj autostart”.": "Click “Load startup programs”.",
    "Wczytaj autostart": "Load startup programs",
    "Wyłącz zaznaczone": "Turn off selected",
    "Włącz zaznaczone": "Turn on selected",
    "Wyłączone": "Off",
    "Włączony": "On",
    "Wyłączony": "Off",
    " (zmiana wymaga trybu administratora)": " (changing it needs administrator mode)",
    "przy każdym starcie Windows": "at every Windows start",
    "Nic nie startuje razem z Windows.": "Nothing starts together with Windows.",
    "Nieznany program": "Unknown program",
    "Nie wiadomo, jaki program to uruchamia. Jeśli go nie rozpoznajesz, wyłącz go — w razie kłopotów włączysz go z "
    "powrotem.":
        "It's not known which program this starts. If you don't recognise it, turn it off — you can turn it back on "
        "if anything goes wrong.",
    "Wyłączenie jest bezpieczne i odwracalne: program działa dalej, gdy go otworzysz, tylko nie startuje sam. Komputer "
    "może uruchamiać się szybciej.":
        "Turning it off is safe and reversible: the program still works when you open it, it just doesn't start by "
        "itself. Your computer may start faster.",
    "Plik programu": "Program file",
    "Zaznacz programy, które mają być włączone.": "Tick the programs that should be turned on.",
    "Zaznacz programy, które mają przestać startować razem z Windows.":
        "Tick the programs that should stop starting together with Windows.",
    "Włączyć autostart {count} {word}?\n\n{names}": "Turn on startup for {count} {word}?\n\n{names}",
    "Włączono: {count}.": "Turned on: {count}.",
    "Wyłączono: {count}. Zmiana zadziała przy następnym starcie Windows.":
        "Turned off: {count}. The change takes effect at the next Windows start.",
    # ui/tabs/programs.py (leftovers), ui/tabs/startup.py (tasks, services)
    "Pozostałości po odinstalowanych programach":
        "Leftovers of uninstalled programs",
    "ostatnia zmiana jakiegokolwiek pliku w folderze":
        "the last change of any file in the folder",
    "Zainstalowane programy i gry (Steam, Epic Games, Xbox, Battle.net i inne) z rozmiarem i datą ostatniego użycia. Odinstalowanie uruchamia własny deinstalator programu albo aplikację, z której gra pochodzi — to one pytają o potwierdzenie. Grupa „Potrzebne innym programom” (biblioteki Visual C++, .NET, sterowniki…) jest zwinięta — zostaw ją. Na dole: foldery, które zostały po odinstalowanych programach (trafiają do Kosza).":
        "Installed programs and games (Steam, Epic Games, Xbox, Battle.net and others) with their size and when they were last used. Uninstalling runs the program's own uninstaller or the app the game comes from – they ask for confirmation. The “Needed by other programs” group (Visual C++ libraries, .NET, drivers…) is collapsed – leave it alone. At the bottom: folders left behind by uninstalled programs (they go to the Recycle Bin).",
    "Odinstaluj / usuń zaznaczone":
        "Uninstall / delete selected",
    "Pozostałości po odinstalowanych: {count} ({size}).":
        "Leftovers of uninstalled programs: {count} ({size}).",
    "Ostatnia zmiana":
        "Last changed",
    "Dlaczego tu jest":
        "Why it's listed",
    "Nazwa folderu nie pasuje do żadnego zainstalowanego programu, gry ani usługi, nic z niego nie korzysta, a od ponad {days} dni nic się w nim nie zmieniło.":
        "The folder's name matches no installed program, game or service, nothing uses it, and nothing in it has changed for over {days} days.",
    "Uprawnienia":
        "Permissions",
    "Usunięcie wymaga trybu administratora (przycisk u góry).":
        "Deleting it needs administrator mode (the button at the top).",
    "Harmonogram zadań":
        "Task Scheduler",
    "usługa Windows":
        "Windows service",
    "Programy — startują razem z Windows":
        "Programs – start with Windows",
    "Zadania w tle (Harmonogram zadań) — włączone":
        "Background tasks (Task Scheduler) – on",
    "Usługi innych firm — startują automatycznie":
        "Other companies' services – start automatically",
    "Automatyczna":
        "Automatic",
    "Ręczna (przełączona przez TidyScope)":
        "Manual (switched by TidyScope)",
    "Włączone":
        "On",
    "gdy program jej potrzebuje":
        "when a program needs it",
    "jeszcze nie uruchamiane":
        "not run yet",
    "Zostaw włączone — to ochrona komputera (antywirus albo jego aktualizacje).":
        "Leave it on – it protects your computer (an antivirus or its updates).",
    "Zostaw włączone — to aktualizator przeglądarki. Dzięki niemu dostajesz poprawki bezpieczeństwa.":
        "Leave it on – it's a browser updater. It brings you security fixes.",
    "Zostaw włączone — to program sterownika albo urządzenia (dźwięk, grafika, kierownica, pad, touchpad). Bez niego coś może przestać działać.":
        "Leave it on – it belongs to a driver or a device (sound, graphics, a wheel, a gamepad, a touchpad). Without it something may stop working.",
    "To tylko automatyczne aktualizacje programu. Po wyłączeniu program przestanie się sam aktualizować — nowsze wersje pokaże zakładka „Aktualizacje”. Wyłączenie jest odwracalne.":
        "These are just the program's automatic updates. Turned off, the program stops updating itself – the “Updates” tab will show newer versions. Turning it off is reversible.",
    "Usługa przejdzie na uruchamianie „ręczne”: wystartuje, gdy program jej potrzebuje, ale nie przy każdym starcie Windows. Jeśli program, do którego należy, zacznie działać gorzej, włącz ją z powrotem. Wyłącz tylko, jeśli wiesz, do czego służy.":
        "The service switches to “manual” start: it starts when a program needs it, but not with every Windows start. If the program it belongs to starts working worse, turn it back on. Only turn it off if you know what it's for.",
    "Zadanie w tle uruchamiane przez Harmonogram zadań. Po wyłączeniu nie będzie startować samo — włączysz je z powrotem tutaj. Wyłącz, jeśli nie wiesz, po co jest, albo nie używasz programu.":
        "A background task started by Task Scheduler. Turned off, it won't start by itself – you can turn it back on here. Turn it off if you don't know what it's for or don't use the program.",
    "Programy, zadania w tle i usługi, które uruchamiają się same — każde wydłuża start komputera i zajmuje pamięć, nawet gdy z niego nie korzystasz. Wyłączenie niczego nie usuwa: program dalej działa, gdy go otworzysz, tylko nie startuje sam. Włączysz go z powrotem tutaj. Czerwone (ochrona antywirusowa, aktualizacje przeglądarek, programy sterowników) zostaw włączone.":
        "Programs, background tasks and services that start by themselves – each one makes your computer start slower and uses memory, even when you don't use it. Turning one off deletes nothing: the program still works when you open it, it just doesn't start by itself. You can turn it back on here. Leave the red ones (antivirus, browser updates, driver programs) on.",
    "Autostart: {on} z {count} pozycji startuje samo (programy, zadania w tle, usługi).":
        "Startup: {on} of {count} items start by themselves (programs, background tasks, services).",
    "Wyłączyć autostart {count} {word}?\n\n{names}\n\nNic nie zostanie usunięte — programy będą działać, gdy je otworzysz. Włączysz je z powrotem tutaj.":
        "Turn off startup for {count} {word}?\n\n{names}\n\nNothing will be deleted – the programs will work when you open them. You can turn them back on here.",
    "\n\nUsługi przejdą na uruchamianie „ręczne” — wystartują, gdy program ich potrzebuje.":
        "\n\nServices switch to “manual” start – they start when a program needs them.",
    "\n\nUWAGA: {count} z nich to ochrona komputera, aktualizator przeglądarki albo program sterownika — zwykle lepiej zostawić je włączone.":
        "\n\nNOTE: {count} of them protect your computer, update a browser or belong to a driver – it's usually better to leave them on.",
    # ui/tabs/startup.py, programs.py (fixes)
    "bez zmian od pół roku: {count} ({size})":
        "unchanged for half a year: {count} ({size})",
    "Skrypt uruchamiany przez {exe} — to nie osobny program, tylko polecenia zapisane w zadaniu.":
        "A script run by {exe} – not a separate program, just commands stored in the task.",
    "Program z folderu {folder} (bez opisu w pliku).":
        "A program from the {folder} folder (its file has no description).",
    "Zadanie dodał: {who}.":
        "Task added by: {who}.",
    # ui/tabs/startup.py (switching in the background)
    "Opis usługi (z Windows)":
        "Service description (from Windows)",
    "Włączam: {name}…":
        "Turning on: {name}…",
    "Wyłączam: {name}…":
        "Turning off: {name}…",
    "\n\nPrzerwano — pozostałych pozycji nie zmieniono: {count}.":
        "\n\nStopped – the remaining items were left unchanged: {count}.",
    "Włączam autostart…":
        "Turning startup on…",
    "Wyłączam autostart…":
        "Turning startup off…",
    "Przerywam…":
        "Stopping…",
    "Ustawienia":
        "Settings",
    "Język":
        "Language",
    "Szczegóły":
        "Details",
    "Zamknij":
        "Close",
    "Tak":
        "Yes",
    "Nie":
        "No",
    "OK":
        "OK",
    "Lista jest pusta.":
        "The list is empty.",
    "do odzyskania":
        "to recover",
    "bezpiecznie od ręki":
        "safe right now",
    "zajęte":
        "used",
    "wolne":
        "free",
    "Pozostałości":
        "Leftovers",
    "po sprzątaniu wolne może być nawet {size}":
        "after cleaning up, free space could be as much as {size}",
    "startuje samo — {count} można wyłączyć bez usuwania":
        "start on their own — {count} can be turned off without deleting anything",
    "folderów po odinstalowanych programach · {size}":
        "folders left by uninstalled programs · {size}",
    "Do wyświetlenia okna TidyScope potrzebny jest składnik Microsoft Edge WebView2 Runtime (w Windows 11 jest wbudowany). Nie znalazłem go na tym komputerze.\n\nOtworzyć stronę Microsoft, z której go pobierzesz?":
        "To show its window, TidyScope needs Microsoft Edge WebView2 Runtime (built into Windows 11). It was not found on this computer.\n\nOpen the Microsoft page where you can download it?",
    'TidyScope potrzebuje pakietu pywebview, żeby pokazać okno. Zainstaluj go raz poleceniem:\n\npy -m pip install pywebview pillow\n\n(albo użyj gotowego TidyScope.exe).':
        'TidyScope needs the pywebview package to show its window. Install it once with:\n\npy -m pip install pywebview pillow\n\n(or use the ready-made TidyScope.exe).',
    "Skanuję wszystko naraz…":
        "Scanning everything at once…",
    "Jednocześnie liczy cache i narzędzia, szuka projektów, sprawdza programy i autostart (F5). Duplikaty szuka się osobno w ich zakładce, bo to trwa dłużej.":
        "Measures caches and tools, finds projects, and checks programs and startup – all at the same time (F5). Duplicates are searched for separately in their tab, because that takes longer.",
    "zalecanych aktualizacji programów i sterowników":
        "recommended program and driver updates",
    "zbędne kopie sterowników: {size}":
        "unneeded driver copies: {size}",
    "Stara wersja sterownika":
        "Old driver version",
    "Programy i sterowniki posegregowane według sprzętu: karta graficzna, procesor, dźwięk i słuchawki, system… Każda pozycja ma stan — zalecana aktualizacja, nic nie trzeba robić albo zbędne. Programy zaktualizujesz tutaj (winget). Sterowników TidyScope nie instaluje — pyta Windows Update i podpowiada oficjalne źródło. Nigdy nie używaj „uniwersalnych” programów do aktualizacji sterowników.":
        "Programs and drivers sorted by hardware: graphics card, processor, audio and headsets, system… Each item has a state – a recommended update, nothing to do, or unnecessary. Programs can be updated right here (winget). TidyScope doesn't install drivers – it asks Windows Update and points to the official source. Never use “universal” driver updater programs.",
    "Nic tu nie ma w tym widoku.":
        "Nothing here in this view.",
    "Zaznacz programy do aktualizacji (kwadracik przy nazwie, w sekcji „Programy”).":
        "Tick the programs to update (the box next to the name, in the “Programs” section).",
    "Data":
        "Date",
    "Pokaż, gdzie usunąć stare kopie":
        "Show where to remove old copies",
    "Zalecane: {count}.":
        "Recommended: {count}.",
    "Przechodzi do „Cache i narzędzia”, gdzie stare kopie sterowników usuniesz oficjalnym narzędziem Windows (w trybie administratora).":
        "Goes to “Caches & tools”, where you can remove old driver copies with Windows' official tool (in administrator mode).",
    "Stare kopie sterowników: {count} ({size}).":
        "Old driver copies: {count} ({size}).",
    "zalecane: {count}":
        "recommended: {count}",
    "Animacje":
        "Animations",
    "Jak w Windows":
        "Like Windows",
    "„Włączone” — płynne animacje nawet wtedy, gdy w Windows efekty animacji są wyłączone. „Jak w Windows” — według ustawienia Windows (Ustawienia → Ułatwienia dostępu → Efekty wizualne).":
        "“On” – smooth animations even when Windows' animation effects are off. “Like Windows” – follows the Windows setting (Settings → Accessibility → Visual effects).",
    # 1.4
    "Zapisz kopię ustawień":
        "Save a copy of the settings",
    "Wczytaj kopię ustawień":
        "Load a copy of the settings",
    "Wczytano ustawienia. Nowych pozycji na liście „Chronione…”: {added}. Usuwanie do Kosza: {recycle}.":
        "Settings loaded. New entries on the “Protected…” list: {added}. Deleting to the Recycle Bin: {recycle}.",
    "Zapisano kopię ustawień: {path}":
        "Settings copy saved: {path}",
    "To nie jest kopia ustawień TidyScope.":
        "This is not a copy of TidyScope settings.",
    "włączone":
        "on",
    "WYŁĄCZONE — pliki będą usuwane na zawsze":
        "OFF – files will be deleted for good",
    "Foldery, filtry i język zadziałają po ponownym uruchomieniu programu.":
        "Folders, filters and the language will apply after the program is restarted.",
    "Foldery, filtry i język zadziałają po ponownym uruchomieniu programu. Uruchomić go teraz ponownie?":
        "Folders, filters and the language will apply after the program is restarted. Restart it now?",
    "Jest nowa wersja TidyScope: {version} (masz {current}).\n\nOtworzyć jej stronę w przeglądarce? Tam przeczytasz, co się zmieniło, i pobierzesz nowy plik. TidyScope niczego nie pobiera sam.":
        "There is a new version of TidyScope: {version} (you have {current}).\n\nOpen its page in the browser? There you can read what changed and download the new file. TidyScope never downloads anything itself.",
    "Nie udało się zapisać kopii ustawień:\n{exc}":
        "Couldn't save the copy of the settings:\n{exc}",
    "\n\nZostawiłem {count} {word}, bo od czasu szukania coś się w nich zmieniło (folder nie jest już pusty albo skrót znów działa):\n":
        "\n\nI left {count} {word} alone, because something changed since the search (the folder isn't empty any more or the shortcut works again):\n",
    "Folder wyżej":
        "Folder above",
    "Kliknij, żeby zobaczyć szczegóły; kliknij dwukrotnie, żeby wejść głębiej.":
        "Click to see the details; double-click to go deeper.",
    "pliki i mniejsze foldery":
        "files and smaller folders",
    "Ten folder jest pusty.":
        "This folder is empty.",
    "Sprawdzaj nowe wersje":
        "Check for new versions",
    "Raz dziennie pyta GitHub o numer najnowszej wersji TidyScope i tylko Cię powiadamia — niczego nie pobiera i nie wysyła żadnych danych o Tobie ani komputerze.":
        "Once a day it asks GitHub for the number of the latest TidyScope version and only tells you – it downloads nothing and sends no data about you or your computer.",
    "Kopia ustawień":
        "Settings copy",
    "Zapisz…":
        "Save…",
    "Wczytaj…":
        "Load…",
    "Zapisuje do pliku ustawienia i listę „Chronione…” — na wypadek ponownej instalacji Windows albo dla drugiego komputera. Wczytanie nigdy niczego nie usuwa z listy chronionych.":
        "Saves the settings and the “Protected…” list to a file – in case you reinstall Windows, or for another computer. Loading never removes anything from the protected list.",
    "Kopiuj raport":
        "Copy report",
    "Kopiuje do schowka wersję programu, wersję Windows i ostatnie błędy (bez Twojej nazwy użytkownika). Możesz go wkleić, zgłaszając problem na GitHubie. Nic nie jest wysyłane automatycznie.":
        "Copies the program version, the Windows version and the latest errors to the clipboard (without your user name). You can paste it when reporting a problem on GitHub. Nothing is sent automatically.",
    "Raport skopiowany. Przejrzyj go, zanim komuś wyślesz.":
        "Report copied. Read it before you send it to anyone.",
    "To wynik z poprzedniego skanu — zaznaczysz go, gdy lista się odświeży.":
        "This is from the previous scan – you can tick it once the list is refreshed.",
    "zaznaczysz je po odświeżeniu":
        "you can tick them after the refresh",
    "Wyniki z poprzedniego skanu ({when}) — {text}.":
        "Results of the previous scan ({when}) – {text}.",
    "odświeżanie przerwano, więc nie da się ich zaznaczyć":
        "the refresh was stopped, so they can't be ticked",
    "nie udało się ich odświeżyć, więc nie da się ich zaznaczyć":
        "they couldn't be refreshed, so they can't be ticked",
    "odświeżam… za chwilę będzie można je zaznaczać":
        "refreshing… you'll be able to tick them in a moment",
    "Puste foldery i skróty":
        "Empty folders and shortcuts",
    "Foldery bez ani jednego pliku i skróty, które prowadzą do nieistniejących programów (na Pulpicie, w menu Start i w wybranym folderze). Nie zajmują miejsca — chodzi o porządek. Pomijam foldery programów, repozytoria git, ukryte i te utworzone w ostatnim tygodniu. Skrótów do dysków sieciowych i odłączonych nie uznaję za zepsute.":
        "Folders without a single file and shortcuts that lead to programs that are gone (on the Desktop, in the Start menu and in the chosen folder). They take no space – this is about tidiness. I skip program folders, git repositories, hidden folders and those created in the last week. Shortcuts to network and unplugged drives are not treated as broken.",
    "Szukam pustych folderów i zepsutych skrótów…":
        "Looking for empty folders and broken shortcuts…",
    "Wybierz folder i kliknij „Szukaj”.":
        "Choose a folder and click “Search”.",
    "pusty od co najmniej {days} dni":
        "empty for at least {days} days",
    "Zepsute skróty":
        "Broken shortcuts",
    "Puste foldery":
        "Empty folders",
    "Czysto — nie ma tu pustych folderów ani zepsutych skrótów.":
        "All tidy – there are no empty folders or broken shortcuts here.",
    "Nazwa":
        "Name",
    "Uwagi":
        "Notes",
    "Puste foldery: {folders}, zepsute skróty: {shortcuts}.":
        "Empty folders: {folders}, broken shortcuts: {shortcuts}.",
    "prowadzi do: {target}":
        "leads to: {target}",
    "Które foldery zajmują najwięcej miejsca — jak w WizTree, ale z wyjaśnieniami. Rozwijaj foldery strzałką; pasek pokazuje, jaką część folderu wyżej zajmuje dany element. Przy znanych folderach piszę, co to jest i jak bezpiecznie odzyskać z nich miejsce. Widok „Mapa” rysuje to samo jako prostokąty: im większy, tym więcej zajmuje. Cały dysk liczy się ok. pół minuty, a w trybie administratora kilka–kilkanaście sekund (czytam wtedy spis plików wprost z dysku).":
        "Which folders take the most space – like WizTree, but with explanations. Expand folders with the arrow; the bar shows how much of the folder above an item takes. For known folders I say what they are and how to safely get space back from them. The “Map” view draws the same as rectangles: the bigger, the more it takes. A whole drive takes about half a minute, and in administrator mode a few to a dozen seconds (I then read the file list straight from the drive).",
    "pozostałe, mniejsze":
        "the rest, smaller",
    "Odczytano wprost ze spisu plików dysku; plik widoczny w kilku miejscach liczę raz.":
        "Read straight from the drive's file list; a file visible in several places is counted once.",
    "Lista":
        "List",
    "Mapa":
        "Map",
    "Lista jeszcze się odświeża — spróbuj za chwilę.":
        "The list is still being refreshed – try again in a moment.",
}
