"""Screen proposals before any of their words can be quoted.

Three flags come from here. They do not judge or score anyone, and they say
nothing about the writer: they keep words from being quoted before a person
has read the proposal on its page.

``personal_data``
    What looks like a phone number (starting with 0, 62 or +), an email
    address, a social media handle (``@name``), an ID number (a run of 15 or
    more digits, such as a NIK or a family card number) or a home address
    (``Jl.``, ``Jln.``, ``Gg.``, ``Jalan`` or ``Gang`` with a house number,
    ``RT 02``, ``RW 05``, ``Blok C3``).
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

_EMAIL = re.compile(r"[\w.+-]+@(?:[^\W_][\w-]*\.)+[^\W\d_]{2,}(?![\w-])")
_HANDLE = re.compile(r"(?<![\w@./])@[A-Za-z0-9_][A-Za-z0-9_.]{0,28}[A-Za-z0-9_]")
# Javanese writes each number between two pada pangkat (꧇), so a phone
# number in Javanese digits can be three numbers, each in its own pair.
_NUMBER_MARKS = "".join(sorted({s.number_mark for s in aksara.SPELLINGS.values()} - {""}))
_M = f"[{_NUMBER_MARKS}]?"
# Digit groups joined by one space, dot or hyphen (or, in Javanese, by the
# pada pangkat that closes one group and opens the next), with an optional +
# and brackets around an area code. Groups after the first have three digits
# or more, so a list such as "10 11 12", a date or a time is not read as one
# long number.
_NUMBER = re.compile(
    rf"(?<![\w+])\(?\+?\(?{_M}\d+{_M}\)?"
    rf"(?:(?:[ .\-]|(?<=[{_NUMBER_MARKS}])(?=[{_NUMBER_MARKS}]))\(?{_M}\d{{3,}}{_M}\)?)*(?!\w)"
)
_AMOUNT = re.compile(r"[1-9]\d{0,2}(?:[.,]\d{3})+(?:[.,]\d{1,2})?")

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
_NAME_BEFORE = re.compile(r"(?:^|(?<=\s))([^\W\d_][\w'\u2019-]*) $")
_TRAILING = ".,;:!?)]}\"'\u201d\u2019"


def _number_kind(candidate: str) -> str | None:
    candidate = re.sub(f"[{_NUMBER_MARKS}]", "", candidate)
    digits = re.sub(r"\D", "", candidate)
    international = candidate.lstrip("(").startswith("+")
    if not international and _AMOUNT.fullmatch(candidate.replace(" ", "")):
        return None  # an amount such as 1.000.000
    if international:
        return "phone" if 8 <= len(digits) <= 15 else None
    if digits.startswith("628") and 11 <= len(digits) <= 14:
        return "phone"
    if digits.startswith("0") and 9 <= len(digits) <= 13:
        return "phone"
    if len(digits) >= 15:
        return "id_number"
    return None


def _address_span(text: str, start: int, end: int) -> Span:
    """From an address marker to the end of its clause, together with up to
    three capitalised names right before it ("Perumahan Griya Asri Blok C3")."""
    for _ in range(3):
        before = _NAME_BEFORE.search(text, 0, start)
        if (
            not before
            or not before.group(1)[0].isupper()
            or before.group(1).casefold() in ALL_STOPWORDS
        ):
            break
        start = before.start(1)
    numbered = any(c.isdigit() for c in text[start:end])
    tokens = list(_TOKEN.finditer(text, end))[:_ADDRESS_WORDS]
    for position, token in enumerate(tokens):
        surface = token.group()
        core = surface.rstrip(_TRAILING) or surface
        bare = core.casefold()
        if bare in ALL_STOPWORDS and bare not in ("no", "nomor"):
            break
        if numbered and not (core[0].isupper() or core[0].isdigit() or bare in _ADDRESS_PARTS):
            break
        numbered = numbered or any(c.isdigit() for c in core)
        end = token.start() + len(core)
        trailing = surface[len(core) :]
        following = tokens[position + 1] if position + 1 < len(tokens) else None
        if following is None or "\n" in text[token.end() : following.start()]:
            break
        if any(mark in trailing for mark in "!?;:"):
            break
        if "." in trailing and bare not in _ABBREVIATIONS:
            break
        if "," in trailing and not following.group()[0].isupper():
            break
    return Span(start, end, "address")


def find_personal_data(text: str) -> list[Span]:
    spans = [Span(m.start(), m.end(), "email") for m in _EMAIL.finditer(text)]
    emails = list(spans)
    for match in _HANDLE.finditer(text):
        if not any(e.start <= match.start() < e.end for e in emails):
            spans.append(Span(match.start(), match.end(), "handle"))
    for match in _NUMBER.finditer(text):
        kind = _number_kind(match.group())
        if kind:
            spans.append(Span(match.start(), match.end(), kind))
    for match in _ADDRESS.finditer(text):
        spans.append(_address_span(text, match.start(), match.end()))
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
    emails = [m.span() for m in _EMAIL.finditer(text)]
    spans: list[Span] = []
    for pattern in (_URL, _DOMAIN):
        for match in pattern.finditer(text):
            start = match.start()
            end = start + len(match.group().rstrip(_TRAILING))
            inside = any(a <= start < b for a, b in emails)
            taken = any(s.start <= start < s.end for s in spans)
            if end > start and not inside and not taken:
                spans.append(Span(start, end, "link"))
    return sorted(spans)


# The needs_care word list ----------------------------------------------------

# Letters and the marks inside them, with an apostrophe inside a word
# ("don't"). Hyphens and other punctuation separate words, so "self harm"
# also matches "self-harm".
_WORD = re.compile(rf"{LETTERS}(?:['\u2019]{LETTERS})*")
_ENTRY_WORD = re.compile(rf"{LETTERS}(?:['\u2019]{LETTERS})*\*?")


def _fold(word: str) -> str:
    """Case folded and without accents, so "Bodóh" matches "bodoh"."""
    decomposed = unicodedata.normalize("NFKD", word.casefold())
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


def _find(text: str, care: WordList) -> dict[str, list[Span]]:
    """What the rules find in ``text``, only for flags that find something.

    Personal data and links are written in Latin letters and digits, and the
    scripts above are often written without spaces, so a number or a link
    can follow a word in script directly. For those patterns every other
    character of these scripts counts as a space; a link still runs on to
    the next space, script included."""
    latin = _SCRIPT_LETTERS.sub(" ", text)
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
