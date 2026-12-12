"""The rules step, offline: toy vectors, and the engine's hash backend."""

from __future__ import annotations

import math
from collections import Counter

import numpy as np
import pytest
from benang_merah import chance as engine_chance
from benang_merah import grouping, pipeline
from benang_merah.embed import Embedder
from benang_merah.models import MODELS
from benang_merah.responses import Response

from benang_merah_eval import engine, rules
from benang_merah_eval import synthetic as synthetic_step
from benang_merah_eval.metrics import adjusted_rand_index, pair_scores
from benang_merah_eval.nusax import load_split


@pytest.fixture(scope="module")
def hashing() -> Embedder:
    return engine.load("hash")


def context(embedder: Embedder, same: float = 0.02, cross: float = 0.01) -> rules.Context:
    spec = embedder.spec
    assert spec.group_floor is not None and spec.raw_group_floor is not None
    found = {
        "centred": rules.Calibration(
            {rules.SHIPPED: spec.group_floor}, same, cross, spec.group_floor
        ),
        "raw": rules.Calibration(
            {rules.SHIPPED: spec.raw_group_floor}, same, cross, spec.raw_group_floor
        ),
    }
    return rules.Context(embedder, found, seed=11)


def toy(groups: int, size: int, alone: int, seed: int = 3) -> rules.Case:
    """Tight groups of ``size`` and ``alone`` loners, in one language, centred."""
    rng = np.random.default_rng(seed)
    dim = 1 + groups + alone
    rows = []
    for g in range(groups):
        for _ in range(size):
            rows.append(np.eye(dim)[1 + g] + rng.normal(0, 0.05, dim))
    for a in range(alone):
        rows.append(np.eye(dim)[1 + groups + a] + rng.normal(0, 0.05, dim))
    vectors = np.asarray(rows)
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    responses = engine.responses((f"r{i}", "id", f"teks {i}") for i in range(len(rows)))
    return rules.Case(tuple(responses), vectors.astype(np.float32), True, (), {"centre": True})


def test_the_candidates_come_simplest_first_with_the_shipped_rule_first() -> None:
    assert rules.CANDIDATES[0] == rules.SHIPPED
    assert rules.REFERENCE not in rules.CANDIDATES
    assert tuple(rules.rules()) == rules.RULES == (*rules.CANDIDATES, rules.REFERENCE)
    assert len(set(rules.RULES)) == len(rules.RULES)


def test_pair_scores_on_the_whole_set_are_the_usual_ones() -> None:
    rng = np.random.default_rng(5)
    truth = [f"idea-{k}" for k in rng.integers(0, 5, size=40)]
    labels = rng.integers(0, 8, size=40)
    found = rules.pair_scores(truth, labels, np.ones((1, 40)))
    usual = pair_scores(truth, labels.tolist(), [str(i) for i in range(40)])
    assert found["precision"][0] == pytest.approx(usual["pair_precision"])
    assert found["recall"][0] == pytest.approx(usual["cross_language_pair_recall"])
    assert found["ari"][0] == pytest.approx(adjusted_rand_index(truth, labels.tolist()))
    precision, recall = found["precision"][0], found["recall"][0]
    assert found["f1"][0] == pytest.approx(2 * precision * recall / (precision + recall))


def test_a_resample_counts_every_pair_of_two_proposals_but_none_of_one_with_itself() -> None:
    rng = np.random.default_rng(9)
    truth = [f"idea-{k}" for k in rng.integers(0, 3, size=12)]
    labels = rng.integers(0, 4, size=12)
    counts = rng.integers(0, 3, size=(6, 12))
    found = rules.pair_scores(truth, labels, counts)
    for row, drawn in enumerate(counts):
        items = [i for i, c in enumerate(drawn) for _ in range(c)]
        pairs = [(a, b) for x, a in enumerate(items) for b in items[x + 1 :] if a != b]
        shared = sum(truth[a] == truth[b] for a, b in pairs)
        linked = sum(labels[a] == labels[b] for a, b in pairs)
        hits = sum(truth[a] == truth[b] and labels[a] == labels[b] for a, b in pairs)
        if linked:
            assert found["precision"][row] == pytest.approx(hits / linked)
        if shared:
            assert found["recall"][row] == pytest.approx(hits / shared)
        if shared + linked:
            assert found["f1"][row] == pytest.approx(2 * hits / (shared + linked))


def test_a_score_no_resample_defines_has_no_interval() -> None:
    truth = ["a", "a", "b", "c"]
    alone = rules.pair_scores(truth, np.arange(4), np.ones((3, 4)))
    assert np.isnan(alone["precision"]).all() and rules.interval(alone["precision"]) is None
    assert rules.defined(alone["precision"]) is None
    assert rules.defined(alone["recall"]) == 0.0
    assert rules.interval(alone["f1"]) == [0.0, 0.0]


def test_the_poisson_tail() -> None:
    assert rules.poisson_tail(0, 3.0) == 1.0
    assert rules.poisson_tail(1, 1.0) == pytest.approx(1 - math.exp(-1))
    assert rules.poisson_tail(3, 2.0) == pytest.approx(1 - 5 * math.exp(-2))
    assert rules.poisson_tail(2, 0.0) == 0.0
    assert rules.poisson_tail(400, 100.0) < 1e-12


def test_shuffled_words_keep_each_language_and_length_but_move_the_words() -> None:
    responses = [
        Response(id="a", wikithon="w", text={"jv": "aku ora isa turu", "id": "saya tidak bisa"}),
        Response(id="b", wikithon="w", text={"id": "guru harus mendengar siswa"}),
        Response(id="c", wikithon="w", text={"jv": "kanca kudu ngrungokake"}),
    ]
    first = rules.shuffled_words(responses, np.random.default_rng(1))
    again = rules.shuffled_words(responses, np.random.default_rng(1))
    assert first == again
    assert [r.id for r in first] == ["a", "b", "c"]
    for lang in ("id", "jv"):
        before = Counter(w for r in responses for w in r.texts.get(lang, "").split())
        after = Counter(w for r in first for w in r.texts.get(lang, "").split())
        assert before == after
    for old, new in zip(responses, first, strict=True):
        assert list(old.texts) == list(new.texts)
        assert [len(t.split()) for t in old.texts.values()] == [
            len(t.split()) for t in new.texts.values()
        ]


def test_copies_left_apart_join_the_first_group_or_form_their_own() -> None:
    labels = np.array([0, 0, 1, 2, 3, 4, 4])
    found = rules.with_copies(labels, [(2, 3), (1, 5)])
    assert found[2] == found[3] and found[2] not in {0, 4}
    assert found[1] == found[5] == 0
    assert np.array_equal(rules.with_copies(labels, []), labels)


def noise(count: int, seed: int) -> np.ndarray:
    found = np.random.default_rng(seed).normal(size=(count, 64))
    return np.asarray(found / np.linalg.norm(found, axis=1, keepdims=True))


def test_the_check_finds_groups_and_no_structure_in_noise(hashing: Embedder) -> None:
    clear = toy(groups=4, size=6, alone=2)
    assert rules.chance(clear, context(hashing))["unrelated"] is False
    # Chance as other noise reaches the floor, as different NusaX sentences do.
    other = grouping.similarity_matrix(noise(400, 1))[np.triu_indices(400, k=1)]
    rate = float(np.mean(other >= hashing.spec.group_floor))
    case = rules.Case(clear.responses[:1] * 40, noise(40, 2), True, (), {"centre": True})
    found = rules.chance(case, context(hashing, rate, rate))
    assert found["unrelated"] is True and found["pairs"] == 40 * 39 // 2
    labels, used = rules.checked(rules.at_floor(None))(case, context(hashing, rate, rate))
    assert len(set(labels.tolist())) == 40 and used["threshold"] is None
    assert rules.chance(case, context(hashing, rate / 4, rate / 4))["unrelated"] is False


def test_the_check_leaves_out_pairs_of_copies(hashing: Embedder) -> None:
    case = toy(groups=1, size=4, alone=0)
    copied = rules.Case(case.responses, case.vectors, True, ((0, 1, 2, 3),), case.options)
    found = rules.chance(copied, context(hashing))
    assert found["pairs"] == 0 and found["unrelated"] is True
    labels, _ = rules.checked(rules.at_floor(None))(copied, context(hashing))
    assert len(set(labels.tolist())) == 1


def test_the_engine_notes_the_check_measured_here(hashing: Embedder) -> None:
    """benang_merah.chance runs this check on every result, with the shares in
    the registry: pair for pair the same counts, chance and verdict."""
    shares = MODELS["e5-small"].chance_shares
    assert shares is not None
    found = context(hashing, shares.same_language, shares.cross_language)
    synthetic, _, _ = rules.synthetic_case(hashing)
    clear = toy(groups=4, size=6, alone=2)
    raw = rules.Case(clear.responses, noise(26, 5), False, ((0, 3),), {"centre": False})
    for case in (synthetic, clear, raw):
        measured = rules.chance(case, found)
        floor = hashing.spec.group_floor if case.centred else hashing.spec.raw_group_floor
        sims = grouping.similarity_matrix(case.vectors)
        noted = engine_chance.check(sims, case.langs, case.copies, floor, shares)
        assert noted == {
            "available": True,
            "pairs": measured["pairs"],
            "at_or_above_floor": measured["at_or_above_floor"],
            "by_chance": round(measured["by_chance"], 4),
            "p": round(measured["p"], 4),
            "alpha": rules.ALPHA,
            "unrelated": measured["unrelated"],
        }
    # With no pair to count, the rule groups nothing, and the note says it did not run.
    copied = rules.Case(clear.responses[:4], clear.vectors[:4], True, ((0, 1, 2, 3),), {})
    assert rules.chance(copied, found)["pairs"] == 0
    sims = grouping.similarity_matrix(copied.vectors)
    assert engine_chance.check(sims, copied.langs, copied.copies, 0.28, shares) == {
        "available": False,
        "reason": "no_pairs",
    }


def test_the_floor_rules_run_the_engines_search(hashing: Embedder) -> None:
    case = toy(groups=3, size=5, alone=3)
    found = context(hashing)
    labels, used = rules.at_floor(None)(case, found)
    expected, threshold = engine.cluster(case.vectors, "auto", floor=hashing.spec.group_floor)
    assert np.array_equal(labels, expected) and used["threshold"] == threshold
    higher = rules.Calibration(
        {**found.calibration["centred"].floors, "floor_p99_9": 0.9}, 0, 0, 0.13
    )
    stricter = rules.Context(hashing, {**found.calibration, "centred": higher}, 11)
    labels, used = rules.at_floor("floor_p99_9")(case, stricter)
    assert used["floor"] == 0.9 and used["threshold"] >= 0.9


def test_hdbscan_keeps_copies_together() -> None:
    case = toy(groups=2, size=5, alone=2)
    copied = rules.Case(case.responses, case.vectors, True, ((0, 11),), case.options)
    labels, used = rules.hdbscan(copied, None)  # type: ignore[arg-type]
    assert labels[0] == labels[11]
    assert used["setting"] == rules.HDBSCAN_SETTING.describe()


def test_the_null_floor_is_seeded(hashing: Embedder) -> None:
    responses, _, _ = rules.synthetic_step.load()
    kept = tuple(r for r in responses if not r.is_empty)[:12]
    vectors = grouping.response_vectors(kept, hashing, centre=False)
    case = rules.Case(kept, vectors, False, (), {"centre": False})
    first, about = rules.null_floor(case, context(hashing))
    again, _ = rules.null_floor(case, context(hashing))
    assert first == again and about["pairs"] == rules.NULL_DRAWS * 12 * 11 // 2
    assert first == round(about["percentile"], 2)


def test_the_pipeline_case_is_what_the_engine_groups(hashing: Embedder) -> None:
    case, answers, about = rules.synthetic_case(hashing)
    document = about["document"]
    labels, _ = rules.rules()[rules.SHIPPED](case, context(hashing))
    assert rules.same_groups(case, labels, document)
    assert about["grouped_by_the_engine"] == len(case.responses) == len(answers)
    assert len(case.copies) == 2 and case.centred
    # The engine's own functions are back in place.
    assert pipeline.response_vectors is grouping.response_vectors  # type: ignore[attr-defined]
    assert pipeline.group is grouping.group  # type: ignore[attr-defined]


def test_the_pipeline_functions_come_back_after_an_error() -> None:
    with pytest.raises(RuntimeError), rules.recorded():
        raise RuntimeError("stop")
    assert pipeline.response_vectors is grouping.response_vectors  # type: ignore[attr-defined]
    assert pipeline.group is grouping.group  # type: ignore[attr-defined]


def test_the_inputs_hold_the_unrelated_proposals_their_versions_and_copies() -> None:
    base = rules.unrelated()
    assert len(base) == 40 and len({r.texts["id"] for r in base}) == 40
    inputs = rules.no_structure_inputs(seed=4)
    kinds = Counter(kind for kind, _ in inputs.values())
    assert kinds == {
        "original": 1,
        "words": rules.SHUFFLES,
        "order": rules.SHUFFLES,
        "subset": len(rules.SUBSETS),
    }
    words = Counter(w for r in base for w in r.texts["id"].split())
    for name, (kind, found) in inputs.items():
        if kind == "words":
            assert Counter(w for r in found for w in r.texts["id"].split()) == words, name
        if kind == "order":
            assert sorted(r.id for r in found) == sorted(r.id for r in base)
            assert [r.index for r in found] == list(range(40))
    assert inputs["words_0"][1] != inputs["words_1"][1]
    assert rules.no_structure_inputs(seed=4)["words_0"] == inputs["words_0"]
    copies = rules.copy_inputs()
    assert [len(found) for found in copies.values()] == list(rules.COPY_COUNTS)


def test_the_engine_finds_every_copy_set(hashing: Embedder) -> None:
    for name, responses in rules.copy_inputs().items():
        case, _ = rules.pipeline_case(responses, rules.wikithon(), hashing)
        assert [len(rows) for rows in case.copies] == [len(responses)], name


def verdict_inputs(
    shipped_ok: bool, f1: dict[str, float], low: dict[str, float]
) -> tuple[dict[str, object], ...]:
    nusax = {name: {"ari": 0.9} for name in rules.RULES}
    passing = {"largest": 2, "share_in_pairs": 0.05}
    failing = {"largest": 3, "share_in_pairs": 0.2}
    no_structure = {
        "unrelated": {
            "kind": "original",
            "rules": {
                name: (failing if name == rules.SHIPPED and not shipped_ok else passing)
                for name in rules.RULES
            },
        },
        "first_10": {"kind": "subset", "rules": {name: failing for name in rules.RULES}},
    }
    copies = {"copies_2": {"rules": {name: {"together": [True]} for name in rules.RULES}}}
    synthetic = {
        name: {"f1": f1.get(name, 0.2), "f1_minus_shipped_interval": [low.get(name, -0.1), 0.1]}
        for name in rules.RULES
    }
    return nusax, no_structure, copies, synthetic


def test_the_engine_keeps_its_rule_unless_a_candidate_beats_it() -> None:
    nusax, no_structure, copies, synthetic = verdict_inputs(True, {}, {})
    resampled = {name: np.zeros(10) for name in rules.RULES}
    found = rules.verdicts(nusax, no_structure, copies, synthetic, resampled)  # type: ignore[arg-type]
    assert found["chosen"] == rules.SHIPPED and found["engine_changes"] is False
    assert found["eligible"] == list(rules.CANDIDATES)
    # Subsets are reported, not judged.
    assert found["rules"][rules.SHIPPED]["no_structure"] is True


def test_the_simplest_candidate_that_beats_the_shipped_rule_is_chosen() -> None:
    nusax, no_structure, copies, synthetic = verdict_inputs(
        False, {"null": 0.5, "hdbscan": 0.6}, {"null": 0.05, "hdbscan": 0.1}
    )
    rng = np.random.default_rng(0)
    resampled = {name: rng.normal(0.2, 0.01, 100) for name in rules.RULES}
    resampled["hdbscan"] = resampled["null"] + rng.normal(0.0, 0.05, 100)
    found = rules.verdicts(nusax, no_structure, copies, synthetic, resampled)  # type: ignore[arg-type]
    assert found["rules"][rules.SHIPPED]["meets_1_to_3"] is False
    assert found["better_than_shipped"] == ["null", "hdbscan"]
    # hdbscan is not ahead of null outside their interval, so the simpler stays.
    assert found["chosen"] == "null" and found["engine_changes"] is True
    resampled["hdbscan"] = resampled["null"] + 0.2
    found = rules.verdicts(nusax, no_structure, copies, synthetic, resampled)  # type: ignore[arg-type]
    assert found["chosen"] == "hdbscan"


def test_the_floor_measured_on_another_cpu_may_round_the_other_way(hashing: Embedder) -> None:
    # The registry's floors were measured on one Mac. On another CPU the
    # percentile can cross a hundredth, and the shipped rule still keeps to the
    # registry, as the engine does; a floor further off is an error.
    valid = load_split("valid")
    found = rules.calibrate(hashing, valid, "centred", 0.13)
    assert found.floors[rules.SHIPPED] == 0.13
    assert round(found.measured, 2) == 0.13
    nearby = rules.calibrate(hashing, valid, "centred", 0.12)
    assert nearby.floors[rules.SHIPPED] == 0.12 and nearby.measured == found.measured
    with pytest.raises(RuntimeError, match=r"the centred floor is 0\.15"):
        rules.calibrate(hashing, valid, "centred", 0.15)


def test_labels_are_numbered_in_order_of_first_appearance() -> None:
    assert rules.canonical(np.array([5, 5, 2, 9, 2, 0])) == [0, 0, 1, 2, 1, 3]


def compared(labels: list[int], ids: list[str], *, ari: float = 0.9, alone: bool = True) -> dict:
    """A result of the rules step that holds only what the comparison reads."""
    f1 = rules.pair_scores(ideas_of(ids), np.asarray(labels), np.ones((1, len(ids))))["f1"]
    return {
        "synthetic": {"scored": ids, "rules": {rules.SHIPPED: {"labels": labels, "f1": f1[0]}}},
        "nusax": {"rules": {rules.SHIPPED: {"ari": ari}}},
        "verdict": {"rules": {rules.SHIPPED: {"no_structure": alone, "copies": True}}},
    }


def ideas_of(ids: list[str]) -> list[str]:
    _, _, ideas = synthetic_step.load()
    return [ideas[rid] for rid in ids]


def test_another_model_beats_the_default_only_outside_the_interval() -> None:
    _, _, ideas = synthetic_step.load()
    ids = sorted(rid for rid, idea in ideas.items() if not idea.startswith("noise"))
    names = sorted(set(ideas_of(ids)))
    truth = [names.index(idea) for idea in ideas_of(ids)]
    default = compared(list(range(len(ids))), ids, ari=0.866)
    # The answers themselves beat a default that leaves every proposal alone.
    found = rules.against_default(compared(truth, ids, ari=0.87), default, seed=7)
    assert found["meets_1_to_3"] is True and found["nusax_bar"] == 0.866
    assert found["f1_minus_default"] == 1.0 and found["beats_default"] is True
    # The same groups are a tie, a lower NusaX score fails criterion 3, and
    # invented groups fail criterion 1 whatever the F1.
    same = rules.against_default(default, default, seed=7)
    assert same["f1_minus_default_interval"] == [0.0, 0.0] and same["beats_default"] is False
    assert rules.against_default(compared(truth, ids, ari=0.8), default, seed=7)["nusax"] is False
    invented = rules.against_default(compared(truth, ids, alone=False), default, seed=7)
    assert invented["beats_default"] is True and invented["meets_1_to_3"] is False
    with pytest.raises(ValueError, match="different proposals"):
        rules.against_default(compared(truth[1:], ids[1:]), default, seed=7)
