from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from benang_merah_eval.lexicon import LEXICON_FILES, coverage, lexicon_rows, load_lexicon, words
from benang_merah_eval.nusax import (
    FOCUS,
    LANGUAGE_NAMES,
    LANGUAGES,
    LOCAL,
    SENTIMENTS,
    ChecksumError,
    load_sentiment,
    load_split,
    recorded_checksums,
    sha256_of,
)
from benang_merah_eval.paths import DATA_DIR


def test_test_split_has_400_sentences_in_12_languages() -> None:
    split = load_split("test")
    assert len(split) == 400
    assert split.languages == LANGUAGES
    assert split.ids[0] == "0" and split.ids[-1] == "399"
    assert all(len(texts) == 400 for texts in split.texts.values())
    assert all(text for texts in split.texts.values() for text in texts)


def test_valid_split_shares_no_sentence_with_test() -> None:
    valid, test = load_split("valid"), load_split("test")
    assert len(valid) == 100
    for lang in LANGUAGES:
        assert set(valid.texts[lang]).isdisjoint(test.texts[lang]), lang


def test_texts_are_aligned_by_id() -> None:
    split = load_split("test")
    assert split.texts["id"][0].startswith("Dekat dengan hotel saya menginap")
    assert split.texts["ban"][0].startswith("Nampek saking hotel tiang nginep")
    assert not split.texts["ban"][0].endswith(" ")


def test_every_committed_file_matches_its_checksum() -> None:
    for name, digest in recorded_checksums().items():
        assert sha256_of(DATA_DIR / name) == digest, name


def test_a_changed_file_is_refused(tmp_path: Path) -> None:
    copy = tmp_path / "nusax"
    shutil.copytree(DATA_DIR, copy)
    with (copy / "test.csv").open("a", encoding="utf-8") as handle:
        handle.write("400,changed\n")
    with pytest.raises(ChecksumError):
        load_split("test", data_dir=copy)


def test_language_lists_are_consistent() -> None:
    assert set(FOCUS) <= set(LOCAL)
    assert set(LANGUAGES) == set(LANGUAGE_NAMES)
    assert set(LEXICON_FILES) == set(LOCAL)
    assert all(set(names) == {"id", "en"} for names in LANGUAGE_NAMES.values())


def test_lexicon_maps_local_words_to_indonesian() -> None:
    balinese = load_lexicon("ban")
    assert balinese["aon"] == ("abu",)
    assert all(headword == headword.strip().lower() for headword in balinese)
    assert all(glosses for glosses in balinese.values())


def test_words_keep_inner_apostrophes_and_hyphens() -> None:
    assert words("Na makanja' anre-anre, 2 kali!") == ["na", "makanja", "anre-anre", "kali"]
    assert words("ma'bbenni") == ["ma'bbenni"]


def test_coverage_counts_known_words() -> None:
    result = coverage(["aon aon tiang"], {"aon": ("abu",), "tiang": ("tiang",)})
    assert result["tokens"] == 3
    assert result["covered"] == pytest.approx(1.0)
    assert result["covered_and_different"] == pytest.approx(2 / 3)


def test_lexicon_rows_keep_the_file_order() -> None:
    rows = lexicon_rows("ban")
    assert rows[:2] == [("abu", "abu"), ("aon", "abu")]
    assert len(rows) > len(load_lexicon("ban")) > 500


def test_sentiment_labels_belong_to_the_test_sentences() -> None:
    test = load_split("test")
    labels = load_sentiment(test)
    assert len(labels) == len(test)
    assert {label: labels.count(label) for label in SENTIMENTS} == {
        "positive": 151,
        "neutral": 96,
        "negative": 153,
    }
    with pytest.raises(ValueError):
        load_sentiment(load_split("valid"))
