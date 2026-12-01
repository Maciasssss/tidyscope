import os
import tempfile
import unittest
from types import SimpleNamespace

from tidyscope import safety
from tidyscope.config import APP_DIR, DELETE_LOG, HOME, LOCAL, WINDIR
from tidyscope.safety import SafetyPolicy, is_critical_path, looks_like_program_dir, user_temp_dirs

from tests.helpers import FakeSettings


class CriticalPathTest(unittest.TestCase):
    def test_never_deletes_system_and_account(self):
        for path in ("C:\\", "C:", str(HOME), str(HOME.parent), str(HOME / "AppData"), str(LOCAL), str(WINDIR),
                     str(WINDIR / "System32" / "kernel32.dll"), r"C:\Program Files", str(HOME / "Desktop"),
                     str(HOME / "Documents"), str(DELETE_LOG), str(APP_DIR)):
            with self.subTest(path=path):
                self.assertTrue(is_critical_path(path))

    def test_still_allows_ordinary_cleanup(self):
        for path in (str(WINDIR / "Temp" / "x.tmp"), str(WINDIR / "SoftwareDistribution" / "Download" / "abc"),
                     str(LOCAL / "Temp" / "abc"), str(HOME / "Desktop" / "Gra" / "build"),
                     str(APP_DIR / ".venv-build")):
            with self.subTest(path=path):
                self.assertFalse(is_critical_path(path))


class PolicyTest(unittest.TestCase):
    def test_verdicts(self):
        policy = SafetyPolicy(FakeSettings(protected=[r"C:\Users\X\zdjecia"]))
        self.assertEqual(policy.verdict(r"C:\Users\X\zdjecia\a.jpg"), SafetyPolicy.USER_PROTECTED)
        self.assertEqual(policy.verdict(str(WINDIR)), SafetyPolicy.SYSTEM)
        self.assertIsNone(policy.verdict(str(LOCAL / "Temp" / "x")))


class TempDirSanityTest(unittest.TestCase):
    def _with_temp(self, value):
        old_env = {k: os.environ.get(k) for k in ("TEMP", "TMP")}
        os.environ["TEMP"] = os.environ["TMP"] = value
        tempfile.tempdir = None
        try:
            return user_temp_dirs()
        finally:
            for k, v in old_env.items():
                os.environ[k] = v
            tempfile.tempdir = None

    def test_temp_pointing_at_desktop_is_ignored(self):
        self.assertEqual(self._with_temp(str(HOME / "Desktop")), [])

    def test_real_temp_is_used(self):
        self.assertEqual(len(self._with_temp(str(LOCAL / "Temp"))), 1)


class ProgramDirTest(unittest.TestCase):
    def entries(self, *names):
        return [SimpleNamespace(name=n) for n in names]

    def test_detects_programs_and_repos(self):
        self.assertTrue(looks_like_program_dir(r"C:\Gry\Gra", self.entries("gra.exe", "engine.dll")))
        self.assertTrue(looks_like_program_dir(r"C:\kod\repo", self.entries(".git", "main.py")))
        self.assertFalse(looks_like_program_dir(r"C:\kod\repo", self.entries(".git"), git=False))
        self.assertFalse(looks_like_program_dir(r"C:\zdjecia", self.entries("a.jpg", "b.jpg")))

    def test_user_folders_are_never_program_dirs(self):
        downloads = str(HOME / "Downloads")
        self.assertFalse(looks_like_program_dir(downloads, self.entries("setup.exe", "x.dll")))

    def test_risky_location_labels(self):
        self.assertEqual(safety.risky_location(r"C:\Program Files\x\a.exe"), "folder programów")
        self.assertIsNone(safety.risky_location(str(HOME / "Downloads" / "x.iso")))
