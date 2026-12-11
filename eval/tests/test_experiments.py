"""The experiments, run offline on the engine's hash backend and the engine's own grouping."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from benang_merah.embed import Embedder
from benang_merah.grouping import centre_by_language

from benang_merah_eval import (
    ablation,
    aksara,
    cost,
    engine,
    explorer,
    grouping,
    loraxbench,
    neighbours,
    retrieval,
    stress,
    summary,
    synthetic,
    threshold,
)
from benang_merah_eval.embeddings import cached_vectors, encode_split
from benang_merah_eval.jsonio import dumps, rounded
from benang_merah_eval.metrics import (
    CONFIDENCE,
    RESAMPLES,
    bootstrap_counts,
    bootstrap_interval,
    per_query,
    retrieval_ranks,
)
from benang_merah_eval.nusax import LANGUAGES, PIVOT, SETTINGS, Split, load_sentiment, load_split
from benang_merah_eval.texts import Item, by_language, item_vectors, items, rendering_transform


def quiet(_: str) -> None:
    return None


@pytest.fixture(scope="module")
def test_split() -> Split:
    return load_split("test")


@pytest.fixture(scope="module")
def valid_split() -> Split:
    return load_split("valid")


@pytest.fixture(scope="module")
def hashing() -> Embedder:
    return engine.load("hash")


@pytest.fixture(scope="module")
def centred(test_split: Split, hashing: Embedder) -> dict[str, np.ndarray]:
    return by_language(hashing, test_split, test_split.languages, "centred")


THRESHOLDS = {"raw": 0.3, "centred": 0.2}


def test_registry_models_are_all_evaluated_and_hash_is_a_baseline() -> None:
    names = engine.evaluated_models()
    assert engine.default_model() in names
    assert "hash" in names and engine.is_baseline("hash")
    assert not engine.is_baseline(engine.default_model())
    card = engine.model_card(engine.default_model())
    assert card["onnx"]["bytes"] > 0 and card["licence"]


def test_vectors_are_cached_and_found_again(test_split: Split, tmp_path: Path) -> None:
    fingerprint = engine.fingerprint("hash")
    assert cached_vectors("hash", fingerprint, test_split, ("id",), work_dir=tmp_path) is None
    first = encode_split(
        engine.load("hash"), fingerprint, test_split, ("id",), work_dir=tmp_path, log=quiet
    )
    again = cached_vectors("hash", fingerprint, test_split, ("id",), work_dir=tmp_path)
    assert again is not None
    np.testing.assert_array_equal(first["id"], again["id"])
    other = cached_vectors("hash", fingerprint + "x", test_split, ("id",), work_dir=tmp_path)
    assert other is None
    batched = cached_vectors(
        "hash", fingerprint, test_split, ("id",), batch_size=32, work_dir=tmp_path
    )
    assert batched is None, "a vector encoded in a batch must never stand in for one on its own"


def test_cached_embedder_serves_known_texts_only(hashing: Embedder) -> None:
    texts = ["Enak sekali", "Mantep pisan"]
    cached = engine.CachedEmbedder("hash", dict(zip(texts, hashing.encode(texts), strict=True)))
    np.testing.assert_allclose(cached.encode(texts[::-1]), hashing.encode(texts[::-1]), atol=1e-6)
    assert cached.name == "hash" and cached.dim == hashing.dim
    with pytest.raises(KeyError):
        cached.encode(["Tidak ada"])


def test_items_go_sentence_by_sentence(test_split: Split) -> None:
    chosen = items(test_split, [3, 1], ("id", "jv"))
    assert [(item.sentence, item.lang) for item in chosen] == [
        (test_split.ids[3], "id"),
        (test_split.ids[3], "jv"),
        (test_split.ids[1], "id"),
        (test_split.ids[1], "jv"),
    ]
    assert len({item.key for item in chosen}) == 4
    assert chosen[1].text == test_split.texts["jv"][3]


def test_centred_vectors_are_the_engines(test_split: Split, hashing: Embedder) -> None:
    langs = ("id", "ban", "bug")
    chosen = items(test_split, range(50), langs)
    vectors = item_vectors(hashing, chosen, "centred")
    raw = hashing.encode([item.text for item in chosen])
    expected = centre_by_language(raw, [item.lang for item in chosen])
    np.testing.assert_allclose(vectors, expected, atol=1e-5)
    np.testing.assert_allclose(item_vectors(hashing, chosen, "raw"), raw, atol=1e-6)
    with pytest.raises(ValueError):
        item_vectors(hashing, chosen, "other")


def test_retrieval_reports_raw_and_centred(test_split: Split, hashing: Embedder) -> None:
    result = retrieval.run(hashing, test_split, seed=1)
    for variant in ("raw", "centred"):
        found = result[variant]
        assert set(found["languages"]) == set(LANGUAGES) - {"id"}
        for group in ("focus", "local", "all"):
            macro = found["macro"][group]
            assert 0.0 <= macro["to_id"]["top1"] <= macro["to_id"]["top5"] <= 1.0
    assert result["raw"]["macro"]["focus"] != result["centred"]["macro"]["focus"]


def test_nusax_retrieval_has_an_interval_for_every_score_by_language(
    test_split: Split, hashing: Embedder
) -> None:
    result = retrieval.run(hashing, test_split, seed=1)
    counts = bootstrap_counts(len(test_split), RESAMPLES, seed=1)
    for variant in ("raw", "centred"):
        vectors = by_language(hashing, test_split, test_split.languages, variant)
        plain = retrieval.evaluate(vectors, test_split.languages)
        found = result[variant]
        for lang, ways in found["languages"].items():
            assert "top1_interval" not in plain["languages"][lang]["mean"]
            for way in ("to_id", "from_id", "mean"):
                for metric in ("top1", "top5", "mrr"):
                    low, high = ways[way][f"{metric}_interval"]
                    assert 0.0 <= low <= ways[way][metric] <= high <= 1.0
                    # The interval sits next to the score, which stays exactly as before.
                    assert ways[way][metric] == plain["languages"][lang][way][metric]
        assert found["macro"] == plain["macro"]
        # Each resample draws the same sentences for every direction and variant, and
        # the mean of both directions is resampled sentence by sentence.
        to_id = per_query(retrieval_ranks(vectors["bug"], vectors["id"]))
        from_id = per_query(retrieval_ranks(vectors["id"], vectors["bug"]))
        both = (to_id["mrr"] + from_id["mrr"]) / 2
        bug = found["languages"]["bug"]
        assert bug["to_id"]["top1_interval"] == list(
            bootstrap_interval(to_id["top1"], counts, CONFIDENCE)
        )
        assert bug["mean"]["mrr_interval"] == list(bootstrap_interval(both, counts, CONFIDENCE))
    assert retrieval.run(hashing, test_split, seed=1) == result
    assert retrieval.run(hashing, test_split, seed=2) != result


def test_loraxbench_retrieval_has_an_interval_for_every_score(hashing: Embedder) -> None:
    split = loraxbench.load()
    result = loraxbench.run(hashing, split, seed=1)
    assert result["sentences"] == 250
    for variant in ("raw", "centred"):
        languages = result[variant]["languages"]
        assert tuple(languages) == loraxbench.LOCAL
        for ways in languages.values():
            for way in ("to_id", "from_id", "mean"):
                for metric in ("top1", "top5", "mrr"):
                    low, high = ways[way][f"{metric}_interval"]
                    assert 0.0 <= low <= ways[way][metric] <= high <= 1.0
            both = (ways["to_id"]["top1"] + ways["from_id"]["top1"]) / 2
            assert ways["mean"]["top1"] == pytest.approx(both)
    assert result["raw"] != result["centred"]
    assert loraxbench.run(hashing, split, seed=1) == result


def test_sentences_in_script_are_script_and_read_back_close_to_the_latin() -> None:
    split = loraxbench.load()
    found = aksara.forms(split)
    assert list(found) == list(aksara.IN_SCRIPT)
    for lang, forms in found.items():
        assert forms["latin"] == split.texts[lang]
        assert forms["unread"] == forms["script"]
        for text in forms["script"]:
            assert not any(c.isascii() and c.isalpha() for c in text), (lang, text)
        # Without spaces only the punctuation still divides the reading.
        for spaced, unspaced in zip(forms["read"], forms["read_unspaced"], strict=True):
            assert len(unspaced.split()) <= spaced.count(".") + spaced.count(",") + 1
        kept = aksara.words_read_back(forms["latin"], forms["read"])
        # Balinese and Javanese script hold every sound of the Latin spelling
        # but h as a seat and some vowel glides; Lontara and Makasar drop
        # final and doubled consonants, so far fewer words come back whole.
        assert kept > 0.85 if aksara.IN_SCRIPT[lang] in ("bali", "jawa") else 0.2 < kept < 0.6


def test_words_read_back_counts_words_in_order() -> None:
    assert aksara.words_read_back(("Taun iki, Hasan!",), ("taun iki asan",)) == pytest.approx(2 / 3)
    assert aksara.words_read_back(("",), ("",)) == 1.0


def test_script_retrieval_has_an_interval_for_every_form(hashing: Embedder) -> None:
    split = loraxbench.load()
    result = aksara.run(hashing, split, seed=1)
    assert result["sentences"] == 250
    assert list(result["languages"]) == list(aksara.IN_SCRIPT)
    for entry in result["languages"].values():
        assert tuple(entry["to_id"]) == aksara.FORMS
        for score in entry["to_id"].values():
            low, high = score["top1_interval"]
            assert 0.0 <= low <= score["top1"] <= high <= 1.0
    assert aksara.run(hashing, split, seed=1) == result


def test_scores_of_a_perfect_grouping_and_of_no_grouping() -> None:
    chosen = [Item(f"{s}-{lang}", s, lang, "") for s in ("a", "b") for lang in ("id", "jv")]
    perfect = grouping.score(np.array([1, 1, 2, 2]), chosen)
    assert perfect["ari"] == pytest.approx(1.0) and perfect["nmi"] == pytest.approx(1.0)
    assert perfect["cross_language_pair_recall"] == 1.0 and perfect["pair_precision"] == 1.0
    assert perfect["groups"] == 2 and perfect["groups_with_several_languages"] == 2
    alone = grouping.score(np.array([1, 2, 3, 4]), chosen)
    assert alone["cross_language_pair_recall"] == 0.0 and alone["pair_precision"] is None
    assert alone["groups"] == 0 and alone["grouped_share"] == 0.0


def test_partition_is_disjoint_and_fixed() -> None:
    parts = grouping.partition(400, seed=3)
    assert [len(p) for p in parts] == [80] * 5
    assert sorted(p for part in parts for p in part) == list(range(400))
    assert parts == grouping.partition(400, seed=3)
    with pytest.raises(ValueError):
        grouping.partition(3, seed=3, samples=4)


def test_threshold_calibration_on_the_validation_split(
    valid_split: Split, hashing: Embedder
) -> None:
    found = threshold.calibrate(hashing, valid_split, ("id", "jv", "ban"), "centred")
    pairs = found["pairs"]
    assert pairs["parallel"]["count"] == 100 * 3
    assert pairs["other_same_language"]["count"] == 3 * 100 * 99 // 2
    assert pairs["other_cross_language"]["count"] == 3 * 100 * 99
    assert sum(found["histogram"]["parallel"]) == 300
    sweep = found["grouping"]["sweep"]
    assert len(sweep["threshold"]) == len(threshold.GRID) == 100
    best = found["grouping"]["best"]
    assert best["ari"] == max(sweep["ari"])
    assert best["threshold"] == max(
        t for t, ari in zip(sweep["threshold"], sweep["ari"], strict=True) if ari == best["ari"]
    )
    assert set(found["parallel_with_id"]) == {"jv", "ban"}
    assert 0.0 <= found["parallel_with_id"]["jv"]["at_or_above_threshold"] <= 1.0


def test_the_translation_threshold_is_the_best_one_on_the_focus_setting(
    valid_split: Split, hashing: Embedder
) -> None:
    found = threshold.run(hashing, valid_split)
    focus = found["settings"]["focus"]
    for variant in ("raw", "centred"):
        best = focus[variant]["grouping"]["best"]
        assert found["translation_threshold"][variant] == best["threshold"]
        assert found["translation_threshold"]["best"][variant] == best
    assert found["settings"]["all"]["raw"]["pairs"]["parallel"]["count"] == 100 * 66


def test_grouping_reports_settings_variants_and_modes(test_split: Split, hashing: Embedder) -> None:
    found = grouping.run(hashing, test_split, THRESHOLDS, seed=2)
    assert found["samples"] == [80] * 5
    for setting in SETTINGS:
        for variant in ("raw", "centred"):
            fixed = found["settings"][setting][variant]["fixed"]
            assert len(fixed["runs"]) == 5
            assert {run["threshold"] for run in fixed["runs"]} == {THRESHOLDS[variant]}
            assert -1.0 <= fixed["mean"]["ari"] <= 1.0
    # Auto starts as the engine ships, from the data, never from the translation
    # threshold, and never goes below the model's floor.
    sample = items(test_split, grouping.partition(400, seed=2)[0], SETTINGS["focus"])
    for variant in ("raw", "centred"):
        vectors = item_vectors(hashing, sample, variant)
        floor = engine.group_floor(hashing, variant)
        assert floor is not None
        _, expected = engine.cluster(vectors, "auto", floor=floor)
        first = found["settings"]["focus"][variant]["auto"]["runs"][0]
        assert first["threshold"] == expected >= floor
        assert first["floor"] == floor
    assert set(found["pairs_with_id"]) == set(LANGUAGES) - {PIVOT}


def test_the_nusax_lexicon_renders_local_words_only(test_split: Split) -> None:
    dictionary = ablation.nusax_dictionary()
    rendered = engine.rendering(dictionary, "ban", test_split.texts["ban"][0])
    assert rendered is not None and rendered != test_split.texts["ban"][0]
    assert engine.rendering(dictionary, "id", test_split.texts["id"][0]) is None
    transform = rendering_transform(dictionary)
    assert transform("id", "Enak") == "Enak"
    assert transform("ban", test_split.texts["ban"][0]) == rendered


def test_ablation_compares_the_signal_off_and_on(
    test_split: Split, valid_split: Split, hashing: Embedder
) -> None:
    dictionary = ablation.nusax_dictionary()
    found = ablation.run(hashing, test_split, valid_split, dictionary, THRESHOLDS, seed=2)
    for lang in ("ban", "bug"):
        stats = found["coverage"][lang]
        assert 0.0 < stats["coverage"]["covered"] < 1.0
        assert 0.0 < stats["texts_with_rendering"] <= 1.0
    for variant in ("raw", "centred"):
        result = found[variant]["retrieval"]["languages"]["bug"]
        assert result["change"]["top1"] == pytest.approx(
            result["on"]["top1"] - result["off"]["top1"]
        )
        grouped = found[variant]["grouping"]
        assert grouped["threshold"] == THRESHOLDS[variant]
        assert grouped["change"]["ari"] == pytest.approx(
            grouped["on"]["ari"] - grouped["off"]["ari"]
        )
    off = retrieval.evaluate(
        by_language(hashing, test_split, test_split.languages, "raw"), test_split.languages
    )
    assert found["raw"]["retrieval"]["macro"]["focus"]["off"] == off["macro"]["focus"]["mean"]


@pytest.mark.parametrize("kind", ["control", "confounded"])
def test_stress_samples_share_twelve_sentences_and_lean_as_designed(
    test_split: Split, kind: str
) -> None:
    labels = load_sentiment(test_split)
    positions, lean = stress.draw(labels, np.random.default_rng(1), kind)
    assert set(positions) == set(stress.LANGS)
    shared = set.intersection(*(set(chosen) for chosen in positions.values()))
    assert len(shared) == 12
    assert Counter(labels[p] for p in shared) == {"positive": 4, "neutral": 4, "negative": 4}
    specific = {lang: set(chosen) - shared for lang, chosen in positions.items()}
    every = [p for chosen in specific.values() for p in chosen]
    assert len(every) == len(set(every)) == 6 * 36
    for lang, chosen in specific.items():
        counts = Counter(labels[p] for p in chosen)
        if kind == "control":
            assert counts == {"positive": 18, "negative": 18} and not lean
        else:
            assert counts == {lean[lang]: 36}
    if kind == "confounded":
        assert Counter(lean.values()) == {"positive": 3, "negative": 3}


def test_stress_run_reports_the_change_from_centring(test_split: Split, hashing: Embedder) -> None:
    labels = load_sentiment(test_split)
    found = stress.run(hashing, test_split, labels, THRESHOLDS, seed=2, repeats=2)
    assert len(found["confounded_leanings"]) == 2
    for kind in stress.KINDS:
        sample = found["samples"][kind]
        change = sample["centring_change"]["fixed"]["ari"]
        assert change == pytest.approx(
            sample["centred"]["fixed"]["ari"] - sample["raw"]["fixed"]["ari"]
        )
        assert 0.0 <= sample["raw"]["auc"] <= 1.0


def test_explorer_neighbours_are_in_other_languages(
    test_split: Split, centred: dict[str, np.ndarray]
) -> None:
    data = explorer.build(test_split, centred, engine.model_card("hash"), 0.2, seed=4)
    assert len(data["entries"]) == explorer.EXPLORER_SENTENCES
    for entry in data["entries"]:
        assert set(entry["neighbours"]) == set(LANGUAGES)
        for lang, found in entry["neighbours"].items():
            assert len(found) == explorer.NEIGHBOURS
            assert all(n["lang"] != lang for n in found)
            assert all(n["lang"] in data["sentences"][n["id"]] for n in found)
    assert data["attribution"]["licence"] == "CC BY-SA 4.0"
    assert data["translation_threshold"] == 0.2
    assert "threshold" not in data
    size = len(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    assert size < 300_000


def test_explorer_ranks_agree_with_retrieval(
    test_split: Split, centred: dict[str, np.ndarray]
) -> None:
    data = explorer.build(test_split, centred, engine.model_card("hash"), 0.2, seed=4)
    position = {sentence: i for i, sentence in enumerate(test_split.ids)}
    for lang in ("ban", "bug", "en"):
        ranks = retrieval_ranks(centred[lang], centred["id"])
        for entry in data["entries"]:
            found = entry["to_id"][lang]
            assert found["rank"] == ranks[position[entry["id"]]]
            assert (found["nearest"] == entry["id"]) == (found["rank"] == 1)
            assert "id" in data["sentences"][found["nearest"]]
    assert "id" not in data["entries"][0]["to_id"]


def test_synthetic_check_scores_both_starts_against_the_intended_ideas(
    hashing: Embedder,
) -> None:
    responses, _, ideas = synthetic.load()
    assert len(responses) == len(ideas) == 72
    found = synthetic.run(hashing, 0.4)
    assert (found["responses"], found["scored_responses"], found["ideas"]) == (72, 63, 14)
    shipped, strict = found["starts"]["data_driven"], found["starts"]["translation_threshold"]
    assert shipped["prior_source"] == "quantile"
    assert strict["prior_source"] == "registry" and strict["prior"] == 0.4
    assert shipped["centred"] and strict["centred"]
    for start in (shipped, strict):
        assert -1.0 <= start["ari"] <= 1.0
        assert start["grouped_responses"] + start["unique"] <= 72
    assert engine.with_threshold(hashing, 0.4).spec.threshold == 0.4
    assert hashing.spec.threshold is None


def test_neighbour_shares_count_translations_by_sentence() -> None:
    found = [[(1, 0.5), (2, 0.4)], [(0, 0.5)], [], []]
    alone = [[(2, 0.4)], [], [], []]  # the same, with each translation taken out
    shares = neighbours._shares(found, alone, ["s1", "s1", "s2", "s3"], range(4))
    assert shares == {
        "texts": 4,
        "found": 0.5,
        "first": 0.5,
        "none": 0.5,
        "precision": pytest.approx(2 / 3),
        "mean_neighbours": 0.75,
        "alone": 0.75,
    }


def test_neighbours_step_scores_the_engines_own_choice(
    test_split: Split, valid_split: Split, hashing: Embedder
) -> None:
    found = neighbours.run(hashing, test_split, valid_split, hashing)
    floor = hashing.spec.neighbour_floor
    assert found["most"] == 3 and found["floor"]["value"] == floor
    langs = SETTINGS["focus"]
    stats = threshold.pair_statistics(by_language(hashing, valid_split, langs, "centred"), langs)
    p99 = stats["pairs"]["other_cross_language"]["p99"]
    assert found["floor"]["other_cross_language_p99"] == p99
    assert found["floor"]["other_cross_language_at_or_above"] <= 0.02
    assert set(found["with_id"]["languages"]) == set(LANGUAGES) - {PIVOT}
    for entry in found["with_id"]["languages"].values():
        both, to_id, from_id = entry["both"], entry["to_id"], entry["from_id"]
        assert both["texts"] == 2 * to_id["texts"] == 2 * from_id["texts"] == 2 * len(test_split)
        assert both["found"] == pytest.approx((to_id["found"] + from_id["found"]) / 2)
        assert 0.0 <= both["first"] <= both["found"] <= 1.0
        # Taking the translation out can only leave more texts without a neighbour.
        assert both["none"] <= both["alone"] <= 1.0
        assert both["mean_neighbours"] <= 3
    assert set(found["with_id"]["macro"]) == {"focus", "local"}
    for name, setting in found["together"].items():
        assert setting["languages"] == list(SETTINGS[name])
        assert setting["all"]["texts"] == len(SETTINGS[name]) * len(test_split)
        assert setting["all"]["none"] <= setting["all"]["alone"]
    lonely = found["synthetic"]
    assert lonely["floor"] == floor and lonely["compared"] == 67 and lonely["scored"] == 63
    assert lonely["idea_in_another_language"] + lonely["idea_nowhere_else"] == 63
    assert lonely["idea_nowhere_else"] == 6  # data/synthetic/README.md
    assert lonely["same_idea"] <= lonely["neighbours"] and lonely["found"] <= 57


def test_synthetic_score_counts_responses_left_alone_as_groups_of_one() -> None:
    ideas = {"a": "x", "b": "x", "c": "y", "d": "noise-empty"}
    document = {
        "groups": [{"id": "g1", "members": ["a", "c", "d"]}],
        "unique": [{"response_id": "b"}],
        "generator": {
            "settings": {
                "threshold": {"value": 0.2, "prior": 0.25, "prior_source": "quantile"},
                "centre": {"applied": True},
            }
        },
    }
    found = synthetic.score(document, ideas)
    assert (found["groups"], found["grouped_responses"], found["unique"]) == (1, 3, 1)
    assert found["pair_recall"] == 0.0
    assert found["pair_precision"] == 0.0


def test_cost_sample_is_fixed_and_spans_languages(test_split: Split) -> None:
    first = cost.sample_sentences(test_split, seed=5)
    assert len(first) == cost.SENTENCES
    assert first == cost.sample_sentences(test_split, seed=5)
    assert first != cost.sample_sentences(test_split, seed=6)


def test_cost_paragraphs_join_eight_sentences_of_one_language(test_split: Split) -> None:
    paragraphs = cost.sample_paragraphs(test_split, seed=5)
    assert len(paragraphs) == cost.PARAGRAPHS
    every_block = {
        " ".join(test_split.texts[lang][start : start + cost.PARAGRAPH_SENTENCES])
        for lang in test_split.languages
        for start in range(0, len(test_split), cost.PARAGRAPH_SENTENCES)
    }
    assert set(paragraphs) <= every_block


@pytest.mark.parametrize("workload", ["sentences", "paragraphs"])
def test_cost_measurement_with_the_hash_backend(workload: str) -> None:
    result = cost.measure("hash", threads=1, cache_dir=None, seed=5, repeats=1, workload=workload)
    expected = cost.SENTENCES if workload == "sentences" else cost.PARAGRAPHS
    assert result["texts"] == expected
    assert result["peak_memory_bytes"] >= result["peak_rss_bytes"] > 0
    assert result["peak_memory_bytes"] >= result["baseline_memory_bytes"] > 0
    assert len(result["encode_seconds"]) == 1
    assert result["mean_tokens"] is None


def row(
    name: str,
    top1: float | list[float],
    peak_mb: float = 700,
    seconds: float = 6.0,
    synthetic_ari: float | None = 0.3,
    baseline: bool = False,
) -> dict[str, Any]:
    by_focus = top1 if isinstance(top1, list) else [top1] * 5
    return {
        "name": name,
        "baseline": baseline,
        "peak_memory_bytes": int(peak_mb * 1_000_000),
        "encode_1000_seconds": {"1": seconds * 2, "2": seconds},
        "retrieval_by_language": {
            lang: {"centred": {"mean": {"top1": value}}}
            for lang, value in zip(("ban", "bjn", "bug", "jv", "mad"), by_focus, strict=True)
        },
        "synthetic": None if synthetic_ari is None else {"data_driven": {"ari": synthetic_ari}},
    }


def test_models_are_listed_in_registry_order() -> None:
    order = engine.evaluated_models()
    assert engine.in_registry_order(reversed(order)) == order
    first, second = order[:2]
    assert engine.in_registry_order(["unknown", second, first]) == [first, second, "unknown"]


def test_choose_keeps_the_default_unless_a_model_passes_every_check() -> None:
    rows = [
        row("default", 0.80),
        row("big", 0.95, peak_mb=2100),
        row("slow", 0.95, seconds=45.0),
        row("one_language_worse", [0.99, 0.99, 0.79, 0.99, 0.99]),
        row("worse_on_synthetic", 0.90, synthetic_ari=0.2),
        row("not_run_on_synthetic", 0.90, synthetic_ari=None),
        row("hash", 0.99, peak_mb=90, baseline=True),
    ]
    chosen, reason = summary.choose(rows, "default")
    assert chosen["name"] == "default"
    assert "default" in reason
    checks = summary.checks(rows[5], rows[0])
    assert checks == {
        "fits_2_vcpus": True,
        "retrieves_better_than_default": True,
        "groups_synthetic_at_least_as_well": None,
    }


def test_choose_takes_the_best_model_that_passes_every_check() -> None:
    rows = [row("default", 0.80), row("better", 0.85), row("best", 0.90, synthetic_ari=0.31)]
    chosen, _ = summary.choose(rows, "default")
    assert chosen["name"] == "best"
    assert summary.fits(row("edge", 0.9, peak_mb=999.9, seconds=29.9))
    assert not summary.fits(row("edge", 0.9, peak_mb=1000))


def test_rounding_and_compact_lists() -> None:
    assert rounded({"a": [0.123456, 1, None, True]}) == {"a": [0.1235, 1, None, True]}
    text = dumps({"a": [1, 2], "b": {"c": "d"}})
    assert '"a": [1, 2]' in text
    with pytest.raises(ValueError):
        rounded(float("nan"))
