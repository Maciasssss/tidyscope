"""Registry of sources for the “Caches & tools” tab (Registry pattern).

Each source is a function (cancel, progress) → iterator of CleanupItem, marked with the @cache_source decorator.
A new source is added in its own module – the code that collects the results (catalog.scan_caches) doesn't change.
"""
from __future__ import annotations

from typing import Callable, Iterable

from ..models import CleanupItem

Source = Callable[..., Iterable[CleanupItem]]
_SOURCES: list[Source] = []


def cache_source(func: Source) -> Source:
    """Decorator: registers a source of items to clean."""
    if func not in _SOURCES:
        _SOURCES.append(func)
    return func


def registered_sources() -> tuple[Source, ...]:
    return tuple(_SOURCES)
