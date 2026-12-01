"""Shared test helpers: temporary folders and fake dependencies."""
from __future__ import annotations

import os
import shutil
import tempfile
import threading
import unittest
from pathlib import Path


TEST_ROOT = Path(__file__).resolve().parent / ".tmp"  # a regular folder – the program treats AppData\Temp as program data


class TempDirTest(unittest.TestCase):
    """Each test gets its own empty temporary folder (deleted after the test)."""

    def setUp(self):
        TEST_ROOT.mkdir(exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(prefix="test_", dir=TEST_ROOT))
        self.cancel = threading.Event()
        self.messages: list[str] = []

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def progress(self, text):
        self.messages.append(text)

    def write(self, rel: str, data: bytes = b"x") -> str:
        path = self.tmp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return str(path)


class FakeSettings:
    """Settings with a chosen list of protected paths – without reading the user's file."""

    def __init__(self, protected=()):
        self.protected = [os.path.normcase(os.path.abspath(p)) for p in protected]

    def is_protected_path(self, path):
        p = os.path.normcase(os.path.abspath(path))
        return any(p == q or p.startswith(q + "\\") or q.startswith(p + "\\") for q in self.protected)

    def is_protected_package(self, _name):
        return False
