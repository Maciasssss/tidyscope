# TidyScope — jak zbudowany jest program

[English](ARCHITECTURE.md) | **Polski**

Kod, komentarze i docstringi są po angielsku. Teksty interfejsu są w kodzie po polsku i każdy ma tłumaczenie
na angielski (sekcja „Języki” niżej).

Program jest podzielony na warstwy. Zależności idą tylko **w dół** — interfejs korzysta ze skanerów i usuwania,
ale skanery i usuwanie nic nie wiedzą o oknie (dzięki temu da się je testować bez interfejsu).

```
gui/web/       strona: HTML, CSS, JS (bez logiki i tekstów)  ← pokazuje to, co wyśle gui/
gui/          okno (pywebview), kontrolery zakładek, model listy  ← korzysta ze wszystkiego poniżej
scanners/      „co zajmuje miejsce” (każde źródło osobno)
deletion.py    „jak usunąć” (strategie)      history.py  dziennik, Kosz, przywracanie
safety.py      „czego nie wolno ruszać”       reminder.py  cotygodniowe przypomnienie
models.py  settings.py  utils/ (format, pliki, Windows API, procesy)
i18n/          języki: funkcja _() i tłumaczenia na angielski
config.py      ścieżki i stałe                           ← nie zależy od niczego
```

## Najważniejsze pliki

| Plik | Odpowiada za |
|---|---|
| `config.py` | ścieżki programu, folder danych (obok programu albo w AppData), stałe |
| `models.py` | `CleanupItem` – „coś, co można usunąć” (co to jest, co się stanie, jak przywrócić), `Risk`, `Mode` |
| `safety.py` | `SafetyPolicy` i `is_critical_path` – czego program **nigdy** nie usunie; rozpoznawanie folderów programów |
| `deletion.py` | `DeletionService` – jedyne wejście do usuwania |
| `history.py` | `DeletionLog`, `PackageLog`, `RecycleBin` – historia i przywracanie |
| `scanners/catalog.py` | zbiera wszystkie źródła „Cache i narzędzia” |
| `scanners/games.py` | gry prosto z launcherów (biblioteki i manifesty Steam, Epic, Xbox) i rozpoznawanie gier wśród programów Windows |
| `scanners/drivers.py` | zainstalowane sterowniki według kategorii, aktualizacje sterowników z Windows Update (tylko wyszukiwanie) i oficjalne źródło dla każdego urządzenia |
| `scanners/update_advisor.py` | decyzje zakładki „Aktualizacje” bez okna i bez wywołań systemu: do której sekcji (karta graficzna, procesor i chipset, dźwięk i słuchawki, płyta główna i BIOS, sieć, dyski, urządzenia, systemowe) i z jakim stanem (zalecana, sprawdź, ostrożnie, aktualny, automatycznie, zbędne) trafia każdy program i sterownik |
| `scanners/driver_store.py` | stare wersje sterowników, które Windows trzyma po aktualizacji (np. NVIDIA, ok. 1–3 GB każda): tylko pakiety firm zewnętrznych, nigdy najnowsza wersja, nigdy ta, której używa urządzenie; usuwa oficjalne narzędzie Windows `pnputil /delete-driver` (bez `/force`) |
| `scanners/gpu_game_caches.py` | cache shaderów (NVIDIA, AMD, Intel, DirectX, Steam), pozostałości instalatorów sterowników, niedokończone pobierania Steam |
| `scanners/startup.py` | to, co startuje samo: klucze Run i foldery Autostart (przełącznik Menedżera zadań, StartupApproved), zadania Harmonogramu spoza `\Microsoft\` (schtasks) i automatyczne usługi innych firm (Automatyczna ↔ Ręczna przez `sc config`, poprzedni typ uruchamiania zapamiętany w ustawieniach) |
| `scanners/leftovers.py` | foldery po odinstalowanych programach: folder trafia na listę tylko wtedy, gdy jego nazwa nie pasuje do niczego zainstalowanego, żadna znana ścieżka (programy, usługi, autostart, skróty w menu Start, uruchomione programy, PATH) nie wskazuje do środka i nic się w nim nie zmieniło od 60 dni; paczek sterowników nigdy nie pokazuje |
| `scanners/winget.py` | aktualizacje programów przez winget (lista oraz aktualizacja tylko tego, co potwierdził użytkownik) |
| `compression.py` | odwracalna kompresja Windows (compact.exe /EXE) rzadko używanych gier i programów |
| `restore_point.py` | punkt przywracania systemu przed odinstalowaniem programów, sprzątaniem Windows albo aktualizacją programów |
| `utils/safe_file.py` | zapis pliku z danymi w jednym kroku (plik tymczasowy → podmiana), więc awaria nigdy nie zostawi połowy pliku |
| `errorlog.py` | nieoczekiwane błędy ze szczegółami (`bledy.log`); `report()` dla błędów pomijanych celowo – pasek stanu mówi wtedy, że czegoś nie udało się sprawdzić |
| `utils/scan_cache.py` | pamięta wolne pomiary między uruchomieniami (analiza magazynu składników DISM, ok. 30 s) przez dobę; zapominane po sprzątaniu |
| `utils/mft.py` | czyta spis plików dysku NTFS wprost z dysku (tylko do odczytu, administrator); cokolwiek nietypowego = `MftError` i zwykłe przeglądanie folderów |
| `utils/shortcuts.py` | czytnik skrótów `.lnk`: mówi „zepsuty” tylko wtedy, gdy to pewne (lokalny, podłączony dysk, plik naprawdę nie istnieje) |
| `scanners/browsers.py` | przeglądarki i aplikacje zbudowane jak przeglądarka: jeden opis układu folderów Chromium dla wszystkich |
| `scanners/clutter.py` | puste foldery i zepsute skróty |
| `gui/results.py` | `ResultStore` – listy z poprzedniego skanu, pokazywane od razu po otwarciu |
| `releases.py` | czy jest nowsza wersja (raz dziennie, tylko powiadomienie) |
| `support.py` | raport do zgłoszenia problemu, bez nazwy użytkownika i komputera |
| `utils/vdf.py` | czytnik plików Steama w formacie KeyValues (libraryfolders.vdf, appmanifest_*.acf) |
| `gui/app.py` | kontroler: zakładki, zadania w tle, „Skanuj wszystko” (skany działają jednocześnie) – bez kodu okna; z oknem rozmawia przez `Bridge` |
| `gui/confirm.py` | teksty wspólnego potwierdzenia usuwania i raportu (co trafi dokąd, propozycja punktu przywracania) |
| `gui/listmodel.py` | `ListModel` – wiersze, grupy, ryzyko, pola wyboru, szukanie, sortowanie (to, co robiła dawna lista Tk) |
| `gui/tabs/` | kontroler każdej zakładki: kontrolki paska, akcje (`do_<akcja>`), szczegóły; `ScanTab` = skan w tle → pokaż |
| `gui/window.py` | okno pywebview: `WebBridge` (strona odpytuje o widoki i pytania; z każdej zakładki zostaje tylko najnowszy widok) i `Api` (co strona może wywołać) |
| `gui/web/` | sama strona: wirtualizowane listy, „płynny” wskaźnik w Podsumowaniu, okna dialogowe, menu; `?mock` pokazuje przykładowe dane w przeglądarce |

## Zastosowane wzorce i zasady

* **Strategia + Fabryka** (`deletion.py`) – każdy tryb usuwania (Kosz, na stałe, zawartość folderu, polecenie,
  pip, npm, deinstalator) to osobna klasa; `strategy_for()` dobiera ją do trybu. Nowy tryb = nowa klasa.
* **Metoda szablonowa** – `PathStrategy.run()` (cele → kontrola bezpieczeństwa → usunięcie → dziennik) oraz
  `ScanTab.refresh()` w zakładkach (ustawienia → przygotuj widok → skan w tle → wynik).
* **Rejestr** (`scanners/registry.py`) – źródła cache zgłaszają się dekoratorem `@cache_source`; dodanie źródła
  nie wymaga zmiany kodu, który je zbiera (zasada otwarte–zamknięte).
* **Repozytorium** (`history.py`) – reszta programu nie zna formatu plików dziennika ani Kosza.
* **Fasada** (`scanners/dev_environment.py`) – zakładka „Programowanie” woła jedną funkcję zamiast pięciu skanerów.
* **Model / model widoku** – skanery zwracają `CleanupItem`, lista w oknie trzyma jego słownikową wersję (`to_row`).
* **Odwracanie zależności** – `DeletionService` dostaje politykę bezpieczeństwa i dzienniki w konstruktorze,
  więc testy podają własne (pliki tymczasowe zamiast Twojego dziennika).
* **Łańcuch odpowiedzialności** (`scanners/update_advisor.py`) – `DRIVER_RULES` to lista małych reguł; pierwsza,
  która zna dany sterownik, decyduje o jego stanie. Nowy przypadek = nowa reguła na liście, reszta bez zmian.
* **Pamiątka (Memento)** – `ListModel.dump()/load()` zapisują i odtwarzają listę z poprzedniego skanu. Odtworzone wiersze
  (`stale`) nie mają poleceń, nie dają się zaznaczyć, a `App.delete_rows` i tak by je odrzucił.
* **„Stare od razu, nowe w tle”** (`SlowMeasure` w `utils/scan_cache.py`) – wolny pomiar (DISM) pokazuje ostatnią odpowiedź,
  a nową robi w tle; zatrzymywany przed każdym usuwaniem i przy zamykaniu.
* **Kompozyt** – „Skanuj wszystko” uruchamia skany zakładek obok siebie i pokazuje każdy wynik, gdy tylko jest gotowy.
* **Szybkość** – kliknięcie kwadracika wysyła do strony tylko zaznaczenie (`checks`), a nie całą listę od nowa; cały
  widok idzie tylko wtedy, gdy zmieniają się wiersze (`ListModel.shape`). Animacje strony nie restartują się przy odświeżeniu.
* **Pojedyncza odpowiedzialność** – każdy moduł robi jedną rzecz; strona (`gui/web/app.js`) tylko rysuje to, co przyśle Python, i zgłasza kliknięcia.

## Bezpieczeństwo (warstwy ochrony)

1. Skanery pomijają foldery systemowe, AppData, repozytoria git i foldery programów.
2. Każda pozycja ma ocenę ryzyka; czerwonych nic nie zaznacza automatycznie.
3. Lista „Chronione” użytkownika.
4. `is_critical_path` – ostatnia linia obrony w samym usuwaniu (dysk, Windows, pliki rozruchowe i odzyskiwania, foldery
   wszystkich kont, Pulpit/Dokumenty/OneDrive tam, gdzie naprawdę są, Program Files, sam program i każdy folder, który
   zawiera któreś z tych miejsc). Sprawdza ścieżkę tak, jak zapisana, i to, dokąd naprawdę prowadzi (dowiązania).
   `still_unneeded` tuż przed usunięciem sprawdza, czy folder nadal jest pusty, a skrót zepsuty.
   W folderze Windows wolno usunąć tylko pliki tymczasowe, pobrane aktualizacje i zrzuty pamięci `*.dmp` (`is_crash_dump`).
   Duplikaty: `copy_survives` tuż przed usunięciem sprawdza, czy kopia, która ma zostać, nadal jest i się nie zmieniła.
5. Domyślnie Kosz, dziennik każdej operacji i przywracanie w zakładce Historia.

## Jak dodać nowe źródło do „Cache i narzędzia”

```python
from ..i18n import _
from ..models import CleanupItem, Risk
from .registry import cache_source

@cache_source
def moje_zrodlo(cancel, progress):
    yield CleanupItem(_("Nazwa"), [folder], _("Co to jest"), _("Co się stanie"), risk=Risk.SAFE, size=rozmiar)
```
…dopisz moduł do `SOURCE_MODULES` w `scanners/catalog.py` i tłumaczenia tekstów do `i18n/en_scanners.py`.

## Języki (polski i angielski)

Teksty w kodzie są po polsku i oznaczone funkcją `_()` – tak jak w standardowym `gettext`:

```python
from ..i18n import _
action("delete", _("Usuń zaznaczone"), primary=True)
_("Zaznaczono {count} {word}").format(count=n, word=plural(n, "pozycja", "pozycje", "pozycji"))
```

* Tłumaczenia leżą w `tidyscope/i18n/en_core.py`, `en_scanners.py`, `en_ui.py` jako słownik
  `{tekst polski: tekst angielski}`. Odmiana przez liczbę: `plural()` i słownik `PLURALS`.
* Liczby i daty formatuj przez `utils/format.py` (`human`, `number`, `decimal`, `fmt_age`) – same wybiorą
  przecinek albo kropkę.
* Pliki danych (dziennik, ustawienia) zapisują znaczniki niezależne od języka, a etykiety tłumaczone są dopiero
  w oknie. Dzięki temu dziennik z polskiej wersji czyta się w angielskiej i odwrotnie.
* Język wybiera się przy starcie (zmienna `TIDYSCOPE_LANG` → ustawienie z okna → język Windows); zmiana w oknie
  uruchamia program ponownie.
* `tests/test_i18n.py` pilnuje, żeby każdy tekst miał tłumaczenie, pola `{nazwa}` się zgadzały, a w słownikach
  nie zostawały tłumaczenia tekstów, których już nie ma.

**Nowy tekst:** napisz go po polsku w `_()` i dopisz tłumaczenie do odpowiedniego pliku `en_*.py` (test powie,
którego brakuje). **Nowy język:** dodaj go do `LANGUAGES` w `i18n/__init__.py` i plik(i) z tłumaczeniami
wczytywane w `set_language()`.

## Uruchamianie

* program z kodu: `Run TidyScope.bat` (albo `pythonw TidyScope.pyw`)
* testy: `run_tests.bat` (albo `python -m unittest discover -s tests -t .`)
* nowy `TidyScope.exe`: `build_exe.bat` (najpierw kontrola kodu i testy)
