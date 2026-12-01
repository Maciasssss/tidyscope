"""Installed runtimes (Python, Node.js, Java…) and global npm packages."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from ..config import FROZEN, HOME, NO_WINDOW, ROAMING
from ..utils.fs import dir_size, last_access
from ..i18n import _


def npm_global_root() -> Path:
    npm = shutil.which("npm")
    if npm:
        try:
            out = subprocess.run([npm, "root", "-g"], capture_output=True, text=True, timeout=20,
                                 creationflags=NO_WINDOW).stdout.strip()
            if out and os.path.isdir(out):
                return Path(out)
        except (OSError, subprocess.SubprocessError):
            pass
    return ROAMING / "npm" / "node_modules"


def scan_npm_global(cancel, progress) -> list:
    """Packages installed with “npm install -g” – usually terminal commands."""
    root = npm_global_root()
    dirs = []
    try:
        for e in os.scandir(root):
            if e.name.startswith("@") and e.is_dir():
                dirs += [s.path for s in os.scandir(e.path) if s.is_dir()]
            elif e.is_dir() and not e.name.startswith("."):
                dirs.append(e.path)
    except OSError:
        return []
    out = []
    for d in dirs:
        if cancel.is_set():
            break
        progress(_("Pakiety npm: {d}").format(d=d))
        pj = os.path.join(d, "package.json")
        used = last_access([pj])  # before reading package.json, which would change its open date
        try:
            with open(pj, encoding="utf-8") as f:
                meta = json.load(f)
        except (OSError, ValueError):
            meta = {}
        bins = meta.get("bin") or {}
        if isinstance(bins, str):
            bins = {meta.get("name", os.path.basename(d)): bins}
        used = max(used, last_access([os.path.join(d, b) for b in bins.values() if isinstance(b, str)]))
        out.append({"name": meta.get("name") or os.path.basename(d), "version": meta.get("version", "?"),
                    "path": d, "size": dir_size(d, cancel), "used": used, "commands": list(bins)[:5]})
    return out


def scan_sdks(cancel, progress) -> list:
    """Installed runtimes: Python, Node.js (including nvm versions), Java, .NET SDK, Rust, Flutter."""
    out = []
    via_settings = _("Odinstalujesz w Ustawienia → Aplikacje → Zainstalowane aplikacje.")

    def add(name, home, exe, how, command=None):
        if cancel.is_set() or not os.path.isdir(home):
            return
        progress(_("Liczę: {name}").format(name=name))
        out.append({"name": name, "path": str(home), "size": dir_size(home, cancel),
                    "used": last_access([str(exe)]) if exe else 0, "how": how, "command": command})

    for exe in find_pythons():
        home = os.path.dirname(exe)
        if os.path.exists(os.path.join(os.path.dirname(home), "pyvenv.cfg")) or "windowsapps" in home.lower():
            continue
        m = re.search(r"Python(\d)(\d+)", home)
        add(f"Python {m.group(1)}.{m.group(2)}" if m else "Python", home, exe, via_settings)
    node = shutil.which("node")
    if node:
        try:
            ver = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=10,
                                 creationflags=NO_WINDOW).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            ver = ""
        add(f"Node.js {ver}".strip(), os.path.dirname(node), node, via_settings)
    nvm_home = Path(os.environ.get("NVM_HOME") or ROAMING / "nvm")
    nvm = shutil.which("nvm") or str(nvm_home / "nvm.exe")
    for d in sorted(nvm_home.glob("v*")) if nvm_home.is_dir() else []:
        add(f"Node.js {d.name} (nvm)", d, d / "node.exe", _("nvm uninstall — usunie tę wersję Node.js."),
            command=[nvm, "uninstall", d.name.lstrip("v")])
    for base in (Path(r"C:\Program Files\Java"), Path(r"C:\Program Files\Eclipse Adoptium"),
                 Path(r"C:\Program Files\Microsoft"), Path(r"C:\Program Files\Zulu")):
        for d in sorted(base.glob("*")) if base.is_dir() else []:
            if (d / "bin" / "java.exe").exists():
                add(f"Java {d.name}", d, d / "bin" / "java.exe", via_settings)
    sdk = Path(r"C:\Program Files\dotnet\sdk")
    for d in sorted(sdk.glob("*")) if sdk.is_dir() else []:
        if d.name[:1].isdigit():
            add(f".NET SDK {d.name}", d, d / "dotnet.dll", via_settings)
    rustup = shutil.which("rustup")
    for d in sorted((HOME / ".rustup" / "toolchains").glob("*")) if (HOME / ".rustup").is_dir() else []:
        add(f"Rust {d.name}", d, d / "bin" / "rustc.exe", _("rustup toolchain uninstall — usunie tę wersję Rusta."),
            command=[rustup or "rustup", "toolchain", "uninstall", d.name])
    flutter = shutil.which("flutter")
    if flutter:
        home = Path(flutter).resolve().parent.parent
        add("Flutter SDK", home, home / "bin" / "cache" / "dart-sdk" / "bin" / "dart.exe",
            _("Usuń folder ręcznie tylko wtedy, gdy nie robisz już aplikacji we Flutterze."))
    return out


def find_pythons() -> list[str]:
    found: list[str] = []

    def add(p):
        p = os.path.normpath(p)
        if os.path.isfile(p) and p.lower() not in (x.lower() for x in found):
            found.append(p)

    if not FROZEN:
        add(re.sub(r"pythonw\.exe$", "python.exe", sys.executable, flags=re.I))
    try:
        out = subprocess.run(["py", "-0p"], capture_output=True, text=True, timeout=10,
                             creationflags=NO_WINDOW).stdout
        for line in out.splitlines():
            m = re.search(r"([A-Za-z]:\\.*?\.exe)\s*$", line)
            if m:
                add(m.group(1))
    except (OSError, subprocess.SubprocessError):
        pass
    which = shutil.which("python")
    if which and "windowsapps" not in which.lower():
        add(which)
    return found
