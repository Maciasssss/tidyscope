"""Formatting for humans: sizes, dates, “3 days ago”, plural forms – in the current language."""
from __future__ import annotations

import datetime as dt
import re
import time

from .. import i18n
from ..i18n import _, plural  # noqa: F401  (plural: kept here as the existing import location for the rest of the program)


def _decimal(text: str) -> str:
    """Polish uses a decimal comma (1,5 GB), English a point (1.5 GB)."""
    return text.replace(".", ",") if i18n.LANG == "pl" else text


def number(n: int) -> str:
    """A number with a thousands separator: 11 179 in Polish, 11,179 in English."""
    text = f"{n:,}"
    return text.replace(",", " ") if i18n.LANG == "pl" else text


def decimal(x: float, digits: int = 1) -> str:
    """A decimal number: 5,0 in Polish, 5.0 in English."""
    return _decimal(f"{x:.{digits}f}")


def human(n) -> str:
    if n is None:
        return "?"
    n = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if abs(n) < 1024:
            return f"{int(n)} B" if unit == "B" else _decimal(f"{n:.1f} {unit}")
        n /= 1024
    return _decimal(f"{n:.1f} TB")


def fmt_date(ts) -> str:
    if not ts:
        return "—"
    try:
        return dt.datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
    except (OverflowError, OSError, ValueError):
        return "—"


def fmt_age(ts, never: bool = False) -> str:
    """“2026-05-13 · 6 mo. ago” – when something was last used."""
    if never:
        return _("nigdy od instalacji")
    if not ts:
        return "—"
    days = (time.time() - ts) / 86400
    try:
        calendar_days = (dt.date.today() - dt.date.fromtimestamp(ts)).days
    except (OverflowError, OSError, ValueError):
        return "—"
    if calendar_days <= 0:
        rel = _("dziś")
    elif calendar_days == 1:
        rel = _("wczoraj")
    elif days < 14:
        rel = _("{days} dni temu").format(days=int(max(days, calendar_days)))
    elif days < 60:
        rel = _("{weeks} tyg. temu").format(weeks=int(days // 7))
    elif days < 365:
        rel = _("{months} mies. temu").format(months=int(days // 30))
    else:
        years = int(days // 365)
        rel = _("ponad rok temu") if years == 1 else _("{years} {word} temu").format(
            years=years, word=plural(years, "rok", "lata", "lat"))
    return f"{fmt_date(ts)} · {rel}"


def age_days(ts) -> float:
    return (time.time() - ts) / 86400 if ts else 1e9


def shorten(text: str, limit: int = 140) -> str:
    return text if len(text) <= limit else text[: limit // 2 - 2] + " … " + text[-(limit // 2 - 2):]


def parse_human(text: str) -> int:
    """The inverse of human() – understands both comma and point (the log may have been written in another language)."""
    m = re.match(r"\s*([\d,.]+)\s*(B|KB|MB|GB|TB)", text or "")
    if not m:
        return 0
    mult = {"B": 1, "KB": 1 << 10, "MB": 1 << 20, "GB": 1 << 30, "TB": 1 << 40}[m.group(2)]
    return int(float(m.group(1).replace(",", ".")) * mult)
