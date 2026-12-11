import hashlib
import json

import pytest
from conftest import FIXTURES, SYNTHETIC

from benang_merah.cli import main

RESPONSES = str(SYNTHETIC / "responses.jsonl")
WIKITHON = str(SYNTHETIC / "wikithon.json")
DICTIONARY = str(SYNTHETIC / "dictionary.tsv")
FIXED = "2026-12-03T15:00:00Z"


def group(tmp_path, *extra):
    out = tmp_path / "out" / "synthetic.clusters.json"
    args = ["group", RESPONSES, "--wikithon", WIKITHON, "--model", "hash", "-o", str(out)]
    return main([*args, *extra]), out


def test_group_writes_the_same_document_as_the_library(tmp_path):
    code, out = group(tmp_path, "--dictionary", DICTIONARY, "--generated-at", FIXED)
    assert code == 0
    golden = json.loads((FIXTURES / "synthetic.hash.clusters.json").read_text(encoding="utf-8"))
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert doc["summary"] == golden["summary"]
    assert [g["members"] for g in doc["groups"]] == [g["members"] for g in golden["groups"]]
    assert not out.with_name(out.name + ".tmp").exists()


def test_source_date_epoch_fixes_the_time(tmp_path, monkeypatch):
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1764774000")
    code, out = group(tmp_path)
    assert code == 0
    assert json.loads(out.read_text(encoding="utf-8"))["generated_at"] == "2025-12-03T15:00:00Z"


def test_options_are_recorded(tmp_path):
    code, out = group(
        tmp_path, "--no-centre", "--threshold", "0.5", "--min-words", "3", "--batch-size", "8"
    )
    assert code == 0
    settings = json.loads(out.read_text(encoding="utf-8"))["generator"]["settings"]
    assert settings["centre"] is False
    assert settings["threshold"] == {"mode": "fixed", "value": 0.5}
    assert settings["flags"]["min_words"] == 3
    assert settings["batch_size"] == 8


def test_each_text_is_encoded_on_its_own_by_default(tmp_path):
    code, out = group(tmp_path)
    assert code == 0
    assert json.loads(out.read_text(encoding="utf-8"))["generator"]["settings"]["batch_size"] == 1


def test_report_in_both_languages(tmp_path, capsys):
    code, out = group(tmp_path, "--dictionary", DICTIONARY, "--generated-at", FIXED)
    assert code == 0
    capsys.readouterr()
    assert main(["report", str(out)]) == 0
    assert "# Laporan Benang Merah" in capsys.readouterr().out
    report = tmp_path / "report.en.md"
    assert main(["report", str(out), "--lang", "en", "-o", str(report)]) == 0
    assert report.read_text(encoding="utf-8").startswith("# Benang Merah report\n")


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["group", "missing.jsonl", "--wikithon", WIKITHON, "--model", "hash"], "missing.jsonl"),
        (["group", RESPONSES, "--wikithon", RESPONSES, "--model", "hash"], "not valid JSON"),
        (["group", RESPONSES, "--wikithon", WIKITHON, "--dictionary-signal"], "needs --dictionary"),
        (["report", RESPONSES], "not valid JSON"),
        (["report", WIKITHON], "not a clusters document, missing generated_at"),
    ],
)
def test_input_errors_exit_with_2(args, message, caplog):
    assert main(args) == 2
    assert message in caplog.text


def test_bad_arguments_stop_before_any_work(capsys):
    with pytest.raises(SystemExit) as stop:
        main(["group", RESPONSES, "--wikithon", WIKITHON, "--threshold", "1.5"])
    assert stop.value.code == 2
    assert "between -1 and 1" in capsys.readouterr().err


def test_models_lists_the_registry(tmp_path, capsys):
    assert main(["models", "--cache-dir", str(tmp_path)]) == 0
    listing = capsys.readouterr().out
    assert "hash" in listing and "built in" in listing
    assert "not downloaded" in listing


def test_a_community_word_list_for_needs_care(tmp_path):
    words = tmp_path / "kata-kami.txt"
    words.write_text("# Daftar kata komunitas\nbodoh\nkampung sebelah\n", encoding="utf-8")
    code, out = group(tmp_path, "--needs-care", str(words))
    assert code == 0
    recorded = json.loads(out.read_text(encoding="utf-8"))["generator"]["settings"]["flags"]
    assert recorded["needs_care"] == {
        "entries": 2,
        "sha256": hashlib.sha256(words.read_bytes()).hexdigest(),
    }
    assert (
        main(
            [
                "group",
                RESPONSES,
                "--wikithon",
                WIKITHON,
                "--model",
                "hash",
                "--needs-care",
                str(tmp_path / "missing.txt"),
                "-o",
                str(out),
            ]
        )
        == 2
    )
