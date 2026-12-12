import json
import time
from datetime import UTC, datetime

import pytest
from conftest import REPO, SYNTHETIC

from benang_merah.aksara import write
from benang_merah.flags import (
    DUPLICATE_WORDS,
    REASONS,
    Flag,
    FlagRules,
    copy_sets,
    find_duplicates,
    flag_responses,
    is_filler,
    placeholder_key,
)
from benang_merah.report import TEXT
from benang_merah.responses import Response, load_responses
from benang_merah.screen import parse_word_list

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


@pytest.mark.parametrize(
    "text",
    [
        "Judul Usulan",
        "Usulan",
        "Usulan Saya",
        "Tulis usulanmu di sini",
        "Tuliskan usulan di sini",
        "Isi usulan di sini",
        "Write your proposal here",
        "Proposal title",
        "Your proposal",
        # A form may name it a policy proposal.
        "Judul Usulan Kebijakan",
        "Usulan kebijakan",
        "Tulis usulan kebijakanmu di sini",
        "Policy proposal title",
        "Write your policy proposal here",
        "Your policy proposal",
    ],
)
def test_proposal_form_defaults_are_filler_next_to_the_old_ones(text):
    assert is_filler(text, FlagRules())
    assert reasons([r("a", {"id": "Sekolah perlu ruang konseling."}, title={"id": text})]) == {
        "a": ["placeholder"]
    }


@pytest.mark.parametrize(
    "text",
    [
        "Ruang BK yang nyaman",
        "Jawaban saya tentang BK",
        "Usulan saya tentang BK",
        "Usulan kebijakan tentang ruang BK",
        "aa",
    ],
)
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


def test_screening_flags_name_what_they_found_without_repeating_it():
    flags = flag_responses(
        [
            r("phone", {"id": "Kalau mau curhat WA aku di 0812-0000-1234 ya, aku siap dengerin."}),
            r("nik", {"id": "Data diri: NIK 9999011203070001, nomor HP +62 857 0000 5678."}),
            r("home", {"id": "Rumahku di Jl. Melati No. 7 RT 02 RW 05, aku susah tidur."}),
            r("spam", {"id": "Slot gacor maxwin, daftar di https://example.com/gacor88 sekarang."}),
            r("care", {"id": "Guru BK itu tolol dan bangsat, nggak pantas jadi guru."}),
            r("fine", {"id": "Sekolah perlu ruang BK yang nyaman dan tenang."}),
        ],
        FlagRules(),
    )
    found = {rid: flag.to_json() for rid, flag in flags.items()}
    assert {rid: data["reasons"] for rid, data in found.items()} == {
        "phone": ["personal_data"],
        "nik": ["personal_data"],
        "home": ["personal_data"],
        "spam": ["link"],
        "care": ["needs_care"],
    }
    assert found["phone"]["detail"] == "Has what looks like a phone number, masked in quotes."
    assert found["nik"]["detail"] == (
        "Has what looks like a phone number and an ID number, masked in quotes."
    )
    assert found["home"]["detail"] == "Has what looks like a home address, masked in quotes."
    assert found["spam"]["detail"] == "Has 1 link, masked in quotes."
    assert found["care"]["detail"] == (
        "Has 2 words or phrases from the needs_care list, masked in quotes."
    )
    details = " ".join(data["detail"] for data in found.values())
    for secret in ("0812", "9999", "Melati", "example", "tolol", "bangsat"):
        assert secret not in details


def test_script_versions_of_the_screening_cases():
    """Numbers in a script's own digits are masked as written. What only the
    Latin reading of the script shows cannot be masked, so nothing is quoted."""
    jawa = {
        "phone": "Kalau mau curhat WA aku di 0812-0000-1234 ya, aku siap dengerin.",
        "nik": "Data diri: NIK 9999011203070001, nomor HP +62 857 0000 5678.",
        "home": "Rumahku di Jl. Melati No. 7 RT 02 RW 05, aku susah tidur.",
        "care": "Guru BK itu tolol dan bangsat, nggak pantas jadi guru.",
        "fine": "Sekolah perlu ruang BK yang nyaman dan tenang.",
    }
    responses = [r(rid, {"jv": write(text, "jawa")}) for rid, text in jawa.items()]
    responses.append(r("both", {"ban": write("Guru BK itu goblok,", "bali") + " cek bit.ly/xxxx"}))
    flags = flag_responses(responses, FlagRules())
    found = {rid: flag.to_json() for rid, flag in flags.items()}
    assert {rid: data["reasons"] for rid, data in found.items()} == {
        "phone": ["personal_data"],
        "nik": ["personal_data"],
        "home": ["personal_data"],
        "care": ["needs_care"],
        "both": ["link", "needs_care"],
    }
    assert found["phone"]["detail"] == "Has what looks like a phone number, masked in quotes."
    assert found["nik"]["detail"] == (
        "Has what looks like a phone number and an ID number, masked in quotes."
    )
    unquoted = (
        "Some of this was found only in the Latin reading of its script, "
        "so none of its words are quoted."
    )
    assert found["home"]["detail"] == f"Has what looks like a home address. {unquoted}"
    assert found["care"]["detail"] == (
        f"Has 2 words or phrases from the needs_care list. {unquoted}"
    )
    assert found["both"]["detail"] == (
        f"Has 1 link. Has 1 word or phrase from the needs_care list. {unquoted}"
    )


def test_script_that_screening_cannot_read_word_by_word_is_flagged():
    """Lontara and Makasar lose final consonants in their reading, and script
    written without spaces reads as one long word, so screening cannot read
    them word by word. What it does find as written is still named."""
    text = "Guru BK itu goblok. Ruang BK harus nyaman. Siswa perlu tempat cerita. Itu saja."
    responses = [
        r("jawa", {"jv": write(text, "jawa", spaces=False)}),
        r("lontara", {"bug": write(text, "lontara"), "id": text.replace("goblok", "cuek")}),
        r("phone", {"ban": write(text, "bali", spaces=False) + " WA 0812-0000-1234"}),
        r("spaced", {"jv": write(text.replace("goblok", "cuek"), "jawa")}),
    ]
    flags = flag_responses(responses, FlagRules())
    found = {rid: flag.to_json() for rid, flag in flags.items()}
    assert {rid: data["reasons"] for rid, data in found.items()} == {
        "jawa": ["unscreened_script"],
        "lontara": ["unscreened_script"],
        "phone": ["personal_data", "unscreened_script"],
    }
    assert found["jawa"]["detail"] == (
        "Has Javanese script written without spaces between words, which screening "
        "cannot read word by word, so none of its words are quoted."
    )
    assert found["lontara"]["detail"] == (
        "Has Buginese (Lontara) script, whose Latin reading loses final consonants, so "
        "screening cannot read it word by word and none of its words are quoted."
    )
    assert found["phone"]["detail"].startswith("Has what looks like a phone number. Has Balinese")
    for secret in ("goblok", "0812"):
        assert secret not in json.dumps(found)


def test_every_reason_is_in_the_schema_and_the_report():
    schema = json.loads((REPO / "schema" / "clusters.schema.json").read_text(encoding="utf-8"))
    # read_first is the schema's last reason: a wiki writes it in place of the
    # screening reasons, and the engine never does.
    enum = schema["$defs"]["flag"]["properties"]["reasons"]["items"]["enum"]
    assert [*REASONS, "read_first"] == enum
    assert "read_first" not in REASONS
    for lang, strings in TEXT.items():
        assert list(strings["reasons"]) == list(REASONS), lang


def test_titles_are_screened_as_texts_are():
    # A wiki shows a proposal's title in its reading box, so a title is screened too.
    answer = r("a", {"id": "Sekolah perlu ruang BK yang nyaman."}, title={"id": "WA 081200001234"})
    assert reasons([answer]) == {"a": ["personal_data"]}
    plain = r("b", {"id": "Sekolah perlu ruang BK yang nyaman."}, title={"id": "Ruang BK"})
    assert reasons([plain]) == {}


def test_screening_reasons_come_after_the_others():
    answer = r("a", {"id": "tes"}, title={"id": "Judul Usulan"})
    spam = r("b", {"id": "Info lengkap di bit.ly/xxxx, goblok."})
    assert reasons([answer, spam]) == {
        "a": ["too_short", "placeholder"],
        "b": ["link", "needs_care"],
    }


def test_a_community_word_list_replaces_the_starting_list():
    text = {"id": "Anak dari kampung sebelah itu bodoh, guru BK juga goblok."}
    assert reasons([r("a", text)]) == {"a": ["needs_care"]}  # goblok is in the starting list
    ours = FlagRules().with_needs_care(parse_word_list("kampung sebelah\n", "ours"))
    assert reasons([r("a", text)], ours) == {"a": ["needs_care"]}
    assert flag_responses([r("a", text)], ours)["a"].to_json()["detail"] == (
        "Has 1 word or phrase from the needs_care list, masked in quotes."
    )
    empty = FlagRules().with_needs_care(parse_word_list("", "none"))
    assert reasons([r("a", text)], empty) == {}
    assert ours.settings()["needs_care"] == {"entries": 1, "sha256": "ours"}


def test_copies_are_a_duplicate_with_what_it_repeats_and_their_copies():
    flags = {
        "b": Flag("b", ["duplicate"], duplicate_of="a"),
        "c": Flag("c", ["duplicate"], duplicate_of="b"),  # like b, not quite like a
        "e": Flag("e", ["duplicate"], duplicate_of="x"),  # x is not among the ids
        "f": Flag("f", ["duplicate"], duplicate_of="x"),
        "g": Flag("g", ["too_short"]),
    }
    assert copy_sets(["a", "b", "c", "d", "e", "f", "g"], flags) == [[0, 1, 2], [4, 5]]
    assert copy_sets(["d", "g"], flags) == []


def test_a_proposal_read_only_in_part_waits_for_a_person():
    """A text or title longer than the engine reads (responses.TEXT_LIMIT) was
    screened only up to there, so its proposal is flagged too_long, which
    names the fields and nothing of what they say."""
    one = Response("a", "w", {"id": "Sekolah perlu ruang BK yang nyaman."}, cut=("text.id",))
    two = Response(
        "b",
        "w",
        {"jv": "Aku pengin ruang BK sing kepenak."},
        title={"en": "A safe place"},
        cut=("text.jv", "title.en"),
    )
    found = {rid: flag.to_json() for rid, flag in flag_responses([one, two], FlagRules()).items()}
    assert {rid: data["reasons"] for rid, data in found.items()} == {
        "a": ["too_long"],
        "b": ["too_long"],
    }
    assert found["a"]["detail"] == (
        "The id text is longer than 20,000 characters, so only the first 20,000 were "
        "read and screened, and none of the proposal's words are quoted."
    )
    assert found["b"]["detail"].startswith(
        "The jv text and the en title are longer than 20,000 characters"
    )


def test_long_texts_are_compared_on_their_first_words():
    """Comparing two texts word for word takes time that grows with the
    product of their lengths, so long ones are compared on their first
    DUPLICATE_WORDS words, once their lengths show they could be copies."""
    start = " ".join(f"kata{i}" for i in range(DUPLICATE_WORDS))
    first = r("a", {"id": f"{start} {'ruang ' * DUPLICATE_WORDS}"}, index=0)
    second = r("b", {"id": f"{start} {'taman ' * DUPLICATE_WORDS}"}, index=1)
    assert find_duplicates([first, second], FlagRules()) == {"b": "a"}
    # Ten thousand words said over and over: the worst case for the matcher.
    copies = [r(rid, {"id": "jl " * 10_000}, index=i) for i, rid in enumerate("cd")]
    began = time.perf_counter()
    assert find_duplicates(copies, FlagRules()) == {"d": "c"}
    assert time.perf_counter() - began < 5
