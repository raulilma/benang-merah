"""Compare two clusters.json files of the same Wikithon, for example from two CPUs.

Prints, for each file, the threshold it used and its counts, then how many
pairs of responses that share a group in the first file also share one in
the second, and which responses are a unique voice in one file but grouped
in the other. Flagged empty responses are left out: they are never grouped.

Usage, from engine/::

    uv run python scripts/compare_groupings.py \\
        benchmarks/cross-cpu/m3-pro.auto.clusters.json \\
        benchmarks/cross-cpu/epyc-9v74.threshold-0.2076.clusters.json
"""

from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path
from typing import Any


def placements(doc: dict[str, Any]) -> dict[str, str]:
    """Where each grouped or unique response ended up: its group id, or ``unique``."""
    where = {member: group["id"] for group in doc["groups"] for member in group["members"]}
    for item in doc["unique"]:
        where[item["response_id"]] = "unique"
    return where


def shared_pairs(where: dict[str, str]) -> set[tuple[str, str]]:
    """Pairs of responses that share a group."""
    by_group: dict[str, list[str]] = {}
    for response, place in where.items():
        if place != "unique":
            by_group.setdefault(place, []).append(response)
    return {
        pair for members in by_group.values() for pair in itertools.combinations(sorted(members), 2)
    }


def describe(name: str, doc: dict[str, Any]) -> str:
    threshold = doc["generator"]["settings"]["threshold"]
    summary = doc["summary"]
    return (
        f"{name}: threshold {threshold['value']} ({threshold['mode']}), "
        f"{summary['responses_grouped']} grouped in {len(doc['groups'])} groups, "
        f"{summary['responses_unique']} unique, {summary['responses_flagged']} flagged"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    args = parser.parse_args()
    first = json.loads(args.first.read_text(encoding="utf-8"))
    second = json.loads(args.second.read_text(encoding="utf-8"))
    print(describe(args.first.name, first))
    print(describe(args.second.name, second))

    where_first, where_second = placements(first), placements(second)
    pairs_first, pairs_second = shared_pairs(where_first), shared_pairs(where_second)
    kept = len(pairs_first & pairs_second)
    print(
        f"same-group pairs: {len(pairs_first)} in the first, {len(pairs_second)} in the second, "
        f"{kept} of the first's {len(pairs_first)} also in the second"
    )
    moved = sorted(
        response
        for response in where_first.keys() & where_second.keys()
        if (where_first[response] == "unique") != (where_second[response] == "unique")
    )
    print(f"unique in one file but grouped in the other: {len(moved)}")
    for response in moved:
        print(f"  {response}: {where_first[response]} then {where_second[response]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
