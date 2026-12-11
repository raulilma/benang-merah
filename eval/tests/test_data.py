from __future__ import annotations

import shutil
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from benang_merah_eval import loraxbench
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
from benang_merah_eval.paths import DATA_DIR, LORAXBENCH_DIR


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
    for data_dir in (DATA_DIR, LORAXBENCH_DIR):
        for name, digest in recorded_checksums(data_dir).items():
            assert sha256_of(data_dir / name) == digest, name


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


def test_loraxbench_has_250_sentences_in_every_variety() -> None:
    split = loraxbench.load()
    assert len(split) == 250
    assert split.rows_per_variety == 251
    # Premise 3410 repeats the Indonesian sentence of 3409, so it is left out.
    assert split.left_out == (("3410", "3409"),)
    assert split.languages == loraxbench.LANGUAGES
    assert all(len(texts) == 250 for texts in split.texts.values())
    assert all(text and text == text.strip() for texts in split.texts.values() for text in texts)
    assert len(set(split.texts["id"])) == 250
    assert split.ids[0] == "3125"
    assert split.texts["id"][0].startswith("Bupati Kotawaringin Timur saat ini")
    assert split.texts["sas"][0].startswith("Bupati ne Kotawaringin Timuq sak nane")
    assert set(loraxbench.LANGUAGE_NAMES) == set(loraxbench.LANGUAGES)


def test_loraxbench_javanese_registers_are_krama_and_ngoko() -> None:
    split = loraxbench.load()
    krama = {"punika", "menika", "sampun", "wonten", "inggih", "ingkang", "kaliyan"}
    ngoko = {"iki", "wis", "ana", "sing", "karo", "yaiku", "saka"}

    def count(lang: str, listed: set[str]) -> int:
        return sum(len(set(words(text)) & listed) for text in split.texts[lang])

    assert count("jv-x-krama", krama) > 10 * count("jv-x-krama", ngoko)
    assert count("jv-x-ngoko", ngoko) > 10 * count("jv-x-ngoko", krama)


def test_a_changed_loraxbench_file_is_refused(tmp_path: Path) -> None:
    copy = tmp_path / "loraxbench"
    shutil.copytree(LORAXBENCH_DIR, copy)
    with (copy / loraxbench.LORAXBENCH_FILE).open("ab") as handle:
        handle.write(b"\0")
    with pytest.raises(ChecksumError):
        loraxbench.load(copy)


def test_loraxbench_refuses_a_variety_without_every_premise(tmp_path: Path) -> None:
    rows = {
        "Premise ID": [1, 2, 1],
        "source_lang": ["sas", "sas", "ban"],
        "target_lang": ["id", "id", "id"],
        "source": ["a", "b", "c"],
        "target": ["x", "y", "x"],
    }
    pq.write_table(pa.table(rows), tmp_path / loraxbench.LORAXBENCH_FILE)
    digest = sha256_of(tmp_path / loraxbench.LORAXBENCH_FILE)
    (tmp_path / "SHA256SUMS").write_text(f"{digest}  {loraxbench.LORAXBENCH_FILE}\n")
    with pytest.raises(ValueError, match="does not have every premise"):
        loraxbench.load(tmp_path)


def test_function_words_ignore_case_accents_and_curly_apostrophes() -> None:
    accented, curly = chr(0xE9), chr(0x2019)
    found = loraxbench.function_words(f"Sibawa ri laleng, s{accented}ddi se{curly}re.")
    assert found == {"sibawa", "ri", "laleng", "seddi", "se're"}


def test_most_loraxbench_makassarese_sentences_use_buginese_words() -> None:
    found = loraxbench.checks(loraxbench.load())
    words_found = found["function_words"]
    assert words_found["mak"] == {"sentences_with": {"mak": 0, "bug": 119}, "matches_label": False}
    assert words_found["bug"] == {"sentences_with": {"mak": 1, "bug": 125}, "matches_label": True}
    assert all(words_found[lang]["matches_label"] is None for lang in ("sas", "ban", "bjn"))
    assert found["identical"] == [{"languages": ["mak", "bug"], "sentences": 11}]
    assert found["same_as_indonesian"]["bjn"] == 2
