"""Translations: every text in _() has an English version, the {name} fields match, and `_` is never rebound."""
from __future__ import annotations

import ast
import re
import string
import unittest
from pathlib import Path

from tidyscope import i18n
from tidyscope.i18n import en_core, en_scanners, en_ui
from tidyscope.utils.format import fmt_age, human, parse_human

PACKAGE = Path(__file__).resolve().parent.parent / "tidyscope"
EN = {**en_core.TEXTS, **en_scanners.TEXTS, **en_ui.TEXTS}


def source_files():
    return [f for f in PACKAGE.rglob("*.py") if "i18n" not in f.parts]


def calls(name):
    """(file, line, arguments) of every name(...) call with constant texts."""
    for f in source_files():
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == name:
                yield f.relative_to(PACKAGE), n.lineno, n.args


def fields(text):
    return sorted(f for _lit, f, _spec, _conv in string.Formatter().parse(text) if f is not None)


class TranslationsComplete(unittest.TestCase):
    def test_every_text_has_english(self):
        missing = [f"{f}:{line}: {args[0].value!r}" for f, line, args in calls("_")
                   if args and isinstance(args[0], ast.Constant) and args[0].value not in EN]
        self.assertEqual(missing, [], "brak tłumaczenia:\n" + "\n".join(missing))

    def test_only_literal_texts(self):
        dynamic = [f"{f}:{line}" for f, line, args in calls("_") if not (args and isinstance(args[0], ast.Constant))]
        self.assertEqual(dynamic, [], "_() musi dostać stały tekst, inaczej test nie sprawdzi tłumaczenia")

    def test_placeholders_match(self):
        bad = [k for k, v in EN.items() if fields(k) != fields(v)]
        self.assertEqual(bad, [], "inne pola {…} w tłumaczeniu:\n" + "\n".join(bad))

    def test_no_stale_translations(self):
        used = {args[0].value for _f, _l, args in calls("_") if args and isinstance(args[0], ast.Constant)}
        self.assertEqual(sorted(set(EN) - used), [], "tłumaczenia tekstów, których już nie ma w kodzie")

    def test_plural_forms_translated(self):
        missing = [f"{f}:{line}: {args[1].value!r}" for f, line, args in calls("plural")
                   if len(args) == 4 and isinstance(args[1], ast.Constant) and args[1].value not in en_core.PLURALS]
        self.assertEqual(missing, [])

    def test_underscore_never_rebound(self):
        """`_` is the translation function – a variable with that name would silently shadow it."""
        bad = []
        for f in source_files():
            for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
                if isinstance(n, ast.Name) and n.id == "_" and isinstance(n.ctx, ast.Store):
                    bad.append(f"{f.name}:{n.lineno}")
                if isinstance(n, ast.arg) and n.arg == "_":
                    bad.append(f"{f.name}:{n.lineno}")
        self.assertEqual(bad, [])


class OwnWords(unittest.TestCase):
    """TidyScope describes itself in its own words – never “like” some other program."""

    COMPARISON = re.compile(r"(?i:\b(?:jak|jak we?|jak z|jak robi(?: to)?|podobn\w+ do|w stylu|na wzór|wzorem|wzorowan\w+ na|"
                            r"znan\w+ z|like|similar to|inspired by|modell?ed on|in the style of|better than|"
                            r"alternative to|(?:way|as) in|(?:the )?way))\s+(?:the )?[„“\"*]*([A-Z][\w+.-]+)")
    ALLOWED = {"Windows", "Explorer", "Eksploratorze"}  # parts of the system TidyScope works with

    def compared_with(self, text):
        return [m[0] for m in self.COMPARISON.finditer(text) if m[1] not in self.ALLOWED]

    def test_finds_comparisons(self):
        for text in ("miejsce — jak w OtherApp, ale", "read-only, like OtherApp does", "the way OtherApp does it",
                     "podobny do „OtherApp”"):
            self.assertTrue(self.compared_with(text), text)
        self.assertFalse(self.compared_with("Animacje: jak w Windows; like Windows"))

    def test_no_comparisons_to_other_programs(self):
        root = PACKAGE.parent
        files = [f for f in PACKAGE.rglob("*") if f.suffix in (".py", ".js", ".html", ".css")]
        for f in files + sorted(root.glob("*.md")):
            for number, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                self.assertEqual(self.compared_with(line), [], f"{f.relative_to(root)}:{number}")


class LanguageSwitch(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("pl")

    def test_english(self):
        i18n.set_language("en")
        self.assertEqual(i18n._("Usuń zaznaczone"), "Delete selected")
        self.assertEqual(human(1536 * 1024), "1.5 MB")
        self.assertEqual(i18n.plural(1, "pakiet", "pakiety", "pakietów"), "package")
        self.assertEqual(i18n.plural(5, "pakiet", "pakiety", "pakietów"), "packages")
        self.assertIn("yesterday", fmt_age(__import__("time").time() - 86400 - 60) + " yesterday")

    def test_polish(self):
        i18n.set_language("pl")
        self.assertEqual(i18n._("Usuń zaznaczone"), "Usuń zaznaczone")
        self.assertEqual(human(1536 * 1024), "1,5 MB")
        self.assertEqual(i18n.plural(3, "pakiet", "pakiety", "pakietów"), "pakiety")

    def test_log_sizes_readable_in_both_languages(self):
        self.assertEqual(parse_human("1,5 MB"), parse_human("1.5 MB"))

    def test_unknown_language_falls_back_to_english(self):
        i18n.set_language("de")
        self.assertEqual(i18n.LANG, "en")


if __name__ == "__main__":
    unittest.main()
