"""The language lens data: positions before and after centring, for site/data/layout.json."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from benang_merah import grouping, pipeline
from benang_merah.responses import load_responses, load_wikithon

from benang_merah_eval import engine, layout
from benang_merah_eval.nusax import LANGUAGES, attribution, load_split, sha256_of
from benang_merah_eval.paths import DATA_DIR, SYNTHETIC_DIR

RESPONSES = SYNTHETIC_DIR / "responses.jsonl"


def tiny_fixture(folder: Path) -> tuple[Path, Path, set[str]]:
    """22 synthetic proposals plus every one the engine leaves out, and six NusaX sentences."""
    lines = [line for line in RESPONSES.read_text(encoding="utf-8").splitlines() if line.strip()]
    kept = {r.id for r in layout.embedded(load_responses(RESPONSES))}
    left_out = [line for line in lines if json.loads(line)["id"] not in kept]
    responses = folder / "responses.jsonl"
    responses.write_text("\n".join(lines[:22] + left_out) + "\n", encoding="utf-8")

    nusax = folder / "nusax"
    nusax.mkdir()
    with (DATA_DIR / "test.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))[:7]
    with (nusax / "test.csv").open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows(rows)
    (nusax / "SHA256SUMS").write_text(f"{sha256_of(nusax / 'test.csv')}  test.csv\n")
    return responses, nusax, {json.loads(line)["id"] for line in left_out}


def coordinates(document: dict[str, Any]) -> list[float]:
    return [
        value
        for name in ("synthetic", "nusax")
        for point in document[name]["points"]
        for state in ("before", "after")
        for value in point[state]
    ]


def test_layout_runs_on_a_tiny_fixture_and_gives_the_same_bytes_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SOURCE_DATE_EPOCH", raising=False)
    responses, nusax, left_out = tiny_fixture(tmp_path)
    outputs = [tmp_path / "first.json", tmp_path / "second.json"]
    for output in outputs:
        arguments = ["--model", "hash", "--responses", str(responses), "--nusax-dir", str(nusax)]
        assert layout.main([*arguments, "--sentences", "3", "-o", str(output)]) == 0
    assert outputs[0].read_bytes() == outputs[1].read_bytes()

    document = json.loads(outputs[0].read_text(encoding="utf-8"))
    assert document["generated_at"] == "2026-12-11T00:00:00Z"
    assert document["model"]["name"] == "hash"
    assert document["caution"] == layout.caution(engine.load("hash").dim)
    assert document["method"]["projection"] == "t-SNE"

    synthetic = document["synthetic"]
    assert synthetic["centred"] is True
    ids = [point["id"] for point in synthetic["points"]]
    assert len(ids) == synthetic["points_total"] == 22
    assert not set(ids) & left_out
    assert all(set(point) == {"id", "lang", "before", "after"} for point in synthetic["points"])

    points = document["nusax"]["points"]
    assert len(points) == 3 * len(LANGUAGES)
    assert document["nusax"]["attribution"] == attribution()
    split = load_split("test", nusax)
    for point in points:
        assert point["text"] == split.texts[point["lang"]][split.ids.index(point["id"])]
    with pytest.raises(ValueError, match="too few"):
        layout.nusax_set(engine.load("hash"), split, 1)  # 12 texts: the engine would not centre

    values = coordinates(document)
    assert all(-1.0 <= value <= 1.0 and round(value, 3) == value for value in values)
    assert max(abs(value) for value in values) == 1.0


def test_the_date_follows_source_date_epoch(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1765497600")
    assert layout.generated_at().strftime("%Y-%m-%dT%H:%M:%SZ") == "2025-12-12T00:00:00Z"
    monkeypatch.delenv("SOURCE_DATE_EPOCH")
    assert layout.generated_at() == layout.FIXED_TIME


def test_the_layout_takes_the_proposals_the_engine_embeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The engine decides in build_document what to embed; layout.embedded must
    # pick the same proposals, in the same order.
    responses = load_responses(RESPONSES)
    embedded: list[list[str]] = []
    original = grouping.response_vectors

    def spy(pool: Any, *args: Any, **kwargs: Any) -> Any:
        embedded.append([response.id for response in pool])
        return original(pool, *args, **kwargs)

    monkeypatch.setattr(pipeline, "response_vectors", spy)
    wikithon = load_wikithon(SYNTHETIC_DIR / "wikithon.json")
    pipeline.build_document(responses, wikithon, engine.load("hash"), pipeline.Options())
    assert embedded == [[response.id for response in layout.embedded(responses)]]


def test_turn_onto_undoes_a_rotation_and_a_mirror() -> None:
    rng = np.random.default_rng(1)
    fixed = rng.normal(size=(30, 2))
    angle = 0.7
    rotation = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    for turn in (rotation, rotation @ np.diag([1.0, -1.0])):
        assert np.allclose(layout.turn_onto(fixed @ turn, fixed), fixed)


def test_the_site_layout_matches_the_data_and_the_engine() -> None:
    # After the synthetic data, the NusaX sentences or the engine's choice of
    # what to embed changes, write the file again: uv run python -m benang_merah_eval.layout
    path = layout.OUTPUT
    assert path.stat().st_size < 80_000
    document = json.loads(path.read_text(encoding="utf-8"))
    assert document["model"] == engine.model_card(engine.default_model())
    assert document["nusax"]["attribution"] == attribution()

    pool = layout.embedded(load_responses(RESPONSES))
    points = document["synthetic"]["points"]
    assert [(p["id"], p["lang"]) for p in points] == [(r.id, r.original_lang) for r in pool]

    split = load_split("test")
    chosen = [split.ids[position] for position in layout.choose_sentences(split, layout.SENTENCES)]
    position = {id_: split.ids.index(id_) for id_ in chosen}
    expected = [(i, lang, split.texts[lang][position[i]]) for i in chosen for lang in LANGUAGES]
    found = [(p["id"], p["lang"], p["text"]) for p in document["nusax"]["points"]]
    assert found == expected
    assert all(-1.0 <= value <= 1.0 for value in coordinates(document))
