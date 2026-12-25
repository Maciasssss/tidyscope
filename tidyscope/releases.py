"""Is there a newer TidyScope? Asks GitHub at most once a day and only tells the user – nothing is downloaded.

The question is the plain public address of the latest release: no account, no identifier, nothing about this
computer. It can be switched off in the settings.
"""
from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import dataclass

from .config import REPOSITORY, VERSION
from .errorlog import note
from .utils.scan_cache import CACHE, ScanCache

API_URL = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
PAGE_PREFIX = f"https://github.com/{REPOSITORY}/releases/"
KEY, MAX_AGE = "latest_release", 24 * 3600


@dataclass(frozen=True)
class Release:
    version: str
    url: str


def version_numbers(text: str) -> tuple[int, ...]:
    """'v1.10.2' → (1, 10, 2); anything that isn't a version → ()."""
    m = re.fullmatch(r"v?(\d+(?:\.\d+){0,3})", (text or "").strip())
    return tuple(int(n) for n in m.group(1).split(".")) if m else ()


def fetch() -> list[str] | None:
    """[version, page] of the latest release – or None (no internet, an unexpected answer)."""
    request = urllib.request.Request(API_URL, headers={"User-Agent": "TidyScope", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(request, timeout=8) as answer:
            data = json.loads(answer.read(1 << 20))
        version, page = str(data["tag_name"]), str(data["html_url"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        note("asking GitHub for the latest version", exc)
        return None
    # only our own release page may ever be opened
    return [version.lstrip("v"), page] if version_numbers(version) and page.startswith(PAGE_PREFIX) else None


def newer_release(cache: ScanCache = CACHE, current: str = VERSION) -> Release | None:
    known = cache.get(KEY, MAX_AGE)
    if known is None:
        known = fetch()
        if known is None:
            return None
        cache.put(KEY, known)
    try:
        version, page = known
    except (TypeError, ValueError):
        return None
    if version_numbers(version) > version_numbers(current) and str(page).startswith(PAGE_PREFIX):
        return Release(version, page)
    return None
