"""Experiment b: the translation threshold of each model.

Runs on the validation split only, so the threshold is never tuned on the test
sentences that the other experiments report. Everything is done twice: with
raw vectors, and with vectors centred by language as the engine ships them.

Pairs. Every pair of texts is one of three kinds:

* parallel: the same sentence id in two languages (the same idea, translated);
* other, cross-language: different ids in different languages;
* other, same language: different ids in the same language.

The third kind matters for grouping across languages: if two unrelated
sentences in the same language look more alike than a sentence and its
translation, groups form by language instead of by idea. The area under the
ROC curve says how well a model's similarity separates parallel pairs from
the others, whatever the threshold.

Grouping. Each text is a response of its own, and the engine groups them
(average linkage) at every threshold from 0.00 to 0.99 in steps of 0.01. The
translation threshold is the one with the best adjusted Rand index against
the sentence ids on the focus setting (Indonesian with Balinese, Banjar,
Buginese, Javanese and Madurese); on a tie the stricter one, because a wrong
merge hides what someone said while a wrong split only leaves a curator one
more merge to make.

It is the threshold that best puts translations of one sentence together. A
translation keeps the content of its sentence, while proposals that share an
idea usually say it in other words and are less alike, so for grouping by
idea this is a ceiling, not a starting point: the engine's registry holds no
threshold, and the synthetic step shows what starting from this one would do.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
from benang_merah.embed import Embedder

from benang_merah_eval import engine
from benang_merah_eval.grouping import score
from benang_merah_eval.metrics import best_index, describe, histogram, roc_auc
from benang_merah_eval.nusax import PIVOT, SETTINGS, Split
from benang_merah_eval.texts import VARIANTS, Item, item_vectors, items

GRID = np.round(np.arange(0.0, 0.995, 0.01), 2)
EDGES = np.round(np.arange(-1.0, 1.0 + 1e-9, 0.02), 2)
SWEEP_KEYS = ("ari", "nmi", "cross_language_pair_recall", "pair_precision", "groups")
RULE = (
    "best adjusted Rand index of the engine's grouping on the validation split, focus "
    "setting, thresholds 0.00 to 0.99 in steps of 0.01; on a tie the stricter threshold"
)


def pair_similarities(
    vectors: Mapping[str, np.ndarray], langs: Sequence[str]
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Similarity of every unordered pair of texts, with the sentence and language of both ends."""
    matrix = np.concatenate([vectors[lang] for lang in langs]).astype(np.float64)
    n = vectors[langs[0]].shape[0]
    sentence = np.tile(np.arange(n), len(langs))
    language = np.repeat(np.arange(len(langs)), n)
    left, right = np.triu_indices(matrix.shape[0], k=1)
    sims = (matrix @ matrix.T)[left, right]
    return sims, sentence[left], sentence[right], language[left], language[right]


def pair_statistics(vectors: Mapping[str, np.ndarray], langs: Sequence[str]) -> dict[str, Any]:
    """Similarity distributions of the three kinds of pairs, and how well they separate."""
    sims, s_left, s_right, l_left, l_right = pair_similarities(vectors, langs)
    same_sentence = s_left == s_right
    same_language = l_left == l_right
    parallel = sims[same_sentence]
    other = sims[~same_sentence]
    other_cross = sims[~same_sentence & ~same_language]
    other_same = sims[~same_sentence & same_language]

    with_pivot: dict[str, dict[str, float]] = {}
    if PIVOT in langs:
        pivot = langs.index(PIVOT)
        for index, lang in enumerate(langs):
            if index == pivot:
                continue
            mask = same_sentence & (
                ((l_left == index) & (l_right == pivot)) | ((l_left == pivot) & (l_right == index))
            )
            values = sims[mask]
            with_pivot[lang] = {
                "mean": float(values.mean()),
                "p05": float(np.quantile(values, 0.05)),
                "p50": float(np.quantile(values, 0.5)),
            }
    return {
        "pairs": {
            "parallel": describe(parallel),
            "other_cross_language": describe(other_cross),
            "other_same_language": describe(other_same),
        },
        "histogram": {
            "edges": [float(e) for e in EDGES],
            "parallel": histogram(parallel, EDGES),
            "other_cross_language": histogram(other_cross, EDGES),
            "other_same_language": histogram(other_same, EDGES),
        },
        "auc": {
            "parallel_vs_other": roc_auc(parallel, other),
            "parallel_vs_other_same_language": roc_auc(parallel, other_same),
        },
        "parallel_with_id": with_pivot,
    }


def grouping_sweep(chosen: Sequence[Item], vectors: np.ndarray) -> dict[str, Any]:
    """Score the engine's grouping of ``chosen`` at every threshold of GRID."""
    runs = [score(engine.cluster(vectors, float(t), None)[0], chosen) for t in GRID]
    sweep = {key: [run[key] for run in runs] for key in SWEEP_KEYS}
    best = best_index(sweep["ari"])
    return {
        "best": {"threshold": float(GRID[best]), **runs[best]},
        "sweep": {"threshold": [float(t) for t in GRID], **sweep},
    }


def calibrate(
    embedder: Embedder, split: Split, langs: Sequence[str], variant: str
) -> dict[str, Any]:
    chosen = items(split, range(len(split)), langs)
    matrix = item_vectors(embedder, chosen, variant)
    vectors = {lang: matrix[index :: len(langs)] for index, lang in enumerate(langs)}
    pairs = pair_statistics(vectors, langs)
    grouping = grouping_sweep(chosen, matrix)
    threshold = grouping["best"]["threshold"]
    for lang, stats in pairs["parallel_with_id"].items():
        sims = np.sum(vectors[lang].astype(np.float64) * vectors[PIVOT], axis=1)
        stats["at_or_above_threshold"] = float(np.mean(sims >= threshold))
    return {
        "languages": list(langs),
        "sentences": len(split),
        **pairs,
        "grouping": grouping,
    }


def run(embedder: Embedder, split: Split) -> dict[str, Any]:
    settings = {
        name: {variant: calibrate(embedder, split, langs, variant) for variant in VARIANTS}
        for name, langs in SETTINGS.items()
    }
    focus = settings["focus"]
    return {
        "settings": settings,
        "translation_threshold": {
            **{variant: focus[variant]["grouping"]["best"]["threshold"] for variant in VARIANTS},
            "rule": RULE,
            "setting": "focus",
            "best": {variant: focus[variant]["grouping"]["best"] for variant in VARIANTS},
        },
    }
