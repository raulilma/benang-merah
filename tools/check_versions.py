#!/usr/bin/env python3
"""Check that every file that states the project's version states the same one.

The engine (engine/src/benang_merah/__init__.py), the evaluation
(eval/pyproject.toml), the MediaWiki extension (extension.json) and
CITATION.cff each carry the version. A release tags them together, so they
must agree. Given a version, they must also match it, as the release workflow
asks for the tag it builds. With --print, prints the version they agree on.

Measurements keep the version of the engine that made them, so the files in
engine/benchmarks/ and eval/results/ are not checked.

Usage: python3 tools/check_versions.py [--print] [VERSION]
Exit status 1 when they disagree, or do not match VERSION.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def line_value(path: str, pattern: str) -> str | None:
    found = re.search(pattern, read(path), re.MULTILINE)
    return found.group(1) if found else None


def versions() -> dict[str, str | None]:
    return {
        "engine/src/benang_merah/__init__.py": line_value(
            "engine/src/benang_merah/__init__.py", r'^__version__ = "([^"]+)"$'
        ),
        "eval/pyproject.toml": line_value("eval/pyproject.toml", r'^version = "([^"]+)"$'),
        "mediawiki/BenangMerah/extension.json": json.loads(read("mediawiki/BenangMerah/extension.json")).get(
            "version"
        ),
        "CITATION.cff": line_value("CITATION.cff", r"^version: (\S+)$"),
    }


def main(argv: list[str]) -> int:
    show = "--print" in argv
    wanted = [a for a in argv if a != "--print"]
    if len(wanted) > 1:
        print(__doc__.strip().splitlines()[-2], file=sys.stderr)
        return 2
    found = versions()
    problems = [f"{path}: no version found" for path, value in found.items() if value is None]
    problems += [
        f"{path}: {value} is not a version of the form 1.2.3"
        for path, value in found.items()
        if value is not None and not SEMVER.match(value)
    ]
    stated = sorted({value for value in found.values() if value is not None})
    if len(stated) > 1:
        problems.append("the files disagree: " + "; ".join(f"{path} says {value}" for path, value in found.items()))
    if wanted and stated and stated != [wanted[0]]:
        problems.append(f"the files say {', '.join(stated)}, not {wanted[0]}")
    date = line_value("CITATION.cff", r"^date-released: (\S+)$")
    if date is None or not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
        problems.append("CITATION.cff: date-released is missing or not of the form 2026-12-31")
    if problems:
        for problem in problems:
            print(problem, file=sys.stderr)
        return 1
    if show:
        print(stated[0])
    else:
        print(f"Every file states version {stated[0]}, released {date}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
