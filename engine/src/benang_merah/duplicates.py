"""Find the proposals that repeat an earlier one, without comparing every pair (#210).

A proposal is a duplicate of the earliest earlier proposal in its language
whose words are nearly the same: their lengths are close, and difflib's ratio
of their first words reaches the similarity of the flag rules (``flags.py``).
Comparing every pair takes time that grows with the square of the number of
proposals, and comparing two long texts word for word takes milliseconds. So
the check first chooses the pairs to compare, and it never leaves out a pair
that could reach the similarity:

* When two texts reach a ratio ``r``, at most ``1 - r`` of all their words
  have no match: for two texts of 1,000 words and ``r`` of 0.9, at most 200.
  Cut the earlier text into one piece more than that, and at least one piece
  has no unmatched word in it or between its words, so the later text has it
  word for word (the pigeonhole principle, as in PassJoin). At 0.9 the pieces
  are four or five words long in nearly every text of 13 words or more, two
  to four in shorter ones, and a text of four words or fewer is one piece.
* So the check keeps every text's pieces in an index, and looks up each run
  of words of the later text that is as long as a piece. Only the proposals
  that have a piece in it are compared, earliest first, as before.
* A proposal word for word the same as an earlier one is not compared again:
  it repeats what the first of them repeats, or the first of them.

Unrelated proposals rarely share a run of four or five words, so the work
grows with the near copies, not with the pairs. Texts made to share many runs
can still need many comparisons, so the check counts its work and stops at
:data:`WORK`. The proposals it did not get to are counted, and the result
says so (``summary.responses_unchecked_for_duplicates``), so that a person
knows that the flags may miss copies among them.
"""

from __future__ import annotations

import heapq
from bisect import bisect_left
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from itertools import accumulate

import numpy as np
import numpy.typing as npt

from .responses import Response
from .textutil import words as split_words

WORK = 400_000_000
"""The most work the check may do, in steps that each take about as long as
one turn of the inner loop of difflib's word matching. Proposals of ordinary
length never come near it: 5,000 proposals of 1,000 words that use the same
words take a tenth of it. Texts made to cost the most reach it after about 17
seconds of CPU time on the laptop of the engine README, far from the hour
that a round gives each of its steps."""
STEP = 10
"""What looking at one candidate costs, in steps: a pop from a heap and a few
comparisons in Python take about as long as ten turns of the matcher's loop."""

_BASE = 0x9E3779B97F4A7C15
"""Odd, so that it has an inverse modulo 2**64: the key of a run of words does
not depend on where the run starts."""
_LENGTH = 0xC2B2AE3D27D4EB4F
"""Mixes a run's length into its key."""
_MASK = (1 << 64) - 1


@dataclass(frozen=True)
class Duplicates:
    """What the check found, and how far it got."""

    of: dict[str, str] = field(default_factory=dict)
    """Each duplicate response id, mapped to the earliest response it repeats."""
    unchecked: int = 0
    """Proposals with words that the check did not compare with every earlier
    proposal in their language, because it reached its limit on work: none of
    them is flagged duplicate, though some may repeat an earlier proposal."""
    steps: int = 0
    """The work the check did, in the steps of :data:`WORK`."""


class _Budget:
    def __init__(self, work: int) -> None:
        self.left = work

    def spend(self, steps: int) -> bool:
        """Count ``steps`` of work; False once the check has used up its limit."""
        self.left -= steps
        return self.left >= 0


class _Lengths:
    """What the length of a text allows under one similarity, worked out as needed."""

    def __init__(self, similarity: float, longest: int) -> None:
        self.longest = longest
        # For two texts of ``total`` words in all, the fewest matched words with
        # which difflib's ratio, ``2.0 * matched / total``, reaches the
        # similarity. A pair cannot match more words than its shorter text has,
        # so a number above ``total // 2`` means that no pair of that size can.
        self.least = [0]
        for total in range(1, 2 * longest + 1):
            most = total // 2
            if not similarity <= 1.0:  # above 1, or not a number: nothing reaches it
                self.least.append(most + 1)
                continue
            matched = max(0, min(most, int(similarity * total / 2) - 2))
            while matched > 0 and 2.0 * (matched - 1) / total >= similarity:
                matched -= 1
            while matched <= most and 2.0 * matched / total < similarity:
                matched += 1
            self.least.append(matched)
        self.known: dict[int, tuple[int, int, int]] = {}

    def fits(self, length: int, other: int) -> bool:
        """Whether a text of ``length`` words and one of ``other`` can reach the similarity."""
        return self.least[length + other] <= min(length, other)

    def __call__(self, length: int) -> tuple[int, int, int]:
        """For a text of ``length`` words: the fewest and most words of a text it
        could match (1 and 0 when none), and how many pieces it is cut into, one
        more than the most unmatched words that any such pair can have.

        The lengths it can match run without a gap through its own: the fewest
        matched words never drop, and grow by at most one with each word more."""
        if length not in self.known:
            if not self.fits(length, length):
                self.known[length] = (1, 0, 0)
                return self.known[length]
            low, high = length, length
            while low > 1 and self.fits(length, low - 1):
                low -= 1
            while high < self.longest and self.fits(length, high + 1):
                high += 1
            # Unmatched words: all of both texts, less twice the matched ones.
            loose = max(
                length + other - 2 * self.least[length + other] for other in range(low, high + 1)
            )
            self.known[length] = (low, high, loose + 1)
        return self.known[length]


def _sizes(length: int, count: int) -> list[int]:
    """``count`` pieces of ``length`` words, as even as can be, shorter ones first."""
    size, longer = divmod(length, count)
    return [size] * (count - longer) + [size + 1] * longer


def _powers(count: int) -> tuple[npt.NDArray[np.uint64], npt.NDArray[np.uint64]]:
    """The base and its inverse modulo 2**64, to the powers 0 to ``count - 1``."""
    inverse = pow(_BASE, -1, 1 << 64)
    powers, inverses = [1], [1]
    for _ in range(count - 1):
        powers.append(powers[-1] * _BASE & _MASK)
        inverses.append(inverses[-1] * inverse & _MASK)
    return np.array(powers, dtype=np.uint64), np.array(inverses, dtype=np.uint64)


@dataclass(frozen=True)
class _Hasher:
    """Keys for runs of words, given as integer ids."""

    powers: npt.NDArray[np.uint64]
    inverses: npt.NDArray[np.uint64]

    def keys(
        self, ids: npt.NDArray[np.uint64], starts: npt.NDArray[np.int64], size: int
    ) -> npt.NDArray[np.uint64]:
        """A key for each run of ``size`` words of ``ids`` that begins at one of
        ``starts``: the same for the same words wherever they stand. Different
        runs can share a key, which only adds a pair to compare."""
        sums = np.zeros(len(ids) + 1, dtype=np.uint64)
        np.cumsum((ids + np.uint64(1)) * self.powers[: len(ids)], out=sums[1:])
        hashes = (sums[starts + size] - sums[starts]) * self.inverses[starts]
        return hashes * np.uint64(_LENGTH) + np.uint64(size)


@dataclass
class _Language:
    """The texts of one language that later texts can repeat, and their pieces."""

    keys: npt.NDArray[np.uint64]
    owners: npt.NDArray[np.int64]
    sizes: dict[int, list[int]]
    """For each piece size, the sorted lengths of the texts cut into pieces of it."""
    whole: list[int]
    """Texts too short to cut into enough pieces, so any later text may repeat them."""


def _index(
    positions: Sequence[int],
    ids: Sequence[npt.NDArray[np.uint64]],
    lengths: _Lengths,
    hasher: _Hasher,
) -> _Language:
    keys: list[npt.NDArray[np.uint64]] = []
    owners: list[npt.NDArray[np.int64]] = []
    sizes: dict[int, set[int]] = {}
    whole: list[int] = []
    for position in positions:
        text = ids[position]
        count = lengths(len(text))[2]
        if count == 0:
            continue  # no text it could match: nothing to index
        if count > len(text):
            whole.append(position)
            continue
        cut = _sizes(len(text), count)
        starts = np.array([0, *accumulate(cut)][:-1], dtype=np.int64)
        each = np.array(cut, dtype=np.int64)
        for size in set(cut):
            sizes.setdefault(size, set()).add(len(text))
            keys.append(hasher.keys(text, starts[each == size], size))
            owners.append(np.full(int(np.count_nonzero(each == size)), position))
    if keys:
        key = np.concatenate(keys)
        owner = np.concatenate(owners)
        order = np.lexsort((owner, key))
        return _Language(
            key[order],
            owner[order],
            {size: sorted(found) for size, found in sizes.items()},
            whole,
        )
    empty = np.zeros(0, dtype=np.uint64)
    return _Language(empty, np.zeros(0, dtype=np.int64), {}, whole)


def _candidates(
    language: _Language,
    hasher: _Hasher,
    text: npt.NDArray[np.uint64],
    position: int,
    fits: tuple[int, int],
    budget: _Budget,
) -> Iterator[int] | None:
    """Positions before ``position`` of the texts with a piece in ``text``, and
    of those too short to cut, in order: once for each piece, or once when too
    short. Only texts of as many words as ``fits`` allows can match it, so only
    their pieces are sought. None when the work reaches the limit."""
    low, high = fits
    runs: list[npt.NDArray[np.uint64]] = []
    for size, lengths in language.sizes.items():
        at = bisect_left(lengths, low)
        if size <= len(text) and at < len(lengths) and lengths[at] <= high:
            starts = np.arange(len(text) - size + 1, dtype=np.int64)
            runs.append(hasher.keys(text, starts, size))
    if not budget.spend(len(text) * len(runs)):
        return None
    streams: list[Iterator[int]] = []
    if runs:
        wanted = np.unique(np.concatenate(runs))
        left = np.searchsorted(language.keys, wanted, side="left")
        right = np.searchsorted(language.keys, wanted, side="right")
        left, right = left[right > left], right[right > left]
        # Owners are in order within a key: a run whose first owner is not
        # earlier than this text has nothing to give.
        earlier = language.owners[left] < position
        left, right = left[earlier], right[earlier]
        if not budget.spend(STEP * len(left)):
            return None
        # A view of the array's memory, read one Python int at a time, so that
        # the merge below takes from each run only what it needs.
        owners = language.owners.data
        bounds = zip(left.tolist(), right.tolist(), strict=True)
        streams = [iter(owners[start:end]) for start, end in bounds]
    if language.whole:
        streams.append(iter(language.whole))
    return heapq.merge(*streams)


def _ratio(
    matcher: SequenceMatcher[int],
    first: Sequence[int],
    second: Sequence[int],
    counts: Counter[int],
    budget: _Budget,
) -> float | None:
    """difflib's ratio of ``first`` and ``second``, which ``matcher`` holds as its
    first and second sequence, counting the work; None at the limit.

    The same matching blocks as ``matcher.ratio()``, found in the same way, one
    longest match at a time: a call takes at most one step for each word of the
    first text in its range, and one for each time that word appears in the
    second text, which ``counts`` holds."""
    sums = list(accumulate((counts.get(word, 0) for word in first), initial=0))
    if not budget.spend(len(first)):
        return None
    queue = [(0, len(first), 0, len(second))]
    matched = 0
    while queue:
        alo, ahi, blo, bhi = queue.pop()
        if not budget.spend(sums[ahi] - sums[alo] + 2 * (ahi - alo)):
            return None
        i, j, k = matcher.find_longest_match(alo, ahi, blo, bhi)
        if k:
            matched += k
            if alo < i and blo < j:
                queue.append((alo, i, blo, j))
            if i + k < ahi and j + k < bhi:
                queue.append((i + k, ahi, j + k, bhi))
    total = len(first) + len(second)
    return 2.0 * matched / total if total else 1.0


def find(
    responses: Sequence[Response], similarity: float, *, words: int, work: int | None = None
) -> Duplicates:
    """The duplicates among ``responses``: each proposal with text, mapped to
    the earliest earlier proposal in its original language whose word count is
    close to its own (``2 * shorter / (shorter + longer)`` at least
    ``similarity``) and whose first ``words`` words reach ``similarity`` in
    difflib's ``quick_ratio`` and ``ratio``. The same as comparing every pair,
    until the work reaches ``work`` steps (:data:`WORK` unless given): then the
    proposals not yet compared are left unflagged, and counted."""
    limit = WORK if work is None else work
    budget = _Budget(limit)
    ordered = sorted((r for r in responses if not r.is_empty), key=lambda r: r.order)
    # Each text as the ids of its words. difflib compares words only to see
    # whether they are equal, so it finds the same matches in the ids.
    vocabulary: dict[str, int] = {}
    texts = [
        np.fromiter(
            (vocabulary.setdefault(word, len(vocabulary)) for word in split_words(r.original_text)),
            dtype=np.int32,
        )
        for r in ordered
    ]
    ids = [text[:words].astype(np.uint64) for text in texts]
    # A text word for word the same as an earlier one in its language repeats
    # what that one repeats, or that one: only the first of them is compared.
    first: dict[tuple[str | None, bytes], int] = {}
    same: dict[int, int] = {}
    by_language: dict[str | None, list[int]] = {}
    for position, response in enumerate(ordered):
        if not len(texts[position]):
            continue
        key = (response.original_lang, texts[position].tobytes())
        if key in first:
            same[position] = first[key]
        else:
            first[key] = position
            by_language.setdefault(response.original_lang, []).append(position)
    longest = max((len(text) for text in ids), default=0)
    lengths = _Lengths(similarity, longest)
    hasher = _Hasher(*_powers(longest + 1))
    indexes = {lang: _index(found, ids, lengths, hasher) for lang, found in by_language.items()}

    found: dict[str, str] = {}
    for position, response in enumerate(ordered):
        if not len(texts[position]):
            continue
        if position in same:
            earlier = ordered[same[position]].id
            if earlier in found:
                found[response.id] = found[earlier]
            elif similarity <= 1.0:
                found[response.id] = earlier
            continue
        low, high, _ = lengths(len(ids[position]))
        if high < low:
            continue  # no text has a length it could match
        repeats = _earliest(
            position,
            texts,
            ids,
            indexes[response.original_lang],
            hasher,
            (low, high),
            similarity,
            budget,
        )
        if repeats is None:
            unchecked = sum(1 for later in texts[position:] if len(later))
            return Duplicates(found, unchecked, limit - budget.left)
        if repeats >= 0:
            found[response.id] = ordered[repeats].id
    return Duplicates(found, 0, limit - budget.left)


def _earliest(
    position: int,
    texts: Sequence[npt.NDArray[np.int32]],
    ids: Sequence[npt.NDArray[np.uint64]],
    language: _Language,
    hasher: _Hasher,
    fits: tuple[int, int],
    similarity: float,
    budget: _Budget,
) -> int | None:
    """The earliest text that the text at ``position`` repeats, -1 for none, or
    None when the work reaches the limit first."""
    candidates = _candidates(language, hasher, ids[position], position, fits, budget)
    if candidates is None:
        return None
    matcher: SequenceMatcher[int] | None = None
    mine: list[int] = []
    counts: Counter[int] = Counter()
    last = -1
    for other in candidates:
        if other >= position:
            break
        if not budget.spend(STEP):
            return None
        if other == last:
            continue
        last = other
        shorter, longer = sorted((len(texts[position]), len(texts[other])))
        if 2 * shorter / (shorter + longer) < similarity:
            continue  # the lengths alone rule out a match
        if matcher is None:
            # The matcher indexes this text once, for every earlier one.
            mine = ids[position].tolist()
            matcher = SequenceMatcher(None, mine, mine, autojunk=False)
            counts = Counter(mine)
            if not budget.spend(3 * len(mine)):
                return None
        theirs = ids[other].tolist()
        matcher.set_seq1(theirs)
        if not budget.spend(2 * len(theirs)):
            return None
        if matcher.quick_ratio() < similarity:
            continue
        ratio = _ratio(matcher, theirs, mine, counts, budget)
        if ratio is None:
            return None
        if ratio >= similarity:
            return other
    return -1
