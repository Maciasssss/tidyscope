"""The developer environment in one call (Facade pattern): projects, Python packages, npm and SDKs.

The “Development” tab only calls scan_dev_environment() – it doesn't need to know how each scanner works.
"""
from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor

from ..utils.proc import Cancelled, run_python
from .projects import scan_projects
from .python_packages import PKG_HELPER, annotate_runs, compute_usage, scan_imports
from .toolchains import scan_npm_global, scan_sdks
from ..i18n import _


def load_python_packages(python: str, code_root: str, cancel, progress) -> dict:
    """Packages of the chosen Python + which of them your code imports + when Python last loaded them."""
    progress(_("Wczytuję pakiety Pythona: {python}").format(python=python))
    r = run_python(python, ["-c", PKG_HELPER], 300, cancel)
    lines = r.stdout.strip().splitlines()
    if r.returncode != 0 or not lines:
        raise RuntimeError((r.stderr or r.stdout).strip()[-300:] or _("nieznany błąd"))
    data = json.loads(lines[-1])
    imported, count = scan_imports(code_root, cancel, progress)
    compute_usage(data["packages"], imported)
    annotate_runs(data["packages"])
    return {"exe": python, "version": data["python"], "packages": data["packages"], "files": count}


def scan_dev_environment(root: str, python: str, cancel, progress) -> dict:
    """The four parts don't need each other, so they run at the same time."""
    out = {"root": root, "python": None, "python_error": None}

    def packages():
        if not (python and os.path.isfile(python)):
            return
        try:
            out["python"] = load_python_packages(python, root, cancel, progress)
        except Cancelled:
            pass
        except (RuntimeError, OSError, ValueError) as exc:
            out["python_error"] = str(exc)

    progress(_("Szukam projektów, pakietów i narzędzi…"))
    with ThreadPoolExecutor(max_workers=4) as pool:
        python_part = pool.submit(packages)
        parts = {"projects": pool.submit(scan_projects, root, cancel, progress),
                 "npm": pool.submit(scan_npm_global, cancel, progress), "sdk": pool.submit(scan_sdks, cancel, progress)}
        python_part.result()
        for name, job in parts.items():
            out[name] = job.result()
    return out
