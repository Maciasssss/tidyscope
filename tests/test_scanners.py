import json
import os
import time

from tidyscope.history import DeletionLog
from tidyscope.scanners import catalog
from tidyscope.scanners.devtools import old_extension_dirs, parse_docker_size
from tidyscope.scanners.duplicates import find_duplicates, keep_order_key, replace_with_hardlinks
from tidyscope.scanners.python_packages import compute_usage, imports_in_file, package_info
from tidyscope.scanners.registry import registered_sources

from tests.helpers import TempDirTest


class RegistryTest(TempDirTest):
    def test_all_sources_registered(self):
        names = {s.__name__ for s in registered_sources()}
        self.assertTrue({"cache_folders", "editor_items", "android_items", "docker_items", "hibernation_file",
                         "docker_wsl_disks"} <= names, names)
        self.assertTrue(catalog.SOURCE_MODULES)


class DuplicatesTest(TempDirTest):
    def test_finds_identical_files_only(self):
        blob = os.urandom(200_000)
        a = self.write("Pictures/wakacje.jpg", blob)
        b = self.write("Downloads/wakacje.jpg", blob)
        self.write("inne/podobny.jpg", blob[:-1] + b"!")
        groups = find_duplicates(str(self.tmp), 1000, True, self.cancel, self.progress)
        self.assertEqual(len(groups), 1)
        self.assertEqual(sorted(p for p, _ in groups[0][1]), sorted([a, b]))

    def test_keeps_original_not_copy_or_download(self):
        now = time.time()
        files = [(r"C:\U\Downloads\a.jpg", now - 999), (r"C:\U\Pictures\a — kopia.jpg", now),
                 (r"C:\U\Pictures\a.jpg", now)]
        ordered = sorted(files, key=lambda f: keep_order_key(*f))
        self.assertEqual(ordered[0][0], r"C:\U\Pictures\a.jpg")

    def test_hardlinks_share_one_file(self):
        blob = os.urandom(100_000)
        orig, copy = self.write("a/orig.bin", blob), self.write("b/kopia.bin", blob)
        done, errors = replace_with_hardlinks([(copy, orig, 100_000)], self.cancel, self.progress,
                                              log=DeletionLog(self.tmp / "d.txt"))
        self.assertEqual((len(done), errors), (1, []))
        self.assertEqual(os.stat(orig).st_ino, os.stat(copy).st_ino)

    def test_hardlinks_refused_for_onedrive(self):
        done, errors = replace_with_hardlinks([(r"C:\U\OneDrive\a.jpg", r"C:\U\OneDrive\b.jpg", 1)], self.cancel,
                                              self.progress, log=DeletionLog(self.tmp / "d.txt"))
        self.assertEqual(done, [])
        self.assertIn("OneDrive", errors[0])


class PythonPackagesTest(TempDirTest):
    def test_imports_from_py_and_notebook(self):
        py = self.write("p/app.py", b"import numpy as np\nfrom PIL import Image\nfrom . import local\n")
        nb = self.write("p/n.ipynb", json.dumps({"cells": [{"cell_type": "code",
                                                            "source": ["%matplotlib inline\n", "import pandas\n"]}]}).encode())
        self.assertEqual(imports_in_file(py), {"numpy", "PIL"})
        self.assertEqual(imports_in_file(nb), {"pandas"})

    def pkg(self, name, **kw):
        base = {"name": name, "version": "1", "size": 1, "requires": [], "required_by": [], "requested": False,
                "installer": "pip", "imports": [name], "scripts": [], "mtime": 0}
        base.update(kw)
        return base

    def test_usage_follows_dependencies(self):
        app = self.pkg("app", requires=["lib"])
        lib = self.pkg("lib", required_by=["app"])
        lonely = self.pkg("lonely")
        compute_usage([app, lib, lonely], {"app": ["main.py"]})
        self.assertEqual((app["used"], lib["used"], lonely["used"]), (True, True, False))

    def test_statuses(self):
        orphan = self.pkg("sierota", used=False, imported_in=[])
        self.assertEqual(package_info(orphan, True)[1], "safe")
        stale = self.pkg("stary", used=True, imported_in=["a.py"], last_run=time.time() - 300 * 86400)
        self.assertEqual(package_info(stale, True)[1], "check")  # in old code – no longer red
        fresh = self.pkg("swiezy", used=True, imported_in=["a.py"], last_run=time.time())
        self.assertEqual(package_info(fresh, True)[1], "careful")
        self.assertEqual(package_info(self.pkg("pip"), True)[1], "protected")


class DevtoolsTest(TempDirTest):
    def test_old_vscode_extension_versions(self):
        for name in ("ms-python.python-2024.1.0", "ms-python.python-2025.2.0", "other.ext-1.0.0"):
            (self.tmp / name).mkdir()
        (self.tmp / "extensions.json").write_text(json.dumps([
            {"relativeLocation": "ms-python.python-2025.2.0"}, {"relativeLocation": "other.ext-1.0.0"}]))
        old = old_extension_dirs(self.tmp)
        self.assertEqual([os.path.basename(p) for p in old], ["ms-python.python-2024.1.0"])

    def test_docker_sizes(self):
        self.assertEqual((parse_docker_size("1.5GB"), parse_docker_size("512kB"), parse_docker_size("0B")),
                         (1_500_000_000, 512_000, 0))
