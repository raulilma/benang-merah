"""The closest proposals in other languages: neighbours.py and the result's ``neighbours``."""

import json
from dataclasses import replace

import numpy as np
import pytest
from conftest import FIXED_TIME, SYNTHETIC

from benang_merah.dictionary import load_dictionary
from benang_merah.embed import load_embedder
from benang_merah.grouping import response_vectors, similarity_matrix
from benang_merah.models import MODELS
from benang_merah.neighbours import MOST, closest_in_other_languages
from benang_merah.pipeline import Options, build_document
from benang_merah.responses import load_responses, load_wikithon

# Rows in earliest-first order: two Indonesian, two Javanese, one English, one Javanese.
LANGS = ["id", "id", "jv", "jv", "en", "jv"]
SIMS = np.array(
    [
        [1.0, 0.9, 0.5, 0.5, 0.3, 0.6],
        [0.9, 1.0, 0.1, 0.2, 0.2, 0.1],
        [0.5, 0.1, 1.0, 0.8, 0.1, 0.7],
        [0.5, 0.2, 0.8, 1.0, 0.0, 0.7],
        [0.3, 0.2, 0.1, 0.0, 1.0, 0.25],
        [0.6, 0.1, 0.7, 0.7, 0.25, 1.0],
    ]
)


def test_closest_first_in_other_languages_from_the_floor_up():
    found = closest_in_other_languages(SIMS, LANGS, 0.3)
    assert found == [
        # Row 1 is closer to row 0 but in the same language. Rows 2 and 3 tie,
        # so the earlier comes first, and row 4 at the floor is a fourth.
        [(5, 0.6), (2, 0.5), (3, 0.5)],
        [],
        [(0, 0.5)],
        [(0, 0.5)],
        [(0, 0.3)],  # the floor itself is close enough
        [(0, 0.6)],
    ]
    assert closest_in_other_languages(SIMS, LANGS, 0.3, most=1)[0] == [(5, 0.6)]
    assert closest_in_other_languages(SIMS, LANGS, 0.55) == [[(5, 0.6)], [], [], [], [], [(0, 0.6)]]


def test_hidden_rows_get_neighbours_but_are_never_one():
    found = closest_in_other_languages(SIMS, LANGS, 0.3, hidden={5})
    assert found[0] == [(2, 0.5), (3, 0.5), (4, 0.3)]
    assert found[5] == [(0, 0.6)]
    assert all(row != 5 for picks in found for row, _ in picks)


def test_no_rows_no_neighbours():
    assert closest_in_other_languages(np.zeros((0, 0)), [], 0.3) == []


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


def test_the_floor_and_the_most_are_recorded(doc):
    assert doc["generator"]["settings"]["neighbours"] == {
        "most": MOST,
        "floor": MODELS["hash"].neighbour_floor,
        "applied": True,
    }


def test_every_compared_proposal_has_an_entry_and_nothing_else_does(doc):
    placed = {m for g in doc["groups"] for m in g["members"]} | {
        u["response_id"] for u in doc["unique"]
    }
    # Empty proposals are not placed at all; too short and filler-only ones are
    # listed as unique voices but never compared (data/synthetic/README.md).
    left_out = {f"WikithonResponse:Sintetis_{n}" for n in ("066", "067", "072")}
    assert left_out <= placed
    assert set(doc["neighbours"]) == placed - left_out
    pointed = {n["response_id"] for found in doc["neighbours"].values() for n in found}
    assert pointed <= placed - left_out
    assert any(doc["neighbours"].values()), "the hash backend finds some neighbours"


def test_neighbours_are_other_languages_closest_first_above_the_floor(synthetic, doc):
    responses, _, _ = synthetic
    lang = {r.id: r.original_lang for r in responses}
    floor = MODELS["hash"].neighbour_floor
    for rid, found in doc["neighbours"].items():
        assert len(found) <= MOST
        assert [n["lang"] for n in found] == [lang[n["response_id"]] for n in found]
        assert all(n["lang"] != lang[rid] for n in found)
        assert all(n["response_id"] != rid for n in found)
        assert len({n["response_id"] for n in found}) == len(found)
        sims = [n["similarity"] for n in found]
        assert sims == sorted(sims, reverse=True)
        assert all(s >= floor for s in sims)
        assert all(set(n) == {"response_id", "lang", "similarity"} for n in found)


def test_similarities_are_those_of_the_grouped_vectors(synthetic, hash_embedder, doc):
    responses, _, _ = synthetic
    compared = [r for r in sorted(responses, key=lambda r: r.order) if r.id in doc["neighbours"]]
    sims = similarity_matrix(response_vectors(compared, hash_embedder))
    row = {r.id: n for n, r in enumerate(compared)}
    for rid, found in doc["neighbours"].items():
        for n in found:
            expected = sims[row[rid], row[n["response_id"]]]
            assert n["similarity"] == pytest.approx(expected, abs=5e-4)


def test_a_duplicate_is_no_neighbour_while_its_original_can_be(doc):
    # Sintetis_068 repeats Sintetis_018 and Sintetis_069 repeats Sintetis_035.
    pointed = {n["response_id"] for found in doc["neighbours"].values() for n in found}
    for repeat, original in (("068", "018"), ("069", "035")):
        assert f"WikithonResponse:Sintetis_{repeat}" in doc["neighbours"]
        assert f"WikithonResponse:Sintetis_{repeat}" not in pointed
        assert f"WikithonResponse:Sintetis_{original}" in pointed


def test_neighbours_carry_no_words(synthetic, doc):
    responses, _, _ = synthetic
    words = {text for r in responses for text in r.texts.values() if len(text) > 20}
    written = json.dumps(doc["neighbours"], ensure_ascii=False)
    assert not any(text in written for text in words)


def test_no_neighbours_without_centring(synthetic, hash_embedder):
    responses, wikithon, _ = synthetic
    for found in (
        build_document(responses, wikithon, hash_embedder, Options(centre=False)),
        build_document(responses[:10], wikithon, hash_embedder),
    ):
        assert "neighbours" not in found
        assert found["generator"]["settings"]["neighbours"]["applied"] is False


def test_no_neighbours_for_a_model_without_a_floor(synthetic):
    responses, wikithon, _ = synthetic
    embedder = load_embedder("hash")
    embedder.spec = replace(embedder.spec, neighbour_floor=None)
    found = build_document(responses, wikithon, embedder)
    assert "neighbours" not in found
    assert found["generator"]["settings"]["neighbours"] == {
        "most": MOST,
        "floor": None,
        "applied": False,
    }


def test_every_registry_model_has_a_floor():
    for spec in MODELS.values():
        assert spec.neighbour_floor is not None and 0 < spec.neighbour_floor < 1


def test_the_schema_and_the_accounting_rule_check_neighbours(doc, clusters_validator, accounting):
    assert [error.message for error in clusters_validator.iter_errors(doc)] == []
    assert accounting(doc) == []
    rid = next(rid for rid, found in doc["neighbours"].items() if found)
    first = doc["neighbours"][rid][0]
    empty = "WikithonResponse:Sintetis_064"

    def problems(neighbours):
        changed = {**doc, "neighbours": neighbours}
        schema = [error.message for error in clusters_validator.iter_errors(changed)]
        return " ".join(schema or accounting(changed))

    cases = {
        f"name {empty}, which is neither": {rid: [{**first, "response_id": empty}]},
        f"neighbours of {empty}, which is neither": {empty: []},
        "is listed as its own neighbour": {rid: [{**first, "response_id": rid}]},
        "more than once": {rid: [first, first]},
        "is too long": {rid: [first] * 4},
        "is greater than": {rid: [{**first, "similarity": 1.5}]},
        "'lang' is a required property": {rid: [{"response_id": empty, "similarity": 0.5}]},
        # Nothing can carry a proposal's words in with a pointer.
        "Additional properties are not allowed": {rid: [{**first, "text": "Kata-kata usulan"}]},
    }
    for expected, neighbours in cases.items():
        assert expected in problems(neighbours)
