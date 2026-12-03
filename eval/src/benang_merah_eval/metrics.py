"""Metrics for retrieval, similarity distributions and grouping.

Adjusted Rand index and normalised mutual information follow the definitions
used by scikit-learn (adjusted_rand_score, and normalized_mutual_info_score with
the arithmetic mean), written here with numpy so the evaluation needs no extra
dependency. tests/test_metrics.py checks them against published reference values.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Hashable, Sequence
from typing import Any

import numpy as np

QUANTILES = (0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99)


def retrieval_ranks(queries: np.ndarray, candidates: np.ndarray) -> np.ndarray:
    """Rank of the aligned candidate for each query, 1 being the nearest.

    Query i is correct when candidate i is retrieved. Rows must be L2 normalised,
    so the dot product is the cosine similarity. Ties count against the query: a
    different candidate with the same similarity ranks ahead of the correct one.
    """
    if queries.shape != candidates.shape:
        raise ValueError("queries and candidates must be aligned row by row")
    sims = queries @ candidates.T
    correct = np.diag(sims)
    return np.asarray((sims >= correct[:, None]).sum(axis=1), dtype=np.int64)


def top_k(ranks: np.ndarray, k: int) -> float:
    return float(np.mean(ranks <= k))


def describe(values: np.ndarray) -> dict[str, float | int]:
    """Count, mean, standard deviation, extremes and quantiles of a set of similarities."""
    values = np.asarray(values, dtype=np.float64)
    summary: dict[str, float | int] = {
        "count": int(values.size),
        "mean": float(values.mean()),
        "std": float(values.std()),
        "min": float(values.min()),
        "max": float(values.max()),
    }
    for q, value in zip(QUANTILES, np.quantile(values, QUANTILES), strict=True):
        summary[f"p{round(q * 100):02d}"] = float(value)
    return summary


def histogram(values: np.ndarray, edges: np.ndarray) -> list[int]:
    """Counts per bin. Values outside the edges are clipped into the first or last bin."""
    clipped = np.clip(values, edges[0], edges[-1])
    counts, _ = np.histogram(clipped, bins=edges)
    return [int(c) for c in counts]


def roc_auc(positives: np.ndarray, negatives: np.ndarray) -> float:
    """Probability that a positive pair scores above a negative pair (ties count half)."""
    scores = np.concatenate([positives, negatives])
    _, inverse, counts = np.unique(scores, return_inverse=True, return_counts=True)
    ends = np.cumsum(counts)
    average_rank = (ends - counts + 1 + ends) / 2.0
    ranks = average_rank[inverse]
    n_pos, n_neg = len(positives), len(negatives)
    return float((ranks[:n_pos].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def threshold_sweep(
    positives: np.ndarray, negatives: np.ndarray, grid: np.ndarray
) -> dict[str, list[float]]:
    """Recall, false positive rate, precision and F1 when pairs at or above a threshold link."""
    pos = np.sort(positives)
    neg = np.sort(negatives)
    tp = len(pos) - np.searchsorted(pos, grid, side="left")
    fp = len(neg) - np.searchsorted(neg, grid, side="left")
    recall = tp / len(pos)
    fpr = fp / len(neg)
    linked = tp + fp
    precision = np.divide(tp, linked, out=np.ones_like(recall), where=linked > 0)
    denominator = precision + recall
    f1 = np.divide(
        2 * precision * recall, denominator, out=np.zeros_like(recall), where=denominator > 0
    )
    return {
        "threshold": [round(float(t), 4) for t in grid],
        "recall": [float(v) for v in recall],
        "false_positive_rate": [float(v) for v in fpr],
        "precision": [float(v) for v in precision],
        "f1": [float(v) for v in f1],
    }


def best_index(values: Sequence[float]) -> int:
    """Index of the largest value; on a tie the later index wins (the stricter threshold)."""
    array = np.asarray(values, dtype=np.float64)
    return int(len(array) - 1 - np.argmax(array[::-1]))


def _contingency(truth: Sequence[Hashable], predicted: Sequence[Hashable]) -> np.ndarray:
    if len(truth) != len(predicted):
        raise ValueError("truth and predicted must have the same length")
    true_index = {label: i for i, label in enumerate(dict.fromkeys(truth))}
    pred_index = {label: i for i, label in enumerate(dict.fromkeys(predicted))}
    table = np.zeros((len(true_index), len(pred_index)), dtype=np.int64)
    for t, p in zip(truth, predicted, strict=True):
        table[true_index[t], pred_index[p]] += 1
    return table


def _pairs(counts: np.ndarray) -> float:
    counts = np.asarray(counts, dtype=np.float64)
    return float((counts * (counts - 1) / 2).sum())


def adjusted_rand_index(truth: Sequence[Hashable], predicted: Sequence[Hashable]) -> float:
    table = _contingency(truth, predicted)
    n = int(table.sum())
    index = _pairs(table)
    sum_rows = _pairs(table.sum(axis=1))
    sum_cols = _pairs(table.sum(axis=0))
    total = n * (n - 1) / 2
    expected = sum_rows * sum_cols / total if total else 0.0
    maximum = (sum_rows + sum_cols) / 2
    if maximum == expected:
        return 1.0
    return float((index - expected) / (maximum - expected))


def _entropy(counts: np.ndarray) -> float:
    p = counts[counts > 0] / counts.sum()
    return float(-(p * np.log(p)).sum())


def normalised_mutual_information(
    truth: Sequence[Hashable], predicted: Sequence[Hashable]
) -> float:
    table = _contingency(truth, predicted)
    if table.shape[0] == table.shape[1] == 1:
        return 1.0
    n = table.sum()
    joint = table / n
    rows = joint.sum(axis=1, keepdims=True)
    cols = joint.sum(axis=0, keepdims=True)
    nonzero = joint > 0
    mutual = float((joint[nonzero] * np.log(joint[nonzero] / (rows @ cols)[nonzero])).sum())
    normaliser = (_entropy(table.sum(axis=1)) + _entropy(table.sum(axis=0))) / 2
    return float(max(mutual, 0.0) / max(normaliser, np.finfo(np.float64).eps))


def pair_scores(
    truth: Sequence[Hashable], predicted: Sequence[Hashable], langs: Sequence[str]
) -> dict[str, float | int | None]:
    """Pair counts for grouping, with recall restricted to pairs written in different languages.

    cross_language_pair_recall: of the pairs that share a sentence id and differ in
    language, the share placed in the same group. pair_precision: of all pairs placed
    in the same group, the share that share a sentence id.
    """
    if not len(truth) == len(predicted) == len(langs):
        raise ValueError("truth, predicted and langs must have the same length")
    by_truth = Counter(truth)
    by_truth_lang = Counter(zip(truth, langs, strict=True))
    by_pred = Counter(predicted)
    by_cell = Counter(zip(truth, predicted, strict=True))
    by_cell_lang = Counter(zip(truth, predicted, langs, strict=True))

    def pairs(counter: Counter[Any]) -> int:
        return sum(c * (c - 1) // 2 for c in counter.values())

    positives_cross = pairs(by_truth) - pairs(by_truth_lang)
    hits_cross = pairs(by_cell) - pairs(by_cell_lang)
    linked = pairs(by_pred)
    hits = pairs(by_cell)
    return {
        "cross_language_pairs": positives_cross,
        "cross_language_pairs_found": hits_cross,
        "cross_language_pair_recall": hits_cross / positives_cross if positives_cross else None,
        "pairs_linked": linked,
        "pair_precision": hits / linked if linked else None,
    }
