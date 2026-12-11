"""Sentences written in traditional scripts by rule, read back, then matched.

No openly licensed set of sentences written by hand in these scripts, with
their Indonesian meaning, was at hand. So this step makes script text by rule
from LoraxBench (see loraxbench.py): every Balinese, Javanese (Krama and
Ngoko) and Buginese sentence is written in its script with the engine's own
rules (``benang_merah.aksara.write``), read back the way the engine reads a
proposal (``benang_merah.matching.matching_text``) and embedded. The
sentences LoraxBench labels Makassarese go into Makasar script, though their
function words are Buginese (see loraxbench.py): the script drops the same
consonants whatever the language. Converted text is not text written by
hand: a person spells, shapes and spaces it in ways these rules do not, so
the scores show what the rules lose, not how well handwritten script is
read.

For every sentence the 250 Indonesian sentences are ranked by cosine
similarity, with vectors centred by language as the engine ships, and the
score is how often the right one comes first (top 1), with a percentile
bootstrap interval over the sentences. Each sentence is compared in four
forms, each centred as a language of its own:

``latin``
    The LoraxBench sentence as its translator wrote it.
``read``
    Written in script with a space between words, then read back.
``read_unspaced``
    Written in script without spaces, as these scripts are often written by
    hand, then read back. The words run together in the reading.
``unread``
    The script itself, as the model saw it before the engine could read these
    scripts: every word one unknown token.

``words_read_back`` is the share of the words of the Latin sentences that
come back exactly (ignoring capitals) when read from the spaced script.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any

import numpy as np
from benang_merah import aksara as rules
from benang_merah.embed import Embedder
from benang_merah.grouping import centre_by_language
from benang_merah.matching import matching_text

from benang_merah_eval import loraxbench
from benang_merah_eval.metrics import bootstrap_counts, bootstrap_interval, retrieval_ranks
from benang_merah_eval.nusax import PIVOT

# LoraxBench variety and the script it is written in, in the order shown.
IN_SCRIPT: dict[str, str] = {
    "ban": "bali",
    "jv-x-krama": "jawa",
    "jv-x-ngoko": "jawa",
    "bug": "lontara",
    "mak": "makasar",
}
FORMS = ("latin", "read", "read_unspaced", "unread")
RESAMPLES = loraxbench.RESAMPLES
CONFIDENCE = loraxbench.CONFIDENCE
_WORDS = re.compile(r"[^\W\d_]+")


def forms(split: loraxbench.Translation) -> dict[str, dict[str, tuple[str, ...]]]:
    """Every sentence of each variety in IN_SCRIPT, in each form, plus the script itself."""
    found: dict[str, dict[str, tuple[str, ...]]] = {}
    for lang, script in IN_SCRIPT.items():
        latin = split.texts[lang]
        written = tuple(rules.write(text, script) for text in latin)
        unspaced = tuple(rules.write(text, script, spaces=False) for text in latin)
        found[lang] = {
            "latin": latin,
            "script": written,
            "read": tuple(matching_text(text) for text in written),
            "read_unspaced": tuple(matching_text(text) for text in unspaced),
            "unread": written,
        }
    return found


def words_read_back(originals: tuple[str, ...], readings: tuple[str, ...]) -> float:
    """Share of the words of ``originals`` that come back, in order, in ``readings``."""
    total = kept = 0
    for original, reading in zip(originals, readings, strict=True):
        before = _WORDS.findall(original.lower())
        after = _WORDS.findall(reading.lower())
        total += len(before)
        matcher = SequenceMatcher(None, before, after, autojunk=False)
        kept += sum(block.size for block in matcher.get_matching_blocks())
    return kept / total if total else 1.0


def _encode(embedder: Embedder, texts: list[str], memo: dict[str, np.ndarray]) -> np.ndarray:
    missing = list(dict.fromkeys(text for text in texts if text not in memo))
    if missing:
        for text, vector in zip(missing, embedder.encode(missing), strict=True):
            memo[text] = vector
    return np.stack([memo[text] for text in texts]).astype(np.float64)


def run(embedder: Embedder, split: loraxbench.Translation, seed: int) -> dict[str, Any]:
    """Top 1 to Indonesian, centred, for each variety in each form, with intervals."""
    counts = bootstrap_counts(len(split), RESAMPLES, seed)
    pivot = list(split.texts[PIVOT])
    memo: dict[str, np.ndarray] = {}
    languages: dict[str, Any] = {}
    for lang, found in forms(split).items():
        texts = pivot + [text for form in FORMS for text in found[form]]
        labels = [PIVOT] * len(pivot) + [form for form in FORMS for _ in found[form]]
        vectors = centre_by_language(_encode(embedder, texts, memo), labels)
        candidates = vectors[: len(pivot)]
        scores: dict[str, Any] = {}
        for position, form in enumerate(FORMS, 1):
            queries = vectors[position * len(pivot) : (position + 1) * len(pivot)]
            top1 = (retrieval_ranks(queries, candidates) <= 1).astype(np.float64)
            scores[form] = {
                "top1": float(top1.mean()),
                "top1_interval": list(bootstrap_interval(top1, counts, CONFIDENCE)),
            }
        languages[lang] = {
            "script": IN_SCRIPT[lang],
            "to_id": scores,
            "words_read_back": words_read_back(found["latin"], found["read"]),
        }
    return {"sentences": len(split), "languages": languages}


def header(split: loraxbench.Translation, seed: int) -> dict[str, Any]:
    """The part of aksara.json that does not depend on the model."""
    data = loraxbench.header(split, seed)["data"]
    return {
        "experiment": "Script read back on LoraxBench",
        "description": (
            "LoraxBench sentences in Balinese, Javanese (Krama and Ngoko), Buginese and those "
            "labelled Makassarese, written in their scripts by rule, read back as the engine "
            "reads proposals, and matched to "
            f"the {len(split)} Indonesian sentences: the share whose own Indonesian sentence comes "
            "first (top1), centred by language, with a percentile bootstrap interval "
            f"({CONFIDENCE:.0%}) over the sentences. Converted text is not text written by hand."
        ),
        "split": "Translation, test",
        "seed": seed,
        "bootstrap": {"resamples": RESAMPLES, "confidence": CONFIDENCE},
        "data": {
            key: data[key]
            for key in ("dataset", "source", "revision", "upstream_file", "sha256", "sentences")
        },
        "method": {
            "scripts": dict(IN_SCRIPT),
            "written_by": "benang_merah.aksara.write",
            "read_by": "benang_merah.matching.matching_text",
            "forms": {
                "latin": "the sentence as its translator wrote it",
                "read": "written in script with spaces between words, then read back",
                "read_unspaced": "written in script without spaces, then read back",
                "unread": "the script itself, which the model reads as unknown tokens",
            },
        },
    }
