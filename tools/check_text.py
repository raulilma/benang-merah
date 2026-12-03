"""Fail when tracked text files contain dash characters used as punctuation.

The project writes ranges with "to" and joins clauses with commas, colons or
parentheses. This check looks for figure, en and em dashes and the horizontal
bar anywhere in tracked text, and for a hyphen with spaces on both sides in
Markdown prose outside code. Third-party corpora are skipped so they are never
altered.

Usage: python tools/check_text.py
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

DASHES = re.compile("[" + "".join(chr(c) for c in (0x2012, 0x2013, 0x2014, 0x2015)) + "]")
SPACED_HYPHEN = re.compile(r"\S - \S")
SKIP_PREFIXES = ("LICENSES/", "eval/data/")
SKIP_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff", ".woff2", ".onnx", ".gz", ".zip")


def tracked_files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], check=True, capture_output=True).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


def check_file(path: str) -> list[str]:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (UnicodeDecodeError, FileNotFoundError):
        return []
    problems = []
    in_code = False
    for number, line in enumerate(text.splitlines(), 1):
        if DASHES.search(line):
            problems.append(f"{path}:{number}: dash character: {line.strip()[:100]}")
        if path.endswith(".md"):
            if line.lstrip().startswith("```"):
                in_code = not in_code
                continue
            prose = re.sub(r"`[^`]*`", "", line)
            if not in_code and SPACED_HYPHEN.search(prose):
                problems.append(f"{path}:{number}: hyphen used as a dash: {line.strip()[:100]}")
    return problems


def main() -> int:
    problems = []
    for path in tracked_files():
        if path.startswith(SKIP_PREFIXES) or path.lower().endswith(SKIP_SUFFIXES):
            continue
        problems.extend(check_file(path))
    for problem in problems:
        print(problem)
    if problems:
        print(f"{len(problems)} problem(s). Use commas, colons, parentheses, or 'to' for ranges.")
        return 1
    print("No dash punctuation found.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
