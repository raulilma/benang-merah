"""The screening rules, on small invented texts.

Every phone number, ID number, address and link below is made up: phone
numbers use 0000 blocks, ID numbers start with the unused region 9999, and
web addresses use example domains.
"""

import hashlib
import random
import re
import time
from importlib import resources

import pytest

from benang_merah.aksara import write
from benang_merah.responses import InputError
from benang_merah.screen import (
    MASK,
    _emails,
    _name_before,
    find_links,
    find_personal_data,
    load_word_list,
    mask,
    parse_word_list,
    screen,
    screen_reading,
    starting_list,
    unscreened,
)
from benang_merah.textutil import DIRECTION_CONTROLS


def found(text: str, finder=find_personal_data) -> list[tuple[str, str]]:
    return [(text[span.start : span.end], span.kind) for span in finder(text)]


def masked(text: str) -> str:
    return mask(text, [span for spans in screen(text, starting_list()).values() for span in spans])


PHONE_NUMBERS = [
    "0812-0000-1234",
    "0812 0000 1234",
    "081200005678",
    "+62 857 0000 5678",
    "+62-812-0000-1234",
    "6281200001234",
    "(031) 0000123",
    "021 0000 1234",
    # Spaces around a hyphen, a run of spaces, no-break spaces, the dash a
    # word processor puts in place of a hyphen, and no space after brackets.
    "0812 - 0000 - 1234",
    "+62 812 - 0000 - 1234",
    "0812  0000  1234",
    "0812\u00a00000\u00a01234",
    "0812\u20130000\u20131234",
    "(031)0000123",
]
ID_NUMBERS = ["9999011203070001", "9999 0112 0307 0001", "999901120307000"]


@pytest.mark.parametrize("number", PHONE_NUMBERS)
def test_phone_numbers(number):
    assert found(f"WA aku di {number}, aku siap dengerin.") == [(number, "phone")]


@pytest.mark.parametrize(
    ("text", "number"),
    [
        ("Hubungi hp0812-0000-1234 ya.", "0812-0000-1234"),
        ("Hubungi WA081200005678 ya.", "081200005678"),
        ("Hubungi Telp(031)0000123 ya.", "(031)0000123"),
        ("Hubungi 0812 . 0000 . 1234 ya.", "0812 . 0000 . 1234"),
    ],
)
def test_phone_numbers_right_after_a_word_or_with_spaced_dots(text, number):
    assert found(text) == [(number, "phone")]


@pytest.mark.parametrize("number", ID_NUMBERS)
def test_id_numbers(number):
    assert found(f"Data diri: NIK {number}.") == [(number, "id_number")]


def test_email_and_handle():
    text = "Email aku di rina.kelas11@example.com atau DM @rina.kelas11 ya."
    assert found(text) == [
        ("rina.kelas11@example.com", "email"),
        ("@rina.kelas11", "handle"),
    ]
    assert find_links(text) == []  # the address after @ is part of the email


ADDRESSES = [
    (
        "Rumahku di Jl. Melati No. 7 RT 02 RW 05, Kelurahan Sukolilo. Aku susah tidur.",
        "Jl. Melati No. 7 RT 02 RW 05, Kelurahan Sukolilo",
    ),
    (
        "Datang ke rumah di Perumahan Griya Asri Blok C3 No. 12, Sidoarjo.",
        "Perumahan Griya Asri Blok C3 No. 12, Sidoarjo",
    ),
    ("rumahku di jl mawar no 3 yang dekat masjid", "jl mawar no 3"),
    ("Tinggal di Jalan Kenangan nomor 5 sejak kecil.", "Jalan Kenangan nomor 5"),
    ("Rumahku di Gg. Mawar III/12, deket sekolah.", "Gg. Mawar III/12"),
    ("Di Kampung Baru RT/RW 002/005, dekat pasar.", "Kampung Baru RT/RW 002/005"),
]
ORDINARY = [
    "Iuran kelas Rp 1.000.000 per tahun, atau Rp 50.000 sebulan.",
    "Jam pelajaran 07.00-15.00 terlalu panjang.",
    "Ujian tanggal 2026-11-22 dan 03-12-2007 bentrok.",
    "Kelas XI IPA 2 sampai kelas 12 tahun 2026.",
    "Ada banyak jalan sukses, dan jalan keluar selalu ada.",
    "Diskon 100% untuk 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 siswa.",
    "Satu blok sekolah isinya kelas 10.",
    "Tahun ajaran 2025 - 2026, ujian tanggal 12 - 08 - 2026 pukul 08.00 - 10.00.",
    "Sekolah kami juara 2019 - 2020 - 2021 - 2022, lalu 2023 2024 2025 2026.",
    "Seragam Rp 100.000 - 150.000, dana kegiatan Rp 10.000.000 - 200.000.000 setahun.",
    # Written in script, the words and commas between these numbers keep them apart.
    "Rapat tanggal 01, kelas 2024, ruang 1234.",
]


@pytest.mark.parametrize(("text", "address"), ADDRESSES)
def test_home_addresses(text, address):
    assert found(text) == [(address, "address")]


@pytest.mark.parametrize("text", ORDINARY)
def test_ordinary_numbers_and_words_are_not_personal_data(text):
    assert found(text) == []


@pytest.mark.parametrize(
    "link",
    [
        "https://example.com/gacor88",
        "http://example.net/slot777?ref=1",
        "www.contoh-promo.example.com/daftar?ref=12345&utm_source=wikithon",
        "bit.ly/3xYzAbC",
        "s.id/curhat",
        "example.org",
        "sekolah.sch.id/bk",
    ],
)
def test_links(link):
    assert found(f"Daftar di {link}, gratis.", find_links) == [(link, "link")]


@pytest.mark.parametrize(
    "text",
    [
        "Konsultasi dengan dr. Andi, Sp.KJ atau psikolog S.Psi. di puskesmas.",
        "Buku, alat tulis, dll. harus murah.",
        "Banyak tugas.Info dari guru sering telat.",
        "Masuk jam 7.30 itu terlalu pagi.",
    ],
)
def test_ordinary_text_is_not_a_link(text):
    assert find_links(text) == []


def test_a_link_with_a_phone_number_is_both():
    text = "Chat ke wa.me/6281200001234 sekarang"
    assert found(text, find_links) == [("wa.me/6281200001234", "link")]
    assert found(text) == [("6281200001234", "phone")]


def test_needs_care_starting_list():
    words = starting_list()
    hits = {
        "Guru BK di sekolah ini GOBLOK semua.": ["GOBLOK"],
        "Bu guru itu tolol dan bangsat.": ["tolol", "bangsat"],
        "Awas, gue hajar sampai masuk rumah sakit.": ["gue hajar"],
        "Kadang aku pengin mati aja.": ["pengin mati"],
        "Some of us self-harm and nobody asks.": ["self-harm"],
        "I felt suicidal last year.": ["suicidal"],
    }
    for text, expected in hits.items():
        assert [text[s.start : s.end] for s in words.find(text)] == expected, text
    for text in ("Lampunya mati pas ujian.", "Aku pengin main bola.", "Anak lemah dan cengeng."):
        assert words.find(text) == [], text


def test_the_starting_list_says_it_is_meant_to_be_replaced():
    raw = resources.files("benang_merah").joinpath("needs_care.txt").read_text(encoding="utf-8")
    header = " ".join(line.lstrip("# ") for line in raw.splitlines() if line.startswith("#"))
    assert "starting point, meant to be replaced" in header
    assert "--needs-care FILE" in header
    assert starting_list().sha256 == hashlib.sha256(raw.encode("utf-8")).hexdigest()
    assert 0 < len(starting_list().entries) <= 60


def test_a_community_list_replaces_the_starting_list(tmp_path):
    first = tmp_path / "kata.txt"
    first.write_bytes("﻿# Daftar kami\nbodoh\nkampung sebelah\n\nBODOH\n".encode())
    second = tmp_path / "more.txt"
    second.write_text("sok pinter*\n", encoding="utf-8")
    words = load_word_list([first, second])
    assert words.entries == (("bodoh",), ("kampung", "sebelah"), ("sok", "pinter*"))
    assert words.sha256 == hashlib.sha256(first.read_bytes() + second.read_bytes()).hexdigest()
    text = "Anak dari Kampung-Sebelah itu bodoh dan sok pinternya kebangetan, goblok."
    assert [text[s.start : s.end] for s in words.find(text)] == [
        "Kampung-Sebelah",
        "bodoh",
        "sok pinternya",
    ]
    assert parse_word_list("# only a comment\n", "x").find(text) == []
    # Case and accents do not matter, on either side.
    accents = parse_word_list("kepénak*\n", "x")
    assert accents.entries == (("kepenak*",),)
    assert [s.end - s.start for s in words.find("Dia BODÓH, ra kepenak")] == [5]
    assert len(accents.find("Ora KEPENAKÉ, ora kepènak")) == 2
    # Read like the other input files: UTF-16 with a byte order mark, or --encoding.
    notepad = tmp_path / "notepad.txt"
    notepad.write_bytes("\ufeffkampung sebelah\r\nbodóh\r\n".encode("utf-16-le"))
    assert load_word_list([notepad]).entries == (("kampung", "sebelah"), ("bodoh",))
    bad = tmp_path / "latin1.txt"
    bad.write_bytes("caf\xe9 kotor\n".encode("latin-1"))
    with pytest.raises(InputError, match="UTF-8"):
        load_word_list([bad])
    assert load_word_list([bad], "cp1252").entries == (("cafe", "kotor"),)


def test_masks_replace_what_was_found_and_keep_the_rest():
    assert masked("WA aku di 0812-0000-1234, aku siap dengerin.") == (
        f"WA aku di {MASK}, aku siap dengerin."
    )
    assert masked("Data diri: NIK 9999011203070001, nomor HP +62 857 0000 5678. Saya ingin.") == (
        f"Data diri: NIK {MASK}, nomor HP {MASK}. Saya ingin."
    )
    assert masked("Guru itu tolol bangsat, tolol dan bangsat.") == (
        f"Guru itu {MASK}, {MASK} dan {MASK}."
    )
    assert masked("Kunjungi https://example.com https://example.com/a") == f"Kunjungi {MASK}"
    assert masked("Sekolah perlu ruang BK yang nyaman.") == "Sekolah perlu ruang BK yang nyaman."


def test_screen_names_each_flag_once():
    text = "Gue hajar kalian, daftar di bit.ly/xxxx atau WA 081200005678."
    assert sorted(screen(text, starting_list())) == ["link", "needs_care", "personal_data"]
    assert screen("Sekolah perlu ruang BK yang nyaman.", starting_list()) == {}


def test_words_in_a_script_with_vowel_signs_stay_whole():
    """Javanese vowel signs are combining marks, not letters: a word in that
    script is still one word, so a list entry matches it and nothing less."""
    care = parse_word_list("ꦧꦺꦴꦝꦺꦴ\n", "x")
    text = "ꦲꦏꦸ ꦧꦺꦴꦝꦺꦴ, ꦧꦢꦺ ꦧꦺꦴꦝꦺꦴꦤꦺ"
    assert [text[s.start : s.end] for s in care.find(text)] == ["ꦧꦺꦴꦝꦺꦴ"]


# Traditional scripts ---------------------------------------------------------
#
# The cases above, written in script by rule (``aksara.write``). Balinese and
# Javanese have digits of their own; Lontara and Makasar keep Latin digits.

WITH_DIGITS = ("bali", "jawa")


def kinds(spans_by_reason: dict) -> list[str]:
    return [span.kind for spans in spans_by_reason.values() for span in spans]


@pytest.mark.parametrize("script", WITH_DIGITS)
@pytest.mark.parametrize(
    ("number", "kind"),
    [*((number, "phone") for number in PHONE_NUMBERS), *((n, "id_number") for n in ID_NUMBERS)],
)
def test_numbers_in_the_digits_of_a_script(script, number, kind):
    text = write(f"WA aku di {number}, aku siap dengerin.", script)
    assert re.search(r"[0-9]", text) is None  # every digit is the script's own
    assert kinds(screen(text, starting_list())) == [kind]
    assert re.search(r"\d", masked(text)) is None  # masked as written, every digit
    assert screen_reading(text, starting_list()) == {}


@pytest.mark.parametrize("script", ["bali", "jawa", "lontara", "makasar"])
def test_numbers_right_after_a_word_in_script(script):
    """These scripts are often written without spaces, so a number can follow
    a word directly. Javanese writes each group between pada pangkat (꧇)."""
    care = starting_list()
    phone = write("WA aku di 0812-0000-1234, aku siap dengerin.", script, spaces=False)
    nik = write("Data diri: NIK 9999 0112 0307 0001.", script, spaces=False)
    assert kinds(screen(phone, care)) == ["phone"]
    assert kinds(screen(nik, care)) == ["id_number"]
    assert re.search(r"\d", masked(phone) + masked(nik)) is None


@pytest.mark.parametrize("script", WITH_DIGITS)
@pytest.mark.parametrize("text", ORDINARY)
def test_ordinary_numbers_and_words_in_script_are_not_personal_data(script, text):
    written = write(text, script)
    assert screen(written, starting_list()) == {}
    assert screen_reading(written, starting_list()) == {}


@pytest.mark.parametrize("script", WITH_DIGITS)
@pytest.mark.parametrize(("text", "address"), ADDRESSES)
def test_addresses_in_script_are_found_in_the_latin_reading(script, text, address):
    """The markers (Jl., RT, Blok) are letters, which only the reading shows,
    so the address cannot be masked in the script."""
    written = write(text, script)
    assert "personal_data" not in screen(written, starting_list())
    assert kinds(screen_reading(written, starting_list())) == ["address"]


@pytest.mark.parametrize(
    ("script", "hits"),
    [
        ("bali", {"Guru BK di sekolah ini GOBLOK semua.": 1, "Bu guru itu tolol dan bangsat.": 2}),
        ("jawa", {"Kadang aku pengin mati aja.": 1, "Bu guru itu tolol dan bangsat.": 2}),
        # Lontara and Makasar drop final consonants, so the reading of most
        # words on the list is not the word; "mau mati aja" has none.
        ("lontara", {"Kadang aku mau mati aja.": 1}),
        ("makasar", {"Kadang aku mau mati aja.": 1}),
    ],
)
def test_needs_care_words_in_script_are_found_in_the_latin_reading(script, hits):
    care = starting_list()
    for text, count in hits.items():
        written = write(text, script)
        assert screen(written, care) == {}, text
        assert kinds(screen_reading(written, care)) == ["needs_care"] * count, text
    for text in ("Lampunya mati pas ujian.", "Aku pengin main bola."):
        assert screen_reading(write(text, script), care) == {}, text


def test_latin_words_next_to_script_are_masked_as_written():
    care = starting_list()
    text = write("Guru BK di sekolah ini", "jawa") + " goblok, WA aku di 0812-0000-1234."
    assert sorted(screen(text, care)) == ["needs_care", "personal_data"]
    assert screen_reading(text, care) == {}
    assert masked(text) == write("Guru BK di sekolah ini", "jawa") + f" {MASK}, WA aku di {MASK}."
    # A handle or a link right after a word in script, as written by hand.
    handle = write("DM saya", "bali", spaces=False) + "@rina.kelas11"
    assert found(handle) == []  # the plain pattern stops at the letter before @
    assert kinds(screen(handle, care)) == ["handle"]
    link = write("daftar", "bali") + "https://example.com/" + write("bali", "bali") + " ya"
    assert masked(link) == write("daftar", "bali") + f"{MASK} ya"  # to the next space


def test_a_link_with_script_in_it_is_found_in_the_latin_reading():
    care = starting_list()
    for text in (
        write("daftar di", "bali") + " " + write("bit", "bali") + ".ly/3xYzAbC",
        "Daftar di " + write("contoh", "jawa") + ".id/curhat sekarang.",
    ):
        assert screen(text, care) == {}, text
        assert kinds(screen_reading(text, care)) == ["link"], text


def test_text_without_script_has_no_reading_to_screen():
    assert screen_reading("Guru BK itu goblok, WA 0812-0000-1234.", starting_list()) == {}


# Script that cannot be read word by word ------------------------------------

CARE = "Guru BK itu goblok, ruang BK harus nyaman dan tenang supaya siswa berani cerita."


@pytest.mark.parametrize("script", ["bali", "jawa"])
def test_script_written_without_spaces_is_not_read_word_by_word(script):
    """Read as one long word, script without spaces hides the words of the list."""
    care = starting_list()
    spaced, unspaced = write(CARE, script), write(CARE, script, spaces=False)
    assert kinds(screen_reading(spaced, care)) == ["needs_care"]
    assert unscreened(spaced) == []
    assert screen_reading(unspaced, care) == {}
    assert unscreened(unspaced) == [script]
    # Two short words run together are enough, and words kept apart only by a
    # zero width space are read together, as screening reads them.
    assert unscreened(write("aja goblok", script, spaces=False)) == [script]
    assert unscreened(spaced.replace(" ", "\u200b")) == [script]
    # So is one long run inside text that is written with spaces.
    joined = write("Ruang BK harus nyaman,", script) + " "
    joined += write("dan tenang supaya siswa berani cerita.", script, spaces=False)
    assert unscreened(joined) == [script]


@pytest.mark.parametrize("script", ["lontara", "makasar"])
def test_lontara_and_makasar_are_never_read_word_by_word(script):
    """Their reading loses final consonants, so almost no word of the list
    survives it, with spaces or without."""
    care = starting_list()
    assert screen_reading(write(CARE, script), care) == {}
    assert unscreened(write(CARE, script)) == [script]
    assert unscreened(write("Ruang BK harus nyaman.", script, spaces=False)) == [script]


def test_script_that_can_be_read_word_by_word():
    assert unscreened("Guru BK itu goblok, ruang BK harus nyaman.") == []
    assert unscreened(write("Ruang BK harus nyaman dan tenang.", "jawa")) == []
    # Long words written with spaces, a word or two in script inside Latin
    # text, and numbers in a script's own digits are read as they are.
    long_words = "Pemerintah perlu memperjuangkan kesejahteraan siswa di sekolah."
    assert unscreened(write(long_words, "bali")) == []
    assert unscreened("Kami ingin belajar " + write("aksara Jawa", "jawa") + " di sekolah.") == []
    assert unscreened(write("WA 0812-0000-1234", "jawa")) == []
    # Each script is judged on its own words.
    both = write("Ruang BK harus nyaman.", "bali") + " " + write(CARE, "jawa", spaces=False)
    assert unscreened(both) == ["jawa"]
    assert unscreened(write(CARE, "bali") + " " + write(CARE, "lontara")) == ["lontara"]


# Direction controls and other format characters -----------------------------


@pytest.mark.parametrize("control", [*sorted(DIRECTION_CONTROLS), "\u200b", "\u00ad", "\u2060"])
def test_format_characters_hide_nothing(control):
    """A direction control, a zero width space, a soft hyphen or a word joiner
    inside a word, a number or a link does not keep it from the rules, and the
    mask covers it."""
    cases = {
        f"WA aku di 0812-{control}0000-1234, aku siap.": "WA aku di {}, aku siap.",
        f"Guru itu tol{control}ol.": "Guru itu {}.",
        f"Daftar di bit{control}.ly/3xYzAbC, gratis.": "Daftar di {}, gratis.",
        f"Daftar di https://exa{control}mple.com/a sekarang.": "Daftar di {} sekarang.",
    }
    for text, expected in cases.items():
        assert masked(text) == expected.format(MASK), repr(text)
        assert control not in masked(text)


def test_a_direction_control_inside_script_hides_nothing():
    care = starting_list()
    text = write("Bu guru itu", "bali") + " " + write("tolol", "bali").replace("ᬮ", "ᬮ\u202e", 1)
    assert kinds(screen_reading(text, care)) == ["needs_care"]
    digits = write("WA 0812-0000-1234", "jawa").replace("꧘", "꧘\u2067")
    assert kinds(screen(digits, care)) == ["phone"]


def test_format_characters_in_a_word_list_are_skipped_too():
    words = parse_word_list("bo\u200bdoh\nkampung\u2060 sebelah\n", "x")
    assert words.entries == (("bodoh",), ("kampung", "sebelah"))


# Long texts ----------------------------------------------------------------

# The two patterns that screen.py once ran as they are written here. On a long
# word, the first tried a match at every letter and read on to the end of the
# word each time, and the second searched from the start of the text for every
# address: both took time that grows with the square of a text's length. The
# engine now reads them another way, and must find exactly the same.
EMAIL = re.compile(r"[\w.+-]+@(?:[^\W_][\w-]*\.)+[^\W\d_]{2,}(?![\w-])")
NAME_BEFORE = re.compile(r"(?:^|(?<=\s))([^\W\d_][\w'\u2019-]*) $")
PIECES = [
    *["a", "Griya", "Sukolilo-Baru", "D'Arcy", "D\u2019Arcy", "_x", "7", "di", "Jl.", "jl"],
    *["@", "@@", ".", "+", "-", "contoh.id", "co.id", "rina.11", "a@b", "x@contoh.id"],
    *[" ", " ", "  ", "\n", " \n", "\t", ")", ",", "\u00a0", "ꦲ", "é", "\u0301"],
]


def random_texts(count: int) -> list[str]:
    rng = random.Random(168)
    return ["".join(rng.choice(PIECES) for _ in range(rng.randint(1, 14))) for _ in range(count)]


def test_emails_are_where_the_whole_pattern_finds_them():
    texts = [
        "a@contoh.id.x@contoh.id",  # two addresses, the second starting at the dot
        "a@b@contoh.id",  # the first @ has no domain, the second has
        "ab.@contoh.id",
        "user@host tanpa titik",
        "email@contoh.id@rina",
        *random_texts(3000),
    ]
    for text in texts:
        assert _emails(text) == [m.span() for m in EMAIL.finditer(text)], repr(text)


def test_names_before_an_address_are_what_the_search_finds():
    for text in ["Griya \nJl. 5", "Griya\nJl. 5", "(Griya) Jl.", "7a Jl.", *random_texts(1000)]:
        for start in range(len(text) + 1):
            found = NAME_BEFORE.search(text, 0, start)
            assert _name_before(text, start) == (found.span(1) if found else None), repr(text)


@pytest.mark.parametrize(
    ("text", "address"),
    [
        # A name joined to the address over one space and a line break.
        ("Rumah di Griya \nJl. Melati 5 dekat pasar", "Griya \nJl. Melati 5"),
        ("Rumah di Griya\nJl. Melati 5 dekat pasar", "Jl. Melati 5"),
        ("Sukolilo-Baru Jl. Kenanga 3", "Sukolilo-Baru Jl. Kenanga 3"),
        ("(Griya) Jl. Kenanga 3", "Jl. Kenanga 3"),
        (
            "Perumahan Griya Asri Indah Blok C3 No. 12, Sidoarjo.",
            "Griya Asri Indah Blok C3 No. 12, Sidoarjo",
        ),
        # Markers inside one word: the clause starts where each marker ends.
        ("jl.jl.jl.jl Melati 7", "jl.jl.jl.jl Melati 7"),
        ("jl.)", "jl.)"),
        ("Jl. Melati ))) 7", "Jl. Melati ))) 7"),
        # The clause ends at ten words, a line break, a stop word or a mark.
        (
            "Jl. Melati No. 7 RT 02 RW 05, Kelurahan Sukolilo, Kecamatan Kenjeran, Kota "
            "Surabaya, Jawa Timur Indonesia",
            "Jl. Melati No. 7 RT 02 RW 05, Kelurahan Sukolilo, Kecamatan Kenjeran, Kota "
            "Surabaya, Jawa Timur",
        ),
        ("Jl. Melati 7, rumah", "Jl. Melati 7"),
        ("Jl. Melati 7. Aku", "Jl. Melati 7"),
        ("Jl. Melati no. 7 lantai dua", "Jl. Melati no. 7"),
    ],
)
def test_where_an_address_starts_and_ends(text, address):
    assert found(text) == [(address, "address")]


def test_an_address_clause_stops_at_a_line_break_and_a_semicolon():
    for text in ("Jl. Melati 7\nRT 02", "Jl. Melati 7; RT 02"):
        assert found(text) == [("Jl. Melati 7", "address"), ("RT 02", "address")]


def test_many_emails_handles_and_links_are_each_found():
    text = "a@contoh.id @rina bit.ly/x " * 500
    assert [kind for _, kind in found(text)] == ["email", "handle"] * 500
    assert len(found(text, find_links)) == 500  # the domains after @ are part of the emails


SCREEN_SECONDS = 10.0
"""Each long text below takes well under a second or two to screen on a laptop
and on GitHub's runners. Read as before, in time that grows with the square
of their length, each would take an hour or more."""


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("a" * 1_000_000, id="1 MB of one long word"),
        pytest.param("jl " * 170_000, id="500 KB of an address marker, word after word"),
        pytest.param("jl." * 170_000, id="500 KB of address markers in one word"),
        pytest.param("a@contoh.id @rina bit.ly/x " * 19_000, id="500 KB of emails, handles, links"),
        pytest.param("a" + "\u0301\u0316" * 100_000, id="200 KB of accents on one letter"),
        pytest.param("ꦲ꧈" * 100_000, id="200 KB of Javanese letters and commas"),
        pytest.param("ꦧꦺꦴꦕꦃ" + "ꧏ" * 100_000, id="100 KB of Javanese repeat signs"),
        pytest.param("1" + " " * 500_000 + "-", id="500 KB of spaces after a digit"),
        pytest.param("1 -" * 170_000, id="500 KB of digits and hyphens"),
        pytest.param("0812 - " * 70_000, id="500 KB of one number in groups"),
    ],
)
def test_long_texts_are_screened_in_time_that_grows_with_their_length(text):
    care = starting_list()
    start = time.perf_counter()
    screen(text, care)
    screen_reading(text, care)
    unscreened(text)
    assert time.perf_counter() - start < SCREEN_SECONDS
