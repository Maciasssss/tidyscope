"""Sizes of all folders (like WizTree) and descriptions of well-known folders."""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor, as_completed

from ..errorlog import note
from ..i18n import _
from ..utils import mft
from ..utils.format import number
from ..utils.fs import is_cloud_only, is_link
from ..utils.winapi import is_admin


KNOWN_FOLDERS = {  # name (lower case) -> (what it is, what you can do)
    "windows": (_("System Windows (bez trybu administratora rozmiar jest trochę zawyżony — pliki widoczne w kilku miejscach liczą się kilka razy)."),
                _("Nie usuwaj ręcznie. Miejsce odzyskasz w Ustawienia → System → Magazyn → Pliki tymczasowe.")),
    "winsxs": (_("Magazyn składników Windows (kopie plików systemowych)."),
               _("Nie usuwaj ręcznie — zmniejsza go Oczyszczanie dysku → „Oczyść pliki systemowe”.")),
    "softwaredistribution": (_("Pobrane aktualizacje Windows."),
                             _("Wyczyścisz w Ustawienia → System → Magazyn → Pliki tymczasowe → Oczyszczanie Windows Update.")),
    "installer": (_("Instalatory zainstalowanych programów."),
                  _("Nie usuwaj ręcznie — programy mogłyby przestać się aktualizować i odinstalowywać.")),
    "program files": (_("Zainstalowane programy."), _("Niepotrzebne programy odinstaluj w Ustawienia → Aplikacje.")),
    "program files (x86)": (_("Zainstalowane programy (32-bitowe)."), _("Niepotrzebne programy odinstaluj w Ustawienia → Aplikacje.")),
    "programdata": (_("Wspólne dane programów."), _("Nie usuwaj ręcznie.")),
    "users": (_("Konta użytkowników."), _("Rozwiń swój folder, żeby zobaczyć, co w nim zajmuje miejsce.")),
    "appdata": (_("Dane i ustawienia programów na Twoim koncie."), _("Cache z AppData wyczyścisz w zakładce „Cache i narzędzia”.")),
    "$recycle.bin": (_("Kosz."), _("Opróżnisz go przyciskiem „Opróżnij Kosz…” na górze okna.")),
    "system volume information": (_("Punkty przywracania systemu."),
                                  _("Ich rozmiar ustawisz w: Panel sterowania → Ochrona systemu → Konfiguruj.")),
    "temp": (_("Pliki tymczasowe."), _("Wyczyścisz je w zakładce „Cache i narzędzia”.")),
    "downloads": (_("Pobrane pliki."), _("Często leżą tu zapomniane instalatory — zobacz zakładkę „Największe pliki”.")),
    "desktop": (_("Pulpit."), ""), "documents": (_("Dokumenty."), ""), "music": (_("Muzyka."), ""), "videos": (_("Wideo."), ""),
    "pictures": (_("Obrazy i zdjęcia."), _("Sprawdź powtórzone zdjęcia w zakładce „Duplikaty”.")),
    "onedrive": (_("Pliki OneDrive."), _("Pliki „tylko w chmurze” nie zajmują dysku i nie są tu liczone.")),
    ".android": (_("Emulatory Androida."), _("Pojedyncze emulatory usuniesz w zakładce „Cache i narzędzia”.")),
    ".gradle": (_("Cache i pobrane wersje Gradle (Android/Java)."), _("Wyczyścisz w zakładce „Cache i narzędzia”.")),
    ".cache": (_("Cache różnych narzędzi (np. modele AI)."), _("Zobacz zakładkę „Cache i narzędzia”.")),
    ".vscode": (_("Rozszerzenia edytora VS Code."), _("Stare wersje rozszerzeń pokaże zakładka „Cache i narzędzia”.")),
    ".nuget": (_("Paczki .NET."), _("Wyczyścisz w zakładce „Cache i narzędzia”.")),
    "node_modules": (_("Paczki Node.js projektu."), _("Usuniesz je w zakładce „Programowanie” (odtworzysz: npm install).")),
    ".venv": (_("Środowisko Pythona projektu."), _("Usuniesz je w zakładce „Programowanie”.")),
    "venv": (_("Środowisko Pythona projektu."), _("Usuniesz je w zakładce „Programowanie”.")),
    "flutter": (_("Prawdopodobnie Flutter SDK."), _("Nie usuwaj, jeśli robisz aplikacje we Flutterze.")),
    "android": (_("Prawdopodobnie Android SDK."), _("Obrazy emulatorów usuniesz w zakładce „Cache i narzędzia”.")),
    "ms-playwright": (_("Przeglądarki Playwright."), _("Wyczyścisz w zakładce „Cache i narzędzia”.")),
    "pip": (_("Cache pip (Python)."), _("Wyczyścisz w zakładce „Cache i narzędzia”.")),
    "npm-cache": (_("Cache npm (Node.js)."), _("Wyczyścisz w zakładce „Cache i narzędzia”.")),
    "docker": (_("Dane Dockera."), _("Nieużywane obrazy usuniesz w zakładce „Cache i narzędzia” (gdy Docker działa).")),
    "crashdumps": (_("Zrzuty awarii programów."), _("Wyczyścisz w zakładce „Cache i narzędzia”.")),
    "steamapps": (_("Gry ze Steam."), _("Gry odinstalujesz w Steamie.")),
    "xboxgames": (_("Gry z aplikacji Xbox / Microsoft Store."), _("Gry odinstalujesz w aplikacji Xbox albo w Ustawienia → Aplikacje.")),
    "wsl": (_("Dyski Linuksa (WSL) albo Dockera."),
            _("Usuwaj przez Docker Desktop (Troubleshoot → Clean / Purge data) albo polecenia wsl — nie ręcznie.")),
    "pagefile.sys": (_("Plik wymiany pamięci Windows."),
                     _("Nie usuwaj — Windows go potrzebuje. Rozmiar dobiera sam (zależy od pamięci RAM); zmienić go "
                       "można w Ustawieniach zaawansowanych systemu → Wydajność → Pamięć wirtualna, ale zwykle lepiej "
                       "zostawić ustawienie automatyczne.")),
    "swapfile.sys": (_("Plik wymiany pamięci Windows."), _("Nie usuwaj — Windows go potrzebuje.")),
    "hiberfil.sys": (_("Plik hibernacji."), _("Zmniejszysz go albo wyłączysz w zakładce „Cache i narzędzia” (tryb "
                                              "administratora).")),
}


def describe_path(path: str) -> tuple[str, str]:
    name = os.path.basename(path.rstrip("\\")).lower()
    if name in KNOWN_FOLDERS:
        return KNOWN_FOLDERS[name]
    if name.startswith("androidstudio") or name.startswith(("pycharm", "intellij")):
        return (_("Ustawienia i cache środowiska programistycznego."), _("Stare wersje pokaże zakładka „Cache i narzędzia”."))
    return "", ""


def _walk_sizes(top: str, cancel, counter: list, progress):
    sizes, children, order = {}, {}, []
    stack = [top]
    while stack:
        if cancel.is_set():
            break
        cur = stack.pop()
        order.append(cur)
        total = count = 0
        subs = []
        try:
            with os.scandir(cur) as it:
                for e in it:
                    try:
                        if is_link(e):
                            continue
                        if e.is_dir(follow_symlinks=False):
                            subs.append(e.path)
                        else:
                            st = e.stat(follow_symlinks=False)
                            count += 1
                            if not is_cloud_only(st):
                                total += st.st_size
                    except OSError:
                        pass
        except OSError:
            pass
        sizes[cur] = [total, count]
        children[cur] = subs
        stack.extend(subs)
        counter[0] += count
        if len(order) % 3000 == 0:
            progress(_("Liczę rozmiary folderów: {count} plików…  {cur}").format(count=number(counter[0]), cur=cur))
    for d in reversed(order):  # from the deepest folders upwards
        for s in children[d]:
            if s in sizes:
                sizes[d][0] += sizes[s][0]
                sizes[d][1] += sizes[s][1]
    return sizes, children


def scan_sizes(root: str, cancel, progress) -> dict:
    """The size of every folder under root. Two ways (Strategy): a whole drive in administrator mode is read from its
    file table, like WizTree does; everything else – and whenever that fails – is walked folder by folder."""
    if len(root) == 3 and root.endswith(":\\") and is_admin():
        progress(_("Czytam spis plików dysku {drive}…").format(drive=root[:2]))
        try:
            result = mft.scan_drive(root, cancel, lambda done, total: progress(
                _("Czytam spis plików dysku {drive}… {percent}%").format(drive=root[:2], percent=done * 100 // total)))
            return {**result, "fast": True}
        except mft.MftError as exc:
            note(f"reading the file table of {root[:2]} (walking the folders instead)", exc)
    return walk_sizes(root, cancel, progress)


def walk_sizes(root: str, cancel, progress) -> dict:
    """Asks Windows about every folder; the top-level ones are measured in parallel."""
    sizes, children, counter = {}, {}, [0]
    tops, total, count = [], 0, 0
    try:
        with os.scandir(root) as it:
            entries = list(it)
    except OSError:
        entries = []
    for e in entries:
        try:
            if is_link(e):
                continue
            if e.is_dir(follow_symlinks=False):
                tops.append(e.path)
            else:
                st = e.stat(follow_symlinks=False)
                count += 1
                total += 0 if is_cloud_only(st) else st.st_size
        except OSError:
            pass
    with ThreadPoolExecutor(max_workers=8) as pool:
        for job in as_completed([pool.submit(_walk_sizes, t, cancel, counter, progress) for t in tops]):
            s, c = job.result()
            sizes.update(s)
            children.update(c)
    for t in tops:
        if t in sizes:
            total += sizes[t][0]
            count += sizes[t][1]
    sizes[root] = [total, count]
    children[root] = [t for t in tops if t in sizes]
    return {"root": root, "sizes": sizes, "children": children}
