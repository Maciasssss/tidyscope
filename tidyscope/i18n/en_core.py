"""Tłumaczenia na angielski: rdzeń programu (usuwanie, historia, bezpieczeństwo, formaty)."""

TEXTS: dict[str, str] = {
    # deletion.py
    "# Pakiety z {python} — zapisane przez TidyScope {now:%Y-%m-%d %H:%M}\n":
        "# Packages from {python} — saved by TidyScope {now:%Y-%m-%d %H:%M}\n",
    "Zapisuję listę pakietów: {value}": "Saving the package list: {value}",
    "Przenoszę do Kosza: {i}/{count}": "Moving to the Recycle Bin: {i}/{count}",
    "Usuwam: {n}/{count}   {p}": "Deleting: {n}/{count}   {p}",
    "kod błędu {code}": "error code {code}",
    "Kończę: {name} — tego nie można bezpiecznie uciąć w połowie. Następnych już nie uruchomię.":
        "Finishing: {name} — this can't be safely cut off halfway. I won't start the next ones.",
    "Sprawdzam: {folder}": "Checking: {folder}",
    "Uruchamiam: {join}": "Running: {join}",
    "Odinstalowuję {count} pakietów Pythona…": "Uninstalling {count} Python package(s)…",
    "Odinstalowuję {count} pakietów npm…": "Uninstalling {count} npm package(s)…",
    "Odinstalowuję: {name} — okno deinstalatora może czekać na Ciebie":
        "Uninstalling: {name} — the uninstaller window may be waiting for you",
    "{name}: deinstalator zakończył się kodem {code}": "{name}: the uninstaller exited with code {code}",

    # history.py
    "nie ma go już w Koszu": "it is no longer in the Recycle Bin",
    "w tym miejscu jest już plik o tej nazwie": "a file with this name already exists there",

    # main.py
    "Ten program działa tylko w Windows.": "This program only runs on Windows.",
    "{APP_NAME} — porządki na dysku": "{APP_NAME} — disk cleanup",

    # models.py
    "Bezpieczne": "Safe",
    "Sprawdź": "Check",
    "Ostrożnie": "Careful",
    "Chronione": "Protected",
    "Zielone – bezpieczne: program odtworzy to sam.\nŻółte – sprawdź opis, zanim usuniesz.\nCzerwone – Twoje dane "
    "albo coś trudnego do odtworzenia.\nSzare – na Twojej liście chronionych, nie da się zaznaczyć.":
        "Green – safe: programs will recreate it themselves.\nYellow – read the description before deleting.\n"
        "Red – your data or something hard to recreate.\nGrey – on your protected list, cannot be selected.",
    "Nie trzeba nic robić — odtworzy się samo, gdy będzie potrzebne.":
        "Nothing to do — it will be recreated automatically when needed.",

    # reminder.py
    "Możesz bezpiecznie odzyskać {size} — to pliki tymczasowe i cache, które programy odtworzą same.\n\n"
    "Otworzyć teraz TidyScope? Nic nie zostanie usunięte bez Twojej zgody.":
        "You can safely free up {size} — temporary files and caches that programs will recreate themselves.\n\n"
        "Open TidyScope now? Nothing will be deleted without your consent.",
    "TidyScope — cotygodniowe przypomnienie": "TidyScope — weekly reminder",

    # safety.py
    "folder systemu Windows": "Windows system folder",
    "folder programów": "programs folder",
    "dane programów": "program data",
    "dane programów (AppData)": "program data (AppData)",
    "ukryte dane programów w Twoim profilu": "hidden program data in your profile",
    "folder zainstalowanego programu albo repozytorium": "folder of an installed program or a repository",
    "Ręcznie usuwam tylko rzeczy z Twojego folderu użytkownika. Systemowe foldery czyść narzędziami Windows "
    "(Ustawienia → System → Magazyn), a programy odinstaluj w Ustawienia → Aplikacje.":
        "I only delete things from your user folder by hand. Clean system folders with Windows tools "
        "(Settings → System → Storage) and uninstall programs in Settings → Apps.",
    "To główny folder Twojego konta — usuń raczej coś w jego środku.":
        "This is your account's main folder — delete something inside it instead.",
    "Jest na Twojej liście chronionych.": "It is on your protected list.",

    # restore_point.py
    "Windows nie utworzył punktu przywracania (sprawdź, czy Ochrona systemu jest włączona dla dysku C:).":
        "Windows didn't create a restore point (check that System Protection is turned on for drive C:).",
    "Utworzono punkt przywracania systemu ({when}).": "System restore point created ({when}).",
    "Windows ma już punkt przywracania z {when} — nowy można utworzyć raz na dobę, więc ten posłuży do cofnięcia "
    "zmian.":
        "Windows already has a restore point from {when} — a new one can be created once a day, so that one will be "
        "used to undo the changes.",
    "Windows nie utworzył nowego punktu przywracania (ostatni jest z {when}).":
        "Windows didn't create a new restore point (the latest is from {when}).",

    # utils/format.py
    "nigdy od instalacji": "never since installation",
    "dziś": "today",
    "wczoraj": "yesterday",
    "{days} dni temu": "{days} days ago",
    "{weeks} tyg. temu": "{weeks} wk. ago",
    "{months} mies. temu": "{months} mo. ago",
    "ponad rok temu": "over a year ago",
    "{years} {word} temu": "{years} {word} ago",
}

# Odmiana przez liczbę: polska forma pojedyncza → (angielska pojedyncza, angielska mnoga)
PLURALS: dict[str, tuple[str, str]] = {
    "pozycja": ("item", "items"),
    "pozycję": ("item", "items"),
    "pozycja jest oznaczona": ("item is marked", "items are marked"),
    "pozycji jest ukryta": ("item is hidden", "items are hidden"),
    "element": ("item", "items"),
    "rzecz": ("item", "items"),
    "podobne zdjęcie": ("similar photo", "similar photos"),
    "kopia": ("copy", "copies"),
    "kopię": ("copy", "copies"),
    "grupa": ("group", "groups"),
    "pakiet": ("package", "packages"),
    "plik": ("file", "files"),
    "rok": ("year", "years"),
    "urządzenie": ("device", "devices"),
    "program": ("program", "programs"),
}
