"""Caches and temporary files that programs will recreate themselves."""
from __future__ import annotations

import dataclasses
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from ..config import HOME, LOCAL, PROGRAMDATA, TEMP_MIN_AGE_DAYS, WINDIR
from ..models import CleanupItem as loc  # short name: the list below is mostly data
from ..safety import user_temp_dirs
from ..utils.fs import dir_size, last_access, old_children
from .registry import cache_source
from ..i18n import _


def browser_cache_dirs(user_data: Path) -> list[Path]:
    out = []
    try:
        for profile in user_data.iterdir():
            for sub in ("Cache", "Code Cache", "GPUCache"):
                if (profile / sub).is_dir():
                    out.append(profile / sub)
    except OSError:
        pass
    return out


def cache_locations():
    """Folders whose CONTENTS programs will recreate themselves."""
    redownload = _("Następnym razem trzeba będzie pobrać to ponownie (potrzebny internet, chwilę dłużej).")
    return [
        loc(_("Pliki tymczasowe (Twoje konto)"), user_temp_dirs(),
            _("Śmieci po instalatorach i programach, nieruszane od ponad {TEMP_MIN_AGE_DAYS} dni.").format(TEMP_MIN_AGE_DAYS=TEMP_MIN_AGE_DAYS),
            _("Nic — programy tworzą takie pliki na bieżąco. Pliki w użyciu zostaną pominięte."),
            min_age=TEMP_MIN_AGE_DAYS),
        loc(_("Pliki tymczasowe Windows"), [WINDIR / "Temp"],
            _("Pliki tymczasowe systemu, nieruszane od ponad {TEMP_MIN_AGE_DAYS} dni.").format(TEMP_MIN_AGE_DAYS=TEMP_MIN_AGE_DAYS),
            _("Nic. Bez uprawnień administratora część plików zostanie pominięta."), min_age=TEMP_MIN_AGE_DAYS),
        loc(_("Cache pip (Python)"), [LOCAL / "pip" / "Cache"], _("Paczki Pythona pobrane przez pip install."), redownload),
        loc(_("Cache uv (Python)"), [LOCAL / "uv" / "cache"], _("Paczki pobrane przez menedżer pakietów uv."), redownload),
        loc(_("Cache Poetry (Python)"), [LOCAL / "pypoetry" / "Cache"], _("Paczki pobrane przez Poetry."), redownload),
        loc(_("Modele i dane Hugging Face"), [HOME / ".cache" / "huggingface"], _("Pobrane modele AI i zbiory danych."),
            _("Programy, które z nich korzystają, pobiorą je ponownie — to mogą być gigabajty."),
            _("Pobiorą się automatycznie przy następnym użyciu modelu (potrzebny internet)."), risk="check"),
        loc(_("Cache PyTorch"), [HOME / ".cache" / "torch"], _("Pobrane wagi modeli PyTorch."),
            _("Skrypty pobiorą wagi ponownie przy następnym uruchomieniu."), risk="check"),
        loc(_("Cache pre-commit"), [HOME / ".cache" / "pre-commit"], _("Środowiska narzędzia pre-commit."), redownload),
        loc(_("Cache npm (Node.js)"), [LOCAL / "npm-cache"], _("Paczki pobrane przez npm install."), redownload),
        loc(_("Cache Yarn (Node.js)"), [LOCAL / "Yarn" / "Cache"], _("Paczki pobrane przez Yarn."), redownload),
        loc(_("Cache Cypress"), [LOCAL / "Cypress" / "Cache"], _("Programy testowe pobrane przez Cypress."),
            _("Testy Cypress nie ruszą, dopóki nie pobierzesz go ponownie."), "npx cypress install", risk="check"),
        loc(_("Cache Pub (Dart/Flutter)"), [LOCAL / "Pub" / "Cache"], _("Paczki Dart/Flutter pobrane przez flutter pub get."),
            _("Projekty Fluttera trzeba będzie odświeżyć poleceniem „flutter pub get”. Narzędzia zainstalowane przez "
            "„dart pub global activate” znikną."), _("flutter pub get w każdym projekcie."), risk="check"),
        loc(_("Cache Gradle (Android/Java)"), [HOME / ".gradle" / "caches"], _("Biblioteki Androida/Javy pobrane przez Gradle."),
            _("Następna kompilacja projektu Android/Flutter pobierze je od nowa i potrwa dłużej.")),
        loc(_("Pobrane wersje Gradle"), [HOME / ".gradle" / "wrapper" / "dists"], _("Pełne wersje programu Gradle (np. gradle-9.3.1)."),
            _("Projekt pobierze swoją wersję Gradle przy następnej kompilacji (ok. 150 MB na wersję).")),
        loc(_("Logi Gradle"), [HOME / ".gradle" / "daemon"], _("Dzienniki działania procesów Gradle."),
            _("Nic — to tylko logi."), min_age=1),
        loc(_("Cache NuGet (.NET)"), [HOME / ".nuget" / "packages"], _("Paczki .NET."), redownload),
        loc(_("Cache Go"), [LOCAL / "go-build"], _("Cache kompilatora Go."), _("Następna kompilacja potrwa dłużej.")),
        loc(_("Przeglądarki Playwright"), [LOCAL / "ms-playwright"],
            _("Przeglądarki (Chromium itp.) pobrane przez Playwright do automatyzacji i testów."),
            _("Skrypty Playwright nie ruszą, dopóki nie pobierzesz przeglądarek ponownie."),
            _("python -m playwright install  (albo: npx playwright install)"), risk="check", used_glob="*/*/*.exe"),
        loc(_("Zrzuty awarii programów"), [LOCAL / "CrashDumps"],
            _("Pliki .dmp tworzone, gdy program się wysypie."), _("Nic — przydają się tylko twórcom tych programów.")),
        loc(_("Raporty błędów Windows"), [LOCAL / "Microsoft" / "Windows" / "WER",
                                       PROGRAMDATA / "Microsoft" / "Windows" / "WER" / "ReportArchive"],
            _("Archiwum raportów o awariach."), _("Nic — Windows już je wysłał albo nie są potrzebne.")),
        loc(_("Cache przeglądarki Chrome"), browser_cache_dirs(LOCAL / "Google" / "Chrome" / "User Data"),
            _("Zapisane kawałki stron internetowych."),
            _("Strony załadują się raz trochę wolniej. Hasła, historia i zakładki ZOSTAJĄ. Najlepiej zamknij Chrome.")),
        loc(_("Cache przeglądarki Edge"), browser_cache_dirs(LOCAL / "Microsoft" / "Edge" / "User Data"),
            _("Zapisane kawałki stron internetowych."),
            _("Strony załadują się raz trochę wolniej. Hasła, historia i zakładki ZOSTAJĄ. Najlepiej zamknij Edge.")),
    ]


def _measure(item: loc, cancel, progress):
    """Measure the size (and last-use date) of one location. None if the folder doesn't exist."""
    existing = [p for p in item.paths if os.path.isdir(p)]
    if not existing or cancel.is_set():
        return None
    progress(_("Liczę: {name}…").format(name=item.name))
    if item.min_age:
        size = sum(sz for p in existing for _path, sz in old_children(p, item.min_age, cancel))
    else:
        size = sum(dir_size(p, cancel) for p in existing)
    used = item.last_used
    if item.used_glob:  # e.g. Playwright browsers: when their .exe last ran
        used = last_access([str(f) for p in existing for f in Path(p).glob(item.used_glob)])
    return dataclasses.replace(item, paths=existing, size=size, last_used=used)


@cache_source
def cache_folders(cancel, progress):
    """Cache folders – measured several at once (the disk responds faster), yielded as soon as each is ready."""
    with ThreadPoolExecutor(max_workers=6) as pool:
        for job in as_completed([pool.submit(_measure, item, cancel, progress) for item in cache_locations()]):
            item = job.result()
            if item:
                yield item
