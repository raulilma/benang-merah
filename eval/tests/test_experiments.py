"""The experiments, run offline on the engine's hash backend."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from benang_merah_eval import ablation, cost, engine, explorer, retrieval, summary, threshold
from benang_merah_eval.embeddings import cached_vectors, encode_split
from benang_merah_eval.jsonio import dumps, rounded
from benang_merah_eval.metrics import retrieval_ranks
from benang_merah_eval.nusax import LANGUAGES, LOCAL, Split, load_split


def quiet(_: str) -> None:
    return None


@pytest.fixture(scope="module")
def test_split() -> Split:
    return load_split("test")


@pytest.fixture(scope="module")
def hash_vectors(
    test_split: Split, tmp_path_factory: pytest.TempPathFactory
) -> dict[str, np.ndarray]:
    work = tmp_path_factory.mktemp("work")
    return encode_split(
        engine.load("hash"),
        engine.fingerprint("hash"),
        test_split,
        test_split.languages,
        work_dir=work,
        log=quiet,
    )


def test_registry_models_are_all_evaluated_and_hash_is_a_baseline() -> None:
    names = engine.evaluated_models()
    assert engine.default_model() in names
    assert "hash" in names and engine.is_baseline("hash")
    assert not engine.is_baseline(engine.default_model())
    card = engine.model_card(engine.default_model())
    assert card["onnx"]["bytes"] > 0 and card["licence"]


def test_retrieval_reports_every_language_and_macro_groups(
    hash_vectors: dict[str, np.ndarray],
) -> None:
    result = retrieval.evaluate(hash_vectors, LANGUAGES)
    assert set(result["languages"]) == set(LANGUAGES) - {"id"}
    for group in ("focus", "local", "all"):
        macro = result["macro"][group]
        assert 0.0 <= macro["to_id"]["top1"] <= macro["to_id"]["top5"] <= 1.0
    assert result["macro"]["all"]["languages"][-1] == "en"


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


def test_threshold_calibration_on_the_validation_split() -> None:
    valid = load_split("valid")
    embedder = engine.load("hash")
    vectors = {lang: embedder.encode(list(valid.texts[lang])) for lang in valid.languages}
    result = threshold.calibrate(vectors, ("id", "jv", "ban"))
    pairs = result["pairs"]
    assert pairs["parallel"]["count"] == 100 * 3
    assert pairs["other_same_language"]["count"] == 3 * 100 * 99 // 2
    assert pairs["other_cross_language"]["count"] == 3 * 100 * 99
    assert sum(result["histogram"]["parallel"]) == 300
    assert 0.0 <= result["pair_f1"]["threshold"] <= 1.0
    assert set(result["parallel_with_id"]) == {"jv", "ban"}
    full = threshold.run(vectors)
    assert full["recommended"]["threshold"] == full["pairs"]["focus"]["pair_f1"]["threshold"]
    assert full["pairs"]["all"]["pairs"]["parallel"]["count"] == 100 * 66


def test_glossing_only_touches_local_languages() -> None:
    transform = ablation.glossing({"ban": {"tiang": ("saya",)}})
    assert transform("ban", "Tiang demen") == "Tiang demen (saya)"
    assert transform("ban", "Demen") == "Demen"
    assert transform("id", "Tiang listrik") == "Tiang listrik"


def test_ablation_compares_glosses_off_and_on(
    test_split: Split, hash_vectors: dict[str, np.ndarray], tmp_path: Path
) -> None:
    lexicons = ablation.load_lexicons()
    glossed = encode_split(
        engine.load("hash"),
        engine.fingerprint("hash"),
        test_split,
        LOCAL,
        variant="glossed",
        transform=ablation.glossing(lexicons),
        work_dir=tmp_path,
        log=quiet,
    )
    result = ablation.run(test_split, hash_vectors, glossed, lexicons)
    for lang in ("ban", "bug"):
        found = result["languages"][lang]
        assert 0.0 < found["coverage"]["covered"] < 1.0
        change = found["change"]["to_id"]["top1"]
        assert change == pytest.approx(found["on"]["to_id"]["top1"] - found["off"]["to_id"]["top1"])
    off = retrieval.evaluate(hash_vectors, LANGUAGES)
    assert result["macro"]["focus"]["off"] == off["macro"]["focus"]["mean"]


def test_explorer_neighbours_are_in_other_languages(
    test_split: Split, hash_vectors: dict[str, np.ndarray]
) -> None:
    data = explorer.build(test_split, hash_vectors, engine.model_card("hash"), 0.5, seed=4)
    assert len(data["entries"]) == explorer.EXPLORER_SENTENCES
    for entry in data["entries"]:
        assert set(entry["neighbours"]) == set(LANGUAGES)
        for lang, found in entry["neighbours"].items():
            assert len(found) == explorer.NEIGHBOURS
            assert all(n["lang"] != lang for n in found)
            assert all(n["lang"] in data["sentences"][n["id"]] for n in found)
    assert data["attribution"]["licence"] == "CC BY-SA 4.0"
    size = len(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    assert size < 300_000


def test_explorer_ranks_agree_with_retrieval(
    test_split: Split, hash_vectors: dict[str, np.ndarray]
) -> None:
    data = explorer.build(test_split, hash_vectors, engine.model_card("hash"), 0.5, seed=4)
    position = {sentence: i for i, sentence in enumerate(test_split.ids)}
    for lang in ("ban", "bug", "en"):
        ranks = retrieval_ranks(hash_vectors[lang], hash_vectors["id"])
        for entry in data["entries"]:
            found = entry["to_id"][lang]
            assert found["rank"] == ranks[position[entry["id"]]]
            assert (found["nearest"] == entry["id"]) == (found["rank"] == 1)
            assert "id" in data["sentences"][found["nearest"]]
    assert "id" not in data["entries"][0]["to_id"]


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


def row(name: str, score: float, peak: int, baseline: bool = False) -> dict[str, Any]:
    return {"name": name, "score": score, "peak_memory_bytes": peak, "baseline": baseline}


def test_choose_prefers_the_best_model_that_fits() -> None:
    rows = [
        row("big", 0.9, 3 << 30),
        row("mid", 0.8, 700 << 20),
        row("small", 0.7, 300 << 20),
        row("hash", 0.95, 100 << 20, baseline=True),
    ]
    chosen, _ = summary.choose(rows)
    assert chosen["name"] == "mid"


def test_choose_prefers_less_memory_on_a_near_tie() -> None:
    rows = [row("mid", 0.805, 700 << 20), row("small", 0.8, 300 << 20)]
    chosen, reason = summary.choose(rows)
    assert chosen["name"] == "small"
    assert "mid" in reason


def test_choose_falls_back_to_the_smallest_when_nothing_fits() -> None:
    rows = [row("big", 0.9, 3 << 30), row("bigger", 0.95, 4 << 30)]
    chosen, _ = summary.choose(rows)
    assert chosen["name"] == "big"


def test_rounding_and_compact_lists() -> None:
    assert rounded({"a": [0.123456, 1, None, True]}) == {"a": [0.1235, 1, None, True]}
    text = dumps({"a": [1, 2], "b": {"c": "d"}})
    assert '"a": [1, 2]' in text
    with pytest.raises(ValueError):
        rounded(float("nan"))
