"""Retrieval on the translation task of LoraxBench, copied under eval/data/loraxbench.

LoraxBench (Aji and Cohn, 2025) translated 251 Indonesian sentences, premises
of IndoNLI from Wikipedia, news and web articles, into 19 local languages, with
native speakers translating and a second native speaker checking each one. It
has Sasak and, by its label, Makassarese, which NusaX does not, and the same
sentences in Balinese, Buginese, Banjar and Javanese (in two registers), so all
of them are compared on the same sentences.

For every local sentence the Indonesian sentences are ranked by cosine
similarity, and the other way round, as in retrieval.py for NusaX. Because the
set is small, every score comes with a bootstrap interval over the sentences.

The file is checked against SHA256SUMS before it is read, so a result can only
come from the exact upstream file named in eval/data/loraxbench/README.md.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq
from benang_merah.embed import Embedder

from benang_merah_eval.lexicon import words
from benang_merah_eval.metrics import bootstrap_counts, bootstrap_interval, retrieval_ranks
from benang_merah_eval.nusax import LANGUAGE_NAMES as NUSAX_NAMES
from benang_merah_eval.nusax import PIVOT, Split, recorded_checksums, verify
from benang_merah_eval.paths import LORAXBENCH_DIR
from benang_merah_eval.texts import VARIANTS, by_language

LORAXBENCH_REPOSITORY = "https://huggingface.co/datasets/google/LoraxBench"
LORAXBENCH_REVISION = "1ebe2dac146872e4fbad982f9d0102f140b7e3ff"
LORAXBENCH_FILE = "translation.parquet"
LORAXBENCH_UPSTREAM_FILE = "Translation/test-00000-of-00001.parquet"
LORAXBENCH_PAPER = "https://aclanthology.org/2025.emnlp-main.881/"
LORAXBENCH_LICENCE = "CC BY 4.0"
LORAXBENCH_LICENCE_URL = "https://creativecommons.org/licenses/by/4.0/"
LORAXBENCH_CITATION = (
    "Aji, A. F. and Cohn, T. (2025). LoraxBench: A Multitask, Multilingual Benchmark Suite "
    "for 20 Indonesian Languages. Proceedings of EMNLP 2025, pages 17421 to 17446."
)
INDONLI_CITATION = (
    "Mahendra, R., Aji, A. F., Louvan, S., Rahman, F. and Vania, C. (2021). IndoNLI: A Natural "
    "Language Inference Dataset for Indonesian. Proceedings of EMNLP 2021, pages 10511 to 10527."
)
INDONLI_LICENCE = "CC BY-SA 4.0"
COLUMNS = ("Premise ID", "source_lang", "target_lang", "source", "target")

# LoraxBench source_lang to the key used here, in the order results are shown.
# LoraxBench marks the Javanese registers FORMAL and INFORMAL; they are Krama
# and Ngoko. Each register is a language of its own here, centred on its own.
VARIETIES: dict[str, str] = {
    "mak": "mak",
    "sas": "sas",
    "ban": "ban",
    "bug": "bug",
    "bjn": "bjn",
    "jv_FORMAL": "jv-x-krama",
    "jv_INFORMAL": "jv-x-ngoko",
}
LOCAL: tuple[str, ...] = tuple(VARIETIES.values())
LANGUAGES: tuple[str, ...] = (PIVOT, *LOCAL)
# The NusaX language each variety is also measured in, if any.
IN_NUSAX: dict[str, str] = {
    "ban": "ban",
    "bug": "bug",
    "bjn": "bjn",
    "jv-x-krama": "jv",
    "jv-x-ngoko": "jv",
}

# Names for people: Indonesian first, then English.
LANGUAGE_NAMES: dict[str, dict[str, str]] = {
    PIVOT: NUSAX_NAMES[PIVOT],
    "mak": {"id": "Bahasa Makassar", "en": "Makassarese"},
    "sas": {"id": "Bahasa Sasak", "en": "Sasak"},
    "ban": NUSAX_NAMES["ban"],
    "bug": NUSAX_NAMES["bug"],
    "bjn": NUSAX_NAMES["bjn"],
    "jv-x-krama": {"id": "Bahasa Jawa krama", "en": "Javanese, Krama"},
    "jv-x-ngoko": {"id": "Bahasa Jawa ngoko", "en": "Javanese, Ngoko"},
}

# Function words in which Makassarese and Buginese, two related languages of
# South Sulawesi, differ, from the Swadesh lists on Wiktionary ("Appendix:Makasar
# Swadesh list" and "Appendix:Buginese Swadesh list"): and or with, in, one, not,
# all, many, if, this, that. Words that are also common Indonesian words are left out.
FUNCTION_WORDS: dict[str, frozenset[str]] = {
    "mak": frozenset(
        {"siagang", "lalang", "se're", "tena", "teai", "ngaseng", "jai", "punna", "anne", "anjo"}
    ),
    "bug": frozenset({"sibawa", "nennia", "laleng", "seddi", "tennia", "maneng", "maega", "iaro"}),
}

# Right single quotation mark and modifier letter apostrophe, written as plain apostrophes.
APOSTROPHES = str.maketrans({chr(0x2019): "'", chr(0x02BC): "'"})

RESAMPLES = 10_000
CONFIDENCE = 0.95
METRICS = ("top1", "top5", "mrr")
DIRECTIONS = ("to_id", "from_id", "mean")


@dataclass(frozen=True)
class Translation(Split):
    """Indonesian and the chosen varieties of LoraxBench, aligned by premise id."""

    rows_per_variety: int = 0
    left_out: tuple[tuple[str, str], ...] = ()
    """Premises left out, each with the earlier premise whose Indonesian sentence it repeats."""

    @property
    def languages(self) -> tuple[str, ...]:
        return tuple(self.texts)


def load(data_dir: Path = LORAXBENCH_DIR) -> Translation:
    """Load the varieties in VARIETIES, with surrounding whitespace removed from each sentence.

    Every row must translate into Indonesian, every premise must have one
    Indonesian sentence, and every variety must have every premise once. A
    premise whose Indonesian sentence repeats an earlier one is left out, so
    each Indonesian sentence is a single candidate.
    """
    path = data_dir / LORAXBENCH_FILE
    verify(path, data_dir)
    table = pq.read_table(path).to_pydict()
    if tuple(table) != COLUMNS:
        raise ValueError(f"{path.name}: expected columns {COLUMNS}, found {tuple(table)}")
    indonesian: dict[int, str] = {}
    local: dict[str, dict[int, str]] = {key: {} for key in LOCAL}
    for premise, source_lang, target_lang, source, target in zip(
        *(table[column] for column in COLUMNS), strict=True
    ):
        if target_lang != PIVOT:
            raise ValueError(f"{path.name}: premise {premise} translates into {target_lang!r}")
        if indonesian.setdefault(premise, target.strip()) != target.strip():
            raise ValueError(f"{path.name}: premise {premise} has two Indonesian sentences")
        key = VARIETIES.get(source_lang)
        if key is None:
            continue
        if premise in local[key]:
            raise ValueError(f"{path.name}: premise {premise} appears twice in {source_lang}")
        local[key][premise] = source.strip()
    premises = sorted(indonesian)
    for key, rows in local.items():
        if sorted(rows) != premises:
            raise ValueError(f"{path.name}: {key} does not have every premise once")
    first: dict[str, int] = {}
    kept: list[int] = []
    left_out: list[tuple[str, str]] = []
    for premise in premises:
        earlier = first.setdefault(indonesian[premise], premise)
        if earlier == premise:
            kept.append(premise)
        else:
            left_out.append((str(premise), str(earlier)))
    texts = {PIVOT: tuple(indonesian[premise] for premise in kept)}
    texts.update({key: tuple(local[key][premise] for premise in kept) for key in LOCAL})
    return Translation(
        name="loraxbench",
        ids=tuple(str(premise) for premise in kept),
        texts=texts,
        rows_per_variety=len(premises),
        left_out=tuple(left_out),
    )


def function_words(text: str) -> set[str]:
    """Lower case words without accents, with typographic apostrophes made plain."""
    plain = unicodedata.normalize("NFKD", text.translate(APOSTROPHES))
    return set(words("".join(ch for ch in plain if not unicodedata.combining(ch))))


def checks(split: Translation) -> dict[str, Any]:
    """What can be checked about the data without a speaker.

    ``same_as_indonesian``: sentences written exactly as their Indonesian one.
    ``identical``: pairs of varieties with the same text for one sentence.
    ``function_words``: for every variety, the sentences with at least one
    Makassarese and with at least one Buginese word of FUNCTION_WORDS. A
    variety labelled Makassarese or Buginese ``matches_label`` when more of its
    sentences use that language's words than the other's.
    """
    same = {
        lang: sum(a == b for a, b in zip(split.texts[lang], split.texts[PIVOT], strict=True))
        for lang in LOCAL
    }
    identical = []
    for a, b in combinations(LOCAL, 2):
        count = sum(x == y for x, y in zip(split.texts[a], split.texts[b], strict=True))
        if count:
            identical.append({"languages": [a, b], "sentences": count})
    found: dict[str, dict[str, Any]] = {}
    for lang in LOCAL:
        found_words = [function_words(text) for text in split.texts[lang]]
        counts = {
            listed: sum(bool(seen & FUNCTION_WORDS[listed]) for seen in found_words)
            for listed in FUNCTION_WORDS
        }
        other = [listed for listed in FUNCTION_WORDS if listed != lang]
        matches = counts[lang] > max(counts[o] for o in other) if lang in FUNCTION_WORDS else None
        found[lang] = {"sentences_with": counts, "matches_label": matches}
    return {"same_as_indonesian": same, "identical": identical, "function_words": found}


def _per_sentence(ranks: np.ndarray) -> dict[str, np.ndarray]:
    return {
        "top1": (ranks <= 1).astype(np.float64),
        "top5": (ranks <= 5).astype(np.float64),
        "mrr": 1.0 / ranks,
    }


def _scores(values: Mapping[str, np.ndarray], counts: np.ndarray) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for metric in METRICS:
        found[metric] = float(values[metric].mean())
        found[f"{metric}_interval"] = list(bootstrap_interval(values[metric], counts, CONFIDENCE))
    return found


def evaluate(vectors: Mapping[str, np.ndarray], counts: np.ndarray) -> dict[str, Any]:
    """Both directions between each variety and Indonesian, and their mean, sentence by sentence."""
    pivot = vectors[PIVOT]
    languages: dict[str, dict[str, Any]] = {}
    for lang in LOCAL:
        ways = {
            "to_id": _per_sentence(retrieval_ranks(vectors[lang], pivot)),
            "from_id": _per_sentence(retrieval_ranks(pivot, vectors[lang])),
        }
        ways["mean"] = {m: (ways["to_id"][m] + ways["from_id"][m]) / 2 for m in METRICS}
        languages[lang] = {way: _scores(ways[way], counts) for way in DIRECTIONS}
    return {"languages": languages}


def run(embedder: Embedder, split: Translation, seed: int) -> dict[str, Any]:
    """Retrieval with raw and centred vectors, every score with its bootstrap interval.

    Every resample draws the same sentences for every variety, direction and
    vector variant, so intervals can be compared side by side.
    """
    counts = bootstrap_counts(len(split), RESAMPLES, seed)
    result: dict[str, Any] = {"sentences": len(split)}
    for variant in VARIANTS:
        result[variant] = evaluate(by_language(embedder, split, LANGUAGES, variant), counts)
    return result


def header(split: Translation, seed: int, data_dir: Path = LORAXBENCH_DIR) -> dict[str, Any]:
    """The part of loraxbench.json that does not depend on the model."""
    return {
        "experiment": "LoraxBench translation retrieval",
        "description": (
            "For each local language and Indonesian, the share of sentences whose translation "
            f"is the nearest (top1) or among the five nearest (top5) of the {len(split)} "
            "LoraxBench translation sentences, in both directions, with the mean reciprocal "
            "rank, raw and centred by language. Each score has a percentile bootstrap "
            f"interval ({CONFIDENCE:.0%}) over the sentences."
        ),
        "split": "Translation, test",
        "seed": seed,
        "bootstrap": {"resamples": RESAMPLES, "confidence": CONFIDENCE},
        "data": {
            "dataset": "LoraxBench (translation task)",
            "source": LORAXBENCH_REPOSITORY,
            "revision": LORAXBENCH_REVISION,
            "upstream_file": LORAXBENCH_UPSTREAM_FILE,
            "sha256": recorded_checksums(data_dir),
            "varieties": {key: source for source, key in VARIETIES.items()},
            "rows_per_variety": split.rows_per_variety,
            "sentences": len(split),
            "left_out": [
                {"premise": premise, "same_indonesian_as": earlier}
                for premise, earlier in split.left_out
            ],
            "checks": checks(split),
        },
    }


def attribution() -> dict[str, str]:
    """Attribution fields for any result derived from LoraxBench."""
    return {
        "dataset": "LoraxBench (translation task)",
        "citation": LORAXBENCH_CITATION,
        "paper": LORAXBENCH_PAPER,
        "source": LORAXBENCH_REPOSITORY,
        "revision": LORAXBENCH_REVISION,
        "licence": LORAXBENCH_LICENCE,
        "licence_url": LORAXBENCH_LICENCE_URL,
        "indonesian_sentences": f"IndoNLI premises, {INDONLI_LICENCE}: {INDONLI_CITATION}",
    }
