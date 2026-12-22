"""Screen proposals before any of their words can be quoted.

Three flags come from here. They do not judge or score anyone, and they say
nothing about the writer: they keep words from being quoted before a person
has read the proposal on its page.

``personal_data``
    What looks like a phone number (starting with 0, 628 or +), an email
    address, a social media handle (``@name``), an ID number (15 or more
    digits, such as a NIK or a family card number) or a home address
    (``Jl.``, ``Jln.``, ``Gg.``, ``Jalan`` or ``Gang`` with a house number,
    ``RT 02``, ``RW 05``, ``Blok C3``). A number may be written in groups of
    digits joined by spaces, a dot or a hyphen, with or without spaces around
    it, or with an area code in brackets, and right after a word, as in
    ``hp0812-0000-1234``.
``link``
    A web address: ``https://...``, ``www...``, or a bare domain or short
    link such as ``example.com`` or ``bit.ly/abc``.
``needs_care``
    A word or phrase from a list that the community controls, such as
    insults, threats or words about self harm. The engine ships a short
    starting list, ``needs_care.txt``, that is meant to be replaced.

The rules are plain patterns, so a curator can predict them. They miss
personal data written in other ways (a name, a school, a street written out
in words) and can catch a harmless number or word. What they find is masked
with ``MASK`` in every quote; the full text stays on the wiki page.

The rules read a text as a person sees it. Format characters, which are
invisible or only change the direction in which text is shown, are skipped,
so a direction control or a zero width space inside a word or a number
hides nothing, and the digits of every script count as 0 to 9.

A text in Balinese, Javanese, Lontara or Makasar script is read twice:
as written (:func:`screen`), and in the Latin letters that matching reads
(:func:`screen_reading`, :mod:`benang_merah.aksara`). What the Latin
reading alone finds cannot be pointed to in the script, so no word of that
proposal is quoted at all.

Some script cannot be read word by word even so (:func:`unscreened`):
Lontara and Makasar, whose reading loses final consonants, and Balinese or
Javanese written without spaces between words, which the reading gives as
one long word. No word of a proposal with such text is quoted either.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from bisect import bisect_right
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from functools import cache, cached_property
from importlib import resources
from pathlib import Path

from . import aksara
from .responses import read_lines
from .textutil import ALL_STOPWORDS, FORMAT, LETTERS

MASK = "[…]"
"""Stands in for masked words in quotes. It is not the author's text, so
every renderer says next to the quote that words were hidden."""

PERSONAL_DATA = {
    "phone": "a phone number",
    "email": "an email address",
    "handle": "a social media handle",
    "id_number": "an ID number",
    "address": "a home address",
}


@dataclass(frozen=True, order=True)
class Span:
    """Characters ``start`` to ``end`` of a text, and what was found there."""

    start: int
    end: int
    kind: str


# Reading a text as a person sees it ----------------------------------------

_SKIPPED = re.compile(f"[{FORMAT}]")
_OTHER_DIGIT = re.compile(r"(?![0-9])\d")


def _digits(text: str) -> str:
    """``text`` with the digits of every script, such as ᭐ or ꧐, as 0 to 9."""
    return _OTHER_DIGIT.sub(lambda digit: str(unicodedata.decimal(digit.group())), text)


def _seen(text: str) -> tuple[str, list[int] | None]:
    """``text`` without format characters and with every digit as 0 to 9, and
    where each of its characters is in ``text`` (None: in the same place)."""
    places = None
    if _SKIPPED.search(text):
        places = [index for index, char in enumerate(text) if not _SKIPPED.match(char)]
        text = _SKIPPED.sub("", text)
    return _digits(text), places


# Personal data -------------------------------------------------------------

# An email address is a run of these characters, then @, then a domain. The
# whole pattern, [\w.+-]+@(?:[^\W_][\w-]*\.)+[^\W\d_]{2,}(?![\w-]), would try
# a match at every letter of a long word and read on to its end each time,
# which takes time that grows with the square of the word's length, so
# :func:`_emails` starts from each @ instead.
_LOCAL = re.compile(r"[\w.+-]")
_DOMAIN_AFTER_AT = re.compile(r"(?:[^\W_][\w-]*\.)+[^\W\d_]{2,}(?![\w-])")
_HANDLE = re.compile(r"(?<![\w@./])@[A-Za-z0-9_][A-Za-z0-9_.]{0,28}[A-Za-z0-9_]")
# Javanese writes each number between two pada pangkat (꧇), so a phone
# number in Javanese digits can be three numbers, each in its own pair.
_NUMBER_MARKS = "".join(sorted({s.number_mark for s in aksara.SPELLINGS.values()} - {""}))
_M = f"[{_NUMBER_MARKS}]?"
# Spaces of any width and tabs, but no line break: a page shows a run of
# them as one space. Hyphens are the hyphen-minus, the Unicode hyphens and
# dashes, which a word processor may put in its place, and the minus sign.
_GAP = "[ \t\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000]"
_HYPHENS = "\\-\u2010-\u2015\u2212"
_JOIN = rf"{_GAP}*[.{_HYPHENS}]{_GAP}*|{_GAP}+"
# Digit groups joined by spaces, a dot or a hyphen, with or without spaces
# around it, or by nothing after a closing bracket (or, in Javanese, by the
# pada pangkat that closes one group and opens the next), with an optional +
# and brackets around an area code. Groups after the first have three digits
# or more, so a list such as "10 11 12", a date or a time is not read as one
# long number. A number may follow letters ("hp0812-0000-1234"), but never
# starts or ends inside a run of digits.
_NUMBER = re.compile(
    rf"(?<![\d+])\(?\+?\(?{_M}\d+{_M}\)?"
    rf"(?:(?:{_JOIN}|(?<=\))|(?<=[{_NUMBER_MARKS}])(?=[{_NUMBER_MARKS}]))"
    rf"\(?{_M}\d{{3,}}{_M}\)?)*(?!\d)"
)
# The groups of a number as written: what spaces, a hyphen or a pair of pada
# pangkat keep apart.
_GROUPS = re.compile(
    rf"{_GAP}*[{_HYPHENS}]{_GAP}*|{_GAP}+|(?<=[{_NUMBER_MARKS}])(?=[{_NUMBER_MARKS}])"
)
_AMOUNT = re.compile(r"[1-9]\d{0,2}(?:[.,]\d{3})+(?:[.,]\d{1,2})?")
_YEAR = re.compile(r"(?:19|20)\d\d")

_ADDRESS = re.compile(
    r"""
      \b(?:jl|jln)\b\.?                                  # Jl. Melati
    | \bgg\.                                             # Gg. Mawar
    | \b(?:jalan|gang)\b(?=(?:\s+\S+){0,4}?\s+(?:no|nomor)\b\.?\s*\d)   # Jalan Melati No. 7
    | \brt\s*/\s*rw\b\.?                                 # RT/RW 02/05
    | \b(?:rt|rw)\b\.?\s*\d{1,3}\b                       # RT 02, RW 05
    | \bblok\s+[a-z]{0,2}\d+[a-z]?\b                     # Blok C3
    | \bblok\s+[a-z]{1,2}\b(?=\s*,?\s*(?:no|nomor)\b\.?\s*\d)   # Blok C No. 5
    """,
    re.IGNORECASE | re.VERBOSE,
)
# Words that end in a full stop inside an address rather than end a sentence.
_ABBREVIATIONS = frozenset(
    [
        "jl",
        "jln",
        "gg",
        "no",
        "kel",
        "kec",
        "kab",
        "kav",
        "ds",
        "dsn",
        "kp",
        "perum",
        "blk",
        "rt",
        "rw",
    ]
)
_ADDRESS_WORDS = 10
# After the house number an address goes on only with these words, capitalised
# names and numbers ("No. 7 RT 02 RW 05, Kelurahan Sukolilo").
_ADDRESS_PARTS = frozenset(
    [
        *["rt", "rw", "blok", "no", "nomor", "kel", "kelurahan", "kec", "kecamatan", "desa"],
        *["dusun", "kota", "kab", "kabupaten", "kp", "kampung", "perum", "perumahan"],
    ]
)
_TOKEN = re.compile(r"\S+")
_TRAILING = ".,;:!?)]}\"'\u201d\u2019"
# A name before an address is a word of these characters that starts with a
# letter, with a space before it (or the start of the text) and one space
# after it, or one space and a line break.
_NAME = re.compile(r"[\w'\u2019-]")
_NAME_START = re.compile(r"[^\W\d_]")
_SPACE = re.compile(r"\s")
_LONGEST_WORD = max(map(len, ALL_STOPWORDS | _ADDRESS_PARTS | _ABBREVIATIONS))
"""No word the address rule looks up is longer. Case folding never makes a
word shorter, so a longer word is none of them and need not be folded."""


def _emails(text: str) -> list[tuple[int, int]]:
    """Where the email addresses in ``text`` start and end, in order.

    The same places as ``[\\w.+-]+@(?:[^\\W_][\\w-]*\\.)+[^\\W\\d_]{2,}(?![\\w-])``
    finds, in time that grows with the length of the text: from each @, the
    address starts where the run of ``[\\w.+-]`` before it starts (or where
    the address before it ended), and ends where the domain after it ends."""
    found: list[tuple[int, int]] = []
    done = 0
    at = text.find("@")
    while at != -1:
        start = at
        while start > done and _LOCAL.match(text, start - 1):
            start -= 1
        domain = _DOMAIN_AFTER_AT.match(text, at + 1) if start < at else None
        if domain:
            found.append((start, domain.end()))
            done = domain.end()
        at = text.find("@", max(at + 1, done))
    return found


def _inside(position: int, starts: Sequence[int], ends: Sequence[int]) -> bool:
    """Whether ``position`` is in one of the spans ``starts[i]`` to ``ends[i]``,
    which are in order and do not overlap."""
    index = bisect_right(starts, position) - 1
    return index >= 0 and position < ends[index]


def _name_before(text: str, start: int) -> tuple[int, int] | None:
    """Where the name right before ``start`` begins and ends, or None.

    The word that ``(?:^|(?<=\\s))([^\\W\\d_][\\w'\\u2019-]*) $`` finds in
    ``text[:start]``, read back from ``start`` rather than searched for from
    the start of the text, so it takes as long as the word."""
    if start >= 1 and text[start - 1] == " ":
        end = start - 1
    elif start >= 2 and text[start - 2 : start] == " \n":
        end = start - 2
    else:
        return None
    begin = end
    while begin > 0 and _NAME.match(text, begin - 1):
        begin -= 1
    if begin == end or not _NAME_START.match(text, begin):
        return None
    if begin > 0 and not _SPACE.match(text, begin - 1):
        return None
    return begin, end


@dataclass(frozen=True)
class _Word:
    """What the address rule asks of a word: where its trailing marks
    (``_TRAILING``) start, its last digit before them (-1 for none), which
    marks it ends with, and whether a line break follows it."""

    stop: int
    digit: int
    ends_clause: bool
    full_stop: bool
    comma: bool
    line_break: bool


@dataclass(frozen=True)
class _Reading:
    """A word as the address rule reads it, from its start or from where a
    marker inside it ends: where the clause ends if it ends after this word
    (``stop``), whether the word is a function word that ends the clause
    before it, whether it may follow a house number (a capitalised word, a
    number or an address part), whether it holds a digit, and whether the
    clause ends after it."""

    stop: int
    stop_word: bool
    may_follow: bool
    digit: bool
    last: bool


class _Words:
    """The words of a text (runs of what is not a space), found once, and
    what the address rule asks of each, worked out once. Every address reads
    the ten words after it, and a long text can hold many addresses inside
    one long word, so no word is read more than once."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.starts: list[int] = []
        self.ends: list[int] = []
        for match in _TOKEN.finditer(text):
            self.starts.append(match.start())
            self.ends.append(match.end())
        self._read: dict[int, _Word] = {}
        self._whole: dict[int, _Reading] = {}

    def __len__(self) -> int:
        return len(self.starts)

    def first(self, position: int) -> int:
        """The word that holds ``position``, or else the first one after it."""
        index = bisect_right(self.starts, position) - 1
        return index if index >= 0 and position < self.ends[index] else index + 1

    def __getitem__(self, index: int) -> _Word:
        if index not in self._read:
            text, start, end = self.text, self.starts[index], self.ends[index]
            stop = end
            while stop > start and text[stop - 1] in _TRAILING:
                stop -= 1
            digit = stop - 1
            while digit >= start and not text[digit].isdigit():
                digit -= 1
            marks = text[stop:end]
            following = self.starts[index + 1] if index + 1 < len(self.starts) else end
            self._read[index] = _Word(
                stop=stop,
                digit=digit,
                ends_clause=any(mark in marks for mark in "!?;:"),
                full_stop="." in marks,
                comma="," in marks,
                line_break="\n" in text[end:following],
            )
        return self._read[index]

    def reading(self, index: int, begin: int) -> _Reading:
        """The word ``index`` as read from ``begin``, its start or a place in it."""
        whole = begin == self.starts[index]
        if whole and index in self._whole:
            return self._whole[index]
        text, word = self.text, self[index]
        marks = begin < word.stop
        # The word without its trailing marks, unless it is nothing but marks.
        stop = word.stop if marks else self.ends[index]
        bare = text[begin:stop].casefold() if stop - begin <= _LONGEST_WORD else ""
        initial = text[begin]
        reading = _Reading(
            stop=stop,
            stop_word=bare in ALL_STOPWORDS and bare not in ("no", "nomor"),
            may_follow=initial.isupper() or initial.isdigit() or bare in _ADDRESS_PARTS,
            digit=marks and word.digit >= begin,
            last=word.line_break
            or (
                marks
                and (
                    word.ends_clause
                    or (word.full_stop and bare not in _ABBREVIATIONS)
                    # A comma ends it unless a capitalised word follows. The
                    # last word of a text ends the clause anyway.
                    or (word.comma and not self._capitalised(index + 1))
                )
            ),
        )
        if whole:
            self._whole[index] = reading
        return reading

    def _capitalised(self, index: int) -> bool:
        return index < len(self.starts) and self.text[self.starts[index]].isupper()


def _number_kind(candidate: str) -> str | None:
    groups = [re.sub(f"[{_NUMBER_MARKS}]", "", group) for group in _GROUPS.split(candidate)]
    candidate = re.sub(f"[{_NUMBER_MARKS}]", "", candidate)
    digits = re.sub(r"\D", "", candidate)
    international = candidate.lstrip("(").startswith("+")
    if not international:
        if all(_AMOUNT.fullmatch(group) for group in groups):
            return None  # an amount such as 1.000.000, or a range or list of amounts
        if len(groups) > 1 and all(_YEAR.fullmatch(group) for group in groups):
            return None  # years, such as 2019 - 2020 - 2021 - 2022
    if international:
        return "phone" if 8 <= len(digits) <= 15 else None
    if digits.startswith("628") and 11 <= len(digits) <= 14:
        return "phone"
    if digits.startswith("0") and 9 <= len(digits) <= 13:
        return "phone"
    if len(digits) >= 15:
        return "id_number"
    return None


def _address_span(text: str, start: int, end: int, words: _Words) -> Span:
    """From an address marker to the end of its clause, together with up to
    three capitalised names right before it ("Perumahan Griya Asri Blok C3").

    The clause is read word by word, at most ``_ADDRESS_WORDS`` of them,
    starting where the marker ends (in the middle of a word, when the marker
    is part of one)."""
    for _ in range(3):
        name = _name_before(text, start)
        if name is None:
            break
        before = text[name[0] : name[1]]
        if not before[0].isupper() or (
            len(before) <= _LONGEST_WORD and before.casefold() in ALL_STOPWORDS
        ):
            break
        start = name[0]
    numbered = any(c.isdigit() for c in text[start:end])
    after, first = end, words.first(end)
    count = min(_ADDRESS_WORDS, len(words) - first)
    for position in range(count):
        index = first + position
        word = words.reading(index, max(words.starts[index], after))
        if word.stop_word or (numbered and not word.may_follow):
            break
        numbered = numbered or word.digit
        end = word.stop
        if position + 1 == count or word.last:
            break
    return Span(start, end, "address")


def find_personal_data(text: str) -> list[Span]:
    emails = _emails(text)
    starts, ends = [start for start, _ in emails], [end for _, end in emails]
    spans = [Span(start, end, "email") for start, end in emails]
    for match in _HANDLE.finditer(text):
        if not _inside(match.start(), starts, ends):
            spans.append(Span(match.start(), match.end(), "handle"))
    for match in _NUMBER.finditer(text):
        kind = _number_kind(match.group())
        if kind:
            spans.append(Span(match.start(), match.end(), kind))
    words: _Words | None = None
    for match in _ADDRESS.finditer(text):
        if words is None:
            words = _Words(text)
        spans.append(_address_span(text, match.start(), match.end(), words))
    return _merge(spans)


def _merge(spans: Iterable[Span]) -> list[Span]:
    """Overlapping spans of one kind, such as "Jl." and "RT 02" in one address, as one."""
    merged: list[Span] = []
    for span in sorted(spans):
        if merged and span.kind == merged[-1].kind and span.start <= merged[-1].end:
            merged[-1] = Span(merged[-1].start, max(merged[-1].end, span.end), span.kind)
        else:
            merged.append(span)
    return merged


# Links ---------------------------------------------------------------------

_TLDS = [
    *["com", "net", "org", "info", "biz", "xyz", "io", "me", "ly", "co", "id", "app", "site"],
    *["online", "store", "shop", "link", "club", "top", "vip", "live", "pro", "gg", "tv"],
    *["to", "cc", "ws", "my", "sg", "in", "us", "uk", "edu", "gov", "ai", "dev", "page", "asia"],
]
_URL = re.compile(r"\b(?:https?://|www\.)[^\s<>\"']+", re.IGNORECASE)
# A bare domain needs a lower case ending, so "sekolah.Info" (a missing
# space after a full stop) is not taken for a web address.
_DOMAIN = re.compile(
    r"(?<![\w@./-])(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+(?:"
    + "|".join(_TLDS)
    + r")\b(?:/[^\s<>\"']*)?"
)


def find_links(text: str) -> list[Span]:
    """Web addresses that do not start inside an email address or inside a
    link found before them: first those with ``https://`` or ``www.``, then
    bare domains."""
    emails = _emails(text)
    # Spans in order that do not overlap: the emails, then the links of each pattern.
    found = [([start for start, _ in emails], [end for _, end in emails])]
    spans: list[Span] = []
    for pattern in (_URL, _DOMAIN):
        starts: list[int] = []
        ends: list[int] = []
        found.append((starts, ends))
        for match in pattern.finditer(text):
            start = match.start()
            end = start + len(match.group().rstrip(_TRAILING))
            if end > start and not any(_inside(start, *where) for where in found):
                starts.append(start)
                ends.append(end)
                spans.append(Span(start, end, "link"))
    return sorted(spans)


# The needs_care word list ----------------------------------------------------

# Letters and the marks inside them, with an apostrophe inside a word
# ("don't"). Hyphens and other punctuation separate words, so "self harm"
# also matches "self-harm".
_WORD = re.compile(rf"{LETTERS}(?:['\u2019]{LETTERS})*")
_ENTRY_WORD = re.compile(rf"{LETTERS}(?:['\u2019]{LETTERS})*\*?")


_FOLD_WHOLE = 64
"""Words up to this long are taken apart in one go; longer ones character by
character, which gives the same: taking a word apart also puts each run of
combining marks in order, which takes time that grows with the square of the
run's length, and the order no longer matters once the marks are dropped."""


def _fold(word: str) -> str:
    """Case folded and without accents, so "Bodóh" matches "bodoh"."""
    folded = word.casefold()
    if len(folded) <= _FOLD_WHOLE:
        decomposed = unicodedata.normalize("NFKD", folded)
    else:
        decomposed = "".join(unicodedata.normalize("NFKD", char) for char in folded)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


@dataclass(frozen=True)
class WordList:
    """Words and phrases for the ``needs_care`` flag.

    Each entry is a tuple of words, case folded and without accents. A word
    that ends in ``*`` matches every word that starts with it.
    """

    entries: tuple[tuple[str, ...], ...] = ()
    sha256: str = field(default=hashlib.sha256(b"").hexdigest())

    def settings(self) -> dict[str, object]:
        return {"entries": len(self.entries), "sha256": self.sha256}

    @cached_property
    def _by_first(self) -> dict[str, list[tuple[str, ...]]]:
        index: dict[str, list[tuple[str, ...]]] = {}
        for entry in self.entries:
            if not entry[0].endswith("*"):
                index.setdefault(entry[0], []).append(entry)
        return index

    @cached_property
    def _open_first(self) -> list[tuple[str, ...]]:
        return [entry for entry in self.entries if entry[0].endswith("*")]

    def find(self, text: str) -> list[Span]:
        tokens = [(_fold(m.group()), m.start(), m.end()) for m in _WORD.finditer(text)]
        spans: list[Span] = []
        for position, (word, start, _) in enumerate(tokens):
            candidates = self._by_first.get(word, []) + [
                entry for entry in self._open_first if word.startswith(entry[0][:-1])
            ]
            for entry in candidates:
                found = tokens[position : position + len(entry)]
                if len(found) == len(entry) and all(
                    _matches(pattern, token[0]) for pattern, token in zip(entry, found, strict=True)
                ):
                    spans.append(Span(start, found[-1][2], "needs_care"))
        return sorted(spans)


def _matches(pattern: str, word: str) -> bool:
    return word.startswith(pattern[:-1]) if pattern.endswith("*") else word == pattern


def parse_word_list(text: str, sha256: str) -> WordList:
    """One word or phrase per line; blank lines and lines that start with # are skipped."""
    entries: list[tuple[str, ...]] = []
    for line in text.splitlines():
        line = _SKIPPED.sub("", line).strip()  # read like the texts they are matched in
        if not line or line.startswith("#"):
            continue
        entry = tuple(_fold(word) for word in _ENTRY_WORD.findall(line))
        if entry and entry not in entries:
            entries.append(entry)
    return WordList(tuple(entries), sha256)


def load_word_list(paths: Sequence[str | Path], encoding: str = "utf-8") -> WordList:
    """Read one or more word list files and combine them, in order.

    They are read like the other input files: UTF-8, UTF-16 with a byte order
    mark, or ``encoding`` (``--encoding``). The checksum is over their bytes.
    """
    lines = [line for path in paths for _, line in read_lines(path, encoding)]
    digest = hashlib.sha256(b"".join(Path(path).read_bytes() for path in paths)).hexdigest()
    return parse_word_list("\n".join(lines), digest)


@cache
def starting_list() -> WordList:
    """The short list that ships with the engine, meant to be replaced."""
    raw = resources.files("benang_merah").joinpath("needs_care.txt").read_bytes()
    return parse_word_list(raw.decode("utf-8"), hashlib.sha256(raw).hexdigest())


# All together ----------------------------------------------------------------

_SCRIPTS = "".join(f"\\U{s.first:08x}-\\U{s.last:08x}" for s in aksara.SCRIPTS.values())
_SCRIPT_DIGITS = "".join(digit for s in aksara.SCRIPTS.values() for digit in s.digits)
# Everything in those scripts but their digits and number marks.
_SCRIPT_LETTERS = re.compile(f"(?![{_SCRIPT_DIGITS}{_NUMBER_MARKS}])[{_SCRIPTS}]")
_SCRIPT_SPACE = "\x1f"
"""What each of those characters becomes for the personal data and link
patterns: white space, which ends an email address, a handle, a link or a
word of an address as a space does, but which does not join the digit groups
of a number, so two numbers with a word or a comma in script between them
are not read as one."""


def _find(text: str, care: WordList) -> dict[str, list[Span]]:
    """What the rules find in ``text``, only for flags that find something.

    Personal data and links are written in Latin letters and digits, and the
    scripts above are often written without spaces, so a number or a link
    can follow a word in script directly. For those patterns every other
    character of these scripts counts as white space (``_SCRIPT_SPACE``); a
    link still runs on to the next space, script included."""
    latin = _SCRIPT_LETTERS.sub(_SCRIPT_SPACE, text)
    links = find_links(text) if latin == text else _merge([*find_links(text), *find_links(latin)])
    found = {
        "personal_data": find_personal_data(latin),
        "link": links,
        "needs_care": care.find(text),
    }
    return {reason: spans for reason, spans in found.items() if spans}


def screen(text: str, care: WordList) -> dict[str, list[Span]]:
    """What each screening flag finds in ``text`` as written, only for flags
    that find something.

    The spans are places in ``text`` itself, so :func:`mask` hides them
    together with any format characters inside them."""
    seen, places = _seen(text)
    found = _find(seen, care)
    if places is None:
        return found
    return {
        reason: [Span(places[span.start], places[span.end - 1] + 1, span.kind) for span in spans]
        for reason, spans in found.items()
    }


def screen_reading(text: str, care: WordList) -> dict[str, list[Span]]:
    """What each screening flag finds only in the Latin reading of ``text``,
    when it holds Balinese, Javanese, Lontara or Makasar script.

    The reading is the one matching uses (:func:`benang_merah.aksara.read`),
    of ``text`` with what :func:`screen` found masked, so it holds only what
    the text as written does not show. Its spans are places in that reading,
    which cannot be masked in the script: a proposal with any of them is not
    quoted at all."""
    if not aksara.scripts_in(text):
        return {}
    spans = [span for found in screen(text, care).values() for span in found]
    rest = mask(text, spans) if spans else text
    return _find(_digits(aksara.read(_SKIPPED.sub("", rest))), care)


# Script that cannot be read word by word -------------------------------------

OPEN_SYLLABLES = ("lontara", "makasar")
"""Scripts that write open syllables only, so their reading loses final consonants."""
UNSPACED_AVERAGE = 4
UNSPACED_LONGEST = 10
"""Balinese or Javanese script is taken as written without spaces between words
when the words of its reading average ``UNSPACED_AVERAGE`` syllables or more,
or one of them has ``UNSPACED_LONGEST`` or more. Written in script with spaces,
no sentence of NusaX or LoraxBench in Javanese, Balinese or Indonesian meets
either rule; written without spaces, every one does (scripts/unspaced_check.py)."""
_RUNS = {key: script.run_pattern() for key, script in aksara.SCRIPTS.items()}
_VOWEL = re.compile("[aiueoé]")


def syllables(word: str) -> int:
    """Syllables of a word of a reading, counted as its vowels."""
    return len(_VOWEL.findall(word))


def reading_words(text: str, script: str) -> list[str]:
    """The words of the Latin reading of every run of ``script`` (a key of
    :data:`benang_merah.aksara.SCRIPTS`) in ``text``, as screening sees them."""
    return [
        word
        for run in _RUNS[script].findall(text)
        for word in _WORD.findall(aksara.read(run, (script,)))
    ]


def unscreened(text: str) -> list[str]:
    """Keys of the scripts in ``text`` that screening cannot read word by word,
    in the order of :data:`benang_merah.aksara.SCRIPTS`.

    Lontara and Makasar always: their reading loses final consonants, so
    almost no word of a list survives it. Balinese and Javanese when they
    are written without spaces between words, which their reading gives as
    one long word (``UNSPACED_AVERAGE``, ``UNSPACED_LONGEST``). Format
    characters are skipped first, as screening skips them, so words kept
    apart only by a zero width space count as written together."""
    seen = _SKIPPED.sub("", text)
    found: list[str] = []
    for key in aksara.scripts_in(seen):
        words = reading_words(seen, key)
        if not words:
            continue  # only digits or punctuation: nothing to read
        counts = [syllables(word) for word in words]
        if (
            key in OPEN_SYLLABLES
            or sum(counts) >= UNSPACED_AVERAGE * len(counts)
            or max(counts) >= UNSPACED_LONGEST
        ):
            found.append(key)
    return found


def mask(text: str, spans: Iterable[Span]) -> str:
    """``text`` with every span replaced by ``MASK``. Overlapping spans, and
    spans with only spaces between them, become one mask."""
    merged: list[list[int]] = []
    for span in sorted(spans):
        if merged and (span.start <= merged[-1][1] or not text[merged[-1][1] : span.start].strip()):
            merged[-1][1] = max(merged[-1][1], span.end)
        else:
            merged.append([span.start, span.end])
    out: list[str] = []
    position = 0
    for start, end in merged:
        out += [text[position:start], MASK]
        position = end
    out.append(text[position:])
    return "".join(out)
