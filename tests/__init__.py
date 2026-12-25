"""The tests get their own data folder: they must never read or change your settings, log or last scan.

The paths are swapped before any other module of the program is imported – that's why the tests run from the project
folder with `-t .` (run_tests.bat does it)."""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

if "tidyscope.settings" in sys.modules:
    raise RuntimeError("Run the tests with: python -m unittest discover -s tests -t .")

from tidyscope import config

os.environ.setdefault("TIDYSCOPE_LANG", "pl")  # the texts the tests look for
_REAL, _DATA = config.DATA_DIR, Path(tempfile.mkdtemp(prefix="tidyscope_tests_"))
atexit.register(shutil.rmtree, _DATA, ignore_errors=True)
for _name, _value in list(vars(config).items()):
    if isinstance(_value, Path) and _value.parent == _REAL and _name.isupper() and _value.suffix in (".txt", ".json", ".log"):
        setattr(config, _name, _DATA / _value.name)
config.DATA_DIR = _DATA
