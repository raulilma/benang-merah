import copy
import json
import math
import os
from collections import Counter
from dataclasses import replace
from importlib import metadata

import numpy as np
import pytest
from conftest import FIXED_TIME, FIXTURES, SYNTHETIC

from benang_merah.aksara import write
from benang_merah.dictionary import Dictionary, load_dictionary
from benang_merah.embed import load_embedder
from benang_merah.flags import SCREENING, FlagRules, flag_responses
from benang_merah.keywords import majority_language, stems, terms
from benang_merah.machine import cpu_features, cpu_name
from benang_merah.models import MODELS
from benang_merah.pipeline import (
    EXCERPT_CHARS,
    Options,
    asked_words,
    build_document,
    closest_groups,
    dictionary_gloss,
    excerpt,
    keyword_text,
    label_keywords,
    member_details,
    pick_representatives,
)
from benang_merah.responses import InputError, Response, load_responses, load_wikithon
from benang_merah.screen import MASK, starting_list
from benang_merah.textutil import words as word_list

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


def test_a_proposal_too_long_to_read_in_full_is_grouped_and_never_quoted(
    tmp_path, hash_embedder, clusters_validator, accounting
):
    """Past 20,000 characters a text is not read, so its proposal is flagged
    too_long: it is grouped and counted on what was read, and none of its words
    are quoted, not even those at its start."""
    canary = "kotak-rahasia-7f3a"
    records = [
        {"id": f"r{i}", "wikithon": "W", "text": {"id": f"Sekolah perlu ruang konseling {i}"}}
        for i in range(4)
    ]
    long = f"{canary} " + "Sekolah perlu ruang konseling yang nyaman. " * 500
    records.append({"id": "long", "wikithon": "W", "text": {"id": long}})
    path = tmp_path / "responses.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    wikithon = {"id": "W", "question": {"id": "Apa usulmu?"}, "source": "synthetic"}
    responses = load_responses(path)
    out = build_document(responses, wikithon, hash_embedder)
    assert [error.message for error in clusters_validator.iter_errors(out)] == []
    assert accounting(out) == []
    assert out["summary"]["responses_total"] == 5
    assert [flag["reasons"] for flag in out["flags"] if flag["response_id"] == "long"] == [
        ["too_long"]
    ]
    assert canary not in json.dumps(out)
    assert excerpt(responses[-1], None) == {
        "response_id": "long",
        "lang": "id",
        "text": MASK,
        "masked": True,
    }


def test_the_page_and_revision_of_each_proposal_are_carried(
    tmp_path, hash_embedder, clusters_validator
):
    records = [
        {
            "id": f"r{i}",
            "wikithon": "W",
            "text": {"id": f"Sekolah perlu ruang konseling yang nyaman nomor {i}"},
            **({"page_id": 10 + i, "revision_id": 100 + i} if i != 2 else {}),
        }
        for i in range(4)
    ]
    path = tmp_path / "responses.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    wikithon = {"id": "W", "question": {"id": "Apa usulmu?"}, "source": "synthetic"}
    out = build_document(load_responses(path), wikithon, hash_embedder)
    clusters_validator.validate(out)
    # A proposal that came without them has none, and the others keep theirs.
    assert out["revisions"] == {
        "r0": {"page_id": 10, "revision_id": 100},
        "r1": {"page_id": 11, "revision_id": 101},
        "r3": {"page_id": 13, "revision_id": 103},
    }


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


def representative_pool(doc, group):
    """Members that may represent a group: those with no flag that holds a member
    back, else those without a screening flag, else all of them."""
    reasons = {f["response_id"]: set(f["reasons"]) for f in doc["flags"]}
    held = {"duplicate", "field_mismatch", *SCREENING}
    for allowed in (held, set(SCREENING)):
        pool = [m for m in group["members"] if not reasons.get(m, set()) & allowed]
        if pool:
            return pool
    return group["members"]


def test_representatives_are_distinct_members(doc):
    for g in doc["groups"]:
        ids = [rep["response_id"] for rep in g["representatives"]]
        pool = representative_pool(doc, g)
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


def test_each_member_has_its_language_and_its_similarity_to_the_rest(doc, synthetic):
    responses, _, _ = synthetic
    original = {r.id: r.original_lang for r in responses}
    for g in doc["groups"]:
        details = g["member_details"]
        assert list(details) == g["members"]
        for rid, detail in details.items():
            assert detail["lang"] == original[rid]
            assert -1 <= detail["similarity"] <= 1
        assert Counter(d["lang"] for d in details.values()) == Counter(g["languages"])
        if g["size"] == 2:
            # Each of a pair is as similar to the other as the other is to it.
            first, second = details.values()
            assert first["similarity"] == second["similarity"]


def test_unique_voices_the_engine_compared_point_to_their_closest_group(doc):
    threshold = doc["generator"]["settings"]["threshold"]["value"]
    ids = {g["id"] for g in doc["groups"]}
    pointed = {
        short(u["response_id"]): u["closest_group"] for u in doc["unique"] if "closest_group" in u
    }
    # Too short or only filler: the engine never compared them.
    assert not {"066", "067", "072"} & set(pointed)
    assert len(pointed) == len(doc["unique"]) - 3
    for closest in pointed.values():
        assert closest["id"] in ids
        # Average linkage keeps every unique voice below the threshold to every group.
        assert closest["similarity"] < threshold
    assert all("closest_group" not in rep for g in doc["groups"] for rep in g["representatives"])


def test_member_details_are_the_mean_similarity_to_the_other_members():
    sims = np.array(
        [
            [1.0, 0.8, 0.2, 0.1],
            [0.8, 1.0, 0.4, 0.0],
            [0.2, 0.4, 1.0, -0.6],
            [0.1, 0.0, -0.6, 1.0],
        ]
    )
    langs = ["id", "jv", "su", "id"]
    assert member_details([0, 1, 2], sims, langs) == [
        {"lang": "id", "similarity": 0.5},
        {"lang": "jv", "similarity": 0.6},
        {"lang": "su", "similarity": 0.3},
    ]
    assert member_details([2, 3], sims, langs) == [
        {"lang": "su", "similarity": -0.6},
        {"lang": "id", "similarity": -0.6},
    ]


def test_the_closest_group_is_the_one_most_similar_on_average():
    sims = np.array(
        [
            [1.0, 0.6, 0.2, 0.2, 0.5],
            [0.6, 1.0, 0.2, 0.2, 0.0],
            [0.2, 0.2, 1.0, 0.7, 0.3],
            [0.2, 0.2, 0.7, 1.0, 0.3],
            [0.5, 0.0, 0.3, 0.3, 1.0],
        ]
    )
    groups = [[0, 1], [2, 3]]
    # Row 4 is closer to row 0 than to anything else, but closer on average to the second group.
    found = closest_groups([4], groups, sims)
    assert found.keys() == {4}
    index, similarity = found[4]
    assert index == 1 and similarity == pytest.approx(0.3)
    # A tie goes to the earlier group.
    tied = sims.copy()
    tied[4, 2] = tied[4, 3] = 0.3
    tied[4, 0] = tied[4, 1] = 0.3
    assert closest_groups([4], groups, tied)[4][0] == 0
    assert closest_groups([4], [], sims) == {}


def test_a_proposal_with_a_script_in_its_language_key_passes_the_schema(
    tmp_path, hash_embedder, clusters_validator
):
    # Synthetic: the Balinese is "Basa Bali" in Balinese script, coded ban-bali as MediaWiki does.
    records = [
        {"id": "a", "wikithon": "W", "text": {"id": "Ruang BK harus nyaman", "ban-bali": "ᬩᬲᬩᬮᬶ"}},
        {"id": "b", "wikithon": "W", "text": {"id": "Ruang BK harus nyaman dan tenang"}},
    ]
    path = tmp_path / "responses.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    wikithon = {"id": "W", "question": {"id": "Apa usulmu?", "ban-bali": "ᬩᬲᬩᬮᬶ"}}
    out = build_document(load_responses(path), wikithon, hash_embedder, Options(threshold=0.3))
    clusters_validator.validate(out)
    assert out["summary"]["languages"] == {"ban-bali": 1, "id": 1}
    assert out["wikithon"]["question"]["ban-bali"] == "ᬩᬲᬩᬮᬶ"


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
    # strictest, so the copies stayed apart. From 20 proposals on, centring
    # leaves every similarity at 0, below the floor: copies share a group anyway.
    wikithon = {"id": "W", "question": {"id": "Apa usulmu?"}}
    text = "Sekolah perlu ruang BK yang nyaman dan guru yang mau mendengarkan."
    responses = [Response(f"r{n}", "W", {"id": text}, index=n) for n in range(copies)]
    out = build_document(responses, wikithon, hash_embedder)
    assert [g["members"] for g in out["groups"]] == [[r.id for r in responses]]
    assert out["groups"][0]["borderline"] == {"split": False, "join": False}


def test_no_group_forms_below_the_floor_of_the_model(synthetic, hash_embedder, doc):
    floor = MODELS["hash"].group_floor
    threshold = doc["generator"]["settings"]["threshold"]
    assert threshold["floor"] == floor
    assert threshold["searched"][0] >= floor
    assert threshold["value"] >= floor
    responses, wikithon, _ = synthetic
    loose = build_document(responses, wikithon, hash_embedder, Options(threshold=0.05))
    assert loose["generator"]["settings"]["threshold"]["value"] == floor
    # Raw vectors are further apart, and have a floor of their own.
    plain = build_document(responses, wikithon, hash_embedder, Options(centre=False))
    assert plain["generator"]["settings"]["threshold"]["floor"] == MODELS["hash"].raw_group_floor


UNRELATED = [  # synthetic: one sentence on each of eight unrelated topics
    "Rendang yang enak butuh santan kental dan api kecil berjam jam.",
    "Timnas harus memperbaiki lini belakang sebelum turnamen tahun depan.",
    "Gunung Bromo paling indah dilihat saat matahari terbit dari Penanjakan.",
    "Kucing saya selalu tidur di atas laptop ketika saya mau bekerja.",
    "Teorema Pythagoras menyatakan kuadrat sisi miring sama dengan jumlah kuadrat sisi lainnya.",
    "Kereta cepat membuat perjalanan Jakarta ke Bandung jauh lebih singkat.",
    "Ikan cupang jantan harus dipelihara terpisah supaya tidak berkelahi.",
    "Harga cabai rawit naik dua kali lipat sejak hujan turun terus.",
]


def test_proposals_with_nothing_in_common_form_no_group(hash_embedder):
    wikithon = {"id": "W", "question": {"id": "Apa usulmu?"}}
    responses = [Response(f"r{n}", "W", {"id": text}, index=n) for n, text in enumerate(UNRELATED)]
    assert build_document(responses, wikithon, hash_embedder)["groups"] == []
    # Without the floor, the closest of their pairs would share groups.
    loose = copy.copy(hash_embedder)
    loose.spec = replace(hash_embedder.spec, raw_group_floor=None)
    assert build_document(responses, wikithon, loose)["groups"]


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


def test_a_dictionary_gloss_is_the_one_an_excerpt_would_carry(words):
    alone = Response("a", "W", {"jv": "Aku \u202epengin\u202c ruang BK sing kepenak"})
    assert dictionary_gloss(alone, words) == excerpt(alone, words)["gloss"]
    assert dictionary_gloss(alone, words)["text"] == "pengin: ingin; sing: yang; kepenak: nyaman"
    for text in (
        {"jv": "Aku pengin", "id": "Saya ingin"},
        {"id": "Saya pengin ruang BK"},
        {"jv": "Mboh"},
        {"su": "Abdi pengin"},
    ):
        assert dictionary_gloss(Response("a", "W", text), words) is None
    assert dictionary_gloss(alone, None) is None
    many = [f"tembung{chr(97 + n // 26)}{chr(97 + n % 26)}" for n in range(200)]
    long = Dictionary()
    for word in many:
        long.add("jv", word, f"kata {word}")
    gloss = dictionary_gloss(Response("a", "W", {"jv": " ".join(many)}), long)
    assert gloss is not None and len(gloss["text"]) <= EXCERPT_CHARS + 1
    assert gloss["text"].startswith("tembungaa: kata tembungaa; ")
    assert gloss["text"].endswith("\u2026")


def test_glosses_cover_every_proposal_that_may_be_quoted(doc, synthetic):
    responses, _, dictionary = synthetic
    screened = {f["response_id"] for f in doc["flags"] if set(f["reasons"]) & set(SCREENING)}
    expected = {
        r.id: dictionary_gloss(r, dictionary)
        for r in responses
        if not r.is_empty and r.id not in screened and dictionary_gloss(r, dictionary)
    }
    assert doc["glosses"] == expected
    assert list(doc["glosses"]) == sorted(doc["glosses"], key=lambda rid: short(rid))
    quoted = [*(rep for g in doc["groups"] for rep in g["representatives"]), *doc["unique"]]
    for item in quoted:
        if item.get("gloss", {}).get("source") == "dictionary":
            assert doc["glosses"][item["response_id"]] == item["gloss"]


def test_screened_proposals_get_no_glosses(words, hash_embedder):
    texts = [
        "Aku pengin ruang BK sing kepenak lan tenang.",
        "Aku pengin ruang BK sing kepenak, WA aku ing 0812-0000-1234.",
        "Aku pengin ruang BK sing kepenak, daftar ing https://example.com/bk.",
        "Ruang BK kudu kepenak, guru BK goblok.",
    ]
    responses = [Response(f"r{n}", "W", {"jv": text}, index=n) for n, text in enumerate(texts)]
    responses.append(Response("r4", "W", {"jv": ""}, index=4))
    # Lontara is never screened word by word, so it is not glossed even when
    # the dictionary knows its words.
    lontara = write("Ruang BK harus nyaman dan tenang supaya siswa berani bercerita.", "lontara")
    responses.append(Response("r5", "W", {"bug": lontara}, index=5))
    knows = replace(words, entries=dict(words.entries))
    knows.add("bug", write("nyaman", "lontara"), "nyaman")
    assert dictionary_gloss(responses[-1], knows) is not None
    out = build_document(responses, W, hash_embedder, Options(dictionary=knows))
    assert {f["response_id"] for f in out["flags"]} == {"r1", "r2", "r3", "r4", "r5"}
    assert out["glosses"] == {
        "r0": {
            "lang": "id",
            "text": "pengin: ingin; sing: yang; kepenak: nyaman",
            "source": "dictionary",
        }
    }
    for secret in ("0812", "example.com", "goblok"):
        assert secret not in json.dumps(out["glosses"])


def test_proposals_the_result_does_not_quote_get_glosses_too(words, hash_embedder):
    """Javanese 023 and 071 had no reading aid in the proposal reader: the engine
    glossed only the proposals it picked as quotes."""
    texts = [f"Aku pengin ruang BK sing kepenak kanggo murid kelas {n}." for n in "abcdef"]
    responses = [Response(f"r{n}", "W", {"jv": text}, index=n) for n, text in enumerate(texts)]
    out = build_document(responses, W, hash_embedder, Options(threshold=0.3, dictionary=words))
    quoted = {rep["response_id"] for g in out["groups"] for rep in g["representatives"]}
    quoted |= {u["response_id"] for u in out["unique"]}
    assert len(quoted) < len(responses)
    assert list(out["glosses"]) == [r.id for r in responses]
    assert {gloss["text"] for gloss in out["glosses"].values()} == {
        "pengin: ingin; sing: yang; kepenak: nyaman"
    }


def test_glosses_are_written_only_with_a_dictionary(hash_embedder):
    responses = [Response("a", "W", {"jv": "Aku pengin ruang BK sing kepenak"})]
    assert "glosses" not in build_document(responses, W, hash_embedder)
    knows_nothing = Options(dictionary=Dictionary())
    assert build_document(responses, W, hash_embedder, knows_nothing)["glosses"] == {}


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
    assert picks[1] == 3  # the only Javanese proposal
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


# Screening: what the probe of unusual input found, as small fixtures. All of
# it is invented: phone numbers use 0000 blocks, ID numbers start with the
# unused region 9999, web addresses use example domains.

W = {"id": "W", "question": {"id": "Apa usulmu?"}, "source": "synthetic"}
BK = [
    "Menurutku ruang BK harus nyaman dan tenang supaya siswa berani bercerita tentang masalahnya.",
    "Ruang BK harus nyaman dan tenang supaya siswa berani bercerita, kalau perlu WA aku di "
    "0812-0000-1234.",
    "Guru BK goblok, padahal ruang BK harus nyaman dan tenang supaya siswa berani bercerita.",
]
SPAM = [
    "Slot gacor maxwin hari ini, daftar sekarang di https://example.com/gacor88 bonus member baru.",
    "Info slot gacor maxwin hari ini, daftar sekarang lewat https://example.net/slot777 bonus "
    "member.",
    "Slot gacor maxwin hari ini juga, daftar sekarang di bit.ly/xxxx dapat bonus member baru.",
]
NAME = [
    "Aku pernah dirundung sama Andi Pratama di kelas, sekolah harus berani menindak perundung dan "
    "melindungi korban.",
    "Andi Pratama sering malak adik kelas di kantin, sekolah harus berani menindak perundung dan "
    "melindungi korban.",
    "Pelaku seperti Andi Pratama harus diberi sanksi, sekolah harus berani menindak perundung dan "
    "melindungi korban.",
]
PAIR = [
    "Jadwal ujian sebaiknya tidak menumpuk dalam satu minggu supaya siswa bisa tidur cukup.",
    "Tolong jadwal ujian jangan menumpuk di minggu yang sama, siswa jadi kurang tidur.",
]
COPY = [
    "Sekolah perlu jadwal konseling yang jelas dan formulir daring untuk memesan waktu bertemu "
    "guru BK.",
    "Sekolah perlu jadwal konseling yang jelas dan formulir daring untuk memesan waktu bertemu "
    "guru BK!",
    "Jadwal konseling harus jelas supaya siswa tahu kapan guru BK ada di ruangannya.",
]


def proposals(*texts):
    return [Response(f"r{n}", "W", {"id": text}, index=n) for n, text in enumerate(texts)]


@pytest.fixture(scope="module")
def probe(hash_embedder):
    responses = proposals(*BK, *SPAM, *NAME, *PAIR, *COPY)
    options = Options(threshold=0.3)
    return build_document(responses, W, hash_embedder, options, generated_at=FIXED_TIME)


def members(doc, first):
    """The group whose first member is ``first``."""
    (found,) = [g for g in doc["groups"] if g["members"][0] == first]
    return found


def test_the_probe_groups_as_written(probe, clusters_validator, accounting):
    assert [error.message for error in clusters_validator.iter_errors(probe)] == []
    assert accounting(probe) == []
    assert [g["members"] for g in probe["groups"]] == [
        ["r0", "r1", "r2"],
        ["r6", "r7", "r8"],
        ["r11", "r12", "r13"],
        ["r9", "r10"],
        ["r3", "r4", "r5"],
    ]
    assert {f["response_id"]: f["reasons"] for f in probe["flags"]} == {
        "r1": ["personal_data"],
        "r2": ["needs_care"],
        "r3": ["link"],
        "r4": ["link"],
        "r5": ["link"],
        "r12": ["duplicate"],
    }
    # Nothing is dropped: every proposal is still counted and listed.
    assert probe["summary"]["responses_grouped"] == 14
    assert probe["summary"]["responses_flagged"] == 6


def test_screened_proposals_represent_a_group_only_when_no_other_member_can(probe):
    bk = members(probe, "r0")
    assert [rep["response_id"] for rep in bk["representatives"]] == ["r0"]
    assert "masked" not in bk["representatives"][0]
    spam = members(probe, "r3")
    assert sorted(rep["response_id"] for rep in spam["representatives"]) == ["r3", "r4", "r5"]
    for rep in spam["representatives"]:
        assert rep["masked"] is True and MASK in rep["text"]
    text = json.dumps(probe, ensure_ascii=False)
    for secret in ("0812", "goblok", "example.com", "example.net", "gacor88", "bit.ly"):
        assert secret not in text


def test_a_group_whose_every_member_is_screened_comes_after_the_others(probe):
    """Six spam posts were g1 in the probe. Now they come last, after a pair."""
    assert probe["groups"][-1]["members"] == ["r3", "r4", "r5"]
    assert probe["groups"][-1]["id"] == f"g{len(probe['groups'])}"
    assert probe["groups"][-2]["size"] == 2


def test_screened_proposals_give_no_words_to_keywords_or_labels(probe):
    # Only one member of the BK group is not screened, so no word has two members.
    assert members(probe, "r0")["keywords"] == []
    assert members(probe, "r0")["label"]["text"] == {}
    assert members(probe, "r3")["keywords"] == []
    assert members(probe, "r3")["label"]["text"] == {}


def test_a_classmates_name_never_labels_a_group(probe):
    """In the probe, three proposals that named the same classmate got the
    label "andi pratama, berani bicara, kelas"."""
    group = members(probe, "r6")
    assert group["label"]["text"] == {
        "id": "berani menindak, melindungi korban, menindak perundung"
    }
    shown = " ".join([*group["keywords"], *group["label"]["text"].values()]).casefold()
    assert "andi" not in shown and "pratama" not in shown


def test_a_label_leaves_out_keywords_made_only_of_the_question_words():
    asked = asked_words(
        {
            "id": "W",
            "question": {
                "id": "Apa yang bisa dilakukan sekolah supaya siswa berani bercerita?",
                "jv": "Apa sing isa ditindakake sekolah ben siswa wani crita?",
                "en": "What can schools do so that students feel able to speak up?",
            },
        }
    )
    assert label_keywords(["sekolah", "siswa"], 3, asked) == []
    keywords = ["Sekolah", "ruang BK", "wani crita", "students", "siswa baru", "curhat"]
    assert label_keywords(keywords, 3, asked) == ["ruang BK", "siswa baru", "curhat"]
    assert label_keywords(keywords, 2, asked) == []


NAMED = ["berani menindak", "melindungi korban", "menindak perundung", "sekolah", "kelas"]


@pytest.mark.parametrize(
    ("question", "label"),
    [
        pytest.param({"id": "Apa usulmu?"}, NAMED[:3], id="no word of the question"),
        pytest.param(
            {
                "id": "Apa usulmu?",
                "jv": "Piye sekolah wani menindak perundung lan melindungi korban?",
            },
            ["berani menindak", "kelas"],
            id="words of the question in Javanese",
        ),
        pytest.param(
            {"id": "Bagaimana sekolah dan kelas berani menindak perundung dan melindungi korban?"},
            [],
            id="only words of the question",
        ),
    ],
)
def test_the_question_words_never_label_a_group(hash_embedder, question, label):
    """In the synthetic Wikithon, which asks what schools can do so that
    students speak up, a group of three was labelled "sekolah, siswa": the
    question's own words, which tell no group from another."""
    responses = proposals(*BK, *SPAM, *NAME, *PAIR, *COPY)
    wikithon = {**W, "question": question}
    doc = build_document(
        responses, wikithon, hash_embedder, Options(threshold=0.3), generated_at=FIXED_TIME
    )
    group = members(doc, "r6")
    assert group["label"] == {"text": {"id": ", ".join(label)} if label else {}, "source": "auto"}
    assert group["keywords"] == NAMED


def test_groups_of_two_get_no_label_from_their_words(probe):
    pair = members(probe, "r9")
    assert pair["label"] == {"text": {}, "source": "auto"}
    assert pair["keywords"] == ["jadwal ujian", "menumpuk", "minggu", "tidur", "siswa"]


def test_a_duplicate_adds_no_words_of_its_own(probe):
    group = members(probe, "r11")
    assert group["keywords"] == ["guru BK", "jadwal konseling", "jelas"]  # shared with r13


def supporters(term, texts, mapping):
    """How many texts use ``term``, counting words the way keywords do."""
    return sum(term.casefold() in {t for t, _ in terms(text, mapping)} for text in texts)


@pytest.mark.parametrize("which", ["doc", "probe"])
def test_every_keyword_is_used_by_two_members_that_may_give_words(which, request):
    """One person's words, such as a name or a place, never become a keyword."""
    out = request.getfixturevalue(which)
    responses = (
        {r.id: r for r in request.getfixturevalue("synthetic")[0]}
        if which == "doc"
        else {r.id: r for r in proposals(*BK, *SPAM, *NAME, *PAIR, *COPY)}
    )
    dictionary = request.getfixturevalue("synthetic")[2] if which == "doc" else None
    silent = {
        f["response_id"] for f in out["flags"] if {"duplicate", *SCREENING} & set(f["reasons"])
    }
    speaking = [r for r in responses.values() if r.id not in silent and not r.is_empty]
    mapping = stems({w for r in speaking for w in word_list(keyword_text(r, dictionary)[0])})
    for group in out["groups"]:
        texts = [
            keyword_text(responses[m], dictionary)[0] for m in group["members"] if m not in silent
        ]
        for term in group["keywords"]:
            assert supporters(term, texts, mapping) >= 2, (group["id"], term)
        if group["size"] < 3:
            assert group["label"]["text"] == {}


@pytest.mark.parametrize("which", ["doc", "probe"])
def test_each_keyword_has_the_language_most_of_its_supporters_wrote_in(which, request):
    """keyword_langs gives one language per keyword, for screen readers."""
    out = request.getfixturevalue(which)
    responses = (
        {r.id: r for r in request.getfixturevalue("synthetic")[0]}
        if which == "doc"
        else {r.id: r for r in proposals(*BK, *SPAM, *NAME, *PAIR, *COPY)}
    )
    dictionary = request.getfixturevalue("synthetic")[2] if which == "doc" else None
    silent = {
        f["response_id"] for f in out["flags"] if {"duplicate", *SCREENING} & set(f["reasons"])
    }
    speaking = [r for r in responses.values() if r.id not in silent and not r.is_empty]
    mapping = stems({w for r in speaking for w in word_list(keyword_text(r, dictionary)[0])})
    for group in out["groups"]:
        assert len(group["keyword_langs"]) == len(group["keywords"]), group["id"]
        inputs = [keyword_text(responses[m], dictionary) for m in group["members"]]
        inputs = [pair for m, pair in zip(group["members"], inputs, strict=True) if m not in silent]
        for term, lang in zip(group["keywords"], group["keyword_langs"], strict=True):
            votes = Counter(
                text_lang
                for text, text_lang in inputs
                if term.casefold() in {t for t, _ in terms(text, mapping)}
            )
            assert lang == majority_language(votes), (group["id"], term, votes)


def test_quotes_mask_what_the_screen_found_and_say_so():
    response = Response(
        "a",
        "W",
        {
            "jv": "Omahku ing Jl. Melati No. 7 RT 02 RW 05, ojo dicritakke. "
            "Kadang aku pengin mati.",
            "id": "Rumahku di Jl. Melati No. 7 RT 02 RW 05, jangan diceritakan. Kadang aku pengin "
            "mati. Email aku di rina.kelas11@example.com.",
        },
        url="https://wiki.example.org/wiki/WikithonResponse:A",
    )
    item = excerpt(response, None)
    assert item["text"] == f"Omahku ing {MASK}, ojo dicritakke. Kadang aku {MASK}."
    assert item["gloss"]["text"] == (
        f"Rumahku di {MASK}, jangan diceritakan. Kadang aku {MASK}. Email aku di {MASK}."
    )
    assert item["masked"] is True
    assert item["url"] == "https://wiki.example.org/wiki/WikithonResponse:A"
    assert "truncated" not in item
    clean = excerpt(Response("b", "W", {"id": "Sekolah perlu ruang BK yang nyaman."}), None)
    assert "masked" not in clean


def test_quotes_mask_numbers_in_a_scripts_own_digits():
    words = write("Yen arep curhat WA aku ing", "jawa")
    response = Response("a", "W", {"jv": f"{words} {write('0812-0000-1234', 'jawa')}"})
    item = excerpt(response, None)
    assert item["text"] == f"{words} {MASK}"
    assert item["masked"] is True


def test_a_proposal_whose_script_hides_a_match_is_not_quoted(words, hash_embedder):
    """The needs_care word is found only in the Latin reading of the Balinese
    script, which cannot be masked, so no word of the proposal is quoted, not
    even the author's Indonesian version."""
    response = Response(
        "a",
        "W",
        {
            "ban": write("Guru BK goblok, ruang BK harus nyaman dan tenang.", "bali"),
            "id": "Guru BK kurang peduli, ruang BK harus nyaman dan tenang.",
        },
        url="https://wiki.example.org/wiki/WikithonResponse:A",
    )
    assert excerpt(response, words) == {
        "response_id": "a",
        "lang": "ban",
        "text": MASK,
        "url": "https://wiki.example.org/wiki/WikithonResponse:A",
        "masked": True,
    }
    out = build_document([response, *proposals(*PAIR)], W, hash_embedder)
    assert [f["reasons"] for f in out["flags"]] == [["needs_care"]]
    assert "Latin reading" in out["flags"][0]["detail"]
    shown = [*out["unique"], *(rep for g in out["groups"] for rep in g["representatives"])]
    assert [item["text"] for item in shown if item["response_id"] == "a"] == [MASK]
    # A field in script with nothing to find is quoted as usual.
    clean = Response("b", "W", {"ban": write("Ruang BK harus nyaman dan tenang.", "bali")})
    assert excerpt(clean, None)["text"] == clean.texts["ban"]


@pytest.mark.parametrize(
    "title",
    [
        pytest.param(write("Ruang curhat yang aman", "lontara"), id="script it cannot read"),
        pytest.param(write("Guru BK goblok", "bali"), id="a match only in the Latin reading"),
    ],
)
def test_a_title_that_hides_a_match_keeps_every_word_from_quotes(title):
    """Screening reads titles as well, since a wiki shows them in its reading
    box. When what a title holds cannot be masked, the flag says that none of
    the proposal's words are quoted, so the excerpt quotes none, though it
    never quotes the title itself."""
    response = Response(
        "a", "W", {"id": "Ruang BK harus nyaman dan tenang."}, {"id": title}, index=0
    )
    flag = flag_responses([response], FlagRules())["a"]
    assert "none of its words are quoted" in " ".join(flag.details)
    assert excerpt(response, None) == {
        "response_id": "a",
        "lang": "id",
        "text": MASK,
        "masked": True,
    }


def test_script_that_screening_cannot_read_is_grouped_but_never_quoted(
    hash_embedder, monkeypatch, clusters_validator, accounting
):
    """Javanese without spaces and Lontara are grouped, counted and listed as
    usual. Only quoting waits for a person: no word of them is quoted, not
    even the author's Indonesian, and they give no words to keywords."""
    bk = (
        "Ruang BK harus nyaman dan tenang. Siswa perlu berani bercerita. "
        "Guru BK harus mendengar. Sekolah wajib peduli."
    )
    responses = [
        *proposals(*PAIR),
        Response("jawa", "W", {"jv": write(bk, "jawa", spaces=False), "id": bk}, index=2),
        Response("lontara", "W", {"bug": write(bk, "lontara")}, index=3),
        Response("plain", "W", {"id": bk.replace("wajib", "harus")}, index=4),
        Response("bali", "W", {"ban": write(PAIR[0], "bali", spaces=False)}, index=5),
    ]
    out = build_document(responses, W, hash_embedder, Options(threshold=0.3))
    assert [error.message for error in clusters_validator.iter_errors(out)] == []
    assert accounting(out) == []
    assert {f["response_id"]: f["reasons"] for f in out["flags"]} == {
        "jawa": ["unscreened_script"],
        "lontara": ["unscreened_script"],
        "bali": ["too_short", "unscreened_script"],  # one sentence reads as one word
    }
    assert [g["members"] for g in out["groups"]] == [["jawa", "lontara", "plain"], ["r0", "r1"]]
    assert [rep["response_id"] for rep in out["groups"][0]["representatives"]] == ["plain"]
    assert out["groups"][0]["keywords"] == []  # one member left that may give words
    assert out["unique"] == [{"response_id": "bali", "lang": "ban", "text": MASK, "masked": True}]
    for response in responses[2:4]:
        assert excerpt(response, None) == {
            "response_id": response.id,
            "lang": response.original_lang,
            "text": MASK,
            "masked": True,
        }
    # Without the rule the same proposals land in the same places.
    monkeypatch.setattr("benang_merah.flags.unscreened", lambda text: [])
    monkeypatch.setattr("benang_merah.pipeline.unscreened", lambda text: [])
    plain = build_document(responses, W, hash_embedder, Options(threshold=0.3))
    assert [g["members"] for g in plain["groups"]] == [g["members"] for g in out["groups"]]
    assert [u["response_id"] for u in plain["unique"]] == ["bali"]
    assert plain["unique"][0]["text"] == responses[-1].texts["ban"]


def test_quotes_leave_out_direction_controls():
    """A right to left override can show a word or a number backwards. The quote
    leaves the controls out, so it shows in the order the screen read it."""
    item = excerpt(Response("a", "W", {"id": "Sekolah perlu \u202eruang BK\u202c nyaman."}), None)
    assert item["text"] == "Sekolah perlu ruang BK nyaman."
    assert "masked" not in item
    hidden = Response("b", "W", {"id": "WA aku di 0812-\u202e0000-1234 atau bit\u2066.ly/xxxx."})
    assert excerpt(hidden, None)["text"] == f"WA aku di {MASK} atau {MASK}."


def test_link_only_and_number_only_proposals_are_screened(hash_embedder):
    """The probe quoted a bare short link, a phone number and a 16 digit NIK."""
    texts = ["https://bit.ly/3xYzAbC", "0812 0000 1234", "9999011203070001", *PAIR]
    out = build_document(proposals(*texts), W, hash_embedder, Options(threshold=0.3))
    flagged = {f["response_id"]: f["reasons"] for f in out["flags"]}
    assert flagged == {
        "r0": ["link"],
        "r1": ["too_short", "placeholder", "personal_data"],
        "r2": ["too_short", "placeholder", "personal_data"],
    }
    assert [(u["response_id"], u["text"], u["masked"]) for u in out["unique"]] == [
        ("r0", MASK, True),
        ("r1", MASK, True),
        ("r2", MASK, True),
    ]


def test_excerpts_are_capped_so_unread_text_cannot_ride_into_a_quote(hash_embedder):
    """A proposal of 2,500 characters on the topic and 17,500 of gambling spam
    was quoted in full: the model reads only the start."""
    topic = "Sekolah perlu ruang konseling yang nyaman dan guru BK yang mau mendengarkan. " * 33
    spam = "Slot gacor maxwin hari ini, daftar sekarang juga dan dapatkan bonus. " * 260
    long = Response("long", "W", {"id": topic + spam})
    item = excerpt(long, None)
    assert len(item["text"]) <= EXCERPT_CHARS + 1
    assert item["text"].endswith("\u2026") and item["truncated"] is True
    assert "gacor" not in item["text"]
    assert item["text"][:-1] == item["text"][:-1].rstrip()
    out = build_document([long], W, hash_embedder)
    assert out["unique"][0]["truncated"] is True
    assert "gacor" not in json.dumps(out)
    short = excerpt(Response("s", "W", {"id": topic[:EXCERPT_CHARS]}), None)
    assert "truncated" not in short


def test_the_needs_care_list_is_recorded(doc):
    assert doc["generator"]["settings"]["flags"]["needs_care"] == {
        "entries": len(starting_list().entries),
        "sha256": starting_list().sha256,
    }
