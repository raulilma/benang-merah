import codecs
import hashlib
import io
import json
import logging
import os
import stat
import sys
from dataclasses import replace

import pytest
from conftest import FIXTURES, SYNTHETIC

from benang_merah import cli
from benang_merah.aksara import write
from benang_merah.cli import main
from benang_merah.models import MODELS, ChanceShares
from benang_merah.report import render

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
    assert sorted(p.name for p in out.parent.iterdir()) == [out.name]  # no temporary file left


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
    floor = MODELS["hash"].raw_group_floor
    assert settings["threshold"] == {"mode": "fixed", "value": 0.5, "floor": floor}
    assert settings["flags"]["min_words"] == 3
    assert settings["batch_size"] == 8


def test_a_threshold_below_the_floor_is_raised_and_said(tmp_path, caplog):
    floor = MODELS["hash"].group_floor
    code, out = group(tmp_path, "--threshold", "0.05")
    assert code == 0
    settings = json.loads(out.read_text(encoding="utf-8"))["generator"]["settings"]
    assert settings["threshold"] == {"mode": "fixed", "value": floor, "floor": floor}
    assert f"threshold 0.05 is below the floor of hash, {floor}" in caplog.text
    caplog.clear()
    assert group(tmp_path, "--threshold", "0.5")[0] == 0
    assert "floor" not in caplog.text


def test_the_run_says_when_proposals_look_no_more_alike_than_chance(tmp_path, caplog, monkeypatch):
    caplog.set_level(logging.INFO, logger="benang_merah")
    assert group(tmp_path)[0] == 0
    assert "chance" not in caplog.text  # the hash backend has no shares
    caplog.clear()
    shares = ChanceShares(same_language=0.9, cross_language=0.9)
    measured = replace(MODELS["hash"], chance_shares=shares, raw_chance_shares=shares)
    monkeypatch.setitem(MODELS, "hash", measured)
    code, out = group(tmp_path)
    assert code == 0
    found = json.loads(out.read_text(encoding="utf-8"))["chance"]
    assert found["unrelated"] is True
    assert (
        f"these proposals look no more alike than chance ({found['at_or_above_floor']} pairs "
        f"at the floor, about {found['by_chance']:.0f} by chance): read the groups as weak hints"
    ) in caplog.text


def test_the_run_says_how_many_proposals_have_no_text(tmp_path, caplog):
    caplog.set_level(logging.INFO, logger="benang_merah")
    assert group(tmp_path)[0] == 0
    assert " unique, 2 with no text, 9 flagged (threshold " in caplog.text
    caplog.clear()
    lines = (SYNTHETIC / "responses.jsonl").read_text(encoding="utf-8").splitlines()
    texted = tmp_path / "texted.jsonl"
    # The two proposals with no text have text fields that are empty or only spaces.
    kept = [line for line in lines if "".join(json.loads(line)["text"].values()).strip()]
    texted.write_text("".join(line + "\n" for line in kept), encoding="utf-8")
    out = tmp_path / "texted.clusters.json"
    args = ["group", str(texted), "--wikithon", WIKITHON, "--model", "hash", "-o", str(out)]
    assert main(args) == 0
    assert " unique, " in caplog.text
    assert "with no text" not in caplog.text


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


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        (["--threshold", "1.5"], "a cosine similarity is at most 1"),
        (["--threshold=-0.5"], "at 0 or below, unrelated proposals would share a group"),
        (["--threshold", "0"], "at 0 or below"),
        (["--threshold", "0,8"], "write decimals with a dot: 0.8"),
        (["--threshold", "nan"], "use auto or a cosine similarity such as 0.85"),
        (["--duplicate-similarity", "nan"], "above 0 and at most 1, such as 0.9"),
        (["--duplicate-similarity", "inf"], "above 0 and at most 1, such as 0.9"),
        (["--duplicate-similarity=-1"], "above 0 and at most 1, such as 0.9"),
        (["--duplicate-similarity", "2"], "above 0 and at most 1, such as 0.9"),
        (["--min-words", "abc"], "use a whole number of 1 or more"),
        (["--threads", "0"], "use a whole number of 1 or more"),
        (["-o", ""], "give a file name, such as clusters.json"),
        (["--encoding", "utf-16"], "keeps plain letters as single bytes"),
        (["--encoding", "latin-9000"], "unknown encoding"),
    ],
)
def test_bad_arguments_stop_before_any_work(capsys, extra, message):
    with pytest.raises(SystemExit) as stop:
        main(["group", RESPONSES, "--wikithon", WIKITHON, *extra])
    assert stop.value.code == 2
    err = capsys.readouterr().err
    assert message in err
    assert "_positive" not in err and "Traceback" not in err


def test_models_lists_the_registry(tmp_path, capsys):
    assert main(["models", "--cache-dir", str(tmp_path)]) == 0
    listing = capsys.readouterr().out
    assert "hash" in listing and "built in" in listing
    assert "not downloaded" in listing


def early(tmp_path, responses=RESPONSES, *extra):
    """Group with a model that is not downloaded: anything that reached it would exit 3."""
    args = ["group", str(responses), "--wikithon", WIKITHON, "--model", "e5-small"]
    return main([*args, "--cache-dir", str(tmp_path / "no-models"), *extra])


@pytest.fixture
def offline(monkeypatch):
    monkeypatch.setenv("BENANG_MERAH_OFFLINE", "1")


def test_problems_stop_before_the_model_loads(tmp_path, caplog, offline, monkeypatch):
    empty = tmp_path / "empty.jsonl"
    empty.write_text("\n  \n", encoding="utf-8")
    other = tmp_path / "other.jsonl"
    other.write_text('{"id": "a", "wikithon": "Wikithon:Lain", "text": {"id": "Ya"}}\n')
    folder = tmp_path / "folder"
    folder.mkdir()
    a_file = tmp_path / "file.json"
    a_file.write_text("{}")
    cases = [
        ([empty], "no proposals found"),
        ([other], "the proposals are for Wikithon:Lain, but the question is"),
        ([RESPONSES, "-o", str(folder)], "is a folder; give a file name for -o"),
        ([RESPONSES, "-o", str(a_file / "out.json")], "is a file, not a folder"),
    ]
    for args, message in cases:
        caplog.clear()
        assert early(tmp_path, *args) == 2, message
        assert message in caplog.text
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "abc")
    assert early(tmp_path) == 2
    assert "SOURCE_DATE_EPOCH is 'abc'; it must be a whole number of seconds" in caplog.text
    monkeypatch.delenv("SOURCE_DATE_EPOCH")
    assert early(tmp_path, RESPONSES) == 3  # with good input, the model is the next step
    assert "the e5-small model is not downloaded" in caplog.text


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="needs POSIX permissions")
def test_a_folder_that_cannot_be_written_stops_before_the_model_loads(tmp_path, caplog, offline):
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0o555)
    try:
        assert early(tmp_path, RESPONSES, "-o", str(locked / "out.json")) == 2
        assert early(tmp_path, RESPONSES, "-o", str(locked / "new" / "out.json")) == 2
    finally:
        locked.chmod(0o755)
    assert caplog.text.count("permission denied; choose another place for -o") == 2


def test_the_output_is_written_whole_or_not_at_all(tmp_path, monkeypatch):
    out = tmp_path / "clusters.json"
    assert cli._temporary(out) != cli._temporary(out)  # each writer has its own
    stale = tmp_path / "clusters.json.tmp"
    stale.mkdir()  # left by an older version; no longer in the way
    cli._write("{}\n", out)
    assert out.read_text(encoding="utf-8") == "{}\n"

    def broken(source, target):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(cli.os, "replace", broken)
    with pytest.raises(OSError, match="No space left"):
        cli._write('{"new": true}\n', out)
    assert out.read_text(encoding="utf-8") == "{}\n"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["clusters.json", "clusters.json.tmp"]


@pytest.mark.skipif(os.name != "posix", reason="file modes are POSIX")
def test_the_output_is_for_its_owner_only(tmp_path):
    """A result holds proposals' words and the titles of their pages, so the
    files the engine writes are readable by their owner only, whatever the
    umask, and a link where the temporary file goes is never followed."""
    before = os.umask(0o022)
    try:
        code, out = group(tmp_path, "--generated-at", FIXED)
        report = tmp_path / "laporan.md"
        assert main(["report", str(out), "-o", str(report)]) == 0
    finally:
        os.umask(before)
    assert code == 0
    for path in (out, report):
        assert stat.S_IMODE(path.stat().st_mode) == 0o600, path
    victim = tmp_path / "victim.txt"
    victim.write_text("untouched", encoding="utf-8")
    link = tmp_path / "link.tmp"
    link.symlink_to(victim)
    with pytest.raises(FileExistsError):
        cli._create(link)
    assert victim.read_text(encoding="utf-8") == "untouched"


def test_not_a_number_never_reaches_the_json():
    with pytest.raises(ValueError, match="not a number"):
        cli._dumps({"cohesion": float("nan")})


def test_unexpected_errors_print_one_line_and_debug_adds_the_traceback(
    tmp_path, capsys, caplog, monkeypatch
):
    clusters = str(FIXTURES / "synthetic.hash.clusters.json")

    def failing(doc, ui):
        raise TypeError("boom")

    monkeypatch.setattr(cli, "render", failing)
    assert main(["report", clusters]) == 2
    assert "unexpected TypeError: boom. Run again with --debug" in caplog.text
    assert "Traceback" not in capsys.readouterr().err
    assert main(["report", clusters, "--debug"]) == 2
    assert "Traceback (most recent call last)" in capsys.readouterr().err
    assert main(["--debug", "report", clusters]) == 2
    assert "Traceback (most recent call last)" in capsys.readouterr().err


def test_ctrl_c_stops_with_one_line(monkeypatch, caplog, capsys):
    def interrupted(doc, ui):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "render", interrupted)
    assert main(["report", str(FIXTURES / "synthetic.hash.clusters.json")]) == 130
    assert "stopped before the end" in caplog.text
    assert "Traceback" not in capsys.readouterr().err


def test_a_reader_that_stops_early_gets_no_traceback(monkeypatch, caplog):
    class ClosedPipe(io.StringIO):
        def write(self, text):
            raise BrokenPipeError(32, "Broken pipe")

    monkeypatch.setattr(sys, "stdout", ClosedPipe())
    assert main(["report", str(FIXTURES / "synthetic.hash.clusters.json")]) == 1
    assert caplog.text == ""


def test_standard_output_is_utf8_on_every_platform(tmp_path, monkeypatch):
    """Before Python 3.15, Windows writes a redirected standard output in its
    code page, so `report clusters.json > report.md` stopped at the first
    letter of Balinese script. A stream in Windows-1252 stands in for it."""
    responses = tmp_path / "responses.jsonl"
    proposals = [
        {
            "id": "a",
            "wikithon": "W",
            "text": {"ban": write("Ruang BK harus nyaman dan tenang.", "bali")},
        },
        {
            "id": "b",
            "wikithon": "W",
            "text": {"id": "Ruang BK harus nyaman, tenang, dan ramah\u2026"},
        },
    ]
    responses.write_text("".join(json.dumps(p) + "\n" for p in proposals), encoding="utf-8")
    wikithon = tmp_path / "wikithon.json"
    wikithon.write_text(json.dumps({"id": "W", "question": {"id": "Apa?"}}), encoding="utf-8")

    def run(*args):
        written = io.BytesIO()
        stream = io.TextIOWrapper(written, encoding="cp1252", newline="\n")
        monkeypatch.setattr(sys, "stdout", stream)
        assert main(list(args)) == 0
        stream.flush()
        return written.getvalue()

    raw = run("group", str(responses), "--wikithon", str(wikithon), "--model", "hash")
    doc = json.loads(raw.decode("utf-8"))
    saved = tmp_path / "clusters.json"
    saved.write_bytes(raw)
    for lang in ("id", "en"):
        assert run("report", str(saved), "--lang", lang) == render(doc, lang).encode("utf-8")


def test_report_reads_a_file_saved_with_a_byte_order_mark(tmp_path, capsys):
    saved = tmp_path / "clusters.json"
    golden = (FIXTURES / "synthetic.hash.clusters.json").read_bytes()
    saved.write_bytes(codecs.BOM_UTF8 + golden)
    assert main(["report", str(saved)]) == 0
    assert capsys.readouterr().out.startswith("# Laporan Benang Merah\n")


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
