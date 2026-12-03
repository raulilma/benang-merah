"""The committed results agree with the engine's registry and with the write-up."""

from __future__ import annotations

import pytest

from benang_merah_eval import engine, report
from benang_merah_eval.jsonio import read_json
from benang_merah_eval.paths import RESULTS_DIR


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
