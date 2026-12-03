"""Experiment b: how to set the grouping threshold for each model.

Runs on the validation split only, so the threshold is never tuned on the test
sentences that the other experiments report.

Every pair of texts in a setting is one of three kinds:

* parallel: the same sentence id in two languages (the same idea, translated);
* other, cross-language: different ids in different languages;
* other, same language: different ids in the same language.

The third kind matters for grouping across languages: if two unrelated
sentences in the same language look more alike than a sentence and its
translation, groups form by language instead of by idea.

Linking every pair at or above a threshold, the recommended threshold is the
one with the best F1 for finding parallel pairs on the focus setting
(Indonesian with Balinese, Banjar, Buginese, Javanese and Madurese). Only
about 1 pair in 120 is parallel there, so F1 rewards a threshold that keeps
false links rare: a missed link leaves an answer listed as a unique voice,
while a false link hides it inside someone else's group.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from benang_merah_eval.metrics import best_index, describe, histogram, roc_auc, threshold_sweep
from benang_merah_eval.nusax import PIVOT, SETTINGS

GRID = np.round(np.arange(0.0, 1.0 + 1e-9, 0.005), 3)
EDGES = np.round(np.arange(0.0, 1.0 + 1e-9, 0.02), 2)


def pair_similarities(
    vectors: Mapping[str, np.ndarray], langs: Sequence[str]
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Similarity of every unordered pair of texts, with the sentence and language of both ends."""
    matrix = np.concatenate([vectors[lang] for lang in langs])
    n = vectors[langs[0]].shape[0]
    sentence = np.tile(np.arange(n), len(langs))
    language = np.repeat(np.arange(len(langs)), n)
    left, right = np.triu_indices(matrix.shape[0], k=1)
    sims = (matrix @ matrix.T)[left, right]
    return sims, sentence[left], sentence[right], language[left], language[right]


def calibrate(vectors: Mapping[str, np.ndarray], langs: Sequence[str]) -> dict[str, Any]:
    sims, s_left, s_right, l_left, l_right = pair_similarities(vectors, langs)
    same_sentence = s_left == s_right
    same_language = l_left == l_right
    parallel = sims[same_sentence]
    other = sims[~same_sentence]
    other_cross = sims[~same_sentence & ~same_language]
    other_same = sims[~same_sentence & same_language]

    pair_sweep = threshold_sweep(parallel, other, GRID)
    best = best_index(pair_sweep["f1"])
    threshold = float(GRID[best])

    pivot = langs.index(PIVOT) if PIVOT in langs else None
    with_pivot: dict[str, dict[str, float]] = {}
    if pivot is not None:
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
                "linked_at_pair_f1_threshold": float(np.mean(values >= threshold)),
            }

    return {
        "languages": list(langs),
        "sentences": int(vectors[langs[0]].shape[0]),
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
        "pair_f1": {
            "threshold": threshold,
            "f1": pair_sweep["f1"][best],
            "precision": pair_sweep["precision"][best],
            "recall": pair_sweep["recall"][best],
            "false_positive_rate": pair_sweep["false_positive_rate"][best],
            "other_same_language_above": float(np.mean(other_same >= threshold)),
            "other_cross_language_above": float(np.mean(other_cross >= threshold)),
        },
        "parallel_with_id": with_pivot,
        "sweep": pair_sweep,
    }


def run(vectors: Mapping[str, np.ndarray]) -> dict[str, Any]:
    pairs = {name: calibrate(vectors, langs) for name, langs in SETTINGS.items()}
    focus = pairs["focus"]["pair_f1"]
    return {
        "pairs": pairs,
        "recommended": {
            "threshold": focus["threshold"],
            "rule": "best F1 for linking parallel pairs on the validation split, focus setting; "
            "on a tie the stricter threshold",
            "setting": "focus",
            **{k: v for k, v in focus.items() if k != "threshold"},
        },
    }
