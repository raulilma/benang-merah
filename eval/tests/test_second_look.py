"""The second_look steps, offline: a toy reader, the engine's hash backend and small numbers."""

from __future__ import annotations

import json
import time
from collections.abc import Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from benang_merah import grouping
from benang_merah.embed import Embedder
from benang_merah.models import MODELS, RemoteFile
from benang_merah.responses import Response
from sklearn.metrics import average_precision_score

from benang_merah_eval import (
    engine,
    rules,
    run,
    second_look,
    second_look_cost,
    second_look_parity,
    second_models,
)
from benang_merah_eval.metrics import adjusted_rand_index, bootstrap_counts
from benang_merah_eval.nusax import FOCUS, PIVOT, load_split


class SharedWords(second_models.PairReader):
    """A toy second model: more shared words, a higher score, a little higher when the
    first text is the longer one, so that the order of a pair matters."""

    name = "shared-words"

    def __init__(self) -> None:
        self.asked: list[tuple[str, str]] = []

    def read(self, pairs: Sequence[tuple[str, str]]) -> np.ndarray:
        self.asked += pairs
        out = []
        for first, second in pairs:
            a, b = set(first.lower().split()), set(second.lower().split())
            out.append(10 * len(a & b) / max(len(a | b), 1) + 0.1 * (len(first) > len(second)))
        return np.array(out)


@pytest.fixture(scope="module")
def hashing() -> Embedder:
    return engine.load("hash")


@pytest.fixture(scope="module")
def synthetic(hashing: Embedder) -> tuple[rules.Case, tuple[str | None, ...], dict[str, Any]]:
    return rules.synthetic_case(hashing)


# The pinned files.


def test_every_file_is_pinned_and_the_exports_go_from_small_to_large() -> None:
    assert list(second_models.SECOND_MODELS) == [
        "mmarco-minilm",
        "gte-reranker",
        "bge-reranker",
        "mdeberta-nli",
    ]
    assert not set(second_models.SECOND_MODELS) & set(MODELS)
    for model in second_models.SECOND_MODELS.values():
        assert model.licence in {"Apache-2.0", "MIT"}
        assert [export.bits for export in model.candidates] == [8, 8, 16, 32]
        assert len(model.upstream_revision) == 40
        pinned = [model.tokenizer, *(f for export in model.candidates for f in export.files)]
        for file in pinned:
            assert len(file.revision) == 40 and len(file.sha256) == 64 and file.size > 0
        assert len({file.sha256 for file in pinned}) == len(pinned)
        if model.chosen is not None:
            assert model.export.path == model.chosen


def test_the_fingerprint_follows_the_chosen_file() -> None:
    for name, model in second_models.SECOND_MODELS.items():
        found = engine.fingerprint(name)
        assert found == second_models.fingerprint(name)
        assert model.tokenizer.sha256 in found
        if model.chosen is not None:
            others = [e for e in model.candidates if e.path != model.chosen]
            assert not any(export.onnx.sha256 in found for export in others)


def test_only_the_files_named_are_removed(tmp_path: Path) -> None:
    from benang_merah.download import local_path

    first, second = (RemoteFile("a/b", "r" * 40, f"onnx/{n}.onnx", 3, "0" * 64) for n in "xy")
    for file in (first, second):
        path = local_path(file, tmp_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"abc")
        path.with_name(path.name + ".verified").write_bytes(b"de")
    assert second_models.remove([first], tmp_path) == 5
    assert not local_path(first, tmp_path).exists()
    assert local_path(second, tmp_path).exists()


# Reading a pair.


def test_the_score_of_an_entailment_model_is_the_log_odds_of_entailment() -> None:
    logits = np.array([[2.0, 0.5, -1.0]])
    p = np.exp(logits[0]) / np.exp(logits[0]).sum()
    assert second_models.log_odds(logits, "entailment") == pytest.approx(np.log(p[0] / (1 - p[0])))
    assert second_models.log_odds(np.array([[-3.5]]), "reranker") == -3.5
    with pytest.raises(ValueError, match="one output"):
        second_models.log_odds(logits, "reranker")
    with pytest.raises(ValueError, match="three outputs"):
        second_models.log_odds(np.array([[1.0]]), "entailment")


def test_a_remembering_reader_reads_each_ordered_pair_once() -> None:
    toy = SharedWords()
    reader = second_models.RememberingReader(toy)
    pairs = [("a b", "a"), ("a", "a b"), ("a b", "a")]
    first = reader.read(pairs)
    assert first.tolist() == SharedWords().read(pairs).tolist()
    assert reader.read(pairs).tolist() == first.tolist()
    assert toy.asked == pairs[:2]


def test_a_pair_is_read_in_both_orders_and_in_every_text_of_both() -> None:
    texts = [["a b", "c d e"], ["a c"], ["z"]]
    reader = SharedWords()
    found = second_look.read_pairs(reader, texts, np.array([[0, 1], [1, 2]]))
    ordered = [("a b", "a c"), ("a c", "a b"), ("c d e", "a c"), ("a c", "c d e")]
    assert reader.asked == [*ordered, ("a c", "z"), ("z", "a c")]
    assert found[0] == pytest.approx(SharedWords().read(ordered).mean())
    assert second_look.read_pairs(reader, texts, np.zeros((0, 2), dtype=int)).size == 0


def test_the_texts_read_are_the_ones_the_engine_reads() -> None:
    responses = (
        Response(id="a", wikithon="w", text={"jv": " aku ", "id": "saya", "en": ""}),
        Response(id="b", wikithon="w", text={"ban": "\u1b05\u1b13\u1b38", "id": "aku"}),
    )
    empty = np.zeros((2, 3))
    fields = {"a": ("jv", "id"), "b": ("id",)}
    case = rules.Case(responses, empty, False, (), {"centre": False, "fields": fields})
    assert second_look.texts_read(case) == [["aku", "saya"], ["aku"]]
    everything = rules.Case(responses, empty, False, (), {"centre": False})
    latin = second_look.texts_read(everything)[1][0]
    assert latin.isascii() and latin  # Balinese script, read in Latin letters


def test_the_reader_gives_the_model_both_texts_as_its_tokenizer_joins_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import onnxruntime
    from tokenizers import Tokenizer, models, pre_tokenizers, processors

    words = {word: number for number, word in enumerate(["<s>", "</s>", "<unk>", "a", "b", "c"])}
    tokenizer = Tokenizer(models.WordLevel(words, unk_token="<unk>"))
    tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
    tokenizer.post_processor = processors.TemplateProcessing(
        single="<s> $A </s>",
        pair="<s> $A </s> </s> $B:1 </s>:1",
        special_tokens=[("<s>", 0), ("</s>", 1)],
    )
    tokenizer.save(str(tmp_path / "tokenizer.json"))
    levels = []

    class Session:
        """Fails with every optimisation on, like a 16-bit export can, then answers with
        the number of tokens."""

        def __init__(self, path: str, sess_options: Any, providers: list[str]) -> None:
            levels.append(sess_options.graph_optimization_level)
            assert sess_options.intra_op_num_threads == 3
            if len(levels) == 1:
                raise RuntimeError("no kernel for this fusion")
            self.fed: list[dict[str, np.ndarray]] = []

        def get_inputs(self) -> list[SimpleNamespace]:
            names = ("input_ids", "attention_mask", "token_type_ids")
            return [SimpleNamespace(name=name, type="tensor(int64)") for name in names]

        def get_outputs(self) -> list[SimpleNamespace]:
            return [SimpleNamespace(name="logits")]

        def run(self, names: list[str], feeds: dict[str, np.ndarray]) -> list[np.ndarray]:
            assert names == ["logits"]
            self.fed.append(feeds)
            return [np.array([[feeds["input_ids"].shape[1]]], dtype=np.float16)]

    monkeypatch.setattr(onnxruntime, "InferenceSession", Session)
    monkeypatch.setattr(second_models, "fetch", lambda file, *_, **__: tmp_path / file.path)
    model = second_models.get("mmarco-minilm")
    reader = second_models.OnnxPairReader(model, model.candidates[0], tmp_path, threads=3)
    assert reader.graph_optimization == "basic"
    basic = onnxruntime.GraphOptimizationLevel.ORT_ENABLE_BASIC
    assert levels == [onnxruntime.GraphOptimizationLevel.ORT_ENABLE_ALL, basic]
    assert reader.read([("a b", "c"), ("c", "a b")]).tolist() == [7.0, 7.0]
    first, second = reader._session.fed
    assert first["input_ids"].tolist() == [[0, 3, 4, 1, 1, 5, 1]]
    assert first["token_type_ids"].tolist() == [[0, 0, 0, 0, 0, 1, 1]]
    assert first["attention_mask"].tolist() == [[1] * 7]
    assert second["input_ids"].tolist() == [[0, 5, 1, 1, 3, 4, 1]]
    assert (reader.calls, reader.tokens) == (2, 14)
    assert reader.read([("a " * 900, "b " * 900)]).tolist() == [second_models.MAX_TOKENS]
    ids = reader._session.fed[-1]["input_ids"][0].tolist()
    assert ids.count(3) == ids.count(4) == (second_models.MAX_TOKENS - 4) / 2
    # Several pairs read at the same time keep their order, one model call for each.
    pairs = [("a " * n, "b " * (n % 3)) for n in range(1, 40)]
    several = second_models.OnnxPairReader(
        model, model.candidates[0], tmp_path, threads=3, workers=4
    )
    assert several.read(pairs).tolist() == [n + n % 3 + 4 for n in range(1, 40)]
    assert several.calls == len(several._session.fed) == len(pairs)
    assert several.tokens == sum(n + n % 3 + 4 for n in range(1, 40))


# The line.


def test_the_line_keeps_the_median_and_puts_the_percentile_on_the_floor() -> None:
    line = second_look.Line(-0.01, 0.28, second_median=-9.0, second_percentile=-4.0)
    found = line.similarity(np.array([-9.0, -4.0, -6.5, 80.0, -90.0]))
    assert found.tolist() == pytest.approx([-0.01, 0.28, 0.135, 1.0, -1.0])
    flat = second_look.Line(-0.01, 0.28, 1.0, 1.0)
    with pytest.raises(ValueError, match="one score"):
        flat.similarity(np.array([1.0]))


def test_the_line_is_drawn_from_different_sentences_in_every_two_languages() -> None:
    valid = load_split("valid")
    pairs = second_look.different_sentences(valid, seed=5)
    langs = (PIVOT, *FOCUS)
    assert len(pairs) == 15 * second_look.SENTENCE_PAIRS
    assert pairs == second_look.different_sentences(valid, seed=5)
    start = 0
    for i, first in enumerate(langs):
        for second in langs[i + 1 :]:
            part = pairs[start : start + second_look.SENTENCE_PAIRS]
            assert len(set(part)) > 0.98 * len(part)  # a sentence or two is there twice
            for left, right in part:
                rows = [n for n, text in enumerate(valid.texts[first]) if text == left]
                others = [n for n, text in enumerate(valid.texts[second]) if text == right]
                assert any(a != b for a in rows for b in others)
            start += second_look.SENTENCE_PAIRS


def test_the_lines_can_be_read_back_from_a_result(hashing: Embedder) -> None:
    lines, about = second_look.draw_lines(hashing, SharedWords(), load_split("valid"), seed=5)
    again = second_look.lines_from(json.loads(json.dumps({"line": about})))
    assert again == lines
    assert lines["centred"].floor == hashing.spec.group_floor
    assert lines["raw"].floor == hashing.spec.raw_group_floor


# Which pairs are read, and the grouping.


def test_the_nearest_pairs_leave_copies_out_and_name_each_pair_once() -> None:
    rng = np.random.default_rng(4)
    vectors = rng.normal(size=(12, 5))
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    sims = grouping.similarity_matrix(vectors)
    copies = [(0, 3, 7)]
    found = [tuple(pair) for pair in second_look.nearest_pairs(sims, copies, count=3)]
    assert found == sorted(set(found)) and all(a < b for a, b in found)
    expected = set()
    for row in range(12):
        others = [o for o in range(12) if o != row and not {o, row} <= {0, 3, 7}]
        for other in sorted(others, key=lambda o: (-sims[row, o], o))[:3]:
            expected.add((min(row, other), max(row, other)))
    assert set(found) == expected
    assert len(second_look.nearest_pairs(sims, count=11)) == 12 * 11 / 2
    assert second_look.nearest_pairs(np.ones((3, 3)), [(0, 1, 2)]).shape == (0, 2)


def test_grouping_a_matrix_gives_the_groups_of_the_engine(
    synthetic: tuple[rules.Case, tuple[str | None, ...], dict[str, Any]],
) -> None:
    case = synthetic[0]
    assert case.copies
    for floor in (0.05, 0.2):
        for copies in ((), case.copies):
            expected = grouping.group(case.vectors, "auto", None, floor=floor, copies=copies)
            labels, threshold = second_look.group_similarities(expected.sims, floor, copies)
            assert labels.tolist() == expected.labels.tolist()
            assert threshold == expected.threshold.value


def test_only_the_pairs_read_change(
    hashing: Embedder, synthetic: tuple[rules.Case, tuple[str | None, ...], dict[str, Any]]
) -> None:
    case = synthetic[0]
    lines, _ = second_look.draw_lines(hashing, SharedWords(), load_split("valid"), seed=5)
    look = second_look.SecondLook(SharedWords(), lines)
    sims, pairs = look.similarities(case)
    before = grouping.similarity_matrix(case.vectors)
    read = np.zeros_like(before, dtype=bool)
    read[pairs[:, 0], pairs[:, 1]] = read[pairs[:, 1], pairs[:, 0]] = True
    assert np.array_equal(sims[~read], before[~read])
    # A score counts both ways round. The rest is the engine's own product, which on some
    # CPUs differs from its transpose in the last bit.
    assert np.array_equal(sims[read], sims.T[read])
    assert np.allclose(sims, sims.T, rtol=0, atol=1e-12)
    assert np.abs(sims).max() <= 1.0
    a, b = pairs[0]
    texts = second_look.texts_read(case)
    score = second_look.read_pairs(SharedWords(), texts, pairs[:1])
    assert sims[a, b] == lines["centred"].similarity(score)[0]


# Average precision and the intervals over ideas.


def toy_pairs(rng: np.random.Generator, count: int = 24, ideas: int = 6) -> second_look.ScoredPairs:
    left, right = np.triu_indices(count, k=1)
    numbers = np.concatenate([np.arange(ideas), rng.integers(0, ideas, size=count - ideas)])
    langs = np.array(["id", "jv", "en"])[rng.integers(0, 3, size=count)]
    return second_look.ScoredPairs(np.arange(count), numbers, left, right, langs)


def test_average_precision_is_the_usual_one_with_weights_and_ties() -> None:
    rng = np.random.default_rng(8)
    pairs = toy_pairs(rng)
    scores = np.round(rng.normal(size=len(pairs.left)) + pairs.same_idea, 1)  # many ties
    counts = rng.integers(0, 3, size=(5, 6))
    weights = np.concatenate([np.ones((1, len(scores))), pairs.weights(counts)])
    found = second_look.average_precision(scores, pairs.same_idea, weights)
    for value, weight in zip(found, weights, strict=True):
        if (weight * pairs.same_idea).sum():
            expected = average_precision_score(pairs.same_idea, scores, sample_weight=weight)
            assert value == pytest.approx(expected)
        else:
            assert np.isnan(value)


def test_a_resample_draws_an_idea_with_all_its_proposals() -> None:
    rng = np.random.default_rng(3)
    pairs = toy_pairs(rng)
    labels = rng.integers(0, 9, size=24)
    linked = labels[pairs.left] == labels[pairs.right]
    counts = np.vstack([np.ones(6, dtype=int), rng.integers(0, 3, size=(8, 6))])
    found = second_look.grouping_scores(pairs.same_idea, linked, pairs.weights(counts))
    for row, drawn in enumerate(counts):
        # One line per proposal and draw of its idea; two draws of one idea make no pairs.
        items = [
            (idea, copy, proposal)
            for idea, times in enumerate(drawn)
            for copy in range(times)
            for proposal in np.flatnonzero(pairs.ideas == idea)
        ]
        kept = [
            (a, b)
            for x, a in enumerate(items)
            for b in items[x + 1 :]
            if a[0] != b[0] or a[1] == b[1]
        ]
        shared = sum(a[0] == b[0] for a, b in kept)
        joined = sum(labels[a[2]] == labels[b[2]] for a, b in kept)
        hits = sum(a[0] == b[0] and labels[a[2]] == labels[b[2]] for a, b in kept)
        assert found["precision"][row] == pytest.approx(hits / joined, nan_ok=True)
        assert found["recall"][row] == pytest.approx(hits / shared)
        assert found["f1"][row] == pytest.approx(2 * hits / (shared + joined))
    truth = [int(idea) for idea in pairs.ideas]
    assert found["ari"][0] == pytest.approx(adjusted_rand_index(truth, labels.tolist()))
    usual = rules.pair_scores([str(t) for t in truth], labels, np.ones((1, 24)))
    for key in ("precision", "recall", "f1", "ari"):
        assert found[key][0] == pytest.approx(usual[key][0])


def test_the_ranking_compares_the_last_model_with_the_first() -> None:
    rng = np.random.default_rng(6)
    pairs = toy_pairs(rng)
    noise = rng.normal(size=len(pairs.left))
    found = second_look.rank(pairs, {"weak": noise, "strong": noise + 3 * pairs.same_idea}, seed=2)
    assert found["pairs"]["all"] == {"pairs": 276, "same_idea": int(pairs.same_idea.sum())}
    for key in ("pairs", "same_idea"):
        parts = [found["pairs"][kind][key] for kind in ("one_language", "two_languages")]
        assert sum(parts) == found["pairs"]["all"][key]
    for kind in second_look.PAIR_KINDS:
        weak, strong = (found["average_precision"][name][kind] for name in ("weak", "strong"))
        assert found["difference"][kind]["value"] == pytest.approx(strong["value"] - weak["value"])
        low, high = found["difference"][kind]["interval"]
        assert 0 < low <= high <= 1
        assert weak["interval"][0] <= weak["value"] <= weak["interval"][1]
    alone = second_look.rank(pairs, {"weak": noise}, seed=2)
    assert "difference" not in alone
    assert alone["average_precision"]["weak"] == found["average_precision"]["weak"]


def test_chunks_do_not_change_the_resamples(monkeypatch: pytest.MonkeyPatch) -> None:
    pairs = toy_pairs(np.random.default_rng(1))

    def total(weights: np.ndarray) -> np.ndarray:
        return np.stack([weights.sum(axis=1), weights @ pairs.same_idea])

    monkeypatch.setattr(second_look, "RESAMPLES", 50)
    monkeypatch.setattr(second_look, "CHUNK", 7)
    found = second_look.resampled(pairs, 4, total)
    whole = total(pairs.weights(bootstrap_counts(6, 50, 4)))
    assert np.array_equal(found, whole)


# The verdict.


def verdict_with(**changes: Any) -> dict[str, Any]:
    shipped = {"in_groups": 8.0, "largest": 2}
    synthetic = {
        "rules": {second_look.SECOND: {"precision": changes.get("precision", 0.80)}},
        "over_ideas": {"f1_minus_shipped_interval": changes.get("interval", [0.01, 0.3])},
    }
    unrelated = {
        kind: {second_look.SHIPPED: shipped, second_look.SECOND: dict(shipped)}
        for kind in second_look.KINDS
    }
    unrelated["words"][second_look.SECOND].update(changes.get("words", {}))
    copies = {
        "copies_2": {"rules": {second_look.SECOND: {"together": changes.get("kept", [True])}}}
    }
    nusax = {
        name: {"rules": {second_look.SHIPPED: {"ari": 0.8}, second_look.SECOND: {"ari": 0.8}}}
        for name in second_look.nusax_settings()
    }
    nusax["bug"]["rules"][second_look.SECOND]["ari"] = changes.get("bug", 0.8)
    return second_look.verdict(synthetic, unrelated, copies, nusax)


def test_the_verdict_needs_every_criterion() -> None:
    assert verdict_with()["meets_1_to_3"]
    assert list(second_look.nusax_settings()) == ["focus", "bug", "mad"]
    failing: list[tuple[dict[str, Any], str]] = [
        ({"interval": [0.0, 0.3]}, "f1_above_shipped"),
        ({"interval": None}, "f1_above_shipped"),
        ({"precision": 0.79}, "precision_enough"),
        ({"precision": None}, "precision_enough"),
        ({"words": {"in_groups": 8.1}}, "no_guard_worse"),
        ({"words": {"largest": 3}}, "no_guard_worse"),
        ({"kept": [True, False]}, "no_guard_worse"),
        ({"bug": 0.79}, "no_guard_worse"),
    ]
    for changes, criterion in failing:
        found = verdict_with(**changes)
        assert not found[criterion] and not found["meets_1_to_3"], changes
        others = {"f1_above_shipped", "precision_enough", "no_guard_worse"} - {criterion}
        assert all(found[other] for other in others), changes
    assert not verdict_with(words={"largest": 3})["guards"]["unrelated_words"]
    assert verdict_with(words={"in_groups": 2.0, "largest": 0})["meets_1_to_3"]


# The file check.


def test_the_probe_pairs_are_translations_then_different_sentences() -> None:
    valid = load_split("valid")
    pairs = second_look_parity.probe_pairs(valid, run.SEED)
    assert len(pairs) == 2 * second_look_parity.PAIRS == 400
    assert pairs == second_look_parity.probe_pairs(valid, run.SEED)
    langs = (PIVOT, *FOCUS)

    def rows(text: str) -> set[tuple[str, int]]:
        return {(lg, n) for lg in langs for n, found in enumerate(valid.texts[lg]) if found == text}

    for number, (first, second) in enumerate(pairs):
        ends = [(a, b) for a in rows(first) for b in rows(second)]
        same = number < second_look_parity.PAIRS
        assert any(a[0] != b[0] and (a[1] == b[1]) is same for a, b in ends)


def test_an_export_matches_only_with_a_high_correlation_and_real_numbers() -> None:
    upstream = np.arange(20, dtype=np.float64)
    assert second_look_parity.compare(2 * upstream + 1, upstream)["passes"]
    assert not second_look_parity.compare(upstream[::-1], upstream)["passes"]
    broken = upstream.copy()
    broken[3] = np.nan
    found = second_look_parity.compare(broken, upstream)
    assert found["pearson"] is None and not found["passes"]


def test_the_export_used_passed_on_every_cpu_it_was_checked_on() -> None:
    model = second_models.get("mdeberta-nli")

    def run_with(*passes: bool) -> dict[str, Any]:
        checks = [
            {**second_models.describe_export(export), "passes": passed}
            for export, passed in zip(model.candidates, passes, strict=False)
        ]
        return {"checks": checks}

    paths = [export.path for export in model.candidates]
    choose = second_look_parity.choose
    assert choose(model.name, [run_with(True, True)]) == paths[0]
    assert choose(model.name, [run_with(True, True), run_with(False, True)]) == paths[1]
    assert choose(model.name, [run_with(True, False), run_with(False, True)]) is None
    both = [run_with(True, False), run_with(False, False, True)]
    assert choose(model.name, both) == paths[2]
    assert choose(model.name, [run_with(False, False, False, False)]) is None


# A whole run, and the cost.


def test_a_run_judges_the_shipped_rule_and_the_second_look(
    hashing: Embedder, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(second_look, "RESAMPLES", 200)
    monkeypatch.setattr(rules, "RESAMPLES", 200)
    monkeypatch.setattr(rules, "SHUFFLES", 1)
    monkeypatch.setattr(second_look, "SENTENCE_PAIRS", 50)
    monkeypatch.setattr(second_look, "nusax_settings", lambda: {"bug": (PIVOT, "bug")})
    test, valid = load_split("test"), load_split("valid")
    toy = SharedWords()
    found = second_look.run(hashing, toy, test, valid, 11, lambda message: None)
    json.dumps(found, allow_nan=False)
    assert len(set(toy.asked)) == len(toy.asked)
    assert found["line"]["pairs"] == 15 * 50
    # Both rules are scored on the same 63 proposals, and the shipped one is the engine's.
    synthetic = found["synthetic"]
    assert len(synthetic["scored"]) == 63 and synthetic["ideas"] == 14
    assert set(synthetic["rules"]) == {second_look.SHIPPED, second_look.SECOND}
    assert found["ranking"]["pairs"]["all"] == {"pairs": 1953, "same_idea": 180}
    assert synthetic["same_idea_pairs"]["pairs"] == 180
    assert 0 < synthetic["same_idea_pairs"]["read"] <= 180
    assert {len(values) for values in found["scores"].values()} == {1953}
    used = synthetic["rules"][second_look.SECOND]
    assert used["threshold"] >= used["floor"] == hashing.spec.group_floor
    at = next(row for row in synthetic["sweep"] if row["threshold"] == round(used["threshold"], 2))
    assert at["f1"] == pytest.approx(used["f1"])
    # Every guard is there, with the proposals in groups counted.
    assert {name: entry["versions"] for name, entry in found["unrelated"].items()} == {
        "original": 1,
        "words": 1,
        "order": 1,
    }
    for entry in found["no_structure"].values():
        for grouped in entry["rules"].values():
            assert grouped["in_groups"] == entry["proposals"] - grouped["unique"]
    assert set(found["copies"]) == {"copies_2", "copies_10", "copies_30", "synthetic"}
    assert found["verdict"]["guards"]["copies"]
    assert set(found["nusax"]["bug"]["rules"]) == {second_look.SHIPPED, second_look.SECOND}
    assert found["nusax"]["bug"]["languages"] == ["id", "bug"]


def test_a_reference_has_only_the_ranking(
    hashing: Embedder, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(second_look, "RESAMPLES", 100)
    found = second_look.reference(hashing, seed=11)
    assert set(found) == {"scored", "ranking", "scores"}
    assert list(found["ranking"]["average_precision"]) == ["hash"]
    assert len(found["scores"]["hash"]) == 1953


def test_the_cost_run_groups_as_the_measures_do(
    hashing: Embedder, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    records = second_look_cost.recombined()
    assert len(records) == 1000 and set(records[0]) == {"id", "wikithon", "text", "created"}
    source = tmp_path / "responses.jsonl"
    source.write_text("".join(json.dumps(r) + "\n" for r in records[:60]), encoding="utf-8")

    class Counting(SharedWords):
        calls = 0
        tokens = 0

        def read(self, pairs: Sequence[tuple[str, str]]) -> np.ndarray:
            self.calls += len(pairs)
            self.tokens += 7 * len(pairs)
            return super().read(pairs)

    lines, about = second_look.draw_lines(hashing, SharedWords(), load_split("valid"), seed=5)
    recorded = {"models": {"toy": {"result": {"line": about}}}}
    (tmp_path / "second_look.json").write_text(json.dumps(recorded), encoding="utf-8")
    monkeypatch.setattr(second_look_cost, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(engine, "default_model", lambda: "hash")
    monkeypatch.setattr(second_models, "load", lambda *_, **__: Counting())
    started = time.time() - 5
    found = second_look_cost.measure("toy", source, 2, None, started)
    json.dumps(found, allow_nan=False)

    responses = engine.wikithon_responses(source)
    case, document = rules.pipeline_case(responses, rules.wikithon(), hashing)
    context = rules.Context(hashing, {}, 0)
    labels, used = second_look.SecondLook(SharedWords(), lines).rule(case, context)
    assert found["proposals"] == 60 and found["compared"] == len(case.responses)
    assert found["groups"] == rules.sizes_of(labels)["groups"]
    assert found["groups_as_shipped"] == len(document["groups"])
    assert found["pairs_read"] == used["pairs_read"]
    assert found["model_calls"] >= 2 * found["pairs_read"] and found["mean_tokens"] == 7
    # The time counts from the start of the process, and the stages add up to it.
    seconds = found["seconds"]
    assert seconds["total"] >= 5
    parts = sum(value for stage, value in seconds.items() if stage != "total")
    assert parts == pytest.approx(seconds["total"], abs=0.01)
    assert found["peak_memory_bytes"] == max(found["peak_memory_by_stage_bytes"].values()) > 0

    shipped = second_look_cost.measure(None, source, 2, None, time.time())
    assert shipped["groups_as_shipped"] == found["groups_as_shipped"]
    assert "pairs_read" not in shipped
    with pytest.raises(RuntimeError, match="run the second_look step first"):
        second_look_cost.measure("another", source, 2, None, time.time())


def test_the_cost_criteria_take_the_median() -> None:
    def one(seconds: float, peak: int) -> dict[str, Any]:
        return {"seconds": {"total": seconds}, "peak_memory_bytes": peak}

    found = second_look_cost.summarise([one(590, 990), one(700, 995), one(599, 2_000_000_000)])
    assert found["seconds"] == 599 and found["peak_memory_bytes"] == 995
    assert found["under_10_minutes"] and found["under_1_gb"]
    found = second_look_cost.summarise([one(600, 1_000_000_000)])
    assert not found["under_10_minutes"] and not found["under_1_gb"]


def test_the_steps_know_which_models_they_take() -> None:
    names = list(second_models.SECOND_MODELS)
    assert run.second_step_models("second_look") == [*names, "e5-small", "e5-large-instruct"]
    assert run.second_step_models("second_look_cost") == names
    assert not set(run.SECOND_STEPS) & set(run.MODEL_STEPS)
    with pytest.raises(ValueError, match="runs only for"):
        run.evaluate_second("hash", "second_look_cost", None)
