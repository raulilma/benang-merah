"""Check the rule that takes Balinese or Javanese script as written without spaces.

Screening reads a word of script in its Latin reading, so script written
without spaces between words, read as one long word, hides every word of the
needs_care list in it. ``screen.unscreened`` takes Balinese or Javanese script
as written without spaces when the words of its reading average
``UNSPACED_AVERAGE`` syllables or more, or one of them has ``UNSPACED_LONGEST``
or more. This script writes real sentences in script by the engine's rules,
once with spaces and once without, and counts how often the rule holds:

* NusaX, test and validation splits (500 sentences a language): Javanese and
  Indonesian in Javanese script, Balinese in Balinese script;
* LoraxBench, translation task: the Balinese, formal Javanese and informal
  Javanese sentences, and the Indonesian translations, in the same scripts.

Written with spaces, no sentence should meet the rule; without spaces, all
of them should. The sentences are written in script by rule, not by hand,
so the check says how the rule behaves on real words and sentence lengths,
not how people write.

Usage, from eval/ (its environment has pyarrow and installs the engine)::

    uv run python ../engine/scripts/unspaced_check.py
"""

from __future__ import annotations

import csv
from collections.abc import Iterable
from pathlib import Path

import pyarrow.parquet as pq

from benang_merah.aksara import write
from benang_merah.screen import reading_words, syllables, unscreened

DATA = Path(__file__).resolve().parents[2] / "eval" / "data"
SCRIPT = {"javanese": "jawa", "indonesian": "jawa", "balinese": "bali"}


def nusax() -> dict[str, list[str]]:
    rows: list[dict[str, str]] = []
    for split in ("test", "valid"):
        with open(DATA / "nusax" / f"{split}.csv", encoding="utf-8", newline="") as handle:
            rows += list(csv.DictReader(handle))
    return {lang: [row[lang] for row in rows] for lang in SCRIPT}


def loraxbench() -> dict[str, list[str]]:
    table = pq.read_table(DATA / "loraxbench" / "translation.parquet").to_pylist()
    names = {"ban": "balinese", "jv_FORMAL": "javanese", "jv_INFORMAL": "javanese"}
    out: dict[str, list[str]] = {}
    for code, lang in names.items():
        out[f"{code} ({lang})"] = sorted({r["source"] for r in table if r["source_lang"] == code})
    out["id (indonesian)"] = sorted({r["target"] for r in table if r["target_lang"] == "id"})
    return out


def average(text: str, script: str) -> float:
    counts = [syllables(word) for word in reading_words(text, script)]
    return sum(counts) / len(counts)


def longest(text: str, script: str) -> int:
    return max(syllables(word) for word in reading_words(text, script))


def report(name: str, script: str, sentences: Iterable[str]) -> tuple[int, int, int]:
    spaced = [write(text, script) for text in sentences]
    unspaced = [write(text, script, spaces=False) for text in sentences]
    wrong = sum(bool(unscreened(text)) for text in spaced)
    caught = sum(bool(unscreened(text)) for text in unspaced)
    print(
        f"{name:34} {script:5} {len(spaced):4}  with spaces: {wrong} taken as unspaced, "
        f"average at most {max(average(t, script) for t in spaced):.2f}, "
        f"longest word {max(longest(t, script) for t in spaced)};  "
        f"without: {caught} taken as unspaced, "
        f"average at least {min(average(t, script) for t in unspaced):.2f}"
    )
    return len(spaced), wrong, caught


def main() -> None:
    totals = [0, 0, 0]
    for lang, sentences in nusax().items():
        found = report(f"NusaX {lang}", SCRIPT[lang], sentences)
        totals = [a + b for a, b in zip(totals, found, strict=True)]
    for name, sentences in loraxbench().items():
        found = report(f"LoraxBench {name}", SCRIPT[name.split("(")[1][:-1]], sentences)
        totals = [a + b for a, b in zip(totals, found, strict=True)]
    count, wrong, caught = totals
    print(f"All {count} sentences: with spaces {wrong} taken as unspaced; without, {caught}.")


if __name__ == "__main__":
    main()
