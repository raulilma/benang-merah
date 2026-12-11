import json

import pytest
from conftest import FIXTURES

from benang_merah.report import render


@pytest.fixture(scope="module")
def doc():
    return json.loads((FIXTURES / "synthetic.hash.clusters.json").read_text(encoding="utf-8"))


def test_indonesian_report(doc):
    text = render(doc, "id")
    assert text.startswith("# Laporan Benang Merah\n")
    assert "| Usulan | 72 |" in text
    assert "### g1: " in text
    assert "*label yang disarankan mesin, belum ditinjau*" in text
    assert "kosong" in text and "duplikat" in text and "mirip dengan" in text
    for english in ("No text in any language", "Nearly identical", "Unique voices"):
        assert english not in text


def test_english_report(doc):
    text = render(doc, "en")
    assert text.startswith("# Benang Merah report\n")
    assert "| Proposals | 72 |" in text
    assert "language does not match the field" in text


def test_original_words_come_before_a_labelled_reading_aid(doc):
    text = render(doc, "en")
    item = next(
        rep
        for g in doc["groups"]
        for rep in g["representatives"]
        if rep.get("gloss", {}).get("source") == "author"
    )
    original = text.index(item["text"])
    label = text.index("*The author's own version in Indonesian:*", original)
    assert original < label < text.index(item["gloss"]["text"], label)


def test_dictionary_glosses_say_they_are_not_a_translation(doc):
    glossed = [
        item
        for item in [rep for g in doc["groups"] for rep in g["representatives"]] + doc["unique"]
        if item.get("gloss", {}).get("source") == "dictionary"
    ]
    assert glossed, "the synthetic set should have a Javanese answer without an Indonesian version"
    assert "Glosa kata dari kamus, bukan terjemahan" in render(doc, "id")


def test_empty_sections_and_unknown_language(doc):
    bare = {**doc, "groups": [], "unique": [], "flags": []}
    text = render(bare, "id")
    assert "Tidak ada kelompok." in text
    assert text.count("Tidak ada.") == 2
    with pytest.raises(ValueError, match="id or en"):
        render(doc, "jv")
