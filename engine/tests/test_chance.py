"""The check that says when a Wikithon's proposals look no more alike than chance (#119)."""

import copy
import math
from dataclasses import replace

import numpy as np
import pytest
from conftest import SYNTHETIC

from benang_merah import chance, pipeline
from benang_merah.chance import ALPHA, check, poisson_tail
from benang_merah.dictionary import load_dictionary
from benang_merah.embed import load_embedder
from benang_merah.models import MODELS, ChanceShares
from benang_merah.pipeline import Options, build_document
from benang_merah.responses import Response, load_responses, load_wikithon

E5 = MODELS["e5-small"]
SHARES = ChanceShares(same_language=0.02, cross_language=0.01)


def reference(sims, langs, copies, floor, shares):
    """The check as the evaluation measured it (eval/src/benang_merah_eval/rules.py),
    pair by pair: every pair that is not two copies of one proposal counts."""
    n = len(langs)
    owner = list(range(n))
    for index, rows in enumerate(copies):
        for row in rows:
            owner[row] = n + index
    pairs, observed, expected = 0, 0, 0.0
    for left in range(n):
        for right in range(left + 1, n):
            if owner[left] == owner[right]:
                continue
            pairs += 1
            observed += bool(sims[left, right] >= floor - 1e-9)
            same = langs[left] == langs[right]
            expected += shares.same_language if same else shares.cross_language
    return pairs, observed, expected


def with_pairs_at_floor(count, langs, copies, floor, rng=None):
    """Similarities for ``langs`` with exactly ``count`` pairs, copies apart, at
    ``floor`` (the first ones, or random ones), every other pair below it, and
    every pair of copies at 1."""
    n = len(langs)
    sims = np.full((n, n), floor - 0.1)
    np.fill_diagonal(sims, 1.0)
    owner = np.arange(n)
    for index, rows in enumerate(copies):
        owner[list(rows)] = n + index
    left, right = np.triu_indices(n, k=1)
    kept = owner[left] != owner[right]
    candidates = np.flatnonzero(kept)
    chosen = candidates[:count] if rng is None else rng.choice(candidates, count, replace=False)
    sims[left[chosen], right[chosen]] = sims[right[chosen], left[chosen]] = floor
    copied = np.flatnonzero(~kept)
    sims[left[copied], right[copied]] = sims[right[copied], left[copied]] = 1.0
    return sims


def test_the_poisson_tail():
    assert poisson_tail(0, 3.0) == 1.0
    assert poisson_tail(2, 0.0) == 0.0
    assert poisson_tail(1, 0.5) == pytest.approx(1 - math.exp(-0.5))
    assert poisson_tail(2, 1.0) == pytest.approx(1 - 2 * math.exp(-1.0))
    # Far above the mean the tail is nil; far below it, it is all.
    assert poisson_tail(3030, 1344.4121) == 0.0
    assert poisson_tail(2, 1344.4121) == pytest.approx(1.0)


def summed_tail(observed, expected):
    """The tail as the check summed it before #210, one term for each count
    below ``observed``."""
    if observed <= 0:
        return 1.0
    if expected <= 0:
        return 0.0
    log_mean = math.log(expected)
    below = math.fsum(
        math.exp(k * log_mean - expected - math.lgamma(k + 1)) for k in range(observed)
    )
    return max(0.0, 1.0 - below)


def test_the_tail_in_closed_form_is_the_sum_it_replaces():
    rng = np.random.default_rng(210)
    cases = [(observed, expected) for observed in range(0, 60) for expected in (0.05, 0.5, 3, 31)]
    cases += [(int(rng.integers(1, 400)), float(rng.uniform(0.01, 300))) for _ in range(2000)]
    for observed, expected in cases:
        assert poisson_tail(observed, expected) == pytest.approx(
            summed_tail(observed, expected), rel=1e-9, abs=1e-12
        )
        # The result keeps four decimals, and they are the same.
        assert round(poisson_tail(observed, expected), 4) == round(
            summed_tail(observed, expected), 4
        )


def test_the_synthetic_p_is_the_one_the_docs_give():
    # 33 pairs at the floor where chance gives 31.0312 (docs/data-format.md).
    assert round(poisson_tail(33, 31.0312), 4) == 0.3854
    assert poisson_tail(33, 31.0312) == pytest.approx(summed_tail(33, 31.0312), rel=1e-12)


def test_the_tail_takes_no_longer_for_many_pairs():
    # The sum took one step for each count below the observed one: seconds at
    # millions of pairs. The closed form answers at once.
    assert 0 < poisson_tail(5_000_000, 4_990_000.0) < 1
    assert poisson_tail(5_000_000, 1_000.0) == 0.0


def test_pairs_of_copies_do_not_count_and_a_pair_at_the_floor_does():
    langs = ["id", "id", "jv", "en"]
    copies = [[0, 1]]
    sims = with_pairs_at_floor(1, langs, copies, 0.28)
    found = check(sims, langs, copies, 0.28, SHARES)
    # Six pairs, less the pair of copies; one of the five sits exactly at the floor.
    assert found["pairs"] == 5
    assert found["at_or_above_floor"] == 1
    # Each copy is in Indonesian, so each pairs with the Javanese and the English
    # proposal across languages, and those two pair across languages too.
    assert found["by_chance"] == pytest.approx(5 * 0.01)
    assert found["p"] == round(poisson_tail(1, 0.05), 4)
    assert found["unrelated"] is False and found["alpha"] == ALPHA
    # A hair below the floor is below it.
    sims[sims == 0.28] = 0.28 - 1e-6
    assert check(sims, langs, copies, 0.28, SHARES)["at_or_above_floor"] == 0


def test_the_check_counts_as_the_evaluation_did():
    rng = np.random.default_rng(7)
    for _ in range(20):
        n = int(rng.integers(2, 40))
        langs = [str(lang) for lang in rng.choice(["id", "jv", "en", "ban"], n)]
        rows = rng.permutation(n)
        copies = [sorted(rows[:2].tolist()), sorted(rows[2:5].tolist())] if n >= 5 else []
        sims = rng.uniform(-0.2, 0.6, (n, n))
        sims = (sims + sims.T) / 2
        np.fill_diagonal(sims, 1.0)
        found = check(sims, langs, copies, 0.28, SHARES)
        pairs, observed, expected = reference(sims, langs, copies, 0.28, SHARES)
        if pairs == 0:
            assert found == {"available": False, "reason": "no_pairs"}
            continue
        assert found["pairs"] == pairs
        assert found["at_or_above_floor"] == observed
        assert found["by_chance"] == round(expected, 4)
        assert found["p"] == round(poisson_tail(observed, expected), 4)
        assert found["unrelated"] == (poisson_tail(observed, expected) >= ALPHA)


def test_without_shares_a_floor_or_a_pair_the_check_is_not_available():
    langs = ["id", "jv", "en"]
    sims = with_pairs_at_floor(0, langs, [], 0.28)
    assert check(sims, langs, [], 0.28, None) == {"available": False, "reason": "no_shares"}
    assert check(sims, langs, [], None, SHARES) == {"available": False, "reason": "no_shares"}
    one = np.ones((1, 1))
    assert check(one, ["id"], [], 0.28, SHARES) == {"available": False, "reason": "no_pairs"}
    assert check(np.ones((0, 0)), [], [], 0.28, SHARES)["reason"] == "no_pairs"
    # Two copies of one proposal are alike, but not by chance: nothing to count.
    two = np.ones((2, 2))
    assert check(two, ["id", "id"], [[0, 1]], 0.28, SHARES)["reason"] == "no_pairs"
    with pytest.raises(ValueError, match="3 languages for 2 proposals"):
        check(two, langs, [], 0.28, SHARES)


# The three verdicts the evaluation measured with e5-small before the check was
# built (docs/evaluation.md#the-decision, eval/results/rules.json): the counts at
# the floor come from its vectors, and the engine's own sets of proposals and
# the registry's shares give the rest. The registry rounds the shares to
# 0.0001, so what chance gives lies a few hundredths from the measurement.


def synthetic_case():
    """The synthetic Wikithon as the engine compares it: the language of each
    proposal it groups, and its sets of copies. The model reads every text, so
    the hash backend leaves out the same proposals as e5-small."""
    seen = {}

    def spy(sims, langs, copies, floor, shares):
        seen.update(langs=list(langs), copies=[list(rows) for rows in copies])
        return {"available": False, "reason": "no_shares"}

    responses = load_responses(SYNTHETIC / "responses.jsonl")
    wikithon = load_wikithon(SYNTHETIC / "wikithon.json")
    options = Options(dictionary=load_dictionary(SYNTHETIC / "dictionary.tsv"))
    original, pipeline.chance.check = pipeline.chance.check, spy
    try:
        build_document(responses, wikithon, load_embedder("hash"), options)
    finally:
        pipeline.chance.check = original
    return seen["langs"], seen["copies"]


def test_the_synthetic_wikithon_looks_no_more_alike_than_chance():
    langs, copies = synthetic_case()
    assert len(langs) == 67 and len(copies) == 2
    sims = with_pairs_at_floor(33, langs, copies, E5.group_floor, np.random.default_rng(1))
    found = check(sims, langs, copies, E5.group_floor, E5.chance_shares)
    # Measured: 33 of 2,209 pairs at 0.28, against 31.04 by chance; p 0.386.
    assert found["pairs"] == 2209
    assert found["at_or_above_floor"] == 33
    assert found["by_chance"] == pytest.approx(31.04, abs=0.02)
    assert found["p"] == pytest.approx(0.386, abs=0.002)
    assert found["unrelated"] is True


def test_forty_unrelated_proposals_look_no_more_alike_than_chance():
    langs = ["id"] * 40
    sims = with_pairs_at_floor(9, langs, [], E5.group_floor, np.random.default_rng(2))
    found = check(sims, langs, [], E5.group_floor, E5.chance_shares)
    # Measured: 9 of 780 pairs, against 15.47 by chance; p 0.971.
    assert found["pairs"] == 780
    assert found["by_chance"] == pytest.approx(15.47, abs=0.03)
    assert found["p"] == pytest.approx(0.971, abs=0.002)
    assert found["unrelated"] is True


@pytest.mark.parametrize("observed", [2794, 3307])
def test_nusax_translations_are_more_alike_than_chance(observed):
    # A test sample of NusaX: 80 sentences in Indonesian and the five focus
    # languages, each sentence in all six. Measured: 2,794 to 3,307 of 114,960
    # pairs at 0.28 across the five samples, against 1,344 by chance.
    langs = [lang for lang in ("id", "ban", "bjn", "bug", "jv", "mad") for _ in range(80)]
    sims = with_pairs_at_floor(observed, langs, [], E5.group_floor)
    found = check(sims, langs, [], E5.group_floor, E5.chance_shares)
    assert found["pairs"] == 114960
    assert found["by_chance"] == pytest.approx(1344.4, abs=1.0)
    assert found["p"] == 0.0
    assert found["unrelated"] is False


def test_the_registry_holds_shares_next_to_floors():
    for name in ("e5-small", "e5-small-fp32"):
        spec = MODELS[name]
        assert spec.chance_shares is not None and spec.raw_chance_shares is not None
    assert E5.chance_shares == ChanceShares(same_language=0.0198, cross_language=0.0101)
    assert E5.raw_chance_shares == ChanceShares(same_language=0.0623, cross_language=0.0100)
    for spec in MODELS.values():
        for shares, floor in (
            (spec.chance_shares, spec.group_floor),
            (spec.raw_chance_shares, spec.raw_group_floor),
        ):
            if shares is None:
                continue
            assert floor is not None, spec.name
            assert 0 < shares.cross_language <= shares.same_language < 1, spec.name


# In the engine's result.


@pytest.fixture(scope="module")
def measured():
    """The hash backend, as if its shares had been measured."""
    embedder = load_embedder("hash")
    embedder.spec = replace(
        embedder.spec,
        chance_shares=ChanceShares(same_language=0.02, cross_language=0.01),
        raw_chance_shares=ChanceShares(same_language=0.05, cross_language=0.01),
    )
    return embedder


def test_the_result_records_the_check_and_its_shares(measured, clusters_validator, accounting):
    responses = load_responses(SYNTHETIC / "responses.jsonl")
    wikithon = load_wikithon(SYNTHETIC / "wikithon.json")
    doc = build_document(responses, wikithon, measured)
    found = doc["chance"]
    assert found["available"] is True and found["pairs"] == 2209
    assert set(found) == {"available", *("pairs", "at_or_above_floor", "by_chance", "p")} | {
        "alpha",
        "unrelated",
    }
    assert doc["generator"]["settings"]["chance"] == {"same_language": 0.02, "cross_language": 0.01}
    assert list(doc).index("chance") == list(doc).index("summary") + 1
    assert not list(clusters_validator.iter_errors(doc))
    assert accounting(doc) == []
    # Without centring the raw floor and its shares are used.
    raw = build_document(responses, wikithon, measured, Options(centre=False))
    assert raw["generator"]["settings"]["chance"]["same_language"] == 0.05


def test_the_check_is_a_note_and_changes_no_group(measured):
    responses = load_responses(SYNTHETIC / "responses.jsonl")
    wikithon = load_wikithon(SYNTHETIC / "wikithon.json")
    unmeasured = copy.copy(measured)
    unmeasured.spec = replace(measured.spec, chance_shares=None, raw_chance_shares=None)
    with_check = build_document(responses, wikithon, measured)
    without = build_document(responses, wikithon, unmeasured)
    assert without["chance"] == {"available": False, "reason": "no_shares"}
    assert without["generator"]["settings"]["chance"] is None
    for key in ("groups", "unique", "flags", "summary", "neighbours"):
        assert with_check[key] == without[key]
    # Even when every proposal looks unrelated, the groups stay.
    unlikely = copy.copy(measured)
    unlikely.spec = replace(
        measured.spec, chance_shares=ChanceShares(same_language=0.9, cross_language=0.9)
    )
    doc = build_document(responses, wikithon, unlikely)
    assert doc["chance"]["unrelated"] is True
    assert doc["groups"] == with_check["groups"]


def test_a_wikithon_of_one_proposal_has_no_pair_to_check(measured):
    wikithon = {"id": "W", "question": {"id": "Apa usulmu?"}}
    alone = [Response("r1", "W", {"id": "Sekolah perlu ruang BK yang nyaman."}, index=0)]
    assert build_document(alone, wikithon, measured)["chance"] == {
        "available": False,
        "reason": "no_pairs",
    }


def test_the_settings_name_the_shares():
    assert chance.settings(None) is None
    assert chance.settings(E5.chance_shares) == {"same_language": 0.0198, "cross_language": 0.0101}


@pytest.mark.onnx
def test_e5_small_finds_the_measured_counts_end_to_end():
    """On this machine's CPU the counts at the floor can differ by a pair or two."""
    embedder = load_embedder("e5-small")
    responses = load_responses(SYNTHETIC / "responses.jsonl")
    wikithon = load_wikithon(SYNTHETIC / "wikithon.json")
    options = Options(dictionary=load_dictionary(SYNTHETIC / "dictionary.tsv"))
    found = build_document(responses, wikithon, embedder, options)["chance"]
    assert found["pairs"] == 2209 and found["by_chance"] == pytest.approx(31.03, abs=0.01)
    assert abs(found["at_or_above_floor"] - 33) <= 2 and found["unrelated"] is True
    unrelated = load_responses(SYNTHETIC / "responses.unrelated.jsonl")
    found = build_document(unrelated, wikithon, embedder)["chance"]
    assert found["pairs"] == 780 and found["by_chance"] == pytest.approx(15.44, abs=0.01)
    assert abs(found["at_or_above_floor"] - 9) <= 2 and found["unrelated"] is True
