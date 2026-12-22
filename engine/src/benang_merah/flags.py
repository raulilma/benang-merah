"""Flag responses that need a human look. Flags are suggestions; nothing is dropped.

The rules are deliberately simple, so a curator can predict them:

``empty``
    No text in any language field (spaces do not count).
``too_short``
    The longest text field has fewer than ``min_words`` words.
``placeholder``
    A title or text is a known form default or filler ("Judul Usulan",
    "Write your proposal here", "tes"), has no letters at all, or is one
    character repeated.
``duplicate``
    The original text is nearly identical, word for word, to an earlier
    response in the same language. ``duplicate_of`` names the earliest one.
    Texts are compared on their first ``DUPLICATE_WORDS`` words, and only
    pairs that could be that alike (``duplicates.py``). The check stops at a
    limit on its work, and then says how many proposals it did not check.
``field_mismatch``
    An Indonesian, Javanese or English field reads as one of the other two,
    judged by counting short function words. Other languages are not checked.
``personal_data``, ``link``, ``needs_care``
    Found by the screening rules in ``screen.py``: what looks like personal
    data, a web address, or a word from the community's needs_care list, in
    a text or title as written or in the Latin reading of its script. They
    keep words from being quoted before a person has read the proposal.
``unscreened_script``
    A text or title has script that screening cannot read word by word
    (:func:`benang_merah.screen.unscreened`): Lontara or Makasar, whose
    reading loses final consonants, or Balinese or Javanese written without
    spaces between words. No word of the proposal is quoted, as above.
``too_long``
    A text or title is longer than ``TEXT_LIMIT`` characters
    (``responses.py``), so the engine read and screened only its start. No
    word of the proposal is quoted, as above.
``unreadable_script``
    The model can read none of the text fields, even after the scripts it can
    be taught are written in Latin letters (``matching.py``). It depends on
    the model, so the pipeline adds it, not :func:`flag_responses`.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace

from . import duplicates
from .aksara import SCRIPTS
from .duplicates import Duplicates
from .responses import TEXT_LIMIT, Response
from .screen import (
    OPEN_SYLLABLES,
    PERSONAL_DATA,
    WordList,
    screen,
    screen_reading,
    starting_list,
    unscreened,
)
from .textutil import MARKED_LANGUAGES, marker_counts, normalise, words

SCREENING = ("personal_data", "link", "needs_care", "unscreened_script", "too_long")
"""Flags that keep words from being quoted before a person has read them."""
REASONS = (
    "empty",
    "too_short",
    "placeholder",
    "duplicate",
    "field_mismatch",
    *SCREENING,
    "unreadable_script",
)
LANGUAGE_NAMES = {"id": "Indonesian", "jv": "Javanese", "en": "English"}
DUPLICATE_WORDS = 1_000
"""Texts are compared for the duplicate flag on their first 1,000 words.
Comparing two texts word for word takes time that grows with the product of
their lengths, so two very long texts are compared on their start, once
their lengths alone show they could be copies. No proposal of the synthetic
Wikithon or of NusaX comes near it."""


def placeholder_key(text: str) -> str:
    """Case folded words of ``text`` with punctuation dropped, for matching filler."""
    return " ".join(re.sub(r"[\W_]+", " ", normalise(text)).split())


DEFAULT_PLACEHOLDERS: frozenset[str] = frozenset(
    placeholder_key(text)
    for text in (
        # Form defaults for titles and texts on a form that asks for an
        # answer, Indonesian and English, which wikis may still use.
        "Judul",
        "Judul Jawaban",
        "Judul Tanggapan",
        "Jawaban",
        "Jawaban Wikithon",
        "Jawaban Saya",
        "Tanpa Judul",
        "Tulis jawaban di sini",
        "Tulis jawabanmu di sini",
        "Tuliskan jawaban di sini",
        "Isi jawaban di sini",
        "Title",
        "Response title",
        "Answer title",
        "Untitled",
        "No title",
        "Write your answer here",
        "Your answer",
        "Your answer here",
        # The same defaults on a form that asks for a proposal, or names it a
        # policy proposal.
        "Judul Usulan",
        "Judul Usulan Kebijakan",
        "Usulan",
        "Usulan Kebijakan",
        "Usulan Wikithon",
        "Usulan Saya",
        "Tulis usulan di sini",
        "Tulis usulanmu di sini",
        "Tulis usulan kebijakan di sini",
        "Tulis usulan kebijakanmu di sini",
        "Tuliskan usulan di sini",
        "Tuliskan usulanmu di sini",
        "Isi usulan di sini",
        "Proposal title",
        "Policy proposal",
        "Policy proposal title",
        "Write your proposal here",
        "Write your policy proposal here",
        "Your proposal",
        "Your proposal here",
        "Your policy proposal",
        # Filler typed to try the form.
        "tes",
        "test",
        "testing",
        "tes tes",
        "coba",
        "coba coba",
        "cobain",
        "asdf",
        "qwerty",
        "lorem ipsum",
    )
)
_REPEATED = re.compile(r"^(\w)\1{2,}$")


@dataclass(frozen=True)
class FlagRules:
    """Settings of the flag rules. All of them are recorded in the output."""

    min_words: int = 4
    duplicate_similarity: float = 0.9
    """Word level similarity (difflib ratio) at or above which a text is a duplicate."""
    mismatch_min_words: int = 3
    """Function words of the other language needed before a field is called mismatched."""
    mismatch_ratio: float = 3.0
    """How many times more function words the other language needs than the field's own."""
    placeholders: frozenset[str] = field(default=DEFAULT_PLACEHOLDERS)
    needs_care: WordList = field(default_factory=starting_list)
    """Words and phrases for the needs_care flag: the starting list unless a
    community gives its own."""

    def settings(self) -> dict[str, object]:
        return {
            "min_words": self.min_words,
            "duplicate_similarity": self.duplicate_similarity,
            "mismatch_min_words": self.mismatch_min_words,
            "mismatch_ratio": self.mismatch_ratio,
            "placeholders": len(self.placeholders),
            "needs_care": self.needs_care.settings(),
        }

    def with_placeholders(self, extra: Iterable[str]) -> FlagRules:
        keys = {placeholder_key(text) for text in extra} - {""}
        return replace(self, placeholders=self.placeholders | keys)

    def with_needs_care(self, words: WordList) -> FlagRules:
        return replace(self, needs_care=words)


@dataclass
class Flag:
    response_id: str
    reasons: list[str] = field(default_factory=list)
    duplicate_of: str | None = None
    details: list[str] = field(default_factory=list)

    def add(self, reason: str, detail: str) -> None:
        if reason not in self.reasons:
            self.reasons.append(reason)
        self.details.append(detail)

    def to_json(self) -> dict[str, object]:
        reasons = sorted(self.reasons, key=REASONS.index)
        out: dict[str, object] = {"response_id": self.response_id, "reasons": reasons}
        if self.duplicate_of is not None:
            out["duplicate_of"] = self.duplicate_of
        if self.details:
            out["detail"] = " ".join(self.details)
        return out


def is_filler(text: str, rules: FlagRules) -> bool:
    key = placeholder_key(text)
    if not words(text):
        return True
    return key in rules.placeholders or bool(_REPEATED.match(key.replace(" ", "")))


def _mismatch(lang: str, text: str, rules: FlagRules) -> str | None:
    """The language a field reads as, when that is clearly not its own."""
    if lang not in MARKED_LANGUAGES:
        return None
    counts = marker_counts(text)
    best = max(sorted(counts), key=lambda other: (counts[other], other == lang))
    if best == lang or counts[best] < rules.mismatch_min_words:
        return None
    if counts[best] < rules.mismatch_ratio * max(counts[lang], 1):
        return None
    return best


def check_duplicates(
    responses: Sequence[Response], rules: FlagRules, *, work: int | None = None
) -> Duplicates:
    """The duplicates among ``responses``, and how many proposals the check did
    not get to before its limit on work (``duplicates.WORK`` unless given)."""
    return duplicates.find(responses, rules.duplicate_similarity, words=DUPLICATE_WORDS, work=work)


def find_duplicates(responses: Sequence[Response], rules: FlagRules) -> dict[str, str]:
    """Map each duplicate response id to the earliest response it repeats."""
    return check_duplicates(responses, rules).of


def copy_sets(ids: Sequence[str], flags: Mapping[str, Flag]) -> list[list[int]]:
    """Positions in ``ids`` of proposals that repeat one another, one list per set, in order.

    A duplicate and the proposal it repeats are copies, and so is a copy of a
    copy, even when the proposal they all repeat is not in ``ids``."""
    parent: dict[str, str] = {}

    def root(key: str) -> str:
        while parent.get(key, key) != key:
            key = parent[key]
        return key

    for key in ids:
        flag = flags.get(key)
        if flag is not None and flag.duplicate_of is not None:
            first, second = root(key), root(flag.duplicate_of)
            if first != second:
                parent[first] = second
    sets: dict[str, list[int]] = {}
    for position, key in enumerate(ids):
        sets.setdefault(root(key), []).append(position)
    return [positions for positions in sets.values() if len(positions) > 1]


def screened_fields(response: Response) -> list[str]:
    """What screening reads of a proposal: every text, and every title that is
    not empty, since a wiki shows a proposal's title next to others in its
    reading box. What it finds in any of them decides what may be quoted."""
    return [
        *response.texts.values(),
        *(title for title in response.title.values() if title.strip()),
    ]


def flag_responses(
    responses: Sequence[Response], rules: FlagRules, *, copies: Duplicates | None = None
) -> dict[str, Flag]:
    """Flags by response id, only for responses with at least one reason.

    ``copies`` is what :func:`check_duplicates` found, when it already ran."""
    flags: dict[str, Flag] = {}
    repeats = (copies if copies is not None else check_duplicates(responses, rules)).of
    for response in responses:
        flag = Flag(response.id)
        texts = response.texts
        if not texts:
            flag.add("empty", "No text in any language.")
        else:
            longest = max(len(words(text)) for text in texts.values())
            if longest < rules.min_words:
                flag.add(
                    "too_short",
                    f"The longest text has {longest} word(s), fewer than {rules.min_words}.",
                )
        if any(is_filler(title, rules) for title in response.title.values() if title.strip()):
            flag.add("placeholder", "The title matches a form default or filler.")
        if any(is_filler(text, rules) for text in texts.values()):
            flag.add("placeholder", "The text is a form default or filler.")
        if response.id in repeats:
            flag.add("duplicate", "Nearly identical to an earlier response.")
            flag.duplicate_of = repeats[response.id]
        for lang, text in texts.items():
            other = _mismatch(lang, text, rules)
            if other is not None:
                flag.add(
                    "field_mismatch",
                    f"The {lang} field reads as {LANGUAGE_NAMES[other]}.",
                )
        _screen(flag, screened_fields(response), rules)
        if response.cut:
            fields = " and ".join(
                f"the {lang} {name}"
                for name, _, lang in (cut.partition(".") for cut in response.cut)
            )
            verb = "is" if len(response.cut) == 1 else "are"
            flag.add(
                "too_long",
                f"{fields[0].upper()}{fields[1:]} {verb} longer than {TEXT_LIMIT:,} characters, "
                f"so only the first {TEXT_LIMIT:,} were read and screened, and none of the "
                "proposal's words are quoted.",
            )
        if flag.reasons:
            flags[response.id] = flag
    return flags


def _plural(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def _script_names(keys: Iterable[str]) -> str:
    names = [SCRIPTS[key].name for key in SCRIPTS if key in set(keys)]
    return " and ".join(names)


def _screen(flag: Flag, texts: Iterable[str], rules: FlagRules) -> None:
    """Add the screening flags. The details never repeat what was found."""
    found: dict[str, list[str]] = {}
    in_reading: list[str] = []  # reasons found only in the Latin reading of a script
    unread: set[str] = set()  # scripts that cannot be read word by word
    for text in texts:
        unread.update(unscreened(text))
        for reason, spans in screen(text, rules.needs_care).items():
            found.setdefault(reason, []).extend(span.kind for span in spans)
        for reason, spans in screen_reading(text, rules.needs_care).items():
            found.setdefault(reason, []).extend(span.kind for span in spans)
            in_reading.append(reason)
    masked = "" if in_reading or unread else ", masked in quotes"
    if "personal_data" in found:
        kinds = [PERSONAL_DATA[kind] for kind in PERSONAL_DATA if kind in found["personal_data"]]
        listed = ", ".join(kinds[:-1]) + " and " + kinds[-1] if len(kinds) > 1 else kinds[0]
        flag.add("personal_data", f"Has what looks like {listed}{masked}.")
    if "link" in found:
        links = _plural(len(found["link"]), "link", "links")
        flag.add("link", f"Has {links}{masked}.")
    if "needs_care" in found:
        matches = _plural(len(found["needs_care"]), "word or phrase", "words or phrases")
        flag.add("needs_care", f"Has {matches} from the needs_care list{masked}.")
    if in_reading:
        flag.add(
            in_reading[0],
            "Some of this was found only in the Latin reading of its script, "
            "so none of its words are quoted.",
        )
    open_syllables = unread & set(OPEN_SYLLABLES)
    if open_syllables:
        flag.add(
            "unscreened_script",
            f"Has {_script_names(open_syllables)} script, whose Latin reading loses final "
            "consonants, so screening cannot read it word by word and none of its words "
            "are quoted.",
        )
    if unread - open_syllables:
        flag.add(
            "unscreened_script",
            f"Has {_script_names(unread - open_syllables)} script written without spaces "
            "between words, which screening cannot read word by word, so none of its "
            "words are quoted.",
        )
