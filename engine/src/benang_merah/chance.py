"""Whether a Wikithon's proposals look no more alike than chance (#119).

The floor bounds one pair at a time: about one pair in a hundred of different
NusaX sentences in two languages reaches it, and about two in a hundred in one
language. So among many proposals some unrelated pairs reach it by chance, and
more as a Wikithon grows. The check looks at the whole set instead. It counts
the pairs of proposals the engine compared, copies of one proposal apart, that
are at least as similar as the floor the grouping used, and compares that
count with what different NusaX sentences would give: each pair counts with
the share of pairs of different sentences in one language, or in two, that
reach the floor (``ChanceShares`` in the registry). Summed, that is how many
pairs chance alone would bring to the floor. The proposals look no more alike
than chance unless more pairs reach it than a Poisson count with that mean
reaches with a probability below :data:`ALPHA`.

The check was measured before it was built, exactly as written here, in the
evaluation's choice of grouping rule (docs/evaluation.md, "Choosing the
grouping rule"): with ``e5-small`` it finds structure in every NusaX sample,
none among 40 proposals on unrelated topics, and none in the synthetic
Wikithon, whose proposals that share an idea are mostly no closer than
unrelated sentences. As a gate it would hide every group of that Wikithon, so
it is a note: the groups stay as they are, and the result says how far to
trust them.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Any

import numpy as np
from scipy.special import gammainc

from .models import ChanceShares

ALPHA = 0.05
"""The proposals look more alike than chance only when chance would bring as
many pairs to the floor with a probability below this."""
TOLERANCE = 1e-9
"""A pair exactly at the floor counts, despite rounding, as it can share a group."""


def poisson_tail(observed: int, expected: float) -> float:
    """The probability that a Poisson count with mean ``expected`` is at least ``observed``.

    One minus the chance of fewer, which is the regularized upper incomplete
    gamma function Q(observed, expected). That leaves the regularized lower one,
    P(observed, expected), which SciPy computes directly, in about the same time
    for any count: a sum of one term for each count below ``observed`` took
    seconds at millions of pairs (#210)."""
    if observed <= 0:
        return 1.0
    if expected <= 0:
        return 0.0
    return min(1.0, max(0.0, float(gammainc(observed, expected))))


def _pairs(count: int) -> int:
    return count * (count - 1) // 2


def check(
    sims: np.ndarray,
    langs: Sequence[str],
    copies: Sequence[Sequence[int]],
    floor: float | None,
    shares: ChanceShares | None,
) -> dict[str, Any]:
    """The check for the proposals whose similarities are ``sims``, as the result records it.

    ``langs`` gives each proposal's original language, ``copies`` the rows of
    proposals that are copies of one another, one set each, and ``floor`` and
    ``shares`` the floor the grouping used and how often different sentences
    reach it. Without shares or a floor, or without a pair to count, the check
    is not available, and the result says why."""
    n = len(langs)
    if sims.shape != (n, n):
        raise ValueError(f"{n} languages for {sims.shape[0]} proposals")
    if floor is None or shares is None:
        return {"available": False, "reason": "no_shares"}
    # Rows of one set of copies share an owner, and their pairs are not counted:
    # copies share a group whatever their similarity.
    owner = np.arange(n)
    for index, rows in enumerate(copies):
        owner[list(rows)] = n + index
    sets: dict[int, list[int]] = {}
    for row, found in enumerate(owner.tolist()):
        sets.setdefault(found, []).append(row)
    copied = [rows for rows in sets.values() if len(rows) > 1]

    pairs = _pairs(n) - sum(_pairs(len(rows)) for rows in copied)
    if pairs <= 0:
        return {"available": False, "reason": "no_pairs"}
    same = sum(_pairs(count) for count in Counter(langs).values())
    same -= sum(
        _pairs(count) for rows in copied for count in Counter(langs[row] for row in rows).values()
    )
    expected = same * shares.same_language + (pairs - same) * shares.cross_language

    reached = sims >= floor - TOLERANCE
    observed = int(np.count_nonzero(np.triu(reached, k=1)))
    for rows in copied:
        observed -= int(np.count_nonzero(np.triu(reached[np.ix_(rows, rows)], k=1)))

    p = poisson_tail(observed, expected)
    return {
        "available": True,
        "pairs": pairs,
        "at_or_above_floor": observed,
        "by_chance": round(expected, 4),
        "p": round(p, 4),
        "alpha": ALPHA,
        "unrelated": p >= ALPHA,
    }


def settings(shares: ChanceShares | None) -> dict[str, float] | None:
    """The shares the check used, for ``generator.settings``; None without them."""
    if shares is None:
        return None
    return {"same_language": shares.same_language, "cross_language": shares.cross_language}
