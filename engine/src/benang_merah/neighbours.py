"""The closest proposals in other languages, for readers who do not read a proposal's own.

For each proposal it compared, the engine records up to ``MOST`` proposals
whose original language is another one, closest first, each with its cosine
similarity on the centred vectors the grouping uses. A proposal is recorded
only when the pair is at least as similar as the model's floor
(``neighbour_floor`` in the registry): the similarity that only one pair in a
hundred of different NusaX sentences in different languages reaches (see
docs/evaluation.md). Below it, two texts are no closer than unrelated
sentences often are, so nothing is recorded rather than a misleading match.
Equal similarities go to the earliest proposal.

The floor is measured on centred vectors, so a result that is not centred
records no neighbours.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence

import numpy as np

MOST = 3
"""Neighbours recorded per proposal at most."""


def closest_in_other_languages(
    sims: np.ndarray,
    langs: Sequence[str],
    floor: float,
    *,
    most: int = MOST,
    hidden: Collection[int] = (),
) -> list[list[tuple[int, float]]]:
    """For each row, up to ``most`` rows in another language with a similarity of
    at least ``floor``, as (row, similarity), closest first.

    ``sims`` is the similarity matrix of the rows, which are in earliest-first
    order, so that equal similarities go to the earliest row. Rows in
    ``hidden`` get neighbours of their own but are never one.
    """
    labels = np.asarray(langs)
    usable = np.ones(len(labels), dtype=bool)
    usable[list(hidden)] = False
    found: list[list[tuple[int, float]]] = []
    for row in range(len(labels)):
        row_sims = sims[row]
        rows = np.flatnonzero(usable & (labels != labels[row]) & (row_sims >= floor))
        ranked = rows[np.lexsort((rows, -row_sims[rows]))][:most]
        found.append([(int(other), float(row_sims[other])) for other in ranked])
    return found
