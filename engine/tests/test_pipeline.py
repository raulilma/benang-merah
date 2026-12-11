import copy
import json
import math
import os
from dataclasses import replace
from importlib import metadata

import numpy as np
import pytest
from conftest import FIXED_TIME, FIXTURES, SYNTHETIC

from benang_merah.dictionary import Dictionary, load_dictionary
from benang_merah.embed import load_embedder
from benang_merah.machine import cpu_features, cpu_name
from benang_merah.models import MODELS
from benang_merah.pipeline import (
    Options,
    build_document,
    excerpt,
    keyword_text,
    pick_representatives,
)
from benang_merah.responses import InputError, Response, load_responses, load_wikithon

GOLDEN = FIXTURES / "synthetic.hash.clusters.json"
UPDATE = os.environ.get("BENANG_MERAH_UPDATE_GOLDEN") == "1"


@pytest.fixture(scope="module")
def synthetic():
    return (
        load_responses(SYNTHETIC / "responses.jsonl"),
        load_wikithon(SYNTHETIC / "wikithon.json"),
        load_dictionary(SYNTHETIC / "dictionary.tsv"),
    )


@pytest.fixture(scope="module")
def hash_embedder():
    return load_embedder("hash")


@pytest.fixture(scope="module")
def doc(synthetic, hash_embedder):
    responses, wikithon, dictionary = synthetic
    options = Options(dictionary=dictionary)
    return build_document(responses, wikithon, hash_embedder, options, generated_at=FIXED_TIME)


def short(rid):
    return rid.rsplit("_", 1)[-1]


def test_output_passes_the_schema_and_the_accounting_rule(doc, clusters_validator, accounting):
    assert [error.message for error in clusters_validator.iter_errors(doc)] == []
    assert accounting(doc) == []
    assert doc["summary"]["responses_total"] == 72
    assert doc["generated_at"] == "2026-12-03T15:00:00Z"


def test_meta_never_reaches_the_output(tmp_path, hash_embedder):
    canary = "canary-7f3a-meta"
    records = [
        {
            "id": f"r{i}",
            "wikithon": "W",
            "text": {"id": f"Sekolah perlu ruang konseling yang nyaman nomor {i}"},
            "meta": {"note": canary, "nested": {"deeper": [canary]}, canary: True},
        }
        for i in range(4)
    ]
    path = tmp_path / "responses.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    wikithon = {"id": "W", "question": {"id": "Apa usulmu?"}, "source": "synthetic"}
    out = build_document(load_responses(path), wikithon, hash_embedder)
    assert canary not in json.dumps(out)
    assert "meta" not in json.dumps(out)


def test_synthetic_meta_is_not_copied(doc):
    text = json.dumps(doc)
    for key in ("intended_idea", "age_band", "meta"):
        assert key not in text


def test_same_result_in_any_file_order(synthetic, hash_embedder, doc):
    responses, wikithon, dictionary = synthetic
    reordered = [
        Response(r.id, r.wikithon, r.text, r.title, r.created, r.url, index=position)
        for position, r in enumerate(reversed(responses))
    ]
    again = build_document(
        reordered, wikithon, hash_embedder, Options(dictionary=dictionary), generated_at=FIXED_TIME
    )
    assert json.dumps(again) == json.dumps(doc)


def test_groups_are_numbered_by_size_then_earliest_member(doc, synthetic):
    order = {r.id: r.order for r in synthetic[0]}
    keys = [(-g["size"], order[g["members"][0]]) for g in doc["groups"]]
    assert keys == sorted(keys)
    assert [g["id"] for g in doc["groups"]] == [f"g{n}" for n in range(1, len(keys) + 1)]
    for g in doc["groups"]:
        assert g["members"] == sorted(g["members"], key=order.__getitem__)
        assert g["size"] == len(g["members"]) > 1
        assert sum(g["languages"].values()) == g["size"]


def test_representatives_are_distinct_members(doc):
    held_back = {
        f["response_id"]
        for f in doc["flags"]
        if {"duplicate", "field_mismatch"} & set(f["reasons"])
    }
    for g in doc["groups"]:
        ids = [rep["response_id"] for rep in g["representatives"]]
        pool = [m for m in g["members"] if m not in held_back] or g["members"]
        assert len(ids) == min(3, len(pool))
        assert len(set(ids)) == len(ids)
        assert set(ids) <= set(pool)


def test_flagged_responses_are_placed_as_the_format_says(doc):
    grouped = {short(m) for g in doc["groups"] for m in g["members"]}
    unique = {short(u["response_id"]) for u in doc["unique"]}
    flagged = {short(f["response_id"]): f["reasons"] for f in doc["flags"]}
    assert {"064", "065"} == {rid for rid, reasons in flagged.items() if "empty" in reasons}
    assert not {"064", "065"} & (grouped | unique)  # empty: only in flags
    assert {"066", "067", "072"} <= unique  # too short or filler: listed, never grouped
    assert len(grouped) + len(unique) == 70


def test_a_real_answer_under_a_default_title_is_still_grouped(hash_embedder):
    wikithon = {"id": "W", "question": {"id": "Apa usulmu?"}}
    responses = [
        Response(
            "a",
            "W",
            {"id": "Ruang BK harus nyaman dan tenang supaya siswa berani cerita"},
            title={"id": "Judul Jawaban"},
            index=0,
        ),
        Response(
            "b", "W", {"id": "Ruang BK yang nyaman dan tenang bikin siswa berani cerita"}, index=1
        ),
        Response("c", "W", {"id": "Write your answer here"}, index=2),
    ]
    out = build_document(responses, wikithon, hash_embedder, Options(threshold=0.3))
    assert [g["members"] for g in out["groups"]] == [["a", "b"]]
    assert [u["response_id"] for u in out["unique"]] == ["c"]
    assert {f["response_id"]: f["reasons"] for f in out["flags"]} == {
        "a": ["placeholder"],
        "c": ["placeholder"],
    }


@pytest.mark.parametrize("copies", [2, 10, 30])
def test_copies_of_one_proposal_end_in_one_group(hash_embedder, copies):
    # Before #24 every threshold tried scored 0 here and the tie went to the
    # strictest, so the copies stayed apart. Now they share the range of the start.
    # From 20 proposals on, centring leaves every similarity at 0, and the start is 0.
    wikithon = {"id": "W", "question": {"id": "Apa usulmu?"}}
    text = "Sekolah perlu ruang BK yang nyaman dan guru yang mau mendengarkan."
    responses = [Response(f"r{n}", "W", {"id": text}, index=n) for n in range(copies)]
    out = build_document(responses, wikithon, hash_embedder)
    assert [g["members"] for g in out["groups"]] == [[r.id for r in responses]]
    assert out["groups"][0]["borderline"] == {"split": False, "join": False}


def test_centring_is_recorded_and_can_be_switched_off(synthetic, hash_embedder, doc):
    assert doc["generator"]["settings"]["centre"] == {
        "by": "language",
        "prior": 5.0,
        "min_responses": 20,
        "applied": True,
    }
    responses, wikithon, _ = synthetic
    plain = build_document(responses, wikithon, hash_embedder, Options(centre=False))
    assert plain["generator"]["settings"]["centre"] is False
    assert "dictionary" not in plain["generator"]["settings"]


def test_borderline_marks_match_the_groups_one_step_away(synthetic, hash_embedder, doc):
    responses, wikithon, dictionary = synthetic
    value = doc["generator"]["settings"]["threshold"]["value"]

    def groups_at(threshold):
        options = Options(threshold=round(threshold, 4), dictionary=dictionary)
        found = build_document(responses, wikithon, hash_embedder, options)
        return [set(g["members"]) for g in found["groups"]]

    stricter, looser = groups_at(value + 0.01), groups_at(value - 0.01)
    marks = [g["borderline"] for g in doc["groups"]]
    assert any(m["split"] for m in marks) and any(m["join"] for m in marks)
    for found in doc["groups"]:
        members = set(found["members"])
        assert found["borderline"]["split"] == (members not in stricter)
        assert found["borderline"]["join"] == (members not in looser)


def test_the_machine_is_recorded_for_an_onnx_model_only(synthetic, hash_embedder, doc):
    assert "machine" not in doc["generator"]["settings"]
    responses, wikithon, _ = synthetic
    pretend = copy.copy(hash_embedder)
    pretend.spec = replace(hash_embedder.spec, onnx=MODELS["e5-small"].onnx)
    settings = build_document(responses, wikithon, pretend)["generator"]["settings"]
    assert settings["model"]["revision"] == MODELS["e5-small"].onnx.revision
    machine = settings["machine"]
    assert machine["cpu"] == cpu_name()
    assert machine["cpu_features"] == cpu_features()
    assert machine["onnxruntime"] == metadata.version("onnxruntime")


def test_small_inputs_are_not_centred_and_skip_the_registry_threshold(synthetic):
    responses, wikithon, _ = synthetic
    embedder = load_embedder("hash")
    embedder.spec = replace(embedder.spec, threshold=0.4)  # as if calibrated
    settings = build_document(responses, wikithon, embedder)["generator"]["settings"]
    assert settings["centre"]["applied"] is True
    assert settings["threshold"]["prior_source"] == "registry"
    assert settings["threshold"]["prior"] == 0.4
    settings = build_document(responses[:10], wikithon, embedder)["generator"]["settings"]
    assert settings["centre"]["applied"] is False
    assert settings["threshold"]["prior_source"] == "quantile"
    plain = build_document(responses, wikithon, embedder, Options(centre=False))
    assert plain["generator"]["settings"]["threshold"]["prior_source"] == "quantile"


def test_each_text_is_encoded_on_its_own(synthetic, monkeypatch):
    responses, wikithon, dictionary = synthetic
    embedder = load_embedder("hash")
    encode, sizes = embedder._encode, []

    def recording(texts, batch_size):
        sizes.append(batch_size)
        return encode(texts, batch_size)

    monkeypatch.setattr(embedder, "_encode", recording)
    options = Options(dictionary=dictionary, dictionary_signal=True)
    out = build_document(responses, wikithon, embedder, options)
    assert sizes == [1]
    assert out["generator"]["settings"]["batch_size"] == 1


def test_the_dictionary_signal_key_stays_internal(synthetic, hash_embedder):
    responses, wikithon, dictionary = synthetic
    options = Options(dictionary=dictionary, dictionary_signal=True)
    out = build_document(responses, wikithon, hash_embedder, options)
    assert out["generator"]["settings"]["dictionary_signal"] is True
    assert "x-dict" not in json.dumps(out)


def test_responses_must_answer_the_given_question(synthetic, hash_embedder):
    responses, wikithon, _ = synthetic
    with pytest.raises(InputError, match="but the question is"):
        build_document(responses, {**wikithon, "id": "OTHER"}, hash_embedder)


def test_nothing_to_group(hash_embedder):
    wikithon = {"id": "W", "question": {"id": "Apa usulmu?"}}
    empty = build_document([], wikithon, hash_embedder, generated_at=FIXED_TIME)
    assert empty["groups"] == [] and empty["unique"] == [] and empty["flags"] == []
    one = build_document([Response("a", "W", {"id": ""})], wikithon, hash_embedder)
    assert [(f["response_id"], f["reasons"]) for f in one["flags"]] == [("a", ["empty"])]
    assert one["summary"]["responses_total"] == 1


@pytest.fixture
def words():
    d = Dictionary()
    d.add("jv", "pengin", "ingin")
    d.add("jv", "sing", "yang")
    d.add("jv", "kepenak", "nyaman")
    return d


def test_gloss_is_the_authors_indonesian_first(words):
    both = Response(
        "a", "W", {"jv": "Aku pengin ruang BK sing kepenak", "id": "Saya ingin BK nyaman"}
    )
    assert excerpt(both, words)["gloss"] == {
        "lang": "id",
        "text": "Saya ingin BK nyaman",
        "source": "author",
    }


def test_gloss_falls_back_to_the_dictionary_then_to_nothing(words):
    alone = Response("a", "W", {"jv": "Aku pengin ruang BK sing kepenak"})
    assert excerpt(alone, words)["gloss"] == {
        "lang": "id",
        "text": "pengin: ingin; sing: yang; kepenak: nyaman",
        "source": "dictionary",
    }
    assert "gloss" not in excerpt(alone, None)
    unknown = Response("a", "W", {"jv": "Mboh"})
    assert "gloss" not in excerpt(unknown, words)
    english = Response("a", "W", {"jv": "Aku pengin", "en": "I would like"})
    assert excerpt(english, None) == {"response_id": "a", "lang": "jv", "text": "Aku pengin"}


def test_indonesian_and_english_originals_get_no_gloss(words):
    for text in ({"id": "Saya setuju", "en": "I agree"}, {"en": "I agree"}):
        item = excerpt(Response("a", "W", text, url="https://example.org/a"), words)
        assert "gloss" not in item
        assert item["url"] == "https://example.org/a"


def test_keywords_read_the_authors_indonesian_where_present(words):
    both = Response("a", "W", {"jv": "Aku pengin", "id": "Saya ingin"})
    assert keyword_text(both, words) == ("Saya ingin", "id")
    alone = Response("a", "W", {"jv": "Aku pengin ruang sing kepenak"})
    assert keyword_text(alone, words) == ("Aku ingin ruang yang nyaman", "id")
    assert keyword_text(alone, None) == ("Aku pengin ruang sing kepenak", "jv")


def unit(*rows):
    data = np.asarray(rows, dtype=np.float64)
    return data / np.linalg.norm(data, axis=1, keepdims=True)


def test_representatives_start_with_the_medoid_and_prefer_another_language():
    vectors = unit([1, 0, 0], [0.9, 0.1, 0], [0.95, 0.05, 0], [0.9, 0, 0.1], [0.8, 0.2, 0])
    sims = vectors @ vectors.T
    rows = [0, 1, 2, 3, 4]
    langs = ["id", "id", "id", "jv", "id"]
    medoid = int(np.argmax(sims.sum(axis=1)))
    picks = pick_representatives(rows, vectors, sims, langs, eligible=set(rows))
    assert picks[0] == medoid
    assert picks[1] == 3  # the only Javanese answer
    assert len(picks) == 3 and len(set(picks)) == 3
    assert 3 not in pick_representatives(rows, vectors, sims, langs, eligible={0, 1, 2, 4})
    assert len(pick_representatives(rows, vectors, sims, langs, eligible=set())) == 3


def close(found, expected, where="doc"):
    """Equal, except that floats may differ in the last rounded digit across platforms."""
    if isinstance(expected, float):
        assert isinstance(found, int | float), where
        assert math.isclose(found, expected, abs_tol=2e-3), where
    elif isinstance(expected, dict):
        assert isinstance(found, dict) and list(found) == list(expected), where
        for key in expected:
            close(found[key], expected[key], f"{where}.{key}")
    elif isinstance(expected, list):
        assert isinstance(found, list) and len(found) == len(expected), where
        for n, (a, b) in enumerate(zip(found, expected, strict=True)):
            close(a, b, f"{where}[{n}]")
    else:
        assert found == expected, where


def test_golden_output_for_the_synthetic_set(doc):
    """The hash backend's output, kept so any change to it shows up in review.

    Regenerate with BENANG_MERAH_UPDATE_GOLDEN=1 after a deliberate change.
    """
    if UPDATE:
        GOLDEN.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    close(doc, json.loads(GOLDEN.read_text(encoding="utf-8")))
