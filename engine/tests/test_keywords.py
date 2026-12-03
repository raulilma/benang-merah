from benang_merah.keywords import class_keywords, display, stems, terms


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
    found = class_keywords(documents, top=10)[0]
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


def test_words_used_by_two_members_rank_before_one_long_answer():
    documents = [
        [
            "Jadwal piket kebersihan kelas ditempel jelas",
            "Kantin kantin kantin kantin kantin kantin",
            "Jadwal piket kebersihan kelas",
        ],
        ["Tugas rumah"],
    ]
    found = class_keywords(documents, top=2)[0]
    assert "kantin" not in found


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
    assert class_keywords([[], ["Tugas rumah"]]) == [[], ["tugas rumah"]]
    assert class_keywords([]) == []
