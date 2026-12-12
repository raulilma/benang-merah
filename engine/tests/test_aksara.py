"""Reading Balinese, Javanese, Lontara and Makasar script by rule, and writing it back."""

from __future__ import annotations

import random
import unicodedata

import pytest

from benang_merah.aksara import SCRIPTS, read, scripts_in, write


@pytest.mark.parametrize(
    ("script", "latin"),
    [
        # Javanese: inherent a, vowel signs, taling tarung, final signs, pangkon
        ("ꦱꦼꦏꦺꦴꦭꦃ", "sekolah"),
        ("ꦗꦮ", "jawa"),
        ("ꦩꦸꦫꦶꦢ꧀", "murid"),
        ("ꦲꦸꦭꦔꦤ꧀", "ulangan"),
        ("ꦱꦶꦁ", "sing"),
        ("ꦥꦼꦂꦭꦸ", "perlu"),
        ("ꦲꦏ꧀ꦱꦫ", "aksara"),
        # ha is a seat at the start of a word and between vowels (ALA-LC note 2)
        ("ꦲꦤ", "ana"),
        ("ꦲꦶꦏꦶ", "iki"),
        ("ꦠꦲꦸꦤ꧀", "taun"),
        ("ꦱꦲꦶꦏꦶ", "saiki"),
        # and h after a consonant, or before a pangkon
        ("ꦕꦸꦂꦲꦠ꧀", "curhat"),
        ("ꦥꦲ꧀ꦭꦮꦤ꧀", "pahlawan"),
        # clusters: cakra, keret, pengkal, pasangan
        ("ꦏꦿꦩ", "krama"),
        ("ꦏꦽꦠ", "kreta"),
        ("ꦱꦾꦫꦠ꧀", "syarat"),
        ("ꦱꦁꦒꦸꦥ꧀", "sanggup"),
        ("ꦲꦩ꧀ꦧꦿꦸꦏ꧀", "ambruk"),
        # nya before ca or ja is n (ALA-LC note 3)
        ("ꦥꦚ꧀ꦕ", "panca"),
        ("ꦥꦽꦚ꧀ꦗꦏ꧀", "prenjak"),
        # pa cerek and nga lelet, murda letters, vowel letters, dirga mure
        ("ꦉꦁꦒ", "rengga"),
        ("ꦊꦩꦃ", "lemah"),
        ("ꦟꦒꦫ", "nagara"),
        ("ꦯꦸꦫꦏꦂꦠ", "surakarta"),
        ("ꦆꦤ꧀ꦢꦺꦴꦤꦺꦱꦶꦪ", "indonesiya"),
        ("ꦄꦩꦺꦫꦶꦏ", "amerika"),
        ("ꦢꦻꦮ", "daiwa"),
        # rekan, with cecak telu
        ("ꦥ꦳ꦏ꧀ꦠ", "fakta"),
        ("ꦗ꦳ꦩꦤ꧀", "zaman"),
        ("ꦏ꦳ꦸꦱꦸꦱ꧀", "khusus"),
        ("ꦲ꦳ꦏ꧀", "hak"),
        # digits between pada pangkat, punctuation, the repeat sign
        ("꧇꧒꧐꧒꧖꧇", "2026"),
        ("ꦲꦶꦏꦶ꧈ꦲꦤ꧉", "iki, ana."),
        ("ꦧꦺꦴꦕꦃꧏ", "bocah-bocah"),
        # Balinese: the same rules, taling is é
        ("ᬲᭂᬓᭀᬮᬄ", "sekolah"),
        ("ᬩᬮᬶ", "bali"),
        ("ᬤᬾᬱ", "désa"),
        ("ᬧᬸᬭ", "pura"),
        ("ᬲᬶᬂ", "sing"),
        ("ᬩᬢᬸᬃ", "batur"),
        ("ᬅᬓ᭄ᬱᬭ", "aksara"),
        ("ᬲ᭄ᬯᬲ᭄ᬢ᭄ᬬᬲ᭄ᬢᬸ", "swastyastu"),
        ("ᬓ᭄ᬭᬫ", "krama"),
        ("ᬓᬺᬢ", "kreta"),
        ("ᬋᬲᬶ", "resi"),
        ("ᬳᬦᬓ᭄", "anak"),
        ("ᬢᬳᬾᬦ᭄", "taén"),
        ("ᬧᬜ᭄ᬘ", "panca"),
        ("ᬧ᬴ᬓ᭄ᬢ", "fakta"),
        ("᭒᭐᭒᭖", "2026"),
        ("ᬩᬮᬶ᭞ᬚᬯ᭟", "bali, jawa."),
        # Lontara and Makasar: open syllables only
        ("ᨅᨘᨁᨗ", "bugi"),
        ("ᨕᨘᨁᨗ", "ugi"),
        ("ᨔᨛᨀᨚᨒ", "sekola"),
        ("ᨆᨙᨒᨚ", "mélo"),
        ("ᨄᨋᨛ", "panre"),
        ("ᨔᨚᨇ", "sompa"),
        ("ᨖᨉᨗ", "hadi"),
        ("𑻥𑻠𑻰𑻭", "makasara"),
        ("𑻱𑻴𑻮𑻡", "ulaga"),
    ],
)
def test_known_words(script: str, latin: str) -> None:
    assert read(script) == latin


def test_what_lontara_and_makasar_do_not_write_is_lost() -> None:
    """No final consonant, no doubled consonant: several words share one spelling."""
    assert read(write("makkokkoe taung balik baling balli", "lontara")) == (
        "makokoe tau bali bali bali"
    )
    assert read(write("Mangkasarak", "makasar")) == "makasara"


def test_other_text_is_left_as_it_is() -> None:
    text = "Sekolah perlu ruang BK 🙂 روواڠ ᮞᮊᮧᮜ (sekolah)!"
    assert read(text) == text
    assert read("Usulan ꦱꦼꦏꦺꦴꦭꦃ ꦲꦶꦗꦺꦴ: taman.") == "Usulan sekolah ijo: taman."


def test_decomposed_balinese_vowels_read_like_composed_ones() -> None:
    composed = "ᬓᭀᬢᬓ᭄"
    decomposed = unicodedata.normalize("NFD", composed)
    assert decomposed != composed
    assert read(decomposed) == read(composed) == "kotak"


def test_joiners_inside_a_word_change_nothing() -> None:
    assert read("ꦱ꧀\u200cꦏꦺꦴꦭ") == read("ꦱ꧀ꦏꦺꦴꦭ") == "skola"


def test_a_repeat_sign_repeats_the_word_before_it_and_no_more() -> None:
    """Each pangrangkep repeats what was read since the word started, or since
    the sign before it, never what a sign before it repeated: a run of signs
    once doubled the reading with every sign, so twenty of them made a reading
    of two million letters."""
    assert read("ꦧꦺꦴꦕꦃꧏ") == "bocah-bocah"
    assert read("ꦧꦺꦴꦕꦃꧏꦩꦔꦤ꧀ꧏ") == "bocah-bocahmangan-mangan"
    assert read("ꦧꦺꦴꦕꦃꧏ꧈ꦧꦺꦴꦕꦃꧏ") == "bocah-bocah, bocah-bocah"
    assert read("ꦧꦺꦴꦕꦃ" + "ꧏ" * 20) == "bocah-bocah"


def test_scripts_in() -> None:
    assert scripts_in("ᬩᬮᬶ ꦗꦮ") == ["bali", "jawa"]
    assert scripts_in("ᨅᨘᨁᨗ 𑻥𑻠𑻰𑻭") == ["lontara", "makasar"]
    assert scripts_in("sekolah ᮞᮊᮧᮜ") == []


SENTENCES = [
    "guru kudu gelem ngrungokake murid sing pengin crita",
    "ulangan aja dibarengke ing minggu sing padha amarga murid ora isa turu",
    "sekolah kudu nduwe panggonan sing kepenak kanggo murid",
    "bocah enom pengin melu nggawe aturan desa, ora mung dikandhani",
    "ing taun 2026 ana 12 sekolah anyar",
]


@pytest.mark.parametrize("script", ["jawa", "bali"])
@pytest.mark.parametrize("sentence", SENTENCES)
def test_writing_then_reading_gives_the_words_back(script: str, sentence: str) -> None:
    written = write(sentence, script)
    assert not any(c.isascii() and c.isalpha() for c in written)
    assert read(written) == sentence


def _syllables(rng: random.Random, words: int) -> str:
    """Latin words made of syllables that Balinese and Javanese script write without loss."""
    onsets = ["k", "g", "ng", "c", "j", "ny", "t", "d", "n", "p", "b", "m", "y", "r", "l", "w", "s"]
    clusters = ["kr", "pr", "gr", "br", "ky", "sy"]
    codas = ["", "", "", "ng", "r", "h", "k", "t", "n", "m", "s", "l", "p"]
    out = []
    for _ in range(words):
        word = ""
        for position in range(rng.randint(1, 4)):
            onset = rng.choice(onsets + clusters if position else onsets)
            coda = rng.choice(codas)
            if coda and onset == coda == "ng":
                coda = ""
            word += onset + rng.choice("aiueo") + coda
        out.append(word)
    return " ".join(out)


@pytest.mark.parametrize("script", ["jawa", "bali"])
def test_random_words_survive_the_round_trip(script: str) -> None:
    rng = random.Random(82)
    for _ in range(300):
        text = _syllables(rng, 6)
        assert read(write(text, script)) == text


def test_reading_is_the_inverse_of_writing_up_to_what_the_rules_lose() -> None:
    """Writing what was read gives the same script: the reading loses nothing
    the script holds. The losses are in the Latin side: h as a seat, glides,
    the final consonants Lontara and Makasar do not write."""
    text = "hak curhat Kaos taun omahe indonesia sanes perhatian, 1.500 murid makkokkoe"
    for script in SCRIPTS:
        written = write(text.lower(), script)
        assert write(read(written), script) == written, script


def test_without_spaces_the_words_run_together() -> None:
    assert read(write("sekolah iki ana", "jawa", spaces=False)) == "sekolahhikiana"
