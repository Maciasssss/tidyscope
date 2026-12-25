"""The tab controllers, in the order shown in the window."""
from __future__ import annotations

from .cache import CacheTab
from .clutter import ClutterTab
from .dev import DevTab
from .duplicates import DuplicatesTab
from .history import HistoryTab
from .large_files import LargeFilesTab
from .programs import ProgramsTab
from .space import SpaceTab
from .startup import StartupTab
from .summary import SummaryTab
from .updates import UpdatesTab

TAB_CLASSES = (SummaryTab, SpaceTab, CacheTab, DevTab, ProgramsTab, StartupTab, UpdatesTab, DuplicatesTab,
               LargeFilesTab, ClutterTab, HistoryTab)


def make_tabs(app) -> list:
    return [cls(app) for cls in TAB_CLASSES]
