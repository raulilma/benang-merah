"""The grouping methods step, offline: toy vectors, and the engine's hash backend."""

from __future__ import annotations

import numpy as np
import pytest
from benang_merah import grouping, pipeline
from benang_merah.embed import Embedder

from benang_merah_eval import engine, methods
from benang_merah_eval.grouping import partition
from benang_merah_eval.nusax import SETTINGS, load_split
from benang_merah_eval.threshold import GRID


@pytest.fixture(scope="module")
def hashing() -> Embedder:
    return engine.load("hash")


def toy(seed: int = 7, groups: int = 4, size: int = 6, alone: int = 2) -> methods.Proposals:
    """Tight groups, each half alike to every other, loners unlike anyone, one unscored."""
    rng = np.random.default_rng(seed)
    dim = 1 + groups + alone
    axes = np.eye(dim)
    rows, answers = [], []
    for g in range(groups):
        for _ in range(size):
            rows.append((axes[0] + axes[1 + g]) / np.sqrt(2) + rng.normal(0, 0.02, dim))
            answers.append(f"idea-{g}")
    for a in range(alone):
        rows.append(axes[1 + groups + a] + rng.normal(0, 0.02, dim))
        answers.append(f"alone-{a}")
    vectors = np.asarray(rows)
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    found: list[str | None] = list(answers)
    found[0] = None
    return methods.Proposals(vectors.astype(np.float32), tuple(found))


def test_noise_becomes_unique_voices_with_labels_of_their_own() -> None:
    labels = methods.unique_voices(np.array([-1, 0, 0, -1, 1, 1]))
    assert labels.tolist()[1:3] == [0, 0] and labels.tolist()[4:] == [1, 1]
    assert labels[0] != labels[3] and {labels[0], labels[3]}.isdisjoint({0, 1})
    assert methods.counts(labels) == {"groups": 2, "unique": 2}
    assert methods.unique_voices(np.array([-1, -1])).tolist() == [0, 1]


def test_the_sweep_puts_the_defaults_first_on_a_tie() -> None:
    assert len(methods.SWEEP) == len(set(methods.SWEEP)) == 7 * 8 * 2
    assert methods.SWEEP[0] == methods.Setting(2, 1, "eom")
    assert methods.DEFAULTS in methods.SWEEP and methods.DEFAULTS.selection == "eom"
    assert methods.setting_of(methods.DEFAULTS.describe()) == methods.DEFAULTS


def test_hdbscan_finds_clear_groups_and_leaves_loners_alone() -> None:
    proposals = toy()
    distances = methods.distances_of(proposals.vectors)
    labels = methods.Setting(3, 2).labels(distances)
    assert methods.counts(labels) == {"groups": 4, "unique": 2}
    assert proposals.ari(labels) == pytest.approx(1.0)
    # Too few points for the setting: everyone is a unique voice.
    small = methods.Setting(5, 5).labels(distances[:4, :4])
    assert methods.counts(small) == {"groups": 0, "unique": 4}


def test_hdbscan_by_silhouette_keeps_the_setting_it_reports() -> None:
    proposals = toy()
    distances = methods.distances_of(proposals.vectors)
    labels, used = methods.hdbscan_by_silhouette(proposals.vectors, distances)
    setting = methods.setting_of(used)
    assert setting in methods.SWEEP
    assert np.array_equal(labels, setting.labels(distances))
    assert used["silhouette"] == pytest.approx(grouping.silhouette(distances, labels))
    assert proposals.ari(labels) == pytest.approx(1.0)


def test_best_k_takes_the_highest_score_and_the_smaller_k_on_a_tie() -> None:
    tried: list[int] = []

    def peak(k: int) -> float:
        tried.append(k)
        return -abs(k - 17)

    assert methods.best_k(peak, 60) == 17
    assert len(tried) == len(set(tried)) and all(2 <= k <= 59 for k in tried)
    assert methods.best_k(lambda k: 1.0, 60) == 2
    assert methods.best_k(lambda k: 1.0, 2) == 1


def test_kmeans_by_silhouette_finds_the_clear_groups() -> None:
    proposals = toy(alone=0)
    distances = methods.distances_of(proposals.vectors)
    labels, used = methods.kmeans_by_silhouette(3)(proposals.vectors, distances)
    assert used["k"] == 4
    assert proposals.ari(labels) == pytest.approx(1.0)
    again, _ = methods.kmeans_with(4, 3)(proposals.vectors, distances)
    assert np.array_equal(labels, again)
    assert methods.kmeans_labels(proposals.vectors[:3], 5, 3).tolist() == [0, 1, 2]


def test_proposals_score_answered_rows_only_and_keep_answers_in_a_subset() -> None:
    proposals = methods.Proposals(np.eye(4, dtype=np.float32), ("a", "a", "b", None))
    assert proposals.ari(np.array([1, 1, 2, 2])) == pytest.approx(1.0)
    assert proposals.ari(np.array([1, 2, 3, 3])) < 1.0
    kept = proposals.subset(np.array([1, 3]))
    assert kept.answers == ("a", None) and kept.vectors.shape == (2, 4)
    with pytest.raises(ValueError):
        methods.Proposals(np.eye(2, dtype=np.float32), ("a",))


def test_left_out_runs_keep_nine_tenths_in_order_and_repeat_with_the_seed() -> None:
    first = methods.left_out_rows(67, 5, np.random.default_rng(1))
    again = methods.left_out_rows(67, 5, np.random.default_rng(1))
    assert all(np.array_equal(a, b) for a, b in zip(first, again, strict=True))
    for rows in first:
        assert len(rows) == 60 and len(set(rows.tolist())) == 60
        assert rows.tolist() == sorted(rows.tolist()) and rows.max() < 67
    assert not all(np.array_equal(first[0], rows) for rows in first[1:])


def test_evaluate_compares_every_method_on_the_same_runs() -> None:
    sets = [toy(seed) for seed in (1, 2)]
    found = methods.evaluate(sets, 0.5, methods.Setting(3, 2), runs=3, seed=5, floor=0.3)
    sweeps = found["sweeps"]
    assert sweeps["engine"]["threshold"] == [float(t) for t in GRID]
    assert sweeps["engine"]["best"] in sweeps["engine"]["threshold"]
    assert len(sweeps["hdbscan"]["settings"]) == len(methods.SWEEP)
    assert sweeps["kmeans"]["best"] in sweeps["kmeans"]["k"]
    shown = found["methods"]
    assert list(shown) == [
        "engine",
        "engine_translation_threshold",
        "engine_best",
        "hdbscan_defaults",
        "hdbscan_silhouette",
        "hdbscan_validation",
        "hdbscan_best",
        "kmeans_silhouette",
        "kmeans_best",
    ]
    for name, entry in shown.items():
        assert entry["method"] in {"engine", "hdbscan", "kmeans"}
        assert len(entry["runs"]) == 2
        assert entry["ari_min"] <= entry["ari"] <= entry["ari_max"]
        assert entry["groups"] + entry["unique"] <= len(sets[0].vectors)
        left_out = entry["left_out"]
        assert -1.0 <= left_out["stability_p05"] <= left_out["stability"] <= 1.0
        assert left_out["above_engine"] + left_out["below_engine"] <= 1.0
        if name == "engine":
            assert left_out["above_engine"] == left_out["below_engine"] == 0.0
    assert shown["engine_translation_threshold"]["runs"][0]["threshold"] == 0.5
    assert shown["hdbscan_validation"]["runs"][0]["min_cluster_size"] == 3
    # Clear groups: the engine as it ships finds them, and leaving people out changes nothing.
    assert shown["engine"]["ari"] == pytest.approx(1.0)
    assert shown["engine"]["left_out"]["stability"] == pytest.approx(1.0)


def test_the_engine_as_shipped_never_groups_below_its_floor() -> None:
    # Unrelated vectors: from the data alone the search settles low.
    rng = np.random.default_rng(3)
    vectors = rng.normal(size=(30, 8))
    vectors = (vectors / np.linalg.norm(vectors, axis=1, keepdims=True)).astype(np.float32)
    distances = methods.distances_of(vectors)
    _, free = methods.engine_auto(None)(vectors, distances)
    labels, floored = methods.engine_auto(0.7)(vectors, distances)
    assert free["threshold"] < 0.7 <= floored["threshold"]
    similarity = vectors @ vectors.T
    for label in np.unique(labels):
        members = np.flatnonzero(labels == label)
        if len(members) > 1:
            pairs = similarity[np.ix_(members, members)][np.triu_indices(len(members), 1)]
            assert pairs.mean() >= 0.7 - 1e-6


def test_nusax_sets_are_the_samples_of_experiment_c(hashing: Embedder) -> None:
    test = load_split("test")
    samples = partition(len(test), 4)[:2]
    found = methods.nusax_sets(hashing, test, samples)
    langs = SETTINGS[methods.SETTING]
    assert [len(s.vectors) for s in found] == [80 * len(langs)] * 2
    assert found[0].answers[: len(langs)] == (test.ids[samples[0][0]],) * len(langs)
    assert np.allclose(np.linalg.norm(found[0].vectors, axis=1), 1.0, atol=1e-5)


def test_the_validation_setting_has_the_best_ari_on_the_validation_split(
    hashing: Embedder,
) -> None:
    found = methods.validation_setting(hashing, load_split("valid"))
    assert found["texts"] == 100 * len(SETTINGS[methods.SETTING])
    assert len(found["ari"]) == len(methods.SWEEP)
    chosen = methods.SWEEP.index(methods.setting_of(found["setting"]))
    assert chosen == int(np.argmax(found["ari"]))


def test_the_synthetic_set_holds_the_vectors_the_engine_groups(hashing: Embedder) -> None:
    proposals, about = methods.synthetic_set(hashing)
    assert about == {
        "responses": 72,
        "grouped_by_the_engine": 67,
        "left_out": 3,
        "scored": 63,
        "ideas": 14,
        "floor": hashing.spec.group_floor,
    }
    assert len(proposals.vectors) == len(proposals.answers) == 67
    # The engine's own grouping step is back in place afterwards.
    assert pipeline.response_vectors is grouping.response_vectors  # type: ignore[attr-defined]


def test_recording_puts_the_engine_back_even_when_the_pipeline_fails() -> None:
    with pytest.raises(RuntimeError), methods.recorded_vectors():
        raise RuntimeError("stop")
    assert pipeline.response_vectors is grouping.response_vectors  # type: ignore[attr-defined]
