"""Fixed texts of the window (buttons, menus, tooltips) – translated here, so the page itself has no language."""
from __future__ import annotations

from ..config import APP_NAME
from ..i18n import _
from ..models import RISK_TIP, RISKS, Risk

SCAN_ALL_TIP = _("Jednocześnie liczy cache i narzędzia, szuka projektów, sprawdza programy i autostart (F5). "
                 "Duplikaty szuka się osobno w ich zakładce, bo to trwa dłużej.")
QUICK_TIP = _("Zaznacza zielone pozycje w zakładce „Cache i narzędzia” i ją otwiera. "
              "Przejrzysz listę i sam klikniesz „Wyczyść zaznaczone”.")


def ui_strings() -> dict:
    return {
        "windowTitle": _("{APP_NAME} — porządki na dysku").format(APP_NAME=APP_NAME),
        "risks": {str(r): RISKS[r][0] for r in (Risk.SAFE, Risk.CHECK, Risk.CAREFUL, Risk.PROTECTED)},
        "riskTip": RISK_TIP,
        # top bar and settings
        "search": _("Szukaj na liście:"),
        "searchTip": _("Wpisz fragment nazwy, folderu albo opisu (skrót: Ctrl+F)."),
        "clearSearch": _("Wyczyść wyszukiwanie"),
        "settings": _("Ustawienia"),
        "language": _("Język"),
        "recycle": _("Usuwaj do Kosza"),
        "recycleTip": _("Włączone: usunięte pliki trafiają do Kosza i można je przywrócić.\n"
                        "Cache i pliki tymczasowe są zawsze usuwane od razu (programy odtworzą je same)."),
        "detailed": _("Szczegóły techniczne"),
        "motion": _("Animacje"),
        "motionOn": _("Włączone"),
        "motionAuto": _("Jak w Windows"),
        "motionOff": _("Wyłączone"),
        "motionTip": _("„Włączone” — płynne animacje nawet wtedy, gdy w Windows efekty animacji są wyłączone. "
                       "„Jak w Windows” — według ustawienia Windows (Ustawienia → Ułatwienia dostępu → Efekty wizualne)."),
        "detailedTip": _("Wyłączone (zalecane): listy pokazują tylko to, co potrzebne do decyzji — co to jest, "
                         "ile zajmuje, kiedy było używane i co się stanie po usunięciu.\nWłączone: także "
                         "ścieżki, polecenia, wersje, wydawcy i skąd wiadomo, kiedy coś było używane."),
        "emptyBin": _("Opróżnij Kosz…"),
        "emptyBinTip": _("Dopiero opróżnienie Kosza naprawdę zwalnia miejsce. Windows zapyta o potwierdzenie."),
        "protected": _("Chronione…"),
        "protectedTip": _("Foldery, pliki i pakiety, których program nigdy nie zaznaczy ani nie usunie."),
        "adminMode": _("Tryb administratora"),
        "runAdmin": _("Uruchom jako administrator"),
        "runAdminTip": _("Uruchamia program ponownie z uprawnieniami administratora — wtedy da się "
                         "wyczyścić też pliki tymczasowe Windows. Windows zapyta o zgodę."),
        "mapUp": _("Folder wyżej"),
        "mapHint": _("Kliknij, żeby zobaczyć szczegóły; kliknij dwukrotnie, żeby wejść głębiej."),
        "mapOther": _("pliki i mniejsze foldery"),
        "mapEmpty": _("Ten folder jest pusty."),
        "checkUpdates": _("Sprawdzaj nowe wersje"),
        "checkUpdatesTip": _("Raz dziennie pyta GitHub o numer najnowszej wersji TidyScope i tylko Cię powiadamia — "
                             "niczego nie pobiera i nie wysyła żadnych danych o Tobie ani komputerze."),
        "settingsCopy": _("Kopia ustawień"),
        "exportSettings": _("Zapisz…"),
        "importSettings": _("Wczytaj…"),
        "settingsCopyTip": _("Zapisuje do pliku ustawienia i listę „Chronione…” — na wypadek ponownej instalacji Windows "
                             "albo dla drugiego komputera. Wczytanie nigdy niczego nie usuwa z listy chronionych."),
        "copyReport": _("Kopiuj raport"),
        "copyReportTip": _("Kopiuje do schowka wersję programu, wersję Windows i ostatnie błędy (bez Twojej nazwy użytkownika). "
                           "Możesz go wkleić, zgłaszając problem na GitHubie. Nic nie jest wysyłane automatycznie."),
        "reportCopied": _("Raport skopiowany. Przejrzyj go, zanim komuś wyślesz."),
        "cancel": _("Przerwij"),
        "scanAll": _("Skanuj wszystko"),
        # lists
        "select": _("Zaznacz"),
        "selectTip": _("Zaznacza za Ciebie według koloru ryzyka albo według tego, jak dawno coś było "
                       "używane. Czerwone pozycje zaznaczasz zawsze sam, klikając w kwadracik."),
        "selSafe": _("Bezpieczne (zielone)"),
        "selSafeCheck": _("Bezpieczne i do sprawdzenia (zielone + żółte)"),
        "selDays": [[90, _("Nieużywane od ponad {txt} (bez czerwonych)").format(txt=_("3 miesięcy"))],
                    [180, _("Nieużywane od ponad {txt} (bez czerwonych)").format(txt=_("pół roku"))],
                    [365, _("Nieużywane od ponad {txt} (bez czerwonych)").format(txt=_("roku"))]],
        "selVisible": _("Wszystko, co widać na liście"),
        "uncheckAll": _("Odznacz wszystko"),
        "explore": _("Pokaż w Eksploratorze"),
        "copyPath": _("Kopiuj ścieżkę"),
        "checkHighlighted": _("Zaznacz podświetlone"),
        "uncheckHighlighted": _("Odznacz podświetlone"),
        "protect": _("Chroń — nigdy nie usuwaj"),
        "detailsHint": _("Kliknij wiersz, żeby zobaczyć: co to jest, co się stanie po usunięciu i jak to przywrócić."),
        "details": _("Szczegóły"),
        "close": _("Zamknij"),
        # dialogs
        "yes": _("Tak"),
        "no": _("Nie"),
        "ok": _("OK"),
        "done": _("Gotowe"),
        "protectedTitle": _("Chronione — nigdy nie usuwaj"),
        "protectedIntro": _("Rzeczy z tej listy nigdy nie zostaną zaznaczone ani usunięte — także wtedy, gdy leżą w "
                            "środku czyszczonego folderu. Szybciej: kliknij prawym przyciskiem wiersz na liście i "
                            "wybierz „Chroń — nigdy nie usuwaj”."),
        "protectedPaths": _("Foldery i pliki"),
        "protectedPackages": _("Pakiety Pythona"),
        "addFolder": _("Dodaj folder…"),
        "addFile": _("Dodaj plik…"),
        "addPackage": _("Dodaj pakiet"),
        "removeFromList": _("Usuń z listy"),
        "listEmpty": _("Lista jest pusta."),
        # summary
        "recoverable": _("do odzyskania"),
        "safeNow": _("bezpiecznie od ręki"),
        "remind": _("Przypominaj co tydzień"),
        "remindTip": _("W każdą niedzielę o 18:00 TidyScope sprawdzi dysk w tle. Jeśli znajdzie co najmniej "
                       "2 GB bezpiecznych śmieci, zapyta, czy go otworzyć. Nigdy niczego nie usuwa sam."),
        "scanAllTip": SCAN_ALL_TIP,
        "quickTip": QUICK_TIP,
        "systemDisk": _("Dysk systemowy"),
        "whereRecover": _("Gdzie możesz odzyskać miejsce"),
        "showArrow": _("Pokaż →"),
        "diskUsed": _("zajęte"),
        "diskFree": _("wolne"),
        "diskRecover": _("do odzyskania"),
    }
