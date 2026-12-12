import codecs
import json
import logging
import unicodedata

import pytest
from conftest import REPO, SYNTHETIC

from benang_merah.responses import (
    TEXT_LIMIT,
    InputError,
    Response,
    check_responses,
    is_web_url,
    load_responses,
    load_wikithon,
)

RECORD = '{"id": "a", "wikithon": "w", "text": {"id": "Sekolah perlu ruang BK yang nyaman."}}'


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
        # A code the engine does not know never outranks Indonesian or English.
        ({"zzz": "lorem ipsum", "id": "Saya setuju"}, "id"),
        ({"xx": "Saya setuju", "en": "I agree"}, "en"),
        ({"xx": "Saya setuju"}, "xx"),
        ({"gor": "Wau setuju", "id": "Saya setuju"}, "gor"),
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
    # 10:00 at +07:00 is 03:00 UTC, so b came first; undated proposals follow in file order.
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


def write(tmp_path, data, name="responses.jsonl"):
    path = tmp_path / name
    path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    return path


@pytest.mark.parametrize(
    "data",
    [
        codecs.BOM_UTF8 + (RECORD + "\n").encode("utf-8") * 1,
        (RECORD + "\r\n").encode("utf-8"),
        codecs.BOM_UTF16_LE + (RECORD + "\r\n").encode("utf-16-le"),
        codecs.BOM_UTF16_BE + (RECORD + "\n").encode("utf-16-be"),
    ],
    ids=["utf8-bom", "crlf", "utf16-le", "utf16-be"],
)
def test_files_are_read_as_editors_save_them(tmp_path, data):
    (response,) = load_responses(write(tmp_path, data))
    assert response.id == "a"
    assert response.texts == {"id": "Sekolah perlu ruang BK yang nyaman."}


def test_a_line_that_is_not_utf8_is_named(tmp_path):
    latin1 = RECORD.replace('"a"', '"b"').replace("nyaman", "caf\u00e9") + "\n"
    path = write(tmp_path, (RECORD + "\n").encode() + latin1.encode("cp1252"))
    with pytest.raises(InputError, match=r":2: this line is not UTF-8 .*--encoding cp1252"):
        load_responses(path)
    assert load_responses(path, encoding="cp1252")[1].texts["id"].endswith("caf\u00e9.")


def test_a_byte_order_mark_inside_a_joined_file_is_skipped(tmp_path):
    path = write(tmp_path, RECORD + "\n\ufeff" + RECORD.replace('"a"', '"b"') + "\n")
    assert [r.id for r in load_responses(path)] == ["a", "b"]


@pytest.mark.parametrize(
    ("line", "message"),
    [
        (RECORD[:40], "column 39: it seems cut off, or has a line break inside a text"),
        ('{id: "a"}', "column 2: a name is not in double quotes"),
        (RECORD + RECORD, "put each proposal on a line of its own"),
        ('{"id": "a", "wikithon": "w", "text": {"id": "x\\q"}}', "backslash"),
        ("{", "one whole proposal must be on each line"),
    ],
)
def test_json_errors_say_where_and_what_to_do(tmp_path, line, message):
    path = write(tmp_path, RECORD + "\n" + line + "\n")
    with pytest.raises(InputError, match=":2: ") as error:
        load_responses(path)
    assert message in str(error.value)


def test_a_deeply_nested_line_is_refused_plainly(tmp_path):
    deep = RECORD[:-1] + ', "meta": ' + "[" * 100_000 + "]" * 100_000 + "}"
    with pytest.raises(InputError, match=":1: nested too deeply to read"):
        load_responses(write(tmp_path, deep + "\n"))


def test_half_an_emoji_is_replaced_and_warned_about(tmp_path, caplog):
    line = '{"id": "a", "wikithon": "w", "text": {"id": "Ruang curhat yang aman \\ud83d"}}'
    with caplog.at_level(logging.WARNING):
        (response,) = load_responses(write(tmp_path, line + "\n"))
    assert response.texts["id"] == "Ruang curhat yang aman \ufffd"
    assert response.texts["id"].encode("utf-8")
    assert ":1: half of a character" in caplog.text


@pytest.mark.parametrize(
    ("key", "hint"),
    [
        ("id\n", "id"),
        ("ID", "id"),
        ("id-ID", "id"),
        ("JAV", "jv"),
        # A script as BCP 47 writes it, and a region, which the format leaves out.
        ("ban-Bali", "ban-bali"),
        ("ban_bali", "ban-bali"),
        ("ban-bali\n", "ban-bali"),
        ("zh-Hans-CN", "zh-hans"),
        ("en-gb", "en"),
    ],
)
def test_language_keys_must_match_whole(tmp_path, key, hint):
    line = json.dumps({"id": "a", "wikithon": "w", "text": {key: "Saya setuju"}})
    with pytest.raises(InputError, match="two or three lower case letters, such as id or jv") as e:
        load_responses(write(tmp_path, line + "\n"))
    assert f"did you mean {hint}?" in str(e.value)


def test_a_language_key_can_name_a_script_as_mediawiki_writes_it(tmp_path, caplog):
    # Synthetic texts: "Basa Bali" in Balinese script, which MediaWiki codes ban-bali, and
    # "Bahasa Melayu" in Jawi, ms-arab.
    records = [
        {"id": "a", "wikithon": "w", "text": {"id": "Saya setuju", "ban-bali": "ᬩᬲᬩᬮᬶ"}},
        {"id": "b", "wikithon": "w", "text": {"ban": "Basa Bali", "ban-bali": "ᬩᬲᬩᬮᬶ"}},
        {"id": "c", "wikithon": "w", "text": {"en": "I agree", "msa-arab": "بهاس ملايو"}},
        {"id": "d", "wikithon": "w", "text": {"zzz-bali": "ᬩᬲᬩᬮᬶ", "id": "Saya setuju"}},
    ]
    path = write(tmp_path, "".join(json.dumps(r) + "\n" for r in records))
    with caplog.at_level(logging.INFO):
        a, b, c, d = load_responses(path)
    # A script does not change the language: ban-bali is local, as ban is.
    assert (a.original_lang, b.original_lang) == ("ban-bali", "ban")
    assert c.original_lang == "ms-arab" and list(c.text) == ["en", "ms-arab"]
    assert "language key 'msa-arab' is read as 'ms-arab'" in caplog.text
    assert d.original_lang == "id"
    assert "language key 'zzz-bali' is not one the engine knows" in caplog.text
    assert "'ban-bali' is not one" not in caplog.text


def test_language_aliases_are_read_as_the_usual_keys(tmp_path, caplog):
    records = [
        {"id": "a", "wikithon": "w", "text": {"eng": "I agree", "ind": "Saya setuju"}},
        {"id": "b", "wikithon": "w", "text": {"jav": "Aku setuju"}, "title": {"sun": "Satuju"}},
        {"id": "c", "wikithon": "w", "text": {"id": "Saya setuju", "ind": "Saya juga"}},
    ]
    path = write(tmp_path, "".join(json.dumps(r) + "\n" for r in records[:2]))
    with caplog.at_level(logging.INFO):
        a, b = load_responses(path)
    assert a.texts == {"en": "I agree", "id": "Saya setuju"}
    assert a.original_lang == "id"
    assert (b.original_lang, b.title) == ("jv", {"su": "Satuju"})
    assert "language key 'jav' is read as 'jv'" in caplog.text
    with pytest.raises(InputError, match="both 'id' and 'ind', which name the same language"):
        load_responses(write(tmp_path, json.dumps(records[2]) + "\n"))


def test_unknown_language_codes_and_fields_are_warned_about(tmp_path, caplog):
    records = [
        {"id": "a", "wikithon": "w", "text": {"zzz": "lorem ipsum", "id": "Saya setuju"}},
        {"id": "b", "wikithon": "w", "text": {}, "teks": {"id": "Saya setuju"}},
        {"id": "c", "wikithon": "w", "text": {}, "teks": {"id": "Saya juga"}},
    ]
    path = write(tmp_path, "".join(json.dumps(r) + "\n" for r in records))
    with caplog.at_level(logging.WARNING):
        a, b, c = load_responses(path)
    assert a.original_lang == "id"
    assert "responses.jsonl:1: language key 'zzz' is not one the engine knows" in caplog.text
    assert "unknown field 'teks' was left out (did you mean text?) (lines 2 and 3)" in caplog.text
    assert b.is_empty and c.is_empty
    path = write(tmp_path, json.dumps({"id": "d", "wikithon": "w", "teks": {}}) + "\n")
    with pytest.raises(
        InputError, match=r"text is required \(the line has 'teks'; did you mean text"
    ):
        load_responses(path)


@pytest.mark.parametrize("name", ["usulan", "jawaban"])
def test_a_field_named_for_the_proposal_hints_at_text(tmp_path, caplog, name):
    record = {"id": "a", "wikithon": "w", "text": {"id": "Saya setuju"}, name: {"id": "Saya"}}
    with caplog.at_level(logging.WARNING):
        load_responses(write(tmp_path, json.dumps(record) + "\n"))
    assert f"unknown field '{name}' was left out (did you mean text?)" in caplog.text


def test_ids_are_normalised_and_must_be_plain_text(tmp_path):
    decomposed = unicodedata.normalize("NFD", "Jawab\u00e1n")
    lines = [json.dumps({"id": f" {decomposed} ", "wikithon": "w", "text": {}})]
    lines.append(json.dumps({"id": "\U0001f469\u200d\U0001f4bb", "wikithon": "w", "text": {}}))
    first, second = load_responses(write(tmp_path, "\n".join(lines) + "\n"))
    assert first.id == "Jawab\u00e1n" == unicodedata.normalize("NFC", first.id)
    assert second.id == "\U0001f469\u200d\U0001f4bb"  # a joiner inside an emoji is fine
    for bad, message in [
        ("   ", "id is only spaces"),
        ("baris\nbaru", r"control or invisible character \(U\+000A\)"),
        ("rlo_\u202efdp.exe", r"\(U\+202E\)"),
        ("ab\u200bc", r"\(U\+200B\)"),
    ]:
        line = json.dumps({"id": bad, "wikithon": "w", "text": {}})
        with pytest.raises(InputError, match=message):
            load_responses(write(tmp_path, line + "\n"))


def test_ids_are_unique_after_normalising(tmp_path):
    lines = [
        json.dumps({"id": "Jawab\u00e1n", "wikithon": "w", "text": {}}),
        json.dumps({"id": "Jawaba\u0301n", "wikithon": "w", "text": {}}),
    ]
    with pytest.raises(InputError, match=r":2: .*already used on line 1 \(written differently"):
        load_responses(write(tmp_path, "\n".join(lines) + "\n"))


@pytest.mark.parametrize(
    ("url", "kept"),
    [
        ("https://wiki.example.org/wiki/WikithonResponse:Ruang_curhat_(SMA_1)", True),
        ("HTTP://wiki.example.org/wiki/A%20B", True),
        ("javascript:alert(document.cookie)", False),
        ("data:text/html,<script>alert(1)</script>", False),
        ("https://x.example/a) [klik di sini](https://phish.example", False),
        ("https://wiki.example.org/wiki/<b>", False),
        ("https:no-host", False),
        ("//wiki.example.org/wiki/A", False),
    ],
)
def test_only_web_addresses_are_kept_as_url(tmp_path, caplog, url, kept):
    assert is_web_url(url) is kept
    line = json.dumps({"id": "a", "wikithon": "w", "text": {}, "url": url})
    with caplog.at_level(logging.WARNING):
        (response,) = load_responses(write(tmp_path, line + "\n"))
    assert response.url == (url if kept else None)
    assert ("so it was left out" in caplog.text) is not kept


def test_page_and_revision_ids_come_together(tmp_path):
    def read(**ids):
        line = json.dumps({"id": "a", "wikithon": "w", "text": {"id": "Ya"}, **ids})
        return load_responses(write(tmp_path, line + "\n"))[0]

    pinned = read(page_id=12, revision_id=345)
    assert (pinned.page_id, pinned.revision_id) == (12, 345)
    assert (read().page_id, read().revision_id) == (None, None)
    with pytest.raises(InputError, match="page_id and revision_id come together"):
        read(page_id=12)
    with pytest.raises(InputError, match="page_id and revision_id come together"):
        read(revision_id=345)
    for wrong in (0, -1, True, 1.5, "12"):
        with pytest.raises(InputError, match="must be a whole number from 1 up"):
            read(page_id=wrong, revision_id=345)


def test_proposals_without_text_or_for_another_question_stop_early():
    wikithon = {"id": "w", "question": {"id": "Apa?"}}
    with pytest.raises(InputError, match="no proposals found"):
        check_responses([], wikithon, "responses.jsonl")
    empty = [
        Response(id="a", wikithon="w", text={"id": " "}),
        Response(id="b", wikithon="w", text={}),
    ]
    with pytest.raises(InputError, match="none of the 2 proposals has any text"):
        check_responses(empty, wikithon, "responses.jsonl")
    other = [Response(id="a", wikithon="Wikithon:Lain", text={"id": "Saya setuju"})]
    with pytest.raises(InputError, match="are for Wikithon:Lain, but the question is w; check"):
        check_responses(other, wikithon, "responses.jsonl")
    check_responses([*empty, Response(id="c", wikithon="w", text={"id": "Ya"})], wikithon, "r")


def test_question_file_quirks(tmp_path, caplog):
    question = {"id": "W", "question": {"ind": "Apa?"}, "url": "javascript:alert(1)"}
    path = write(tmp_path, codecs.BOM_UTF8 + json.dumps(question).encode(), "wikithon.json")
    with caplog.at_level(logging.WARNING):
        wikithon = load_wikithon(path)
    assert wikithon == {"id": "W", "question": {"id": "Apa?"}}
    assert "url is not a web address" in caplog.text
    path = write(tmp_path, '{\n  "id": "W",\n  question: {}\n}\n', "wikithon.json")
    with pytest.raises(InputError, match=r"wikithon.json:3: not valid JSON at column 3: a name"):
        load_wikithon(path)
    path = write(
        tmp_path, '{"id": "W", "question": {"id": "caf\u00e9?"}}'.encode("cp1252"), "w.json"
    )
    with pytest.raises(InputError, match=r"w.json:1: this line is not UTF-8"):
        load_wikithon(path)


def test_the_repository_validator_reads_json_lines_the_same_way(tmp_path):
    """tools/validate_json.py, like the engine, ends a line only at a line feed."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("validate_json", REPO / "tools/validate_json.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    line = '{"id": "a", "wikithon": "w", "text": {"id": "Satu\u2028dua"}}'
    path = write(tmp_path, f"{line}\r\n\n{line.replace('a', 'b', 1)}\n")
    assert [number for number, _ in module.json_lines(path)] == [1, 3]
    assert [r.id for r in load_responses(path)] == ["a", "b"]


def test_a_text_or_title_longer_than_the_limit_is_read_only_that_far(tmp_path, caplog):
    long = "Sekolah perlu ruang BK yang nyaman. " * 600  # 21,600 characters
    record = {
        "id": "a",
        "wikithon": "w",
        "title": {"id": "Ruang BK " * 3000},
        "text": {"id": long, "en": "A short one stays whole."},
    }
    with caplog.at_level(logging.WARNING):
        (response,) = load_responses(write(tmp_path, json.dumps(record) + "\n"))
    assert response.text["id"] == long.strip()[:TEXT_LIMIT]
    assert len(response.title["id"]) == TEXT_LIMIT
    assert response.text["en"] == "A short one stays whole."
    assert sorted(response.cut) == ["text.id", "title.id"]
    assert "longer than 20,000 characters was read only that far" in caplog.text
    # Spaces around a text are not read, so they do not count.
    padded = {"id": "b", "wikithon": "w", "text": {"id": " " * 30_000 + "Saya setuju."}}
    (response,) = load_responses(write(tmp_path, json.dumps(padded) + "\n"))
    assert response.cut == ()
