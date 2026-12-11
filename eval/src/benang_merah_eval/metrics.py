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
# Every bootstrap interval in the evaluation, NusaX and LoraxBench alike.
RESAMPLES = 10_000
CONFIDENCE = 0.95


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


def per_query(ranks: np.ndarray) -> dict[str, np.ndarray]:
    """Top 1, top 5 and reciprocal rank of each query: each retrieval score is their mean."""
    return {
        "top1": (ranks <= 1).astype(np.float64),
        "top5": (ranks <= 5).astype(np.float64),
        "mrr": 1.0 / ranks,
    }


def bootstrap_counts(n: int, resamples: int, seed: int) -> np.ndarray:
    """How often each of ``n`` items is drawn in each resample of ``n`` draws with replacement.

    One row per resample. Drawn once from ``seed`` and shared by every score
    it is applied to, so intervals do not depend on the order they are computed in.
    """
    draws = np.random.default_rng(seed).integers(0, n, size=(resamples, n))
    offsets = draws + n * np.arange(resamples)[:, None]
    return np.bincount(offsets.ravel(), minlength=resamples * n).reshape(resamples, n)


def bootstrap_interval(
    values: np.ndarray, counts: np.ndarray, confidence: float = 0.95
) -> tuple[float, float]:
    """Percentile bootstrap interval for the mean of per-item ``values``.

    ``counts`` comes from :func:`bootstrap_counts` for the same items. The
    candidates an item was ranked against stay fixed, so the interval shows how
    much a score depends on which sentences happen to be in the set.
    """
    values = np.asarray(values, dtype=np.float64)
    if counts.shape[1] != values.size:
        raise ValueError("counts must have one column per item")
    means = counts @ values / values.size
    tail = (1.0 - confidence) / 2.0
    low, high = np.quantile(means, [tail, 1.0 - tail])
    return float(low), float(high)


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
