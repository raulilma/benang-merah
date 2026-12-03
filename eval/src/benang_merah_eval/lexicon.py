"""Load NusaX-Lexicon as a word list from local language words to Indonesian glosses."""

from __future__ import annotations

import csv
import itertools
import re
from collections.abc import Mapping, Sequence
from pathlib import Path

from benang_merah_eval.nusax import NUSAX_COLUMNS, PIVOT, verify
from benang_merah_eval.paths import DATA_DIR

LEXICON_FILES: dict[str, str] = {
    key: column for column, key in NUSAX_COLUMNS.items() if key not in (PIVOT, "en")
}

WORD = re.compile(r"[^\W\d_]+(?:['-][^\W\d_]+)*")


def words(text: str) -> list[str]:
    """Lower case words, keeping inner apostrophes and hyphens (ma'bbenni, anre-anre)."""
    return [match.group(0).lower() for match in WORD.finditer(text)]


def load_lexicon(lang: str, data_dir: Path = DATA_DIR) -> dict[str, tuple[str, ...]]:
    """Map each local headword (one or more words, lower case) to its Indonesian glosses.

    Glosses keep the order of the file and are not repeated. Rows with an empty
    side are skipped.
    """
    column = LEXICON_FILES[lang]
    path = data_dir / "lexicon" / f"{column}.csv"
    verify(path, data_dir)
    glosses: dict[str, list[str]] = {}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            headword = " ".join(words(row[column]))
            gloss = " ".join(row["indonesian"].split()).lower()
            if not headword or not gloss:
                continue
            known = glosses.setdefault(headword, [])
            if gloss not in known:
                known.append(gloss)
    return {headword: tuple(found) for headword, found in glosses.items()}


def coverage(texts: Sequence[str], lexicon: Mapping[str, tuple[str, ...]]) -> dict[str, float]:
    """Share of word tokens that are single word headwords, and of those whose gloss differs."""
    tokens = [token for text in texts for token in words(text)]
    if not tokens:
        return {"tokens": 0, "covered": 0.0, "covered_and_different": 0.0}
    covered = [token for token in tokens if token in lexicon]
    different = [token for token in covered if token not in lexicon[token]]
    return {
        "tokens": len(tokens),
        "covered": len(covered) / len(tokens),
        "covered_and_different": len(different) / len(tokens),
    }


def glosses_in(text: str, lexicon: Mapping[str, tuple[str, ...]], longest: int = 3) -> list[str]:
    """Indonesian glosses of the headwords found in ``text``, in reading order.

    Headwords of up to ``longest`` words are matched greedily, longest first,
    and only across plain spaces. Each match contributes its first gloss.
    """
    matches = list(WORD.finditer(text))
    found: list[str] = []
    index = 0
    while index < len(matches):
        for span in range(min(longest, len(matches) - index), 0, -1):
            group = matches[index : index + span]
            gaps = (text[a.end() : b.start()] for a, b in itertools.pairwise(group))
            if span > 1 and any(gap != " " for gap in gaps):
                continue
            key = " ".join(match.group(0).lower() for match in group)
            if key in lexicon:
                found.append(lexicon[key][0])
                index += span
                break
        else:
            index += 1
    return found
