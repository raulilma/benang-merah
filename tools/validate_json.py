"""Validate the schemas, and every example and data file against them.

Files named responses*.jsonl are checked line by line against
schema/responses.schema.json. Files named clusters*.json, or *.clusters.json,
are checked against schema/clusters.schema.json. Each clusters file is also
checked for the accounting rule in docs/data-format.md: every response is a
group member, a unique voice, or flagged empty, exactly once. Neighbours, too,
point only to responses placed in a group or among the unique voices, never to
the response itself, and to each one once. Dictionary glosses are only for
responses placed that way that no screening flag keeps from being quoted. A
flag with read_first, which a wiki gives in place of the screening reasons,
gives none of them and no detail. A
group that gives its keywords' languages gives one per keyword. A group's
member details name exactly its members, a unique voice's closest group is a
group of the result, the record of proposals curators moved says where
each one is, the proposals marked as new and those a group suggests are
placed (and a suggested one not in that group), those a group turned down are
placed elsewhere and not suggested for it too, and the list of decisions an
import could not carry over names no group of the result, no group twice and
only placed proposals. The chance check gives its counts exactly when it ran,
and its reason exactly when it did not; it counts no more pairs than the
proposals the result places make, and no more of them at the floor than it
counts. The duplicate check leaves no more proposals unchecked than the
result places.

Usage: uv run --with jsonschema --with rfc3339-validator python tools/validate_json.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parent.parent
# Flags that keep a proposal's words from being quoted (docs/data-format.md#flags).
SCREENING = {"personal_data", "link", "needs_care", "unscreened_script", "too_long"}
# What a wiki's copy of a result gives in their place.
READ_FIRST = "read_first"
# What the chance check records when it ran (docs/data-format.md#compared-with-chance).
CHANCE_COUNTS = ("pairs", "at_or_above_floor", "by_chance", "p", "alpha", "unrelated")


def load_validator(name: str) -> Draft202012Validator:
    schema = json.loads((ROOT / "schema" / name).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def tracked(pattern_ok) -> list[Path]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True).stdout
    return [ROOT / p for p in out.decode("utf-8").split("\0") if p and pattern_ok(Path(p).name)]


def is_responses(name: str) -> bool:
    return name.startswith("responses") and name.endswith(".jsonl")


def is_clusters(name: str) -> bool:
    if name.endswith(".schema.json"):
        return False
    return (name.startswith("clusters") and name.endswith(".json")) or name.endswith(".clusters.json")


def accounting_errors(doc: dict) -> list[str]:
    errors = []
    seen: dict[str, str] = {}
    for group in doc["groups"]:
        if group["size"] != len(group["members"]):
            errors.append(f"group {group['id']}: size {group['size']} but {len(group['members'])} members")
        if "member_details" in group and set(group["member_details"]) != set(group["members"]):
            errors.append(f"group {group['id']}: member_details do not name exactly its members")
        if "keyword_langs" in group and len(group["keyword_langs"]) != len(group["keywords"]):
            errors.append(
                f"group {group['id']}: {len(group['keywords'])} keywords but {len(group['keyword_langs'])} keyword_langs"
            )
        for rid in group["members"]:
            if rid in seen:
                errors.append(f"response {rid} appears in {seen[rid]} and in group {group['id']}")
            seen[rid] = f"group {group['id']}"
    group_ids = {group["id"] for group in doc["groups"]}
    for excerpt in doc["unique"]:
        rid = excerpt["response_id"]
        if rid in seen:
            errors.append(f"response {rid} appears in {seen[rid]} and in unique")
        seen[rid] = "unique"
        closest = excerpt.get("closest_group", {}).get("id")
        if closest is not None and closest not in group_ids:
            errors.append(f"the closest group of {rid}, {closest}, is not a group of the result")
    for group in doc["groups"]:
        for excerpt in group["representatives"]:
            if "closest_group" in excerpt:
                errors.append(f"group {group['id']}: a representative has a closest group")
    for rid, place in doc.get("curation", {}).get("moved", {}).items():
        where = "unique" if place == "unique" else f"group {place}"
        if seen.get(rid) != where:
            errors.append(f"curators moved {rid} to {place}, but it is not there")
    for rid in doc.get("curation", {}).get("new", []):
        if rid not in seen:
            errors.append(f"{rid} is marked as new, but the result does not place it")
    for group in doc["groups"]:
        suggested = group["curation"].get("suggested", [])
        for rid in suggested:
            if rid not in seen or seen[rid] == f"group {group['id']}":
                errors.append(f"group {group['id']} suggests {rid}, which it holds or no one places")
        for rid in group["curation"].get("declined", []):
            if rid not in seen or seen[rid] == f"group {group['id']}" or rid in suggested:
                errors.append(
                    f"group {group['id']} turned down {rid}, which it holds, suggests or no one places"
                )
    listed: set[str] = set()
    for entry in doc.get("curation", {}).get("uncarried", []):
        if entry["group"] in group_ids:
            errors.append(f"the list of decisions names {entry['group']}, a group of the result")
        if entry["group"] in listed:
            errors.append(f"the list of decisions names {entry['group']} more than once")
        listed.add(entry["group"])
        for rid in entry["proposals"]:
            if rid not in seen:
                errors.append(f"the list of decisions gives {rid} for {entry['group']}, but it is not placed")
    empty = {f["response_id"] for f in doc["flags"] if "empty" in f["reasons"]}
    for rid in empty & set(seen):
        errors.append(f"response {rid} is flagged empty but also appears in {seen[rid]}")
    summary = doc["summary"]
    grouped = sum(len(g["members"]) for g in doc["groups"])
    if summary["responses_grouped"] != grouped:
        errors.append(f"summary.responses_grouped is {summary['responses_grouped']}, members total {grouped}")
    if summary["responses_unique"] != len(doc["unique"]):
        errors.append(f"summary.responses_unique is {summary['responses_unique']}, unique has {len(doc['unique'])}")
    if summary["responses_total"] != grouped + len(doc["unique"]) + len(empty):
        errors.append("summary.responses_total does not equal grouped + unique + flagged empty")
    flagged = len({f["response_id"] for f in doc["flags"]})
    if summary["responses_flagged"] != flagged:
        errors.append(f"summary.responses_flagged is {summary['responses_flagged']}, flags name {flagged} responses")
    unchecked = summary.get("responses_unchecked_for_duplicates", 0)
    if unchecked > len(seen):
        errors.append(f"the duplicate check left {unchecked} proposals unchecked, but the result places {len(seen)}")
    for rid, found in doc.get("neighbours", {}).items():
        if rid not in seen:
            errors.append(f"neighbours of {rid}, which is neither in a group nor a unique voice")
        pointed = [n["response_id"] for n in found]
        for other in pointed:
            if other not in seen:
                errors.append(f"neighbours of {rid} name {other}, which is neither in a group nor a unique voice")
        if rid in pointed:
            errors.append(f"{rid} is listed as its own neighbour")
        if len(set(pointed)) != len(pointed):
            errors.append(f"neighbours of {rid} name a response more than once")
    for f in doc["flags"]:
        if READ_FIRST in f["reasons"] and (set(f["reasons"]) & SCREENING or "detail" in f):
            errors.append(f"the flag of {f['response_id']} gives read_first with a screening reason or a detail")
    screened = {f["response_id"] for f in doc["flags"] if set(f["reasons"]) & (SCREENING | {READ_FIRST})}
    for rid in doc.get("glosses", {}):
        if rid not in seen:
            errors.append(f"glosses for {rid}, which is neither in a group nor a unique voice")
        elif rid in screened:
            errors.append(f"glosses for {rid}, which is flagged so that no word of it is quoted")
    return errors + chance_errors(doc.get("chance"), len(seen))


def chance_errors(chance: dict | None, placed: int) -> list[str]:
    """The chance check of a result that places ``placed`` proposals."""
    if chance is None:
        return []
    given = [key for key in CHANCE_COUNTS if key in chance]
    if not chance["available"]:
        if given or "reason" not in chance:
            return ["chance: a check that did not run gives its reason and no counts"]
        return []
    if len(given) != len(CHANCE_COUNTS) or "reason" in chance:
        return ["chance: a check that ran gives every count and no reason"]
    errors = []
    if chance["pairs"] > placed * (placed - 1) // 2:
        errors.append(f"chance: {chance['pairs']} pairs, but the result places {placed} proposals")
    if chance["at_or_above_floor"] > chance["pairs"]:
        errors.append(f"chance: {chance['at_or_above_floor']} pairs at the floor of {chance['pairs']}")
    return errors


def json_lines(path: Path) -> list[tuple[int, str]]:
    """Numbered non-blank lines of a JSON Lines file. Lines end at \\n only, so a
    U+2028 inside a JSON string, which is valid, does not split a record."""
    lines = path.read_text(encoding="utf-8").split("\n")
    return [(number, line) for number, line in enumerate(lines, 1) if line.strip()]


def main() -> int:
    responses = load_validator("responses.schema.json")
    clusters = load_validator("clusters.schema.json")
    failures = 0
    checked = 0
    for path in tracked(is_responses):
        for number, line in json_lines(path):
            checked += 1
            for error in responses.iter_errors(json.loads(line)):
                failures += 1
                print(f"{path.relative_to(ROOT)}:{number}: {error.json_path}: {error.message}")
    for path in tracked(is_clusters):
        checked += 1
        doc = json.loads(path.read_text(encoding="utf-8"))
        errors = [f"{e.json_path}: {e.message}" for e in clusters.iter_errors(doc)]
        if not errors:
            errors = accounting_errors(doc)
        for error in errors:
            failures += 1
            print(f"{path.relative_to(ROOT)}: {error}")
    print(f"Checked {checked} record(s) and file(s), {failures} problem(s).")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
