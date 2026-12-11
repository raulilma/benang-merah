from __future__ import annotations

import numpy as np
import pytest

from benang_merah_eval.metrics import (
    adjusted_rand_index,
    best_index,
    bootstrap_counts,
    bootstrap_interval,
    describe,
    histogram,
    normalised_mutual_information,
    pair_scores,
    per_query,
    retrieval_ranks,
    roc_auc,
    top_k,
)


def unit_rows(matrix: np.ndarray) -> np.ndarray:
    return matrix / np.linalg.norm(matrix, axis=1, keepdims=True)


def test_retrieval_ranks_find_the_aligned_row() -> None:
    candidates = unit_rows(np.eye(3, dtype=np.float32))
    queries = unit_rows(np.array([[1, 0.1, 0], [0, 0.3, 1], [0, 0.2, 1]], dtype=np.float32))
    ranks = retrieval_ranks(queries, candidates)
    assert ranks.tolist() == [1, 2, 1]
    assert top_k(ranks, 1) == pytest.approx(2 / 3)
    assert top_k(ranks, 5) == 1.0


def test_retrieval_ties_count_against_the_query() -> None:
    candidates = unit_rows(np.array([[1, 0], [1, 0]], dtype=np.float32))
    queries = unit_rows(np.array([[1, 0], [1, 0]], dtype=np.float32))
    assert retrieval_ranks(queries, candidates).tolist() == [2, 2]


def test_per_query_values_average_to_the_retrieval_scores() -> None:
    ranks = np.array([1, 3, 7, 1, 2])
    found = per_query(ranks)
    assert found["top1"].tolist() == [1.0, 0.0, 0.0, 1.0, 0.0]
    assert found["top1"].mean() == top_k(ranks, 1)
    assert found["top5"].mean() == top_k(ranks, 5)
    assert found["mrr"].mean() == pytest.approx(np.mean(1.0 / ranks))


def test_bootstrap_counts_draw_every_item_set_once_per_resample() -> None:
    counts = bootstrap_counts(7, 500, seed=3)
    assert counts.shape == (500, 7)
    assert (counts.sum(axis=1) == 7).all()
    np.testing.assert_array_equal(counts, bootstrap_counts(7, 500, seed=3))
    assert not np.array_equal(counts, bootstrap_counts(7, 500, seed=4))
    # Each item is drawn n / n = 1 time per resample on average.
    assert counts.mean() == pytest.approx(1.0)


def test_bootstrap_interval_brackets_the_mean() -> None:
    values = np.array([1.0] * 180 + [0.0] * 70)
    counts = bootstrap_counts(values.size, 2000, seed=20261203)
    low, high = bootstrap_interval(values, counts)
    assert low < values.mean() < high
    # Close to the normal approximation for a proportion of 0.72 out of 250.
    half = 1.96 * np.sqrt(0.72 * 0.28 / 250)
    assert low == pytest.approx(0.72 - half, abs=0.01)
    assert high == pytest.approx(0.72 + half, abs=0.01)
    assert bootstrap_interval(np.ones(250), counts) == (1.0, 1.0)
    with pytest.raises(ValueError):
        bootstrap_interval(np.ones(10), counts)


def test_adjusted_rand_index_reference_values() -> None:
    assert adjusted_rand_index([0, 0, 1, 1], [0, 0, 1, 1]) == pytest.approx(1.0)
    assert adjusted_rand_index([0, 0, 1, 1], [1, 1, 0, 0]) == pytest.approx(1.0)
    assert adjusted_rand_index([0, 0, 1, 2], [0, 0, 1, 1]) == pytest.approx(4 / 7)
    assert adjusted_rand_index([0, 0, 0, 0], [0, 1, 2, 3]) == pytest.approx(0.0)
    assert adjusted_rand_index([0, 0, 1, 1], [0, 1, 0, 1]) == pytest.approx(-0.5)


def test_normalised_mutual_information_reference_values() -> None:
    assert normalised_mutual_information([0, 0, 1, 1], [1, 1, 0, 0]) == pytest.approx(1.0)
    assert normalised_mutual_information([0, 0, 0, 0], [0, 1, 2, 3]) == pytest.approx(0.0)
    # MI is ln 2, the entropies are 1.5 ln 2 and ln 2, so NMI is 1 / 1.25.
    assert normalised_mutual_information([0, 0, 1, 2], [0, 0, 1, 1]) == pytest.approx(0.8)


def test_clustering_scores_match_scikit_learn_when_installed() -> None:
    metrics = pytest.importorskip("sklearn.metrics")
    rng = np.random.default_rng(7)
    for _ in range(20):
        truth = rng.integers(0, 8, size=60).tolist()
        predicted = rng.integers(0, 12, size=60).tolist()
        assert adjusted_rand_index(truth, predicted) == pytest.approx(
            metrics.adjusted_rand_score(truth, predicted)
        )
        assert normalised_mutual_information(truth, predicted) == pytest.approx(
            metrics.normalized_mutual_info_score(truth, predicted)
        )


def test_pair_scores_count_cross_language_pairs() -> None:
    scores = pair_scores(
        truth=["a", "a", "b", "b"],
        predicted=["x", "x", "y", "z"],
        langs=["id", "ban", "id", "ban"],
    )
    assert scores["cross_language_pairs"] == 2
    assert scores["cross_language_pairs_found"] == 1
    assert scores["cross_language_pair_recall"] == pytest.approx(0.5)
    assert scores["pairs_linked"] == 1
    assert scores["pair_precision"] == pytest.approx(1.0)


def test_pair_scores_ignore_same_language_pairs_for_recall() -> None:
    scores = pair_scores(truth=["a", "a", "a"], predicted=["x", "x", "y"], langs=["id", "id", "jv"])
    assert scores["cross_language_pairs"] == 2
    assert scores["cross_language_pairs_found"] == 0
    assert scores["pair_precision"] == pytest.approx(1.0)


def test_nothing_linked_has_no_precision() -> None:
    scores = pair_scores(truth=["a", "a"], predicted=["x", "y"], langs=["id", "jv"])
    assert scores["pair_precision"] is None
    assert scores["cross_language_pair_recall"] == 0.0


def test_roc_auc() -> None:
    assert roc_auc(np.array([0.9, 0.8]), np.array([0.1, 0.2])) == pytest.approx(1.0)
    assert roc_auc(np.array([0.5]), np.array([0.5])) == pytest.approx(0.5)
    assert roc_auc(np.array([0.9, 0.3]), np.array([0.5, 0.1])) == pytest.approx(0.75)


def test_best_index_prefers_the_later_of_equal_values() -> None:
    assert best_index([0.1, 0.5, 0.5, 0.2]) == 2
    assert best_index([0.9, 0.5]) == 0


def test_describe_and_histogram() -> None:
    values = np.linspace(0.0, 1.0, 101)
    summary = describe(values)
    assert summary["count"] == 101
    assert summary["p50"] == pytest.approx(0.5)
    assert summary["p01"] == pytest.approx(0.01)
    counts = histogram(np.array([-0.5, 0.05, 0.5, 2.0]), np.array([0.0, 0.1, 1.0]))
    assert counts == [2, 2]
