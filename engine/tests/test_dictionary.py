import codecs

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


def test_spreadsheet_exports_are_read(tmp_path):
    path = tmp_path / "words.tsv"
    rows = 'headword\tlang\tgloss_id\r\n"kepenak"\tjav\t"nyaman"\r\nkata\tjv\t"kata ""kunci"""\r\n'
    path.write_bytes(codecs.BOM_UTF8 + rows.encode("utf-8"))
    d = load_dictionary(path)
    assert d.languages == {"jv"}
    assert d.gloss("Kepenak tenan, kata", "jv") == 'kepenak: nyaman; kata: kata "kunci"'
    path.write_bytes(codecs.BOM_UTF16_LE + rows.encode("utf-16-le"))  # Excel's "Unicode Text"
    assert load_dictionary(path).gloss("kepenak", "jv") == "kepenak: nyaman"


def test_columns_must_be_separated_by_tabs(tmp_path):
    path = tmp_path / "words.tsv"
    for header, problem in [
        ("headword lang gloss_id", "separated by tabs, not spaces"),
        ("headword,lang,gloss_id", "this line uses commas"),
    ]:
        path.write_text(header + "\napik jv baik\n", "utf-8")
        with pytest.raises(InputError, match=f"header needs gloss_id, headword, lang; .*{problem}"):
            load_dictionary(path)
    path.write_text("headword\tlang\tgloss_id\napik jv baik\n", "utf-8")
    with pytest.raises(InputError, match=":2: expected 3 columns separated by tabs, found 1"):
        load_dictionary(path)


def test_encoding_and_language_key_problems_name_the_line(tmp_path):
    path = tmp_path / "words.tsv"
    path.write_bytes("headword\tlang\tgloss_id\nkaf\u00e9\tjv\tkafe\n".encode("cp1252"))
    with pytest.raises(InputError, match=":2: this line is not UTF-8"):
        load_dictionary(path)
    assert (
        load_dictionary(path, encoding="cp1252").gloss("ning kaf\u00e9", "jv") == "kaf\u00e9: kafe"
    )
    path.write_text("headword\tlang\tgloss_id\napik\tJV\tbaik\n", "utf-8")
    with pytest.raises(InputError, match=r":2: lang has an invalid language key 'JV'.*mean jv\?"):
        load_dictionary(path)
