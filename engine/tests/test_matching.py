"""What the model reads: the matching text, and fields in a script it cannot read.

The script sentences are synthetic: Indonesian and Javanese proposals from
the tests, written in Balinese, Javanese and Sundanese script by rule.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence

import pytest
from conftest import FIXED_TIME

from benang_merah.embed import HashEmbedder, load_embedder
from benang_merah.matching import UNREADABLE_SHARE, matching_text, readable_fields, settings
from benang_merah.models import DEFAULT_MODEL
from benang_merah.pipeline import Options, build_document
from benang_merah.responses import Response

W = {"id": "W", "question": {"id": "Apa usulmu?"}, "source": "synthetic"}

JAVANESE = "ꦱꦼꦏꦺꦴꦭꦃ ꦥꦼꦂꦭꦸ ꦏꦺꦴꦠꦏ꧀ ꦕꦸꦂꦲꦠ꧀ ꦲꦤꦺꦴꦤꦶꦩ꧀ ꦲꦶꦁ ꦱꦧꦼꦤ꧀ ꦭꦤ꧀ꦠꦲꦶ"
BALINESE = "ᬲᭂᬓᭀᬮᬄ ᬧᭂᬃᬮᬸ ᬓᭀᬢᬓ᭄ ᬘᬸᬃᬳᬢ᭄ ᬳᬦᭀᬦᬶᬫ᭄ ᬳᬶᬂ ᬲᬩᭂᬦ᭄ ᬮᬦ᭄ᬢᬳᬶ"
# Sundanese script: the engine does not read it (yet), so the model cannot.
SUNDANESE = "ᮞᮊᮧᮜ ᮕᮨᮁᮜᮥ ᮊᮧᮒᮊ᮪ ᮎᮥᮁᮠᮒ᮪ ᮃᮔᮧᮔᮤᮙ᮪"
KOTAK = "Sekolah perlu kotak curhat anonim di setiap lantai, biar siswa berani cerita."


class LatinOnly(HashEmbedder):
    """The hash backend, with the unknown share of a tokenizer that knows Latin letters only."""

    def unknown_shares(self, texts: Sequence[str]) -> list[float]:
        shares = []
        for text in texts:
            letters = [c for c in text if unicodedata.category(c)[0] in "LM"]
            unknown = [c for c in letters if not unicodedata.name(c, "").startswith("LATIN")]
            shares.append(len(unknown) / len(letters) if letters else 0.0)
        return shares


@pytest.fixture(scope="module")
def latin_only() -> LatinOnly:
    return LatinOnly(load_embedder("hash").spec)


def test_matching_text_reads_the_scripts_and_leaves_the_rest() -> None:
    assert matching_text(JAVANESE) == "sekolah perlu kotak curhat anonim ing saben lantai"
    assert matching_text(BALINESE) == "sekolah perlu kotak curhat anonim ing saben lantai"
    assert matching_text("Usulan: ꦱꦼꦏꦺꦴꦭꦃ ꦲꦶꦗꦺꦴ!") == "Usulan: sekolah ijo!"
    for text in (KOTAK, SUNDANESE, "Ruang BK 🙂 harus nyaman, ya?", "روواڠ بيكا", ""):
        assert matching_text(text) == text


def test_fields_the_model_cannot_read_are_left_out(latin_only: LatinOnly) -> None:
    responses = [
        Response("latin", "W", {"id": KOTAK}),
        Response("jawa", "W", {"jv": JAVANESE}),
        Response("sunda", "W", {"su": SUNDANESE}),
        Response("both", "W", {"su": SUNDANESE, "id": KOTAK}),
        Response("a_word", "W", {"id": f"{KOTAK} ᮞᮊᮧᮜ"}),
    ]
    assert readable_fields(responses, latin_only) == {
        "latin": ("id",),
        "jawa": ("jv",),
        "sunda": (),
        "both": ("id",),
        "a_word": ("id",),
    }
    shares = latin_only.unknown_shares([SUNDANESE, f"{KOTAK} ᮞᮊᮧᮜ", JAVANESE])
    assert shares[0] == 1 and shares[1] < UNREADABLE_SHARE and shares[2] == 1


def test_the_hash_backend_reads_every_character() -> None:
    hashing = load_embedder("hash")
    assert hashing.unknown_shares([SUNDANESE, JAVANESE, ""]) == [0.0, 0.0, 0.0]


def proposals(*texts: dict[str, str]) -> list[Response]:
    return [Response(f"r{n}", "W", text, index=n) for n, text in enumerate(texts)]


def test_a_proposal_the_model_cannot_read_is_flagged_and_listed_on_its_own(
    latin_only, clusters_validator, accounting
):
    responses = proposals(
        {"id": KOTAK},
        {"id": "Tiap lantai sekolah butuh kotak curhat tanpa nama supaya murid berani bercerita."},
        {"jv": JAVANESE},
        {"ban": BALINESE},
        {"su": SUNDANESE},
        {"su": "ᮊᮧᮒᮊ᮪ ᮎᮥᮁᮠᮒ᮪", "id": "Kotak curhat anonim perlu ada di setiap lantai sekolah."},
        {"id": "Jadwal ujian sebaiknya tidak menumpuk dalam satu minggu supaya siswa bisa tidur."},
        {"id": "Tolong jadwal ujian jangan menumpuk di minggu yang sama, siswa jadi kurang tidur."},
    )
    doc = build_document(responses, W, latin_only, Options(threshold=0.3), generated_at=FIXED_TIME)
    assert [error.message for error in clusters_validator.iter_errors(doc)] == []
    assert accounting(doc) == []
    flags = {f["response_id"]: f for f in doc["flags"]}
    assert list(flags) == ["r4"]
    assert flags["r4"]["reasons"] == ["unreadable_script"]
    # Still counted, listed once as a unique voice, quoted as written.
    assert doc["summary"]["responses_total"] == 8
    grouped = {member for group in doc["groups"] for member in group["members"]}
    assert "r4" not in grouped
    unique = {u["response_id"]: u for u in doc["unique"]}
    assert unique["r4"]["text"] == SUNDANESE
    # Script the engine reads, and a proposal with one readable field, are grouped.
    assert {"r2", "r3", "r5"} <= grouped
    assert doc["generator"]["settings"]["matching"] == settings()


def test_unreadable_script_is_never_raised_by_the_hash_backend():
    doc = build_document(
        proposals({"su": SUNDANESE}, {"id": KOTAK}), W, load_embedder("hash"), Options()
    )
    assert doc["flags"] == []


@pytest.mark.onnx
def test_the_default_model_cannot_read_the_scripts_until_they_are_read_in_latin() -> None:
    """Every word in these scripts is one unknown token for the default model."""
    model = load_embedder(DEFAULT_MODEL)
    raw = model.unknown_shares([JAVANESE, BALINESE, SUNDANESE, KOTAK, f"{KOTAK} ꦱꦼꦏꦺꦴꦭꦃ", ""])
    assert raw[:3] == [1.0, 1.0, 1.0]
    assert raw[3] == 0.0 and 0 < raw[4] < UNREADABLE_SHARE and raw[5] == 0.0
    read = model.unknown_shares([matching_text(JAVANESE), matching_text(BALINESE)])
    assert read == [0.0, 0.0]
