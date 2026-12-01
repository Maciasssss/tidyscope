"""Program languages: Polish and English.

UI texts are written in Polish in the code and marked with _() – just like standard gettext:

    _("Usuń zaznaczone")
    _("Zaznaczono {count} pozycji").format(count=n)

Translations live in separate files (en_core.py, en_scanners.py, en_ui.py) as a dict
{Polish text: English text}. A missing translation doesn't break the program – the Polish text is shown –
and tests/test_i18n.py makes sure none is missing and that the {name} fields match.

The language is chosen once, at startup: the TIDYSCOPE_LANG variable (tests) → the choice saved from the window
→ the Windows display language. Changing it in the window needs a restart, because some texts are computed when
the modules load.
"""
from __future__ import annotations

import ctypes
import os

LANGUAGES = {"pl": "Polski", "en": "English"}
FALLBACK = "en"  # for Windows in any language other than Polish

_texts: dict[str, str] = {}
_plurals: dict[str, tuple[str, str]] = {}
LANG = "pl"


def system_language() -> str:
    """Windows language: Polish → "pl", anything else → English."""
    try:
        lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
    except (AttributeError, OSError):
        return FALLBACK
    return "pl" if lang_id & 0x3FF == 0x15 else FALLBACK  # 0x15 = LANG_POLISH


def preferred_language() -> str:
    env = os.environ.get("TIDYSCOPE_LANG", "").lower()
    if env in LANGUAGES:
        return env
    from ..settings import SETTINGS
    saved = SETTINGS.data.get("language")
    return saved if saved in LANGUAGES else system_language()


def set_language(lang: str) -> None:
    global LANG, _texts, _plurals
    LANG = lang if lang in LANGUAGES else FALLBACK
    if LANG == "en":
        from . import en_core, en_scanners, en_ui
        _texts = {**en_core.TEXTS, **en_scanners.TEXTS, **en_ui.TEXTS}
        _plurals = dict(en_core.PLURALS)
    else:
        _texts, _plurals = {}, {}


def _(text: str) -> str:
    """The text in the current language (the key is the Polish text)."""
    return _texts.get(text, text)


def plural(n: int, one: str, few: str, many: str) -> str:
    """Plural forms. Polish has three (1 plik, 2 pliki, 5 plików), English has two."""
    if LANG == "en":
        singular, plural_form = _plurals.get(one, (one, many))
        return singular if n == 1 else plural_form
    if n == 1:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


set_language(preferred_language())
