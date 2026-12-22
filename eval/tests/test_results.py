"""The committed results agree with the engine's registry and with the write-up."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from benang_merah import models as registry
from sklearn.metrics import average_precision_score

from benang_merah_eval import (
    aksara,
    engine,
    loraxbench,
    report,
    second_look,
    second_look_cost,
    second_look_parity,
    second_models,
    summary,
    synthetic,
)
from benang_merah_eval.jsonio import read_json, rounded
from benang_merah_eval.metrics import CONFIDENCE, RESAMPLES
from benang_merah_eval.paths import EVAL_ROOT, RESULTS_DIR
from benang_merah_eval.run import SECOND_REFERENCE, SEED


def test_fill_replaces_only_the_marked_tables() -> None:
    document = "Intro\n\n<!-- table: a -->\n| old |\n|---|\n\nText\n| kept |"
    filled = report.fill(document, {"a": "| new |\n|---|"})
    assert filled == "Intro\n\n<!-- table: a -->\n| new |\n|---|\n\nText\n| kept |"
    assert report.markers(document) == ["a"]
    with pytest.raises(KeyError):
        report.fill(document, {})


def test_the_registry_holds_no_grouping_threshold() -> None:
    # The translation thresholds are a ceiling for grouping by idea, not a start
    # (docs/evaluation.md), so the engine starts its search from the data.
    for name in engine.evaluated_models():
        assert engine.model_card(name)["registry_threshold"] is None


def test_each_neighbour_floor_is_the_99th_percentile_that_experiment_b_measured() -> None:
    found = read_json(RESULTS_DIR / "threshold.json")["models"]
    for name in engine.evaluated_models():
        pairs = found[name]["result"]["settings"]["focus"]["centred"]["pairs"]
        p99 = pairs["other_cross_language"]["p99"]
        assert registry.get_model(name).neighbour_floor == round(p99, 2), name
    measured = read_json(RESULTS_DIR / "neighbours.json")["models"]
    assert engine.default_model() in measured
    for name, entry in measured.items():
        assert entry["model"] == engine.model_card(name)
        assert entry["environment"]["code_changed_since_commit"] is False
        floor = entry["result"]["floor"]
        assert floor["value"] == registry.get_model(name).neighbour_floor
        pairs = found[name]["result"]["settings"]["focus"]["centred"]["pairs"]
        assert floor["other_cross_language_p99"] == pytest.approx(
            pairs["other_cross_language"]["p99"], abs=1e-3
        )


def test_each_group_floor_follows_the_rule_of_the_neighbour_floor() -> None:
    # The 99th percentile of different sentences in different languages, on
    # centred and on raw vectors. A model gets a floor once its grouping has
    # been measured with it, and the grouping results say which floor they used.
    found = read_json(RESULTS_DIR / "threshold.json")["models"]
    grouped = read_json(RESULTS_DIR / "grouping.json")["models"]
    assert registry.get_model(engine.default_model()).group_floor is not None
    for name in engine.evaluated_models():
        spec = registry.get_model(name)
        for variant, floor in (("centred", spec.group_floor), ("raw", spec.raw_group_floor)):
            if floor is not None:
                pairs = found[name]["result"]["settings"]["focus"][variant]["pairs"]
                assert floor == round(pairs["other_cross_language"]["p99"], 2), (name, variant)
            for setting in grouped[name]["result"]["settings"].values():
                for run in setting[variant]["auto"]["runs"]:
                    assert run.get("floor") == floor, (name, variant)


def test_the_method_comparison_starts_from_the_engines_own_results() -> None:
    # methods.json groups the same vectors as grouping.json and synthetic.json,
    # so its engine rows must give their numbers again, to the last digit.
    model = engine.default_model()
    entry = read_json(RESULTS_DIR / "methods.json")["models"][model]
    assert entry["model"] == engine.model_card(model)
    assert entry["environment"]["code_changed_since_commit"] is False
    found = entry["result"]
    threshold = read_json(RESULTS_DIR / "threshold.json")["models"][model]["result"]
    assert found["translation_threshold"] == threshold["translation_threshold"]["centred"]
    # The engine as it ships keeps to its floor here too.
    floor = registry.get_model(model).group_floor
    assert found["nusax"]["floor"] == found["synthetic"]["floor"] == floor
    grouping = read_json(RESULTS_DIR / "grouping.json")["models"][model]["result"]
    focus = grouping["settings"]["focus"]["centred"]
    nusax = found["nusax"]["methods"]
    for key, mode in (("engine", "auto"), ("engine_translation_threshold", "fixed")):
        assert nusax[key]["ari"] == focus[mode]["mean"]["ari"]
        assert nusax[key]["groups"] == focus[mode]["mean"]["groups"]
        assert [run["threshold"] for run in nusax[key]["runs"]] == [
            run["threshold"] for run in focus[mode]["runs"]
        ]
    starts = read_json(RESULTS_DIR / "synthetic.json")["models"][model]["result"]["starts"]
    shipped = found["synthetic"]["methods"]["engine"]
    assert shipped["ari"] == starts["data_driven"]["ari"]
    assert shipped["groups"] == starts["data_driven"]["groups"]
    assert shipped["unique"] + found["synthetic"]["left_out"] == starts["data_driven"]["unique"]
    assert shipped["runs"][0]["threshold"] == starts["data_driven"]["threshold"]


def test_the_rule_comparison_starts_from_the_engines_own_results() -> None:
    # rules.json runs the shipped rule on the vectors of grouping.json and
    # synthetic.json, so its rows for that rule must give their numbers again,
    # for every model it was run for.
    measured = read_json(RESULTS_DIR / "rules.json")["models"]
    default = engine.default_model()
    assert set(measured) == {name for name, spec in registry.MODELS.items() if spec.onnx}
    for model, entry in measured.items():
        assert entry["model"] == engine.model_card(model)
        assert entry["environment"]["code_changed_since_commit"] is False
        found = entry["result"]
        spec = registry.get_model(model)
        assert found["calibration"]["centred"]["floors"]["floor"] == spec.group_floor
        assert found["calibration"]["raw"]["floors"]["floor"] == spec.raw_group_floor
        # The registry keeps, next to each floor, how often different NusaX
        # sentences reach it, as this step measured it, for every model, and
        # the engine's chance check counts with those shares.
        for variant, shares in (("centred", spec.chance_shares), ("raw", spec.raw_chance_shares)):
            assert shares is not None, (model, variant)
            calibration = found["calibration"][variant]
            same = calibration["same_language_at_or_above_floor"]
            assert shares.same_language == same, model
            cross = calibration["cross_language_at_or_above_floor"]
            assert shares.cross_language == cross, model
        focus = read_json(RESULTS_DIR / "grouping.json")["models"][model]["result"]
        auto = focus["settings"]["focus"]["centred"]["auto"]
        shipped = found["nusax"]["rules"]["floor"]
        assert shipped["ari"] == auto["mean"]["ari"], model
        assert [run["threshold"] for run in shipped["runs"]] == [
            run["threshold"] for run in auto["runs"]
        ]
        starts = read_json(RESULTS_DIR / "synthetic.json")["models"][model]["result"]["starts"]
        expected = starts["data_driven"]
        synthetic = found["synthetic"]["rules"]["floor"]
        assert synthetic["threshold"] == expected["threshold"], model
        assert synthetic["groups"] == expected["groups"]
        assert synthetic["unique"] + found["synthetic"]["left_out"] == expected["unique"]
        assert synthetic["ari"] == pytest.approx(expected["ari"], abs=1e-4)
        assert synthetic["precision"] == pytest.approx(expected["pair_precision"], abs=1e-4)
        assert synthetic["recall"] == pytest.approx(expected["pair_recall"], abs=1e-4)
        # Each model is compared with the default on the same proposals.
        assert found["synthetic"]["scored"] == measured[default]["result"]["synthetic"]["scored"]
    # The engine ships the rule the comparison chose for its default model.
    verdict = measured[default]["result"]["verdict"]
    assert verdict["chosen"] == "floor"
    assert verdict["engine_changes"] is False


def second_look_entries(step: str) -> dict[str, Any]:
    """The entries of a step of #367, made by committed code."""
    found: dict[str, Any] = read_json(RESULTS_DIR / f"{step}.json")["models"]
    for name, entry in found.items():
        assert entry["environment"]["code_changed_since_commit"] is False, name
    return found


def test_each_second_model_runs_from_the_file_that_the_check_chose() -> None:
    upstream = read_json(RESULTS_DIR / "second_look_upstream.json")["models"]
    checked = second_look_entries("second_look_parity")
    assert set(checked) == set(upstream) == set(second_models.SECOND_MODELS)
    for name, model in second_models.SECOND_MODELS.items():
        scored = upstream[name]
        assert (scored["upstream"], scored["revision"]) == (model.upstream, model.upstream_revision)
        if model.kind == "entailment":
            assert len(scored["labels"]) == 3
            assert scored["labels"][second_models.ENTAILMENT] == "entailment"
        else:
            assert len(scored["labels"]) == 1
        found = checked[name]["result"]
        assert second_look_parity.choose(name, found["runs"]) == found["chosen"] == model.chosen
        # An 8-bit file has to match on more than one CPU, and on one without VNNI.
        if model.export.bits == 8:
            vnni = [any("vnni" in item for item in run["cpu_features"]) for run in found["runs"]]
            assert set(vnni) == {True, False}, name


def test_the_second_look_scores_follow_from_what_each_model_said() -> None:
    ideas = synthetic.load()[2]
    measured = second_look_entries("second_look")
    references = {engine.default_model(), SECOND_REFERENCE}
    assert set(measured) == {*second_models.SECOND_MODELS, *references}
    scored = measured[engine.default_model()]["result"]["scored"]
    left, right = np.triu_indices(len(scored), k=1)
    same = np.array(
        [ideas[scored[a]] == ideas[scored[b]] for a, b in zip(left, right, strict=True)]
    )
    assert (len(same), int(same.sum())) == (1953, 180)
    for name, entry in measured.items():
        found = entry["result"]
        for model, scores in found["scores"].items():
            value = found["ranking"]["average_precision"][model]["all"]["value"]
            assert average_precision_score(same, scores) == pytest.approx(value, abs=1e-3), name
        if name in references:
            assert entry["model"] == engine.model_card(name)
            assert found["scored"] == scored
            continue
        assert entry["model"] == second_models.model_card(name)
        assert found["file_on_this_machine"]["passes"], name
        assert found["synthetic"]["scored"] == scored
        for rule in found["synthetic"]["rules"].values():
            labels = np.array(rule["labels"])
            linked = labels[left] == labels[right]
            assert rule["precision"] == pytest.approx(
                (linked & same).sum() / linked.sum(), abs=1e-3
            )
            assert rule["recall"] == pytest.approx((linked & same).sum() / same.sum(), abs=1e-3)


def test_the_second_look_is_judged_by_the_criteria_of_its_issue() -> None:
    measured = second_look_entries("second_look")
    spent = second_look_entries("second_look_cost")
    assert set(spent) == set(second_models.SECOND_MODELS)
    for name in second_models.SECOND_MODELS:
        found = measured[name]["result"]
        judged = [found[key] for key in ("synthetic", "unrelated", "copies", "nusax")]
        assert second_look.verdict(*judged) == found["verdict"], name
        assert rounded(second_look.unrelated_summary(found["no_structure"])) == found["unrelated"]
        assert spent[name]["model"] == second_models.model_card(name)
        cost = spent[name]["result"]
        assert cost["threads"] == second_look_cost.THREADS == 2
        assert cost["limits"] == {"seconds": 600, "peak_memory_bytes": 1_000_000_000}
        for key in ("shipped", "second_look"):
            again = second_look_cost.summarise(cost[key]["runs"])
            for part in ("under_1_gb", "under_10_minutes"):
                assert cost[key][part] is again[part], name
            assert all(run["proposals"] == 1000 for run in cost[key]["runs"])


def test_summary_and_explorer_name_the_translation_threshold() -> None:
    summary = read_json(RESULTS_DIR / "summary.json")
    found = read_json(RESULTS_DIR / "threshold.json")["models"]
    model = summary["recommended"]["model"]
    assert not engine.is_baseline(model)
    expected = found[model]["result"]["translation_threshold"]["centred"]
    assert summary["recommended"]["translation_threshold"] == expected
    assert "threshold" not in summary["recommended"]
    for row in summary["models"]:
        assert row["translation_threshold"] == {
            variant: found[row["name"]]["result"]["translation_threshold"][variant]
            for variant in ("centred", "raw")
        }
    explorer = read_json(RESULTS_DIR / "explorer.json")
    assert explorer["model"]["name"] == model
    assert explorer["translation_threshold"] == expected
    assert "threshold" not in explorer


def test_the_write_up_shows_the_committed_results() -> None:
    document = report.DOCUMENT.read_text(encoding="utf-8")
    found = report.tables()
    assert sorted(report.markers(document)) == sorted(found)
    assert report.fill(document, found) == document, "run: uv run benang-merah-eval report --write"


def test_loraxbench_results_name_the_data_and_code_they_come_from() -> None:
    found = read_json(RESULTS_DIR / "loraxbench.json")
    split = loraxbench.load()
    assert found["seed"] == SEED
    assert found["data"] == loraxbench.header(split, SEED)["data"]
    assert engine.default_model() in found["models"] and "hash" in found["models"]
    for name, entry in found["models"].items():
        assert entry["model"] == engine.model_card(name)
        assert entry["result"]["sentences"] == len(split)
        environment = entry["environment"]
        assert environment["repository_commit"]
        assert environment["code_changed_since_commit"] is False
        assert environment["machine"]["cpu"] and environment["software"]["onnxruntime"]


def test_script_results_name_the_data_and_code_they_come_from() -> None:
    found = read_json(RESULTS_DIR / "aksara.json")
    split = loraxbench.load()
    assert {key: found[key] for key in ("seed", "data", "method")} == {
        key: aksara.header(split, SEED)[key] for key in ("seed", "data", "method")
    }
    assert engine.default_model() in found["models"]
    for name, entry in found["models"].items():
        assert entry["model"] == engine.model_card(name)
        assert entry["result"]["sentences"] == len(split)
        environment = entry["environment"]
        assert environment["repository_commit"]
        assert environment["code_changed_since_commit"] is False


def test_nusax_retrieval_intervals_are_drawn_as_for_loraxbench() -> None:
    found = read_json(RESULTS_DIR / "retrieval.json")
    lorax = read_json(RESULTS_DIR / "loraxbench.json")
    assert found["seed"] == lorax["seed"] == SEED
    bootstrap = {"resamples": RESAMPLES, "confidence": CONFIDENCE}
    assert found["bootstrap"] == lorax["bootstrap"] == bootstrap
    # Every model in the registry has an interval next to every score by language
    # (#91); the summary passes them on for the models it lists.
    rows = {row["name"]: row for row in read_json(RESULTS_DIR / "summary.json")["models"]}
    assert set(found["models"]) == set(registry.MODELS)
    assert {engine.default_model(), "hash"} <= set(rows)
    for name, entry in found["models"].items():
        assert entry["environment"]["code_changed_since_commit"] is False
        for variant in ("raw", "centred"):
            for lang, ways in entry["result"][variant]["languages"].items():
                for way, scores in ways.items():
                    for metric in ("top1", "top5", "mrr"):
                        low, high = scores[f"{metric}_interval"]
                        assert low <= scores[metric] <= high
                    if name in rows:
                        shown = rows[name]["retrieval_by_language"][lang][variant][way]
                        assert shown["top1_interval"] == scores["top1_interval"]
    assert read_json(RESULTS_DIR / "summary.json")["bootstrap"] == bootstrap


def test_summary_is_built_from_the_committed_results() -> None:
    # summary.json quotes the other results; after any of them changes, run
    # uv run benang-merah-eval summary
    assert read_json(RESULTS_DIR / "summary.json") == rounded(summary.build())


def test_the_site_shows_copies_of_the_results() -> None:
    site = EVAL_ROOT.parent / "site" / "data"
    for result, copy in (("summary.json", "evaluation.json"), ("explorer.json", "explorer.json")):
        assert (site / copy).read_bytes() == (RESULTS_DIR / result).read_bytes(), copy
