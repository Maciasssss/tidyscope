"""Python packages: sizes, dependencies, use in code and when they were last loaded."""
from __future__ import annotations

import ast
import json
import os
import re

from ..config import PROTECTED_PACKAGES
from ..i18n import _
from ..safety import looks_like_program_dir, should_skip
from ..settings import norm_pkg
from ..utils.format import age_days, fmt_age
from ..utils.fs import atime_enabled, is_link


# Runs in the CHOSEN Python – collects information about its packages and prints JSON
PKG_HELPER = r'''
import json, os, re, sys
from importlib import metadata

def norm(n):
    return re.sub(r"[-_.]+", "-", n).lower()

try:
    mods_by_dist = {}
    for mod, dists in metadata.packages_distributions().items():
        for dn in dists:
            mods_by_dist.setdefault(norm(dn), set()).add(mod)
except Exception:
    mods_by_dist = {}

pk = {}
for d in metadata.distributions():
    try:
        name = d.metadata["Name"]
    except Exception:
        name = None
    if not name or norm(name) in pk:
        continue
    size = 0
    for f in (d.files or []):
        try:
            size += os.path.getsize(f.locate())
        except Exception:
            pass
    reqs = []
    for r in (d.requires or []):
        if ";" in r and "extra" in r.split(";", 1)[1]:
            continue
        m = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", r)
        if m:
            reqs.append(norm(m.group(1)))
    path = getattr(d, "_path", None)
    try:
        mtime = os.path.getmtime(str(path)) if path else 0
    except OSError:
        mtime = 0
    imports = set(mods_by_dist.get(norm(name), set()))
    try:
        imports |= set((d.read_text("top_level.txt") or "").split())
    except Exception:
        pass
    if not imports:
        imports = {name.replace("-", "_").replace(".", "_")}
    try:
        scripts = [ep.name for ep in d.entry_points if ep.group in ("console_scripts", "gui_scripts")]
    except Exception:
        scripts = []
    # Ostatnie ZAŁADOWANIE przez Pythona: daty otwarcia plików .pyc/.pyd (edytory czytają .py, nie .pyc).
    last = 0.0
    for f in (d.files or [])[:6000]:
        if str(f).endswith((".pyc", ".pyd")):
            try:
                last = max(last, os.stat(f.locate()).st_atime)
            except Exception:
                pass
    try:
        base = str(d.locate_file(""))
        tag = sys.implementation.cache_tag
        for mod in imports:
            for pc in (os.path.join(base, mod, "__pycache__"),):
                try:
                    for e in os.scandir(pc):
                        if e.name.endswith(".pyc"):
                            last = max(last, e.stat().st_atime)
                except OSError:
                    pass
            try:
                last = max(last, os.stat(os.path.join(base, "__pycache__", f"{mod}.{tag}.pyc")).st_atime)
            except OSError:
                pass
    except Exception:
        pass
    pk[norm(name)] = {
        "name": name, "version": d.version or "?", "size": size, "requires": reqs, "mtime": mtime,
        "requested": d.read_text("REQUESTED") is not None,
        "installer": (d.read_text("INSTALLER") or "").strip().lower(),
        "summary": (d.metadata.get("Summary") or "").strip(), "required_by": [],
        "imports": sorted(imports), "scripts": scripts, "last_access": last,
    }
for key, p in pk.items():
    for r in p["requires"]:
        if r in pk and r != key and p["name"] not in pk[r]["required_by"]:
            pk[r]["required_by"].append(p["name"])
print(json.dumps({"python": sys.version.split()[0], "prefix": sys.prefix, "packages": list(pk.values())}))
'''


IMPORT_SKIP = {"site-packages", "node_modules", ".git", "__pycache__", "appdata", ".venv", "venv", ".tox",
               ".dart_tool", "$recycle.bin", "system volume information", ".ipynb_checkpoints"}


def imports_in_file(path: str) -> set:
    """Names of modules imported in a .py file or an .ipynb notebook."""
    try:
        with open(path, "rb") as f:
            data = f.read(3_000_000)
    except OSError:
        return set()
    text = data.decode("utf-8", "replace")
    if path.lower().endswith(".ipynb"):
        try:
            cells = json.loads(text).get("cells", [])
            text = "\n".join("".join(c["source"]) if isinstance(c.get("source"), list) else (c.get("source") or "")
                             for c in cells if c.get("cell_type") == "code")
        except (ValueError, AttributeError, TypeError, KeyError):
            return set()
        text = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith(("%", "!")))  # Jupyter magics
    mods = set()
    try:
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Import):
                mods.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                mods.add(node.module.split(".")[0])
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        for m in re.finditer(r"^\s*(?:from\s+([A-Za-z_]\w*)|import\s+([A-Za-z_]\w*))", text, re.M):
            mods.add(m.group(1) or m.group(2))
    return mods


def scan_imports(root: str, cancel, progress):
    """Searches your code (.py, .ipynb) and collects imported modules: {module: [files]}."""
    found: dict[str, list] = {}
    count, stack = 0, [root]
    while stack:
        if cancel.is_set():
            break
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                entries = list(it)
        except OSError:
            continue
        names = {e.name.lower() for e in entries}
        if cur != root and ("pyvenv.cfg" in names or "conda-meta" in names
                            or looks_like_program_dir(cur, entries, git=False)):
            continue
        for e in entries:
            try:
                if is_link(e):
                    continue
                if e.is_dir(follow_symlinks=False):
                    if e.name.lower() not in IMPORT_SKIP and not should_skip(cur, e.name):
                        stack.append(e.path)
                elif e.name.lower().endswith((".py", ".pyw", ".ipynb")):
                    count += 1
                    for mod in imports_in_file(e.path):
                        files = found.setdefault(mod, [])
                        if len(files) < 5:
                            files.append(e.path)
            except OSError:
                continue
        progress(_("Szukam importów w Twoim kodzie: {count} plików…  {cur}").format(count=count, cur=cur))
    return found, count


def compute_usage(packages: list, imported: dict) -> None:
    """Marks packages: imported_in (files that import it) and used (imported, or needed by a used package)."""
    index = {norm_pkg(p["name"]): p for p in packages}
    by_module: dict[str, list] = {}
    for p in packages:
        for mod in p.get("imports", []):
            by_module.setdefault(mod, []).append(norm_pkg(p["name"]))
    used, stack = set(), []
    for p in packages:
        files = [f for mod in p.get("imports", []) for f in imported.get(mod, [])]
        p["imported_in"] = sorted(set(files))[:5]
        if files:
            stack.append(norm_pkg(p["name"]))
    while stack:
        key = stack.pop()
        if key in used:
            continue
        used.add(key)
        stack.extend(r for r in index[key]["requires"] if r in index)
    for p in packages:
        p["used"] = norm_pkg(p["name"]) in used


def annotate_runs(packages: list) -> None:
    """last_run = when Python last loaded the package; never_run = only at install time (pip compiles .pyc then)."""
    for p in packages:
        last, installed = p.get("last_access") or 0, p.get("mtime") or 0
        if not atime_enabled() or not last:
            p["last_run"], p["never_run"] = None, False
        elif last <= installed + 3600:
            p["last_run"], p["never_run"] = None, True
        else:
            p["last_run"], p["never_run"] = last, False


def is_stale(p: dict) -> bool:
    """Python hasn't loaded this package for half a year (or never since it was installed)."""
    return bool(p.get("never_run") or (p.get("last_run") and age_days(p["last_run"]) > 180))


def only_in_stale_code(p: dict) -> bool:
    """Your code imports it, but that code hasn't run for a long time – a candidate for removal."""
    return bool(p.get("imported_in")) and is_stale(p)


def package_info(p: dict, usage: bool = False):
    """(status, risk, whether it can be selected, what happens).
    usage=True: we know which packages your code imports (the imported_in and used fields)."""
    if norm_pkg(p["name"]) in PROTECTED_PACKAGES:
        return (_("Narzędzie do instalowania pakietów — zostaw"), "protected", False,
                _("Bez niego nie zainstalujesz ani nie usuniesz żadnego pakietu."))
    if usage and p.get("imported_in"):
        files = p["imported_in"]
        where = os.path.basename(files[0]) + (" …" if len(files) > 1 else "")
        if only_in_stale_code(p):
            when = _("nigdy od instalacji") if p.get("never_run") else fmt_age(p["last_run"]).split("· ")[-1]
            return (_("W starym kodzie ({where}) — Python nie ładował go: {when}").format(where=where, when=when),
                    "check", True,
                    _("Importują go Twoje pliki (np. {file}), ale Python nie ładował go: {when}. Jeśli tych skryptów "
                      "już nie uruchamiasz, możesz go usunąć.").format(file=files[0], when=when))
        return (_("Używany w Twoim kodzie: {where}").format(where=where), "careful", True,
                _("Przestaną działać Twoje pliki, które go importują, np. {file}").format(file=files[0]))
    if usage and not p.get("used") and p.get("last_run") and age_days(p["last_run"]) < 30:
        when = fmt_age(p["last_run"]).split("· ")[-1]
        return (_("Kod go nie importuje, ale Python ładował go {when}").format(when=when), "check", True,
                _("Żaden Twój plik go nie importuje, a mimo to Python ładował go {when} — może go używać jakieś "
                      "narzędzie albo skrypt spoza przeszukanego folderu. Sprawdź, zanim usuniesz.").format(when=when))
    if usage and not p.get("used"):
        names = sorted(p["required_by"], key=str.lower)
        short = ", ".join(names[:3]) + (" …" if len(names) > 3 else "")
        if names:
            return (_("NIEUŻYWANY — potrzebny tylko nieużywanym: {short}").format(short=short), "check", True,
                    _("Twój kod z niego nie korzysta. Przestaną działać tylko pakiety, których też nie używasz: "
                          "{short}.").format(short=short))
        if p.get("scripts"):
            return (_("NIEUŻYWANY w kodzie — ma też polecenie „{command}”").format(command=p["scripts"][0]),
                    "check", True,
                    _("Żaden Twój plik go nie importuje. Przestaną działać jego polecenia w terminalu: "
                      "{commands}.").format(commands=", ".join(p["scripts"][:4])))
        if not p["requested"] and p["installer"] == "pip":
            return (_("OSIEROCONY i nieużywany"), "safe", True,
                    _("Nic — żaden pakiet go nie potrzebuje i żaden Twój plik go nie importuje."))
        return (_("NIEUŻYWANY — żaden Twój plik go nie importuje"), "check", True,
                _("W przeszukanym folderze nic go nie importuje. Jeśli używasz go w skryptach gdzie indziej, "
                "przestaną działać."))
    if p["required_by"]:
        names = sorted(p["required_by"], key=str.lower)
        short = ", ".join(names[:4]) + (" …" if len(names) > 4 else "")
        return (_("Potrzebny dla: {short}").format(short=short), "careful", True,
                _("Przestaną działać pakiety, które go potrzebują: {names}.").format(names=", ".join(names)))
    if p["requested"]:
        return (_("Zainstalowany przez Ciebie — nic od niego nie zależy"), "check", True,
                _("Przestaną działać Twoje skrypty, które go importują (inne pakiety go nie potrzebują)."))
    if p["installer"] == "pip":
        return (_("OSIEROCONY — była to zależność, ale nic już go nie używa"), "safe", True,
                _("Nic — żaden inny pakiet go nie używa, a Ty nie instalowałeś go bezpośrednio."))
    return (_("Nic od niego nie zależy"), "check", True, _("Przestaną działać skrypty, które go importują."))
