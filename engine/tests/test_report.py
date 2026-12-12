import copy
import json
import re

import pytest
from conftest import FIXTURES

from benang_merah.embed import load_embedder
from benang_merah.pipeline import build_document
from benang_merah.report import (
    LANGUAGES,
    TEXT,
    _code,
    _lang,
    _link,
    _md,
    _number,
    render,
    without_text,
)
from benang_merah.responses import Response
from benang_merah.textutil import DIRECTION_CONTROLS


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


@pytest.mark.parametrize(
    ("ui", "row", "above", "below"),
    [
        ("en", "| With no text | 2 |", "| Unique voices |", "| Need a look |"),
        ("id", "| Tanpa teks | 2 |", "| Suara unik |", "| Perlu dilihat |"),
    ],
)
def test_the_summary_adds_up_with_the_proposals_that_have_no_text(doc, ui, row, above, below):
    text = render(doc, ui)
    assert text.index(above) < text.index(row) < text.index(below)
    summary = doc["summary"]
    assert summary["responses_total"] == (
        summary["responses_grouped"] + summary["responses_unique"] + without_text(doc)
    )


def test_a_summary_has_no_row_for_proposals_with_no_text_when_there_are_none(doc):
    flags = [flag for flag in doc["flags"] if "empty" not in flag["reasons"]]
    text = render({**doc, "flags": flags}, "en")
    assert "With no text" not in text
    assert "| Unique voices |" in text and "| Need a look |" in text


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
    assert glossed, (
        "the synthetic set should have a Javanese proposal without an Indonesian version"
    )
    assert "Glosa kata dari kamus, bukan terjemahan" in render(doc, "id")


def test_empty_sections_and_unknown_language(doc):
    bare = {**doc, "groups": [], "unique": [], "flags": []}
    text = render(bare, "id")
    assert "Tidak ada kelompok." in text
    assert text.count("Tidak ada.") == 2
    with pytest.raises(ValueError, match="id or en"):
        render(doc, "jv")


@pytest.mark.parametrize(
    ("code", "ui", "name"),
    [
        ("ban-bali", "id", "Bali (ban-bali)"),
        ("ban-bali", "en", "Balinese (ban-bali)"),
        ("ban", "en", "Balinese"),
        ("zzz-bali", "en", "zzz-bali"),
    ],
)
def test_a_language_with_a_script_is_named_with_its_code(code, ui, name):
    assert _lang(code, ui) == name


def hostile(doc):
    """The synthetic result with strings a person could type, or edit on the wiki."""
    doc = copy.deepcopy(doc)
    doc["wikithon"]["question"]["id"] = "Apa? [klik](javascript:alert(1)) <script>x</script>"
    group = doc["groups"][0]
    group["label"]["text"] = {"id": "**tebal** <b>label</b>"}
    group["keywords"] = ["<img src=x onerror=alert(1)>", "[a](b)"]
    rep = group["representatives"][0]
    rep["response_id"] = "WikithonResponse:back`tick` <img src=x onerror=alert(1)>"
    rep["text"] = "# Judul\n1. satu\n- dua\n<div style='display:none'>x</div> &lt;b&gt; [x](y)"
    rep["url"] = "javascript:alert(document.cookie)"
    group["members"][0] = rep["response_id"]
    doc["unique"][0]["url"] = "https://wiki.example.org/wiki/Ruang_(SMA_1)"
    return doc


def test_strings_from_the_document_cannot_become_html_or_links(doc):
    edited = hostile(doc)
    span = _code(edited["groups"][0]["representatives"][0]["response_id"])
    text = render(edited, "en")
    assert span == "``WikithonResponse:back`tick` <img src=x onerror=alert(1)>``"
    assert "<" not in text.replace(span, "").replace("\\<", "")  # code, or escaped
    targets = re.findall(r"(?<!\\)\]\(([^)]*)", text.replace(span, ""))
    assert targets and all(t.startswith("https://wiki.example.org/wiki/") for t in targets)
    assert "\\[klik\\](javascript:alert(1))" in text
    assert "\\*\\*tebal\\*\\* \\<b\\>label\\</b\\>" in text
    assert text.count(span) == 2  # as the source of the excerpt, and among the members
    assert "** \\# Judul\n> 1\\. satu\n> \\- dua\n" in text
    assert "\\&lt;b\\&gt;" in text


def test_only_web_addresses_become_links(doc):
    text = render(hostile(doc), "en")
    unique_id = doc["unique"][0]["response_id"]
    assert f"[{_md(unique_id)}](https://wiki.example.org/wiki/Ruang_%28SMA_1%29)" in text
    rid = hostile(doc)["groups"][0]["representatives"][0]["response_id"]
    assert f"\n{_code(rid)}\n" in text  # shown, but not as a link


def test_direction_controls_are_shown_as_their_codes(doc):
    """A right to left override in a string edited by hand would turn the rest
    of its line around unseen; the report writes each control as its code."""
    edited = copy.deepcopy(doc)
    edited["wikithon"]["question"]["id"] = "Apa \u202eusulmu?"
    edited["groups"][0]["label"] = {"text": {"id": "ruang \u2067BK"}, "source": "curator"}
    edited["groups"][0]["members"][0] = "WikithonResponse:\u202eA"
    edited["unique"][0]["text"] = "Sekolah perlu \u202eruang BK\u202c nyaman."
    text = render(edited, "id")
    assert not DIRECTION_CONTROLS & set(text)
    assert "Apa \\[U+202E\\]usulmu?" in text
    assert "ruang \\[U+2067\\]BK" in text
    assert "`WikithonResponse:[U+202E]A`" in text
    assert "Sekolah perlu \\[U+202E\\]ruang BK\\[U+202C\\] nyaman." in text


def test_hand_edited_fields_do_not_break_the_report(doc):
    edited = copy.deepcopy(doc)
    del edited["groups"][0]["keywords"]
    edited["groups"][1]["curation"]["status"] = "ditolak"
    del edited["groups"][2]["curation"]
    edited["groups"][3]["cohesion"] = "tinggi"
    edited["flags"][0]["reasons"] = ["not_a_reason"]
    # A document exported from a wiki keeps pointers to proposals, not their words.
    for item in [*edited["unique"], *(r for g in edited["groups"] for r in g["representatives"])]:
        item.pop("text", None)
        item.pop("gloss", None)
    text = render(edited, "id")
    rid = edited["unique"][0]["response_id"]
    assert _link(rid, edited["unique"][0]["url"]) in text
    assert f"*{TEXT['id']['label_auto']}, ditolak*" in text
    assert "kekompakan ?" in text
    assert "not\\_a\\_reason" in text


@pytest.mark.parametrize(
    ("text", "span"),
    [
        ("a", "`a`"),
        ("back`tick", "``back`tick``"),
        ("`x", "`` `x ``"),
        ("a``b`", "``` a``b` ```"),
        ("baris\nbaru", "`baris baru`"),
    ],
)
def test_code_spans_hold_any_id(text, span):
    assert _code(text) == span


def test_screened_and_shortened_quotes_say_so():
    texts = [
        "Kalau mau curhat WA aku di 0812-0000-1234 atau buka bit.ly/xxxx, goblok.",
        "Sekolah perlu ruang konseling yang nyaman dan guru yang mau mendengarkan. " * 20,
    ]
    responses = [Response(f"r{n}", "W", {"id": t}, index=n) for n, t in enumerate(texts)]
    wikithon = {"id": "W", "question": {"id": "Apa usulmu?"}}
    doc = build_document(responses, wikithon, load_embedder("hash"))
    text = render(doc, "id")
    # The mask is escaped like any other text, so it shows as "[…]".
    assert "Kalau mau curhat WA aku di \\[\u2026\\] atau buka \\[\u2026\\], \\[\u2026\\]." in text
    assert "0812" not in text and "goblok" not in text
    assert "> *Sebagian kata disembunyikan di sini" in text
    assert "> *Dipendekkan di sini; usulan lengkapnya ada di halamannya.*" in text
    assert "tampak seperti data pribadi, ada tautan, ada kata yang perlu dibaca dulu" in text
    english = render(doc, "en")
    assert "> *Some words are hidden here until a person has read this proposal" in english
    assert "looks like personal data, has a link, has words to read first" in english


def excerpts(doc):
    return [*(rep for g in doc["groups"] for rep in g["representatives"]), *doc["unique"]]


def pointer(item, ui):
    rid = item["response_id"]
    return f"- {_link(rid, item.get('url')) or _code(rid)} ({LANGUAGES[ui][item['lang']]})"


@pytest.mark.parametrize("ui", ["id", "en"])
def test_a_result_with_pointers_only_lists_each_proposal_by_id_and_language(doc, ui):
    # A result exported from a wiki keeps pointers to proposals, not their words.
    wiki = copy.deepcopy(doc)
    for item in excerpts(wiki):
        del item["text"]
        item.pop("gloss", None)
    wiki.pop("glosses", None)
    del wiki["unique"][0]["url"]
    wiki["unique"][1].update(masked=True, truncated=True)
    text = render(wiki, ui)
    assert text.count(TEXT[ui]["pointers"]) == 1
    assert TEXT[ui]["pointers"] not in render(doc, ui)
    assert not [line for line in text.splitlines() if line.startswith(">")], "no quote at all"
    assert "**[" not in text, "no language label with nothing next to it"
    assert TEXT[ui]["masked"] not in text and TEXT[ui]["truncated"] not in text
    for item in excerpts(wiki):
        assert f"\n{pointer(item, ui)}\n" in text
    first = wiki["unique"][0]  # no address, so its id is not a link
    assert f"\n- {_code(first['response_id'])} ({LANGUAGES[ui][first['lang']]})\n" in text


def test_an_excerpt_without_words_is_never_an_empty_quote(doc):
    edited = copy.deepcopy(doc)
    blank = edited["groups"][0]["representatives"][1]
    blank["text"] = "  "
    gone = edited["unique"][0]
    del gone["text"]
    text = render(edited, "en")
    assert TEXT["en"]["pointers"] not in text, "the other proposals' words are still there"
    assert not re.search(r"^> \*\*\[[^\]]*\]\*\* *$", text, re.MULTILINE)
    # Each is a list of its own, with a blank line before the next quote.
    assert f"\n{pointer(blank, 'en')}\n\n> " in text
    assert f"\n{pointer(gone, 'en')}\n\n> " in text


# Compared with chance (#119).

UNRELATED = {
    "available": True,
    "pairs": 2209,
    "at_or_above_floor": 33,
    "by_chance": 31.0312,
    "p": 0.3854,
    "alpha": 0.05,
    "unrelated": True,
}


# How the numbers of UNRELATED read in each language.
SHOWN = {
    "en": {"pairs": "2,209", "floor": "0.13", "many": "3,030"},
    "id": {"pairs": "2.209", "floor": "0,13", "many": "3.030"},
}


def groups_part(text: str, ui: str) -> str:
    """The report from its groups heading to the first group."""
    start = text.index(f"## {TEXT[ui]['groups']}\n")
    return text[start : text.index("### ", start)]


@pytest.mark.parametrize("ui", ["en", "id"])
def test_the_report_says_when_proposals_look_no_more_alike_than_chance(doc, ui):
    unrelated = copy.deepcopy(doc)
    unrelated["chance"] = UNRELATED
    part = groups_part(render(unrelated, ui), ui)
    shown = SHOWN[ui]
    expected = TEXT[ui]["chance_unrelated"].format(
        observed=33, pairs=shown["pairs"], floor=shown["floor"], expected="31", p="39%"
    )
    assert expected in part
    related = copy.deepcopy(doc)
    related["chance"] = {**UNRELATED, "at_or_above_floor": 3030, "p": 0.0, "unrelated": False}
    part = groups_part(render(related, ui), ui)
    assert (
        TEXT[ui]["chance_related"].format(
            observed=shown["many"],
            pairs=shown["pairs"],
            floor=shown["floor"],
            expected="31",
            p=TEXT[ui]["below_one"],
        )
        in part
    )
    assert TEXT[ui]["chance_unrelated"][:30] not in part


def test_the_report_says_in_english_what_to_do_with_the_groups(doc):
    unrelated = copy.deepcopy(doc)
    unrelated["chance"] = {**UNRELATED, "by_chance": 0.62}
    text = render(unrelated, "en")
    assert (
        "These proposals are not more alike than unrelated texts would be by chance, so read "
        "the suggested groups as weak hints: 33 of their 2,209 pairs have a similarity of at "
        "least 0.13, the model's floor, where different sentences would give about 0.6, and "
        "chance alone gives as many or more 39% of the time."
    ) in text


def test_the_report_says_in_indonesian_what_to_do_with_the_groups(doc):
    unrelated = copy.deepcopy(doc)
    unrelated["chance"] = {**UNRELATED, "by_chance": 0.62}
    text = render(unrelated, "id")
    assert (
        "jadi anggap kelompok yang disarankan sebagai petunjuk lemah: 33 dari 2.209 pasangannya "
        "punya kemiripan paling sedikit 0,13, batas bawah model, sementara kalimat yang berbeda "
        "sudah memberi sekitar 0,6, dan peluang kebetulan saja memberi sebanyak itu atau lebih "
        "adalah 39%."
    ) in text


# Numbers in the report's language (#285).


@pytest.mark.parametrize(
    ("value", "ui", "digits", "shown"),
    [
        (2209, "en", 0, "2,209"),
        (2209, "id", 0, "2.209"),
        (0.28, "en", 2, "0.28"),
        (0.28, "id", 2, "0,28"),
        (12345.67, "en", 1, "12,345.7"),
        (12345.67, "id", 1, "12.345,7"),
        (72, "id", 0, "72"),
    ],
)
def test_numbers_have_the_separators_of_the_report_language(value, ui, digits, shown):
    assert _number(value, ui, digits) == shown


@pytest.mark.parametrize(
    ("ui", "threshold", "cohesion"),
    [("id", r"ambang kemiripan \d,\d\d ", r"\d,\d\d"), ("en", r"threshold \d\.\d\d ", r"\d\.\d\d")],
)
def test_decimals_are_written_as_the_report_language_writes_them(doc, ui, threshold, cohesion):
    text = render(doc, ui)
    assert re.search(threshold, text)
    word = "kekompakan" if ui == "id" else "cohesion"
    found = re.findall(rf"{word} (\S+)", text)
    assert found and all(re.fullmatch(cohesion, value) for value in found)


@pytest.mark.parametrize(
    ("ui", "row", "langs"),
    [
        ("en", "| Proposals | 1,500 |", "Indonesian 1,200"),
        ("id", "| Usulan | 1.500 |", "Indonesia 1.200"),
    ],
)
def test_large_counts_have_thousands_separators(doc, ui, row, langs):
    summary = {**doc["summary"], "responses_total": 1500, "languages": {"id": 1200}}
    text = render({**doc, "summary": summary}, ui)
    assert row in text
    assert f"| {TEXT[ui]['languages']} | {langs} |" in text


@pytest.mark.parametrize(
    ("reason", "key"), [("no_shares", "chance_no_shares"), ("no_pairs", "chance_no_pairs")]
)
def test_the_report_says_why_the_check_did_not_run(doc, reason, key):
    edited = copy.deepcopy(doc)
    edited["chance"] = {"available": False, "reason": reason}
    for ui in ("en", "id"):
        assert TEXT[ui][key] in groups_part(render(edited, ui), ui)


def test_a_result_without_the_check_says_nothing_of_chance(doc):
    edited = copy.deepcopy(doc)
    del edited["chance"]
    for ui in ("en", "id"):
        text = render(edited, ui)
        assert not any(TEXT[ui][key][:40] in text for key in TEXT[ui] if key.startswith("chance_"))
    # Hand-edited counts show as unknown, and nothing breaks.
    edited["chance"] = {**UNRELATED, "pairs": "many", "p": None}
    edited["generator"]["settings"]["threshold"].pop("floor")
    text = render(edited, "en")
    assert "33 of their ? pairs have a similarity of at least ?" in text
