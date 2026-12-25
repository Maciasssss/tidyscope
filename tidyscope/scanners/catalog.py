"""Collects results from all registered “Caches & tools” sources.

Importing the modules below registers their sources (the @cache_source decorator) – so this module is the only
place that has to know about them.
"""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

from . import browsers, caches, devtools, driver_store, gpu_game_caches, windows_cleanup
from ..errorlog import report
from ..models import CleanupItem
from ..utils.proc import Cancelled
from .registry import registered_sources

# importing them is enough to register their sources
SOURCE_MODULES = (browsers, caches, devtools, driver_store, gpu_game_caches, windows_cleanup)


def scan_caches(cancel, progress, on_item=None) -> list[CleanupItem]:
    """Runs all sources in parallel; yields each item right away (on_item) so the list grows live."""
    results: list[CleanupItem] = []
    lock = threading.Lock()

    def run(source):
        try:
            for item in source(cancel, progress):
                if item.size > 0:
                    with lock:
                        results.append(item)
                    if on_item:
                        on_item(item)
        except Cancelled:
            pass
        except Exception as exc:  # noqa: BLE001 – one source must not break the whole scan
            report(f"checking a cleanup source ({getattr(source, '__name__', source)})", exc)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(run, registered_sources()))
    return results
