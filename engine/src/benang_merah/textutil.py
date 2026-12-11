"""Small text helpers: normalisation, word lists and a rough language guess.

The word lists are short and written by hand. They cover Indonesian,
Javanese (ngoko, with a few common East Javanese forms) and English, the
languages of the synthetic Wikithon and of most Wikithon forms. Other local
languages have no list yet, which limits keywords and language checks for
them; see the engine README.
"""

from __future__ import annotations

import re
import unicodedata


def _ranges(category: str, beyond: tuple[tuple[int, int], ...]) -> str:
    """Every character whose Unicode category starts with ``category``, as the
    inside of a regular expression character class. The first two planes are
    searched; ``beyond`` gives the ranges of that category past them."""
    found: list[list[int]] = []
    for point in range(0x20000):
        if unicodedata.category(chr(point)).startswith(category):
            if found and found[-1][1] == point - 1:
                found[-1][1] = point
            else:
                found.append([point, point])
    found += [[start, end] for start, end in beyond]
    return "".join(f"\\U{start:08x}-\\U{end:08x}" for start, end in found)


MARKS = _ranges("M", ((0xE0100, 0xE01EF),))
"""Every combining mark (Unicode categories Mn, Mc and Me).

Python's ``\\w`` leaves marks out, so on its own it cuts a word in an
abugida at every vowel sign: Javanese ꦱꦼꦏꦺꦴꦭꦃ (sekolah) became three
words. Marks outside the first two planes are only the variation selectors
at U+E0100 to U+E01EF."""

FORMAT = _ranges("Cf", ((0xE0001, 0xE0001), (0xE0020, 0xE007F)))
"""Every format character (Unicode category Cf): characters that are not
seen, or that only change how the text around them is shown, such as the
direction controls, zero width spaces and joiners, the word joiner and the
soft hyphen. Past the first two planes there are only the tag characters."""

DIRECTION_CONTROLS = frozenset(
    "\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
)
"""The characters Unicode lists as bidirectional controls: the marks U+061C,
U+200E and U+200F, the embeddings and overrides U+202A to U+202E, and the
isolates U+2066 to U+2069. They change the order in which a text is shown,
not what it says: after U+202E (right to left override) a word or a number
is shown backwards."""
_NO_DIRECTION = dict.fromkeys(map(ord, DIRECTION_CONTROLS))


def without_direction_controls(text: str) -> str:
    """``text`` without :data:`DIRECTION_CONTROLS`, so it shows in the order it is stored."""
    return text.translate(_NO_DIRECTION)


LETTERS = rf"[^\W\d_](?:[^\W\d_]|[{MARKS}])*"
"""A run of letters, with the combining marks (vowel signs, accents) inside it."""

# Letters, optionally joined by hyphens (Indonesian and Javanese write
# reduplication as "teman-teman", "kanca-kanca"), or by an apostrophe.
_WORD = re.compile(rf"{LETTERS}(?:['\-]{LETTERS})*")
WORD_PATTERN = _WORD


def normalise(text: str) -> str:
    """NFKC, case folded, with runs of whitespace collapsed to one space."""
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def words(text: str, *, lower: bool = True) -> list[str]:
    """Words made of letters, in order. Numbers and punctuation are dropped."""
    text = unicodedata.normalize("NFKC", text)
    found = _WORD.findall(text)
    return [w.casefold() for w in found] if lower else found


def _split(text: str) -> frozenset[str]:
    return frozenset(text.split())


STOPWORDS: dict[str, frozenset[str]] = {
    "id": _split(
        """
        ada adalah agar aja akan aku amat anda antara apa apabila apakah atau
        bagaimana bagi bahwa banget banyak beberapa begitu belum biar bila bisa
        buat bukan cuma dalam dan dari deh dengan di dia dong dsb emang gak ga
        gimana hanya harus hingga ingin ini itu iya jadi jangan jika juga kak
        kalau kalian kalo kami kamu kan karena karna kayak ke kenapa ketika kita
        kok ku lagi lah lebih lewat lho loh mau maupun masih memang menurut
        menurutku mereka misalnya mu nah nggak enggak nya oh oleh pada para
        pernah pun saat saja sama sampai sangat saya sebagai sebelum sebuah
        sedang sehingga sekali selalu semua sering seperti setelah setiap si sih
        sudah supaya tak tanpa tapi telah tentang terhadap terus tetapi tiap
        tidak udah untuk ya yaitu yang
        akhirnya alih-alih apalagi ayo berapa biasa bikin boleh daripada gini
        gitu jadinya kadang kadang-kadang kapan kemudian lain lalu makanya mana
        misal mungkin nanti pasti perlu sekarang sendiri siapa sini soalnya
        tahu tau yuk
        """
    ),
    "jv": _split(
        """
        ae aja ajeg akeh aku amarga ana apa arep awake awakdhewe bae ben bisa
        dadi dadine dening dhewe dheweke durung endi gak gelem iki iku ing isa
        iso kabeh kae kanggo kangge karo kepiye kok kowe kudu kuwi lan lagi
        luwih malah marang merga mergane mesthi mung nalika nang ndak nek neng
        ngapa ngendi ngene ngono ning ojo ono opo ora padha pas pengin piye ra
        saben sak saka sampeyan seka sing supaya tenan terus uga wae wes wis ya
        yen yo
        gawe isih jare kaya koyo koyok kudune mbok mek nggawe ojok rek sithik
        yok
        """
    ),
    "en": _split(
        """
        a about all also am an and any are as at be because been but by can
        could did do does don each even every for from get got had has have how
        i if in into is it its just like many me more most much my need no not
        of on one only or other our out should so some than that the their them
        then there these they this those to too up us very was we were what when
        where which while who why will with would you your
        let lot lots maybe really something thing things way
        """
    ),
}
ALL_STOPWORDS: frozenset[str] = frozenset().union(*STOPWORDS.values())

# Function words that are common in one of these languages and rare in the
# other two. Words the languages share (aku, bisa, supaya, banget, terus, aja,
# gak) are left out on purpose.
_MARKERS: dict[str, frozenset[str]] = {
    "id": _split(
        """
        adalah agar akan atau bagaimana bahwa banyak belum biar bukan buat
        cuma dalam dan dari dengan di harus hanya ingin ini itu jangan jika
        juga kalau karena kami kita lebih lewat mereka misalnya nggak oleh pada
        saja sangat saya sebagai sedang sekali selalu seperti setiap sudah
        tapi tentang terhadap tetapi tidak udah untuk yang
        """
    ),
    "jv": _split(
        """
        akeh amarga ana arep awake dadi dening dhewe dheweke durung iki iku ing
        isa kabeh kanggo karo kowe kudu kuwi lan luwih marang merga mung
        nalika nek neng ngono ojo ono opo ora pengin piye saben saka sing tenan
        uga wae wes wis yen
        """
    ),
    "en": _split(
        """
        about and are as at be because but by can could do does for from has
        have if in into is it not of on or our should so than that the their
        them they this to was we were what when which who will with would you
        your
        """
    ),
}

MARKED_LANGUAGES: frozenset[str] = frozenset(_MARKERS)


def marker_counts(text: str) -> dict[str, int]:
    """How many words of ``text`` are function words of each marked language."""
    tokens = words(text)
    return {lang: sum(1 for t in tokens if t in markers) for lang, markers in _MARKERS.items()}
