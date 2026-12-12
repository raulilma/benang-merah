from collections import Counter

from benang_merah.keywords import (
    class_keywords,
    class_keywords_with_languages,
    display,
    majority_language,
    name_like,
    stems,
    terms,
)
from benang_merah.textutil import words


def test_distinctive_words_beat_words_every_group_uses():
    documents = [
        ["Sekolah perlu ruang konseling", "Konseling di sekolah harus rahasia"],
        ["Sekolah memberi tugas terlalu banyak", "Tugas sekolah bikin capek"],
    ]
    first, second = class_keywords(documents, top=2)
    assert first[0] == "konseling"
    assert second[0] == "tugas"
    assert "sekolah" not in first[:1] + second[:1]


def test_function_words_are_never_keywords():
    documents = [
        ["Aku pengin sing luwih apik lan kepenak", "The room is not as quiet as it should be"]
    ]
    found = class_keywords(documents, top=10, min_members=1)[0]
    assert found
    for word in ("sing", "lan", "the", "is", "not", "as", "aku", "pengin"):
        assert word not in " ".join(found).split()


def test_a_phrase_is_shown_once_instead_of_its_words():
    documents = [["Ruang BK harus nyaman", "Ruang BK yang tenang"], ["Tugas terlalu banyak"]]
    assert class_keywords(documents, top=3)[0][0] == "ruang BK"
    assert "ruang" not in class_keywords(documents, top=3)[0]


def test_a_pair_replaces_a_single_word_it_contains():
    documents = [
        ["Ruang kelas panas", "Ruang kelas sempit", "Ruang guru", "Ruang tunggu"],
        ["Tugas rumah"],
    ]
    found = class_keywords(documents, top=3)[0]
    assert found[0] == "ruang kelas"
    assert "ruang" not in found


def test_words_of_one_member_never_become_keywords():
    documents = [
        [
            "Jadwal piket kebersihan kelas ditempel jelas",
            "Kantin kantin kantin kantin kantin kantin, rumahku dekat pasar",
            "Jadwal piket kebersihan kelas",
        ],
        ["Tugas rumah"],
    ]
    found = class_keywords(documents, top=10)[0]
    assert found == ["jadwal piket", "kebersihan kelas"]
    alone = class_keywords(documents, top=10, min_members=1)[0]
    assert any("kantin" in term for term in alone)  # what the rule keeps out


def test_name_like_words():
    texts = [
        "Aku pernah dirundung sama Andi Pratama dari kelas XI IPA 2.",
        "Andi Pratama dan gengnya sering malak di kantin Sekolah.",
        "Sekolah harus tegas. Guru BK harus berani, kata Bu Ratna.",
        "Semua guru di sekolah harus berani.",
    ]
    # Names written with a capital in mid sentence and never in lower case.
    # "Sekolah" and "guru" are also written in lower case, "BK" and "IPA" are
    # acronyms, and "Guru" and "Aku" start a sentence.
    assert name_like(texts) == {"andi", "pratama", "bu", "ratna"}
    assert name_like(["sama andi pratama dari kelas"]) == set()  # lower case is not caught


def test_names_are_left_out_even_when_several_members_use_them():
    documents = [
        [
            "Aku dirundung sama Andi Pratama, sekolah harus menindak perundung.",
            "Pelaku seperti Andi Pratama harus diberi sanksi, sekolah harus menindak perundung.",
            "Sekolah harus menindak perundung seperti Andi Pratama dan melindungi korban.",
        ],
        ["Tugas rumah terlalu banyak"],
    ]
    names = name_like(text for members in documents for text in members)
    found = class_keywords(documents, top=10, exclude=names)[0]
    assert found and not {"andi", "pratama"} & {w for term in found for w in term.split()}
    assert "andi pratama" in class_keywords(documents, top=10)[0]


def test_possessive_endings_merge_with_their_stem():
    mapping = stems({"tugas", "tugasnya", "kancane", "kanca", "bae"})
    assert mapping == {"tugasnya": "tugas", "kancane": "kanca"}
    documents = [["Tugasnya terlalu numpuk", "Tugas rumah numpuk"], ["Kantin mahal"]]
    found = class_keywords(documents, top=3)[0]
    assert "tugas" in found
    assert "tugasnya" not in found


def test_display_keeps_acronyms_and_lowers_the_rest():
    assert display("Sekolah") == "sekolah"
    assert display("BK") == "BK"
    assert display("WhatsApp grup") == "WhatsApp grup"
    assert terms("Guru BK baik") == [
        ("guru", "guru"),
        ("bk", "BK"),
        ("guru bk", "guru BK"),
        ("baik", "baik"),
        ("bk baik", "BK baik"),
    ]


def test_empty_documents_get_no_keywords():
    assert class_keywords([[], ["Tugas rumah"]]) == [[], []]
    assert class_keywords([[], ["Tugas rumah"]], min_members=1) == [[], ["tugas rumah"]]
    assert class_keywords([]) == []


def test_words_keep_combining_marks():
    """Vowel signs in Balinese and Javanese script, and accents typed as a
    separate mark, stay inside the word they belong to."""
    assert words("ꦱꦼꦏꦺꦴꦭꦃ ꦏꦸꦢꦸ, teman-teman don't ᬲᭂᬓᭀᬮᬄ kepénak") == [
        "ꦱꦼꦏꦺꦴꦭꦃ",
        "ꦏꦸꦢꦸ",
        "teman-teman",
        "don't",
        "ᬲᭂᬓᭀᬮᬄ",
        "kepénak",
    ]


def test_each_keyword_is_in_the_language_most_of_its_users_wrote_it_in():
    documents = [
        [
            "Jadwal ujian menumpuk terus",
            "Jadwal ujian padat sekali",
            "Jadwal ujian nganti bocah susah sinau",
            "Bocah susah sinau ning omah",
        ],
        ["Kantin sekolah mahal", "Kantin sekolah kotor"],
    ]
    languages = [["id", "id", "jv", "jv"], ["id", "id"]]
    found = class_keywords_with_languages(documents, languages, top=3)
    # Two Indonesian texts and one Javanese use "jadwal ujian"; two Javanese ones the rest.
    assert found[0] == [("jadwal ujian", "id"), ("bocah susah", "jv"), ("susah sinau", "jv")]
    assert found[1] == [("kantin sekolah", "id")]
    # The keywords are the ones class_keywords gives, in the same order.
    assert [[word for word, _ in keywords] for keywords in found] == class_keywords(
        documents, top=3
    )


def test_a_tie_goes_to_indonesian_then_to_the_code_that_sorts_first():
    assert majority_language(Counter({"jv": 1, "id": 1})) == "id"
    assert majority_language(Counter({"jv": 1, "ban": 1})) == "ban"
    assert majority_language(Counter({"jv": 2, "id": 1})) == "jv"
    # A text without a language gives none.
    assert majority_language(Counter({"": 3, "jv": 1})) == "jv"
    assert majority_language(Counter({"": 2})) == ""
