"""Keywords for each group with class-based TF-IDF.

Every group is treated as one document (all unique voices together form one
more document, so their words count as common too). A term scores high when
it is frequent in its group and rare in the others:

    score(t, g) = tf(t, g) / terms(g) * log(1 + A / f(t))

where ``A`` is the mean number of terms per document and ``f(t)`` the number
of times ``t`` appears anywhere. Terms are single words and pairs of adjacent
words, after dropping short function words in Indonesian, Javanese and
English. Only terms used by at least two members of a group count, so one
person's words, such as a name or a place, cannot become a keyword. On
equal scores a pair of words ranks before single words, so words that
always come together are shown as one phrase ("ruang BK" rather than
"ruang" and "BK").

Words that look like names of people or places are left out as well (see
``name_like``): two classmates who both name a third should not see that
name become the label of their group.

Two small clean-ups make keywords easier to read: a word with a possessive
ending (Indonesian "-nya", Javanese "-ne" or "-e") counts as its stem when
the stem is also used, so "tugasnya" and "tugas" are one term; and a word is
shown in lower case unless it has capitals after its first letter ("BK").

Each keyword can also carry the language it is in: the one that most of the
member texts using it are in. The result records it next to the keywords
(``keyword_langs``), so that a screen reader reads an Indonesian or a
Javanese keyword in its own language rather than in the interface's.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Sequence

from .textutil import ALL_STOPWORDS, WORD_PATTERN, normalise, words

_ENDINGS = ("nya", "ne", "e")
_MIN_STEM = 4


def _keep(term: str) -> bool:
    return term not in ALL_STOPWORDS and len(term) > 1


def stems(vocabulary: set[str]) -> dict[str, str]:
    """Map words with a possessive ending to their stem, when the stem is used too."""
    mapping: dict[str, str] = {}
    for word in vocabulary:
        for ending in _ENDINGS:
            stem = word[: -len(ending)]
            if word.endswith(ending) and len(stem) >= _MIN_STEM and stem in vocabulary:
                mapping[word] = stem
                break
    return mapping


def display(surface: str) -> str:
    """Lower case, except words with capitals after the first letter (acronyms)."""
    return " ".join(
        word if any(c.isupper() for c in word[1:]) else word.lower() for word in surface.split()
    )


# Characters after which a capital letter says nothing: the start of a
# sentence, a line or a quote.
_BREAK = re.compile(r"[.!?:;\u2026\n\"\u201c\u201d\u2018\u2019'(\[]")


def name_like(texts: Iterable[str]) -> frozenset[str]:
    """Case folded words that look like names of people or places.

    A word looks like a name when the authors write it with a capital first
    letter in the middle of a sentence ("sama Andi Pratama dari kelas") and
    never in lower case. Acronyms such as "BK" and words at the start of a
    sentence say nothing either way. A name written in lower case is not
    caught.
    """
    titled: set[str] = set()
    lower: set[str] = set()
    for raw in texts:
        text = unicodedata.normalize("NFKC", raw)
        end = 0
        for number, match in enumerate(WORD_PATTERN.finditer(text)):
            surface = match.group()
            initial = number == 0 or bool(_BREAK.search(text, end, match.start()))
            end = match.end()
            if surface[0].isupper() and not any(c.isupper() for c in surface[1:]):
                if not initial:
                    titled.add(normalise(surface))
            elif not any(c.isupper() for c in surface):
                lower.add(normalise(surface))
    return frozenset(titled - lower)


def terms(
    text: str, mapping: dict[str, str] | None = None, exclude: frozenset[str] = frozenset()
) -> list[tuple[str, str]]:
    """(term, display form) for every word and adjacent pair that carries meaning.

    Words in ``exclude`` are skipped like function words, and no pair spans them.
    """
    mapping = mapping or {}
    found: list[tuple[str, str]] = []
    previous: tuple[str, str] | None = None
    for surface in words(text, lower=False):
        term = surface.casefold()
        if not _keep(term) or term in exclude:
            previous = None
            continue
        if term in mapping:
            term, shown = mapping[term], mapping[term]
        else:
            shown = display(surface)
        found.append((term, shown))
        if previous is not None:
            found.append((f"{previous[0]} {term}", f"{previous[1]} {shown}"))
        previous = (term, shown)
    return found


def _select(ranked: Sequence[str], top: int) -> list[str]:
    """Best terms, skipping any whose words are all covered already.

    A pair of words replaces a single word it contains, so "ruang" and
    "ruang bk" do not both appear.
    """
    chosen: list[str] = []
    for term in ranked:
        parts = term.split()
        covered = {word for item in chosen for word in item.split()}
        if all(part in covered for part in parts):
            continue
        replaced = [item for item in chosen if len(item.split()) == 1 and item in parts]
        if replaced:
            position = chosen.index(replaced[0])
            chosen = [item for item in chosen if item not in replaced]
            chosen.insert(position, term)
        else:
            chosen.append(term)
        if len(chosen) == top:
            break
    return chosen


def class_keywords(
    documents: Sequence[Sequence[str]],
    top: int = 5,
    *,
    min_members: int = 2,
    exclude: frozenset[str] = frozenset(),
) -> list[list[str]]:
    """Keywords per document, where each document is a list of member texts.

    A term counts only when at least ``min_members`` member texts use it.
    Words in ``exclude`` (case folded) never appear in a keyword.
    """
    found = _keywords(documents, None, top, min_members, exclude)
    return [[form for form, _ in keywords] for keywords in found]


def class_keywords_with_languages(
    documents: Sequence[Sequence[str]],
    languages: Sequence[Sequence[str]],
    top: int = 5,
    *,
    min_members: int = 2,
    exclude: frozenset[str] = frozenset(),
) -> list[list[tuple[str, str]]]:
    """The keywords of class_keywords, each with the language it is in.

    ``languages`` holds the language of each member text, in the order of
    ``documents``. A keyword's language is the one that most of the member
    texts using it are in, so that a screen reader can read it in that
    language. On a tie, Indonesian comes first, then the code that sorts
    first, as for a group's label. A member text without a language gives
    none.
    """
    return _keywords(documents, languages, top, min_members, exclude)


def majority_language(langs: Counter[str]) -> str:
    """The language with the most votes; on a tie Indonesian, then the code that sorts first."""
    voted = [lang for lang in langs if lang]
    if not voted:
        return ""
    return min(voted, key=lambda lang: (-langs[lang], lang != "id", lang))


def _keywords(
    documents: Sequence[Sequence[str]],
    languages: Sequence[Sequence[str]] | None,
    top: int,
    min_members: int,
    exclude: frozenset[str],
) -> list[list[tuple[str, str]]]:
    """(keyword, language) per document; the language is empty without ``languages``."""
    vocabulary = {
        word for members in documents for text in members for word in words(text) if _keep(word)
    }
    mapping = stems(vocabulary)
    per_class: list[Counter[str]] = []
    shared: list[Counter[str]] = []
    voices: list[dict[str, Counter[str]]] = []
    shown: dict[str, Counter[str]] = {}
    for position, members in enumerate(documents):
        counts: Counter[str] = Counter()
        spread: Counter[str] = Counter()
        voice: dict[str, Counter[str]] = {}
        langs = languages[position] if languages is not None else [""] * len(members)
        for text, lang in zip(members, langs, strict=True):
            found = terms(text, mapping, exclude)
            used = {term for term, _ in found}
            counts.update(term for term, _ in found)
            spread.update(used)
            for term in used:
                voice.setdefault(term, Counter())[lang] += 1
            for term, form in found:
                shown.setdefault(term, Counter())[form] += 1
        per_class.append(counts)
        shared.append(spread)
        voices.append(voice)
    overall: Counter[str] = Counter()
    for counts in per_class:
        overall.update(counts)
    sizes = [sum(counts.values()) for counts in per_class]
    average = sum(sizes) / len(sizes) if sizes else 0.0
    result: list[list[tuple[str, str]]] = []
    for counts, spread, voice, size in zip(per_class, shared, voices, sizes, strict=True):
        if not size:
            result.append([])
            continue
        scores = {
            term: count / size * math.log(1 + average / overall[term])
            for term, count in counts.items()
            if spread[term] >= min_members
        }
        ranked = sorted(scores, key=lambda t: (-scores[t], -t.count(" "), t))
        result.append(
            [
                (min(shown[t], key=lambda f: (-shown[t][f], f)), majority_language(voice[t]))
                for t in _select(ranked, top)
            ]
        )
    return result
