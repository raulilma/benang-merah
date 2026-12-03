import json

import pytest
from conftest import SYNTHETIC

from benang_merah.responses import InputError, Response, load_responses, load_wikithon


def response(text, **extra):
    return Response(id="r", wikithon="w", text=text, **extra)


@pytest.mark.parametrize(
    ("text", "lang"),
    [
        ({"jv": "Aku setuju", "id": "Saya setuju"}, "jv"),
        ({"id": "Saya setuju", "jv": "Aku setuju"}, "jv"),
        ({"en": "I agree", "id": "Saya setuju"}, "id"),
        ({"id": " ", "jv": "", "en": "I agree"}, "en"),
        ({"ban": "Tiang setuju", "jv": "Aku setuju"}, "ban"),
        ({"jv": "  ", "ban": "Tiang setuju", "id": "Saya setuju"}, "ban"),
        ({"id": "", "en": "   "}, None),
        ({}, None),
    ],
)
def test_original_language_rule(text, lang):
    """First non-empty local language field, then Indonesian, then English."""
    r = response(text)
    assert r.original_lang == lang
    assert r.is_empty is (lang is None)
    assert r.original_text == (text[lang].strip() if lang else "")


def test_earliest_uses_time_then_file_order(tmp_path):
    records = [
        {"id": "a", "wikithon": "w", "text": {"id": "x"}, "created": "2026-11-20T10:00:00+07:00"},
        {"id": "b", "wikithon": "w", "text": {"id": "x"}, "created": "2026-11-20T02:30:00Z"},
        {"id": "c", "wikithon": "w", "text": {"id": "x"}},
        {"id": "d", "wikithon": "w", "text": {"id": "x"}},
    ]
    path = tmp_path / "responses.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    responses = load_responses(path)
    # 10:00 at +07:00 is 03:00 UTC, so b came first; undated answers follow in file order.
    assert [r.id for r in sorted(responses, key=lambda r: r.order)] == ["b", "a", "c", "d"]


def test_synthetic_dataset_loads_without_meta():
    responses = load_responses(SYNTHETIC / "responses.jsonl")
    assert len(responses) == 72
    assert len({r.id for r in responses}) == 72
    assert not hasattr(responses[0], "meta")
    assert sum(r.is_empty for r in responses) == 2


@pytest.mark.parametrize(
    ("line", "message"),
    [
        ("{not json", "not valid JSON"),
        ('{"wikithon": "w", "text": {}}', "id must be"),
        ('{"id": "a", "wikithon": "w"}', "text is required"),
        ('{"id": "a", "wikithon": "w", "text": {"Jawa": "x"}}', "invalid language key"),
        ('{"id": "a", "wikithon": "w", "text": {"jv": 3}}', "must be a string"),
        ('{"id": "a", "wikithon": "w", "text": {}, "created": "2026-11-20 10:00"}', "time zone"),
        ('{"id": "a", "wikithon": "w", "text": {}, "created": "yesterday"}', "RFC 3339"),
    ],
)
def test_invalid_lines_are_reported_with_their_line_number(tmp_path, line, message):
    path = tmp_path / "responses.jsonl"
    path.write_text('{"id": "ok", "wikithon": "w", "text": {}}\n\n' + line + "\n", encoding="utf-8")
    with pytest.raises(InputError, match=message) as error:
        load_responses(path)
    assert ":3:" in str(error.value)


def test_duplicate_ids_are_refused(tmp_path):
    path = tmp_path / "responses.jsonl"
    record = '{"id": "a", "wikithon": "w", "text": {"id": "x"}}\n'
    path.write_text(record * 2, encoding="utf-8")
    with pytest.raises(InputError, match="already used on line 1"):
        load_responses(path)


def test_wikithon_file(tmp_path):
    wikithon = load_wikithon(SYNTHETIC / "wikithon.json")
    assert wikithon["source"] == "synthetic"
    assert list(wikithon["question"]) == ["id", "jv", "en"]
    bad = tmp_path / "wikithon.json"
    bad.write_text(json.dumps({"id": "W", "question": {}, "owner": "x"}), encoding="utf-8")
    with pytest.raises(InputError, match="unknown field"):
        load_wikithon(bad)
    bad.write_text(json.dumps({"id": "W", "question": {}, "source": "survey"}), encoding="utf-8")
    with pytest.raises(InputError, match="source must be"):
        load_wikithon(bad)
    bad.write_text(json.dumps({"id": "W"}), encoding="utf-8")
    with pytest.raises(InputError, match="question is required"):
        load_wikithon(bad)
