# SPDX-License-Identifier: GPL-2.0-or-later
"""Write the pages of the Benang Merah development wiki as a MediaWiki XML dump.

The dump holds the pages in pages/, the Semantic MediaWiki properties, one page
per Wikithon, and one WikithonResponse page per synthetic response from
data/synthetic/responses.jsonl and docs/examples/responses.jsonl, plus one more
synthetic response that says no. setup.sh imports it with importDump.php.

Every other response says yes in the revision that creates it, so its author
gave the consent that Benang Merah's default opt-in mode asks for.

Each response page gets one revision dated at the response's `created` time,
so Semantic MediaWiki's "Creation date" gives that time back on export.

The pages call Semantic MediaWiki only inside {{#ifexist:Special:Ask|...}},
so they also read well on a wiki without it, such as the MediaWiki 1.47
development wiki; --without-smw leaves out the property pages for that wiki.

Usage: python3 mediawiki/dev/make_seed.py [--without-smw] OUTPUT.xml
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
PAGES = Path(__file__).resolve().parent / "pages"

# Revision time of every page that is not a response.
BASE_TIME = "2026-11-15T00:00:00Z"
# Revision time of a response that has no `created` time.
UNDATED_TIME = "2026-11-20T12:00:00Z"

# Pages kept as files: title, file in pages/. The main page is not here: the
# installer has already made it, so setup.sh saves it with edit.php instead.
FILE_PAGES = [
    ("Mental health at school", "Mental_health_at_school.wikitext"),
    ("Template:WikithonResponse", "Template-WikithonResponse.wikitext"),
    ("Form:WikithonResponse", "Form-WikithonResponse.wikitext"),
    ("Category:WikithonResponse", "Category-WikithonResponse.wikitext"),
    ("Category:Wikithon", "Category-Wikithon.wikitext"),
    ("Category:Benang Merah consent", "Category-Benang_Merah_consent.wikitext"),
    ("Category:Benang Merah opt-out", "Category-Benang_Merah_opt-out.wikitext"),
]

LANGUAGES = {"id": "Indonesian", "jv": "Javanese", "ban": "Balinese", "en": "English"}

# One response written here to test opting out: its author answers no. Like
# everything else in the dev wiki it is synthetic.
OPT_OUT_RESPONSE = {
    "id": "WikithonResponse:Sintetis_opt_out",
    "wikithon": "Wikithon:Sintetis_Berani_Bercerita_di_Sekolah",
    "title": {"id": "Usulan sintetis yang tidak diikutkan"},
    "text": {
        "id": "Ini usulan sintetis untuk menguji opt-out. Penulisnya memilih agar kata-katanya "
        "tidak ikut diekspor dan tidak dikutip oleh Benang Merah."
    },
    "created": "2026-11-16T12:00:00+07:00",
    "meta": {"synthetic": True, "age_band": "16-17"},
}


READ_BY_EXPORT = "Benang Merah's export reads it."


def property_pages() -> list[tuple[str, str]]:
    pages = [
        (
            "Property:Response wikithon",
            f"The Wikithon a response page belongs to. {READ_BY_EXPORT}\n\n[[Has type::Page]]",
        ),
        (
            "Property:Response age band",
            "The age band a contributor gave. It is public: anyone can read it on the page, in "
            "its history and in queries. Benang Merah's export leaves it out unless a wiki maps "
            "it in <code>$wgBenangMerahFieldMap['meta']</code>."
            "\n\n[[Has type::Text]]",
        ),
    ]
    for code, name in LANGUAGES.items():
        for field in ("title", "text"):
            pages.append(
                (
                    f"Property:Response {field} {code}",
                    f"The {field} of a Wikithon response in {name}. {READ_BY_EXPORT}"
                    "\n\n[[Has type::Text]]",
                )
            )
        pages.append(
            (
                f"Property:Wikithon question {code}",
                f"The question of a Wikithon in {name}, on the Wikithon's own page. Benang Merah's "
                "export writes it to the question file for the engine.\n\n[[Has type::Text]]",
            )
        )
    return pages


def wikithon_page(question: dict[str, str]) -> str:
    for code, text in question.items():
        if code not in LANGUAGES or any(mark in text for mark in ("|", "{{", "}}", "[[", "]]")):
            raise SystemExit(f"the question in {code} has no property or holds wiki markup")
    # The question in each language, as properties that the export reads into
    # the question file for the engine.
    stored = "".join(f"|Wikithon question {code}={text}" for code, text in question.items())
    lines = [
        "A synthetic Wikithon: the question and every policy proposal were written for testing.",
        "{{#ifexist:Special:Ask|{{#set:" + stored[1:] + "}}}}",
        "",
        "== Question ==",
    ]
    for code, text in question.items():
        name = LANGUAGES.get(code, code)
        lines.append(f'* {name}: <span lang="{code}">{text}</span>')
    lines += [
        "",
        "== Proposals ==",
        "{{#ifexist:Special:Ask|"
        "{{#ask:[[Response wikithon::{{FULLPAGENAME}}]]|format=count}} proposals so far.&#32;}}"
        "[[Form:WikithonResponse|Write a proposal]].",
        "",
        "== Priority ideas ==",
        "{{#benangmerah:{{FULLPAGENAME}}}}",
        "",
        "[[Category:Wikithon]]",
    ]
    return "\n".join(lines)


def response_page(response: dict, consent: str) -> str:
    params = [("wikithon", response["wikithon"])]
    for field in ("title", "text"):
        for code, value in response.get(field, {}).items():
            if code not in LANGUAGES:
                raise SystemExit(f"{response['id']}: no form field for {field} in {code}")
            params.append((f"{field}_{code}", value.strip()))
    age_band = response.get("meta", {}).get("age_band")
    if age_band:
        params.append(("age_band", age_band))
    params.append(("consent", consent))
    params.append(("synthetic", "yes"))
    for name, value in params:
        if any(mark in value for mark in ("|", "{{", "}}", "[[", "]]")):
            raise SystemExit(
                f"{response['id']}: {name} holds wiki markup that a template call would break"
            )
    return "{{WikithonResponse\n" + "".join(f"|{name}={value}\n" for name, value in params) + "}}"


def utc(timestamp: str | None, fallback: str) -> str:
    if not timestamp:
        return fallback
    moment = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def page_xml(title: str, text: str, timestamp: str, comment: str) -> str:
    return (
        "  <page>\n"
        f"    <title>{escape(title)}</title>\n"
        "    <revision>\n"
        f"      <timestamp>{timestamp}</timestamp>\n"
        "      <contributor><username>Synthetic data</username></contributor>\n"
        f"      <comment>{escape(comment)}</comment>\n"
        "      <model>wikitext</model>\n"
        "      <format>text/x-wiki</format>\n"
        f'      <text xml:space="preserve">{escape(text)}</text>\n'
        "    </revision>\n"
        "  </page>\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("output", type=Path, help="where to write the XML dump")
    parser.add_argument(
        "--without-smw",
        action="store_true",
        help="leave out the Semantic MediaWiki properties, for a wiki without it",
    )
    args = parser.parse_args()
    pages: list[tuple[str, str, str, str]] = []
    for title, name in FILE_PAGES:
        text = (PAGES / name).read_text(encoding="utf-8").rstrip("\n")
        pages.append(
            (title, text, BASE_TIME, f"Development wiki page from mediawiki/dev/pages/{name}")
        )
    if not args.without_smw:
        for title, text in property_pages():
            pages.append((title, text, BASE_TIME, "Development wiki property"))

    synthetic = json.loads((ROOT / "data/synthetic/wikithon.json").read_text(encoding="utf-8"))
    example = json.loads((ROOT / "docs/examples/clusters.json").read_text(encoding="utf-8"))[
        "wikithon"
    ]
    for wikithon in (synthetic, example):
        pages.append(
            (
                wikithon["id"],
                wikithon_page(wikithon["question"]),
                BASE_TIME,
                "Synthetic Wikithon question",
            )
        )

    sources = [
        (
            "data/synthetic/responses.jsonl",
            read_jsonl(ROOT / "data/synthetic/responses.jsonl"),
            "yes",
        ),
        (
            "docs/examples/responses.jsonl",
            read_jsonl(ROOT / "docs/examples/responses.jsonl"),
            "yes",
        ),
        ("mediawiki/dev/make_seed.py", [OPT_OUT_RESPONSE], "no"),
    ]
    seen: set[str] = set()
    for source, responses, consent in sources:
        for response in responses:
            if response["id"] in seen:
                raise SystemExit(f"{response['id']} appears twice")
            seen.add(response["id"])
            # A response without a date still needs a revision time; it gets a
            # fixed one, and the export check does not compare it.
            timestamp = utc(response.get("created"), UNDATED_TIME)
            pages.append(
                (
                    response["id"],
                    response_page(response, consent),
                    timestamp,
                    f"Synthetic response from {source}",
                )
            )

    out: Path = args.output
    with out.open("w", encoding="utf-8") as handle:
        handle.write(
            '<mediawiki xmlns="http://www.mediawiki.org/xml/export-0.11/"'
            ' version="0.11" xml:lang="en">\n'
        )
        for title, text, timestamp, comment in pages:
            handle.write(page_xml(title, text, timestamp, comment))
        handle.write("</mediawiki>\n")
    print(f"Wrote {len(pages)} pages, {len(seen)} of them responses, to {out}")


if __name__ == "__main__":
    main()
