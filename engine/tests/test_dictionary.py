import pytest
from conftest import SYNTHETIC

from benang_merah.dictionary import Dictionary, load_dictionary
from benang_merah.responses import InputError


@pytest.fixture(scope="module")
def synthetic() -> Dictionary:
    return load_dictionary(SYNTHETIC / "dictionary.tsv")


def test_synthetic_word_list_loads(synthetic):
    assert len(synthetic.entries) == 165
    assert synthetic.languages == {"jv"}
    assert synthetic.longest == 2
    assert len(synthetic.sha256) == 64


def test_longest_match_wins():
    d = Dictionary()
    d.add("jv", "ora", "tidak")
    d.add("jv", "ora usah", "tidak usah")
    d.add("jv", "usah", "perlu")
    assert d.gloss("Ora usah wedi.", "jv") == "ora usah: tidak usah"
    assert d.gloss("Aku ora wedi", "jv") == "ora: tidak"


def test_gloss_lists_each_word_once_in_order():
    d = Dictionary()
    d.add("jv", "kanca", "teman")
    d.add("jv", "kepenak", "nyaman")
    text = "Kanca-kanca seneng yen kancane kepenak, kanca uga kepenak."
    assert d.gloss(text, "jv") == "kepenak: nyaman; kanca: teman"
    assert d.gloss(text, "ban") is None  # other languages are not looked up


def test_substitute_keeps_unknown_words_as_written():
    d = Dictionary()
    d.add("jv", "pengin", "ingin")
    d.add("jv", "sing", "yang")
    d.add("jv", "kepenak", "nyaman")
    assert (
        d.substitute("Aku pengin ruang BK sing kepenak.", "jv") == "Aku ingin ruang BK yang nyaman"
    )
    assert d.substitute("Tidak ada yang dikenal", "jv") is None


def test_comments_header_and_errors(tmp_path):
    path = tmp_path / "words.tsv"
    path.write_text("# comment\nheadword\tlang\tgloss_id\nwong tuwa\tjv\torang tua\n", "utf-8")
    d = load_dictionary(path)
    assert d.gloss("Wong tuwa kudu ngerti", "jv") == "wong tuwa: orang tua"
    path.write_text("word\tlang\n", "utf-8")
    with pytest.raises(InputError, match="header needs"):
        load_dictionary(path)
    path.write_text("headword\tlang\tgloss_id\nwong\tJawa\torang\n", "utf-8")
    with pytest.raises(InputError, match="invalid language key"):
        load_dictionary(path)
    path.write_text("headword\tlang\tgloss_id\nwong\tjv\n", "utf-8")
    with pytest.raises(InputError, match="expected 3 columns"):
        load_dictionary(path)
