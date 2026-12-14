"""Reader for Valve's KeyValues text format (Steam's libraryfolders.vdf and appmanifest_*.acf).

    "AppState"
    {
        "appid"      "2694490"
        "SizeOnDisk" "154325097553"
    }

Only the text form is supported (quoted keys/values and braces) – that is all Steam uses for these files.
"""
from __future__ import annotations

import re

_TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}])|//[^\n]*')


def loads(text: str) -> dict:
    """Parses KeyValues text into nested dicts. Malformed input never raises – it just stops early."""
    root: dict = {}
    stack = [root]
    key = None
    for m in _TOKEN.finditer(text):
        quoted, brace = m.group(1), m.group(2)
        if quoted is None and brace is None:  # a // comment
            continue
        if brace == "{":
            child: dict = {}
            if key is not None:
                stack[-1][key] = child
            stack.append(child)
            key = None
        elif brace == "}":
            if len(stack) > 1:
                stack.pop()
            key = None
        elif key is None:
            key = quoted.replace('\\\\', '\\')
        else:
            stack[-1][key] = quoted.replace('\\\\', '\\')
            key = None
    return root


def load(path) -> dict:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return loads(f.read())
    except OSError:
        return {}
