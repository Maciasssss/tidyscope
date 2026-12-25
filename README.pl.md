# TidyScope — porządki na dysku dla Windows

[English](README.md) | **Polski**

Czytelny program do odzyskiwania miejsca na dysku. Pokazuje, **co** zajmuje miejsce, **co się stanie**, gdy to usuniesz,
i **jak to przywrócić** — a decyzję zostawia Tobie. Nic nie jest usuwane bez Twojego potwierdzenia.

Szczególnie przydatny dla programistów: znajduje stare `venv`, `node_modules`, pliki budowania, nieużywane pakiety
Pythona i npm, emulatory Androida czy cache narzędzi — z datą ostatniego użycia przy każdej pozycji.

Program jest dostępny **po polsku i po angielsku**. Przy pierwszym uruchomieniu wybiera język Windows; zmienisz go
w każdej chwili w górnym pasku okna.

> Program usuwa pliki. Domyślnie przenosi je do Kosza i zapisuje każdą operację w dzienniku, ale zanim
> zatwierdzisz usunięcie, przeczytaj opis zaznaczonych pozycji.

![Podsumowanie: ile miejsca możesz odzyskać i gdzie](docs/summary_pl.png)

![Cache i narzędzia: przy każdej pozycji co to jest, co się stanie po usunięciu i jak to przywrócić](docs/caches_pl.png)

![Gdzie jest miejsce: foldery jako prostokąty — im większy, tym więcej zajmuje (dane przykładowe)](docs/map_pl.png)

![Aktualizacje: programy i sterowniki posegregowane według sprzętu, każdy ze stanem — zalecana, nie wymaga aktualizacji albo zbędne](docs/updates_pl.png)

![Puste foldery i skróty: foldery bez ani jednego pliku i skróty, które donikąd nie prowadzą (dane przykładowe)](docs/clutter_pl.png)

## Pobierz

Pobierz **`TidyScope.exe`** z [najnowszego wydania](https://github.com/Maciasssss/tidyscope/releases/latest) — jeden
plik, bez instalacji i bez Pythona. Windows SmartScreen może ostrzec o nieznanym wydawcy (plik nie jest podpisany
cyfrowo); wybierz *Więcej informacji → Uruchom mimo to* albo zbuduj .exe samodzielnie z kodu (opis niżej).

## Co potrafi

| Zakładka | Co robi |
|---|---|
| **Podsumowanie** | „Skanuj wszystko” jednym kliknięciem: ile miejsca możesz odzyskać, ile z tego bezpiecznie, w których kategoriach. „Zaznacz bezpieczny cache” zaznacza tylko zielone pozycje w „Cache i narzędzia” — przeglądasz je i sam klikasz „Wyczyść zaznaczone”. |
| **Gdzie jest miejsce** | Drzewo folderów posortowane według rozmiaru — od dysku w dół — albo **mapa** z prostokątów, w której większy znaczy cięższy. W trybie administratora cały dysk NTFS jest odczytywany wprost ze spisu plików (tak jak w WizTree, tylko do odczytu), więc trwa to kilka–kilkanaście sekund. Pokaż w Eksploratorze albo usuń do Kosza. |
| **Cache i narzędzia** | Pliki tymczasowe, raporty błędów i zrzuty awarii, cache przeglądarek (Chrome, Edge, Brave, Firefox, Opera, Vivaldi), dane stron do pracy bez internetu (żółte), cache aplikacji (Discord, VS Code, Steam i inne zbudowane jak przeglądarka), miniatury Windows oraz cache narzędzi: pip, uv, Poetry, Hugging Face, PyTorch, npm, Yarn, Pub (Flutter), Gradle, NuGet, Go, Playwright, Cypress, Conda, Docker. Do tego stare wersje rozszerzeń edytorów i dane starych wersji IDE, emulatory i obrazy systemu Androida. **Pozostałości po grach i grafice:** cache shaderów NVIDIA / AMD / Intel / DirectX / Steam (tylko pliki nieużywane od ponad 30 dni, więc gry, w które grasz, zachowują swój), rozpakowane instalatory sterowników (`C:\NVIDIA`, `C:\AMD`) i niedokończone pobierania Steam. W trybie administratora: zrzuty pamięci Windows po awariach (potrafią mieć kilka GB), pobrane aktualizacje Windows, Delivery Optimization, plik hibernacji (wyłączenie albo samo zmniejszenie o połowę z zachowaniem szybkiego uruchamiania), zmniejszanie dysków WSL/Docker (`.vhdx`), poprzednia instalacja Windows (`Windows.old`, przez wbudowane Oczyszczanie dysku) i stare składniki systemu (WinSxS, przez oficjalne narzędzie DISM). **Stare wersje sterowników**, które Windows trzyma po aktualizacji (nigdy używana ani najnowsza), usuwane wbudowanym narzędziem Windows `pnputil`. |
| **Programowanie** | Foldery w projektach: `venv`, `node_modules`, pliki budowania Flutter/Dart i Rust, cache Godot i Unity. Nieużywane pakiety Pythona (sprawdza importy w Twoich projektach i datę ostatniego użycia), globalne pakiety npm, zainstalowane środowiska (Python, Node.js z nvm, Java, .NET, Rust, Flutter). |
| **Programy i gry** | Zainstalowane programy i gry w grupach: **Gry**, **Programy**, **Potrzebne innym programom** (Visual C++, .NET, sterowniki – zwinięta i oznaczona na czerwono) oraz **Pozostałości po odinstalowanych programach** – foldery w AppData, ProgramData i Program Files, z których nie korzysta żaden zainstalowany program, usługa ani skrót i w których od ponad 60 dni nic się nie zmieniło (żółte albo czerwone, gdy są w nich programy lub zapisy gier; usuwane do Kosza). Gry odczytywane prosto ze Steam (wszystkie biblioteki, dokładny rozmiar i data ostatniej gry), Epic Games i Xbox, a także gry z Battle.net, EA, Riot, Ubisoft i GOG. Ostatnie użycie pozostałych programów – z historii uruchomień Windows. Filtry: nieużywane od 3 miesięcy / pół roku / roku, bez śladu uruchomienia. Programy usuwa ich własny deinstalator; gry ze Steam są przekazywane Steamowi, który pyta o potwierdzenie. Zamiast odinstalowywać, rzadko używane gry i programy możesz **skompresować**: pliki zostają i działają, ale zajmują 10–50% mniej (wbudowana kompresja Windows, w pełni odwracalna przyciskiem **Cofnij kompresję**). |
| **Autostart** | Wszystko, co startuje samo: programy (co to jest i kiedy ostatnio uruchamiałeś je sam), **zadania w tle** z Harmonogramu zadań (aktualizatory, powiadomienia – z informacją, kiedy się uruchamiają) i **usługi innych firm** startujące automatycznie. Wyłączenie niczego nie usuwa: programy mają ten sam przełącznik co Menedżer zadań, zadania są wyłączane w Harmonogramie, a usługi przechodzą na „Ręczne” (dalej startują, gdy program ich potrzebuje, a ponowne włączenie przywraca dokładnie poprzednie ustawienie). Antywirus, aktualizatory przeglądarek (poprawki bezpieczeństwa) i programy sterowników (dźwięk, grafika, kierownice, pady) są oznaczone na czerwono i nigdy nie są zaznaczane automatycznie. |
| **Aktualizacje** | Programy i sterowniki w czytelnych sekcjach — programy, karta graficzna, procesor i chipset, dźwięk i słuchawki, płyta główna i BIOS, sieć, dyski, urządzenia oraz sterowniki samego Windows (zwinięte) — i przełącznik: **Wszystko / Zalecane / Nie wymaga aktualizacji / Zbędne**. Każda pozycja ma kolorowy stan, więc od razu widać, co warto zrobić. **Programy:** nowsze wersje znalezione przez winget (oficjalny menedżer pakietów Windows) — zaznacz je i kliknij **Aktualizuj zaznaczone programy**. **Sterowniki:** pyta Windows Update, jakie nowsze sterowniki czekają, a dla reszty pokazuje oficjalne źródło (aplikacje NVIDIA / AMD / Intel, strona producenta płyty głównej). Oferty Windows Update *starsze* od tego, co masz (częste przy NVIDIA), są oznaczone jako zbędne. **Stare kopie sterowników**, które Windows trzyma po aktualizacjach (przy NVIDIA kilka GB), też są na liście — usuniesz je w „Cache i narzędzia”. Sterowników TidyScope sam nie instaluje — **Otwórz Windows Update** prowadzi do Aktualizacji opcjonalnych. BIOS jest pokazany z ostrzeżeniem, żeby aktualizować go tylko według instrukcji producenta. |
| **Duplikaty** | Identyczne pliki (porównanie zawartości) albo podobne zdjęcia. Automatyczne zaznaczanie: „zostaw oryginały”, najnowszą, najstarszą albo kopie w wybranym folderze. Podgląd zdjęć, zamiana kopii na dowiązania twarde (plik zostaje w obu miejscach, a miejsce zajmuje raz). |
| **Największe pliki** | Lista największych plików na dysku (domyślnie z pominięciem folderów systemowych, programów i katalogów programistycznych). |
| **Puste foldery i skróty** | Foldery bez ani jednego pliku i skróty, które prowadzą do nieistniejących programów. Tuż przed usunięciem program sprawdza jeszcze raz, czy folder nadal jest pusty, a skrót zepsuty. |
| **Historia** | Dziennik wszystkich usunięć i licznik „łącznie odzyskano”. Przywracanie plików z Kosza dokładnie na swoje miejsce i ponowna instalacja odinstalowanych pakietów Pythona. |

Każda lista ma domyślnie widok prosty — tylko to, co potrzebne do decyzji: co to jest, ile zajmuje, kiedy było ostatnio używane i co się stanie po usunięciu. Włącz **Szczegóły techniczne** (Ustawienia – ikona suwaków na dole lewego paska), żeby zobaczyć też ścieżki, polecenia, wersje, wydawców i to, skąd wiadomo, kiedy coś było używane.

Po otwarciu programu od razu widać **wyniki z poprzedniego skanu** z datą; da się je zaznaczać i usuwać dopiero po odświeżeniu.

Poza tym: nowoczesny, ciemny interfejs (szklane panele, „płynny” wskaźnik dysku w Podsumowaniu, płynne animacje,
które słuchają ustawienia Windows „ogranicz animacje”), szukanie na każdej liście (Ctrl+F), menu „Zaznacz” według ryzyka lub wieku,
opcjonalne przypomnienie raz w tygodniu (tylko powiadomienie — nigdy nie usuwa niczego samo), kopia ustawień do pliku
i przycisk **Kopiuj raport** do zgłaszania problemów (bez Twojej nazwy użytkownika).

Raz dziennie TidyScope pyta GitHub o numer najnowszego wydania i pokazuje informację, gdy jest nowsze. Niczego nie pobiera
i nie wysyła żadnych danych o Tobie ani komputerze; wyłączysz to w Ustawieniach.

## Bezpieczeństwo

* Każda pozycja ma ocenę ryzyka: **zielona** (program sam to odtworzy), **żółta** (przeczytaj i zdecyduj),
  **czerwona** (ostrożnie). Czerwonych program nigdy nie zaznacza automatycznie.
* Przy każdej pozycji: *co to jest*, *co się stanie, gdy usuniesz* i *jak przywrócić*.
* Przed odinstalowaniem programów, sprzątaniem Windows albo aktualizacją programów TidyScope proponuje utworzenie
  **punktu przywracania systemu** (w trybie administratora), żeby dało się cofnąć Windows do stanu sprzed zmian.
* Skanery pomijają foldery Windows, Program Files, AppData, repozytoria git i foldery zainstalowanych programów.
* Lista **Chronione** — Twoje foldery, pliki i pakiety, których program nie ruszy.
* Ostatnia linia obrony w samym usuwaniu: dysk, Windows, folder konta, Program Files i sam TidyScope
  nie zostaną usunięte nawet przez pomyłkę.
* Domyślnie **Kosz**, dziennik każdej operacji i przywracanie w zakładce Historia.

## Wymagania

* Windows — program jest testowany na Windows 11
* [Python](https://www.python.org/downloads/) — testowany na wersji 3.13
* [pywebview](https://pypi.org/project/pywebview/) — okno; korzysta z Microsoft Edge WebView2, wbudowanego w Windows 11
* opcjonalnie [Pillow](https://pypi.org/project/pillow/) — podgląd zdjęć i wyszukiwanie podobnych zdjęć
  (bez niego reszta programu działa normalnie)

## Jak uruchomić

### Z kodu źródłowego

```powershell
git clone https://github.com/Maciasssss/tidyscope.git
cd tidyscope
python -m pip install pywebview pillow    # pillow opcjonalnie
```

Potem dwuklik na **`Run TidyScope.bat`** (otwiera program bez okna konsoli) albo w terminalu:

```powershell
python -m tidyscope
```

Niektóre pozycje (aktualizacje Windows, plik hibernacji, dyski WSL) wymagają uprawnień administratora —
program ma do tego przycisk **„Uruchom jako administrator”**.

### Jako jeden plik `TidyScope.exe`

Dwuklik na **`build_exe.bat`**. Skrypt tworzy osobne środowisko `.venv-build` (nie zaśmieca Twojego Pythona),
sprawdza kod, uruchamia testy i dopiero gdy wszystko przejdzie, buduje `TidyScope.exe` w folderze projektu.
Gotowy plik działa na komputerach bez zainstalowanego Pythona.

### Testy

```powershell
python -m unittest discover -s tests -t . -v
```

albo dwuklik na `run_tests.bat`. Testy działają na plikach tymczasowych — nie dotykają Twoich plików,
dziennika ani Kosza. Jeden z nich sprawdza, czy każdy tekst programu ma tłumaczenie na angielski.

## Gdzie program zapisuje dane

W swoim folderze (albo w `%LOCALAPPDATA%\TidyScope`, jeśli do folderu programu nie da się pisać):

| Plik | Zawartość |
|---|---|
| `dziennik_usuniec.txt` | co, kiedy i jak zostało usunięte |
| `odinstalowane_pakiety.txt` | odinstalowane pakiety Pythona i npm (do ponownej instalacji) |
| `ustawienia.json` | język, opcje, lista Chronione, ostatnio wybrane foldery |
| `ustawienia.kopia.json` | poprzednia wersja ustawień — używana, gdy główny plik się uszkodzi |
| `bledy.log` | techniczne szczegóły błędów (powstaje dopiero po błędzie; nigdzie nie jest wysyłany) |
| `poprzednie_wyniki.json` | listy z ostatniego skanu, pokazywane od razu po otwarciu |
| `pamiec_pomiarow.json` | wyniki wolnych pomiarów i numer najnowszego wydania |
| `ostatni_skan.json` | wynik ostatniego skanu do ekranu Podsumowanie |

Te pliki są w `.gitignore` — to Twoje dane, nie część kodu.

## Budowa programu

Kod jest podzielony na warstwy (`ui` → `scanners` → `deletion` / `history` → `safety` → `utils`) i korzysta
z kilku wzorców projektowych: strategia + fabryka (sposoby usuwania), metoda szablonowa, rejestr źródeł cache,
repozytorium, fasada. Tłumaczenia leżą w `tidyscope/i18n`. Szczegóły oraz instrukcja dodawania nowego źródła
i nowego języka: [ARCHITEKTURA.md](ARCHITEKTURA.md).

## Licencja

[MIT](LICENSE)
