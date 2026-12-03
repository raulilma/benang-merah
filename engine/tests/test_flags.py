from datetime import UTC, datetime

import pytest
from conftest import SYNTHETIC

from benang_merah.flags import FlagRules, flag_responses, is_filler, placeholder_key
from benang_merah.responses import Response, load_responses

EXPECTED = {
    "064": (["empty", "placeholder"], None),
    "065": (["empty"], None),
    "066": (["too_short", "placeholder"], None),
    "067": (["too_short"], None),
    "068": (["duplicate"], "018"),
    "069": (["duplicate"], "035"),
    "070": (["field_mismatch"], None),
    "071": (["field_mismatch"], None),
    "072": (["placeholder"], None),
}


def short(rid: str) -> str:
    return rid.rsplit("_", 1)[-1]


def test_synthetic_flags_match_the_dataset_notes():
    """data/synthetic/README.md lists the entries that should be flagged, and why."""
    flags = flag_responses(load_responses(SYNTHETIC / "responses.jsonl"), FlagRules())
    found = {}
    for rid, flag in flags.items():
        data = flag.to_json()
        duplicate_of = data.get("duplicate_of")
        found[short(rid)] = (data["reasons"], short(duplicate_of) if duplicate_of else None)
    assert found == EXPECTED


def r(rid, text, *, title=None, created=None, index=0):
    when = datetime.fromisoformat(created).astimezone(UTC) if created else None
    return Response(rid, "w", text, title=title or {}, created=when, index=index)


def reasons(responses, rules=None):
    flags = flag_responses(responses, rules or FlagRules())
    return {rid: flag.to_json()["reasons"] for rid, flag in flags.items()}


def test_too_short_counts_words_of_the_longest_field():
    rules = FlagRules(min_words=4)
    assert reasons([r("a", {"id": "tiga kata saja"})], rules) == {"a": ["too_short"]}
    assert reasons([r("a", {"id": "ini empat kata saja"})], rules) == {}
    assert reasons([r("a", {"jv": "setuju", "id": "saya setuju dengan usul ini"})], rules) == {}


@pytest.mark.parametrize(
    "text", ["Judul Jawaban", "judul  jawaban!", "Write your answer here", "TES", "...", "aaaa"]
)
def test_filler(text):
    assert is_filler(text, FlagRules())


@pytest.mark.parametrize("text", ["Ruang BK yang nyaman", "Jawaban saya tentang BK", "aa"])
def test_not_filler(text):
    assert not is_filler(text, FlagRules())


def test_placeholder_title_on_a_real_answer_is_flagged_but_kept():
    answer = r("a", {"id": "Sekolah perlu ruang konseling yang nyaman."}, title={"id": "Judul"})
    assert reasons([answer]) == {"a": ["placeholder"]}


def test_extra_placeholders():
    rules = FlagRules().with_placeholders(["Isi di sini"])
    assert placeholder_key("Isi di sini!") in rules.placeholders
    assert is_filler("isi di sini", rules)
    assert not is_filler("isi di sini", FlagRules())


def test_duplicate_points_to_the_earliest_even_when_it_comes_later_in_the_file():
    text = "Sediakan kotak curhat anonim di beberapa tempat supaya siswa berani bercerita."
    changed = text.replace("beberapa", "banyak")
    responses = [
        r("late", {"id": changed}, created="2026-11-22T10:00:00+07:00", index=0),
        r("early", {"id": text}, created="2026-11-17T10:00:00+07:00", index=1),
    ]
    flags = flag_responses(responses, FlagRules())
    assert list(flags) == ["late"]
    assert flags["late"].duplicate_of == "early"


def test_same_words_in_another_language_field_is_not_a_duplicate():
    responses = [
        r("a", {"id": "Sekolah perlu ruang konseling yang nyaman bagi semua siswa."}, index=0),
        r("b", {"jv": "Sekolah perlu ruang konseling yang nyaman bagi semua siswa."}, index=1),
    ]
    assert not any("duplicate" in found for found in reasons(responses).values())


def test_field_mismatch_only_for_languages_with_word_lists():
    indonesian = "Sekolah harus lebih mendengarkan suara siswa dan tidak hanya memberi tugas."
    assert reasons([r("a", {"jv": indonesian})]) == {"a": ["field_mismatch"]}
    assert reasons([r("a", {"id": indonesian})]) == {}
    assert reasons([r("a", {"ban": indonesian})]) == {}  # no Balinese word list: not judged


def test_a_few_loanwords_do_not_make_a_mismatch():
    mixed = (
        "Menurutku sekolah harus lebih peduli sama mental health siswa, soalnya banyak yang stress."
    )
    assert reasons([r("a", {"id": mixed})]) == {}


def test_detail_and_order_of_reasons():
    flag = flag_responses([r("a", {"id": ""}, title={"id": "Judul Jawaban"})], FlagRules())["a"]
    data = flag.to_json()
    assert data["reasons"] == ["empty", "placeholder"]
    assert data["detail"] == "No text in any language. The title matches a form default or filler."
