#!/usr/bin/env python3
"""Print the notes of one version from CHANGELOG.md, for its release.

A version's notes are everything under its heading, "## 1.2.3 (2026-12-31)",
up to the next heading of that level. Fails when the version has no notes.

Usage: python3 tools/release_notes.py VERSION
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

CHANGELOG = Path(__file__).resolve().parent.parent / "CHANGELOG.md"


def notes(version: str) -> str | None:
    heading = re.compile(rf"^## {re.escape(version)} \(\d{{4}}-\d{{2}}-\d{{2}}\)$")
    lines = CHANGELOG.read_text(encoding="utf-8").splitlines()
    for start, line in enumerate(lines):
        if heading.match(line):
            end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
            body = "\n".join(lines[start + 1 : end]).strip()
            return body or None
    return None


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    found = notes(argv[0])
    if found is None:
        print(f'CHANGELOG.md has no notes under "## {argv[0]} (YYYY-MM-DD)"', file=sys.stderr)
        return 1
    print(found)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
