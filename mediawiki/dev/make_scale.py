# SPDX-License-Identifier: GPL-2.0-or-later
"""Write synthetic Wikithons of any size, to measure the extension at scale.

Every result has the shape of the engine's result for the synthetic Wikithon
in data/synthetic before the threshold rule of #24: for each 72 proposals,
19 groups (one of five, one of four, seven of three and ten of two), 20 unique
voices, 2 empty proposals and 9 flags. Groups of two carry no label, as the
engine leaves them, and larger ones a label made of their keywords. The
proposals are pages called WikithonResponse:Skala_00001 and so on, and the
result for N proposals names the first N of them, so one set of pages serves
every size. Each page takes its words from one of the synthetic responses in
data/synthetic/responses.jsonl, in turn, and is marked synthetic like them.
One more kind of result puts all the grouped proposals in a single group, for
a group too long to list in full. With --neighbours, a result also lists three
close proposals in other languages for every proposal it places, spread over
the whole result, as pointers like the engine's: the most that a curator's
page of a group's proposals can show under each one.

Nothing here is real writing, and the output is deterministic: the same size
always gives the same file. smoke.py writes these files into the work folder
of the development wiki; they are never committed.

Usage:
  python3 mediawiki/dev/make_scale.py pages COUNT OUTPUT.xml
  python3 mediawiki/dev/make_scale.py result PROPOSALS OUTPUT.json [--neighbours]
  python3 mediawiki/dev/make_scale.py one-group PROPOSALS OUTPUT.json [--neighbours]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from make_seed import ROOT, page_xml, read_jsonl, response_page, utc

# The proposals' pages, and the Wikithon each result is about.
PAGE_PREFIX = "WikithonResponse:Skala_"
WIKITHON_PREFIX = "Wikithon:Skala_"
WIKI_URL = "https://wiki.example.org/wiki/"
GENERATED_AT = "2026-12-01T00:00:00Z"

# Per 72 proposals, as in the engine's result for the synthetic Wikithon.
BLOCK = 72
UNIQUE_PER_BLOCK = 20
EMPTY_PER_BLOCK = 2
FLAGGED_PER_BLOCK = 9
# Its groups in its order, largest first: size, representatives, keywords, cohesion.
GROUPS = [
    (5, 3, 5, 0.707),
    (4, 3, 5, 0.694),
    (3, 3, 5, 0.745),
    (3, 3, 5, 0.723),
    (3, 3, 3, 0.702),
    (3, 2, 2, 0.734),
    (3, 2, 0, 0.858),
    (3, 3, 2, 0.71),
    (3, 3, 3, 0.707),
    (2, 2, 1, 0.838),
    (2, 2, 3, 0.824),
    (2, 2, 1, 0.786),
    (2, 2, 0, 0.777),
    (2, 2, 0, 0.821),
    (2, 2, 1, 0.802),
    (2, 2, 3, 0.796),
    (2, 2, 1, 0.855),
    (2, 2, 0, 0.816),
    (2, 2, 3, 0.838),
]
# Its flags, with the engine's details. The empty ones come first.
EMPTY_FLAGS = [
    (
        ["empty", "placeholder"],
        "No text in any language. The title matches a form default or filler.",
    ),
    (["empty"], "No text in any language."),
]
OTHER_FLAGS = [
    (
        ["too_short", "placeholder"],
        (
            "The longest text has 1 word(s), fewer than 4. The title matches a form default or "
            "filler. The text is a form default or filler."
        ),
    ),
    (["too_short"], "The longest text has 2 word(s), fewer than 4."),
    (["duplicate"], "Nearly identical to an earlier response."),
    (["duplicate"], "Nearly identical to an earlier response."),
    (["field_mismatch"], "The id field reads as English."),
    (["field_mismatch"], "The jv field reads as Indonesian."),
    (
        ["placeholder"],
        "The title matches a form default or filler. The text is a form default or filler.",
    ),
]
# Words for keywords and labels, from the engine's labels for the synthetic Wikithon.
WORDS = [
    "ruang BK",
    "teman",
    "guru BK",
    "cerita",
    "kotak",
    "nama",
    "dibaca guru",
    "melapor",
    "antiperundungan",
    "konselor",
    "psikolog",
    "mental",
    "sekolah",
    "siswa",
    "tidur",
    "orang tua",
    "anak",
    "nyaman",
    "pendengar",
    "gampang cerita",
]
NATIONAL = ("id", "en")
# Close proposals in other languages, with --neighbours: as many as the engine
# lists for a proposal at most, each this many places on from the last in the
# order of the pages, so that they spread over the whole result, closest first,
# with similarities above the floor of every model in the engine's registry.
NEIGHBOURS = 3
NEIGHBOUR_STRIDE = 97
NEIGHBOUR_SIMILARITIES = (0.6, 0.55, 0.5)


def page_title(number: int) -> str:
    return f"{PAGE_PREFIX}{number:05d}"


def sources() -> list[dict]:
    """The synthetic responses that have words, which the pages take in turn."""
    responses = read_jsonl(ROOT / "data/synthetic/responses.jsonl")
    return [r for r in responses if any(t.strip() for t in r.get("text", {}).values())]


def original_language(response: dict) -> str:
    """The language a quote of the response is in, as the extension picks it."""
    present = [code for code, text in response.get("text", {}).items() if text.strip()]
    local = [code for code in present if code not in NATIONAL]
    if local:
        return local[0]
    return next(code for code in NATIONAL if code in present)


def pages_xml(count: int) -> str:
    """A MediaWiki XML dump with the first `count` proposal pages."""
    pool = sources()
    root = (
        '<mediawiki xmlns="http://www.mediawiki.org/xml/export-0.11/" version="0.11" xml:lang="en">'
    )
    parts = [root + "\n"]
    for number in range(1, count + 1):
        source = pool[(number - 1) % len(pool)]
        title = page_title(number)
        response = {
            "id": title,
            "wikithon": f"{WIKITHON_PREFIX}{count}",
            "title": source.get("title", {}),
            "text": source["text"],
            "meta": source.get("meta", {}),
        }
        parts.append(
            page_xml(
                title,
                response_page(response, consent="yes"),
                utc(source.get("created"), GENERATED_AT),
                f"Synthetic proposal for the scale test, with the words of {source['id']}",
            )
        )
    parts.append("</mediawiki>\n")
    return "".join(parts)


def group_sizes(grouped: int) -> list[int]:
    """Sizes in the engine's pattern, adding up to `grouped`, none below two."""
    sizes: list[int] = []
    left = grouped
    while left > 0:
        size = GROUPS[len(sizes) % len(GROUPS)][0]
        if left < size + 2:
            size = left
        sizes.append(size)
        left -= size
    return sizes


def neighbours_of(placed: int, language: dict[int, str]) -> dict[str, list[dict]]:
    """Three close proposals in other languages for each of the first `placed`
    proposals, as pointers, closest first: the next ones whose language is
    another, NEIGHBOUR_STRIDE places on each time, round the placed proposals."""
    out: dict[str, list[dict]] = {}
    for number in range(1, placed + 1):
        found: list[int] = []
        for step in range(1, placed):
            other = (number - 1 + step * NEIGHBOUR_STRIDE) % placed + 1
            if other != number and language[other] != language[number] and other not in found:
                found.append(other)
                if len(found) == NEIGHBOURS:
                    break
        out[page_title(number)] = [
            {"response_id": page_title(other), "lang": language[other], "similarity": similarity}
            for other, similarity in zip(found, NEIGHBOUR_SIMILARITIES, strict=False)
        ]
    return out


def result(
    proposals: int,
    revisions: dict[str, dict[str, int]] | None = None,
    neighbours: bool = False,
) -> dict:
    """The grouping result for the first `proposals` proposal pages. With
    `revisions`, the page and revision of each proposal page by title, it names
    the page and revision each proposal was read from, as the engine does for
    proposals exported from a wiki. With `neighbours`, it lists three close
    proposals in other languages for each proposal it places."""
    pool = sources()
    wikithon = json.loads((ROOT / "data/synthetic/wikithon.json").read_text(encoding="utf-8"))
    language = {
        number: original_language(pool[(number - 1) % len(pool)])
        for number in range(1, proposals + 1)
    }
    empty = round(proposals * EMPTY_PER_BLOCK / BLOCK)
    unique = round(proposals * UNIQUE_PER_BLOCK / BLOCK)
    grouped = proposals - unique - empty
    flagged = max(round(proposals * FLAGGED_PER_BLOCK / BLOCK), empty)

    def excerpt(number: int) -> dict:
        title = page_title(number)
        return {
            "response_id": title,
            "lang": language[number],
            "url": WIKI_URL + title.replace(" ", "_"),
        }

    def counts(numbers: range) -> dict[str, int]:
        out: dict[str, int] = {}
        for number in numbers:
            out[language[number]] = out.get(language[number], 0) + 1
        return dict(sorted(out.items(), key=lambda item: -item[1]))

    groups = []
    start = 1
    for index, size in enumerate(group_sizes(grouped)):
        _, representatives, keywords, cohesion = GROUPS[index % len(GROUPS)]
        members = range(start, start + size)
        words = [WORDS[(index * 3 + k) % len(WORDS)] for k in range(keywords)]
        label = {"id": ", ".join(words[:3])} if size > 2 and len(words) >= 2 else {}
        groups.append(
            {
                "id": f"g{index + 1}",
                "label": {"text": label, "source": "auto"},
                "keywords": words,
                "size": size,
                "languages": counts(members),
                "cohesion": cohesion,
                "representatives": [excerpt(n) for n in members[: min(representatives, size)]],
                "members": [page_title(n) for n in members],
                "curation": {"status": "auto"},
            }
        )
        start += size

    flags = []
    for k, number in enumerate(range(proposals - empty + 1, proposals + 1)):
        reasons, detail = EMPTY_FLAGS[k % len(EMPTY_FLAGS)]
        flags.append({"response_id": page_title(number), "reasons": reasons, "detail": detail})
    others = flagged - empty
    placed = grouped + unique
    for k in range(others):
        number = 1 + (2 * k + 1) * placed // (2 * others)
        reasons, detail = OTHER_FLAGS[k % len(OTHER_FLAGS)]
        flag = {"response_id": page_title(number), "reasons": reasons, "detail": detail}
        if reasons == ["duplicate"]:
            flag["duplicate_of"] = page_title(number - 1 if number > 1 else number + 1)
        flags.append(flag)
    flags.sort(key=lambda flag: flag["response_id"])

    data = {
        "schema_version": "1.1",
        "generated_at": GENERATED_AT,
        "generator": {"name": "benang-merah", "version": "scale test", "embedding": "none"},
        "wikithon": {
            "id": f"{WIKITHON_PREFIX}{proposals}",
            "question": wikithon["question"],
            "source": "synthetic",
        },
        "summary": {
            "responses_total": proposals,
            "responses_grouped": grouped,
            "responses_unique": unique,
            "responses_flagged": len(flags),
            "languages": counts(range(1, proposals - empty + 1)),
        },
        "groups": groups,
        "unique": [excerpt(n) for n in range(grouped + 1, grouped + unique + 1)],
        "flags": flags,
    }
    if revisions:
        named = [page_title(number) for number in range(1, proposals + 1)]
        data["revisions"] = {title: revisions[title] for title in named if title in revisions}
    if neighbours:
        data["neighbours"] = neighbours_of(placed, language)
    return data


def one_group(
    proposals: int,
    revisions: dict[str, dict[str, int]] | None = None,
    neighbours: bool = False,
) -> dict:
    """The result for the first `proposals` proposal pages, with every grouped
    proposal in one group, which keeps the first group's label and quotes;
    `revisions` and `neighbours` as for result()."""
    data = result(proposals, revisions, neighbours)
    first = data["groups"][0]
    languages: dict[str, int] = {}
    for entry in data["groups"]:
        for language, count in entry["languages"].items():
            languages[language] = languages.get(language, 0) + count
    first["members"] = [member for entry in data["groups"] for member in entry["members"]]
    first["size"] = len(first["members"])
    first["languages"] = dict(sorted(languages.items(), key=lambda item: -item[1]))
    data["groups"] = [first]
    data["wikithon"]["id"] = f"{WIKITHON_PREFIX}{proposals}_satu_kelompok"
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    pages = commands.add_parser("pages", help="write the proposal pages as an XML dump")
    pages.add_argument("count", type=int, help="how many proposal pages")
    pages.add_argument("output", type=Path, help="where to write the XML dump")
    for name, about in (
        ("result", "write the grouping result for N proposals"),
        ("one-group", "write it with every grouped proposal in one group"),
    ):
        one = commands.add_parser(name, help=about)
        one.add_argument("proposals", type=int, help="how many proposals the result places")
        one.add_argument("output", type=Path, help="where to write clusters.json")
        one.add_argument(
            "--neighbours",
            action="store_true",
            help="list three close proposals in other languages for each proposal",
        )
    args = parser.parse_args()
    if args.command == "pages":
        args.output.write_text(pages_xml(args.count), encoding="utf-8")
    else:
        make = result if args.command == "result" else one_group
        data = make(args.proposals, neighbours=args.neighbours)
        args.output.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    main()
