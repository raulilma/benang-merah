"""Group responses by meaning: one vector per response, then agglomerative clustering.

Vectors. Every non-empty text an author wrote is embedded on its own (for
example a Javanese proposal and the author's own Indonesian version; all of
them are the author's words, so none is preferred), as the model reads it
(:func:`benang_merah.matching.matching_text`). Each vector is centred on the
mean vector of its language (see :func:`centre_by_language`), and the
vectors of one response are averaged and normalised.

Groups. Average linkage clustering on cosine distance: two groups merge while
the mean similarity between their members is at least the threshold.
Responses left on their own are unique voices.

Threshold. ``auto`` starts from a prior: the model's threshold in the
registry, when one is set and the vectors are centred, and otherwise the
similarity that only 5% of all pairs of responses in this Wikithon reach. No
registry model has a threshold yet: one calibrated on NusaX translations is
a ceiling for grouping by idea, not a start (see docs/evaluation.md).

The prior is rounded to a multiple of 0.01, the start, and every multiple of
0.01 within 0.05 of the start is tried. Neighbouring thresholds that give
the same groups form a stable range. The engine keeps the range that holds
the start, unless another range has a higher mean silhouette (unique voices
count 0): higher by more than 0.005 for a stricter range, or by more than
0.02 for a looser one; when several do, the highest wins. It takes the
middle of the range it keeps. The 8-bit models round a little differently
on different CPUs: that moves the prior by a few ten thousandths and a
silhouette by about 0.005 typically and up to about 0.015, so a smaller gain
is no reason to move. A looser range has to beat nearly all of that noise,
a stricter one only the typical part, because a wrong merge hides what
people said, while a wrong split only leaves a curator one more merge to
make. For the same reason the stricter one wins between two equally good
ranges, and between the two middle thresholds of a range.

Floor. However the threshold is chosen, it is never below the model's
floor (``group_floor`` in the registry for centred vectors,
``raw_group_floor`` for raw ones): the similarity that only one pair in a
hundred of different sentences in different languages reaches on NusaX, so
below it two proposals are no closer than unrelated sentences. The auto
search starts at the floor when the prior is lower, and tries no threshold
below it; a fixed threshold below it is raised to it. Copies of one proposal
(``duplicate`` flags) count as fully alike, so they share a group at every
threshold.

Borderline groups. The groups are also cut one step (0.01) stricter and one
step looser than the threshold, so each group can say whether it would
split, or take in more proposals, that close to it.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform

from .dictionary import Dictionary
from .embed import DEFAULT_BATCH_SIZE, Embedder
from .matching import matching_text
from .responses import Response

CENTRE_PRIOR = 5.0
"""Pseudo count that pulls each language's mean towards the mean of all texts."""
MIN_CENTRE_RESPONSES = 20
"""Fewer responses than this are not centred. The means of a handful of texts
are mostly the content of those texts: centring two proposals makes them exact
opposites, and with n proposals it lowers their average similarity by about
1 / (n - 1), which passes the 0.05 search window below 21 proposals."""
RENDERING = "id-x-dict"
"""Internal language key for dictionary renderings while centring. Nobody
wrote them, and one is made for every local language proposal without an
Indonesian version, so counted as Indonesian they would outnumber the real
Indonesian texts and drag that language's mean. The key never reaches the
output."""
FALLBACK_QUANTILE = 0.95
"""Without a registry threshold, the prior is this quantile of pairwise similarity."""
STEP = 0.01
"""Thresholds are tried at multiples of this step, and borderline groups are
checked one step either side of the threshold."""
WINDOW = 5
"""Steps tried on either side of the rounded prior."""
STRICTER_MARGIN = 0.005
"""How much higher the silhouette of a stricter stable range must be to move
to it from the range that holds the rounded prior. In 400 random subsets of
the synthetic Wikithon, the CPU alone moved the silhouette of one threshold by
a median of 0.0048 (scripts/threshold_scan.py, on an Apple M3 Pro and on x86
CPUs with and without AVX-512 VNNI), before the floor was added."""
LOOSER_MARGIN = 0.02
"""How much higher the silhouette of a looser stable range must be to move to
it. In the same subsets the CPU moved the silhouette by less than 0.015 in 95%
of cases."""


def centre_by_language(
    vectors: np.ndarray, langs: Sequence[str], prior: float = CENTRE_PRIOR
) -> np.ndarray:
    """Subtract each language's mean vector, then normalise the rows again.

    Multilingual models place texts of one language near each other whatever
    they say. Removing each language's mean takes much of that away, so the
    same idea in two languages comes closer (Libovický, Rosa and Fraser,
    2020, "On the Language Neutrality of Pre-trained Multilingual
    Representations"). A language with few texts has an unreliable mean, so
    every language mean is shrunk towards the mean of all texts, as if
    ``prior`` average texts were added to it.
    """
    data = vectors.astype(np.float64)
    overall = data.mean(axis=0)
    labels = np.asarray(langs)
    centred = np.empty_like(data)
    for lang in sorted(set(langs)):
        rows = labels == lang
        mean = (data[rows].sum(axis=0) + prior * overall) / (rows.sum() + prior)
        centred[rows] = data[rows] - mean
    norms = np.linalg.norm(centred, axis=1, keepdims=True)
    return centred / np.where(norms > 0, norms, 1.0)


def response_vectors(
    responses: Sequence[Response],
    embedder: Embedder,
    *,
    centre: bool = True,
    dictionary: Dictionary | None = None,
    dictionary_signal: bool = False,
    batch_size: int = DEFAULT_BATCH_SIZE,
    fields: Mapping[str, Sequence[str]] | None = None,
) -> np.ndarray:
    """One unit vector per response (all must have text).

    Every non-empty text field is embedded on its own, as the model reads it
    (:func:`~benang_merah.matching.matching_text`), by default one text per
    model call, so a text's embedding does not depend on the other proposals.
    ``fields`` can name, per response id, the only language keys to embed
    (the fields the model can read). With ``centre`` (the default) the
    vectors are centred per language of the field, see
    :func:`centre_by_language`. The vectors of one response are then
    averaged and normalised.

    With ``dictionary_signal``, a local language proposal that has no
    Indonesian version from its author also contributes its word by word
    dictionary rendering, as one more text, centred as a language of its
    own (:data:`RENDERING`).
    """
    if not responses:
        return np.zeros((0, embedder.dim), dtype=np.float32)
    texts: list[str] = []
    owners: list[int] = []
    langs: list[str] = []
    for row, response in enumerate(responses):
        chosen = None if fields is None else set(fields.get(response.id, ()))
        items = [(k, v) for k, v in response.texts.items() if chosen is None or k in chosen]
        if not items:
            raise ValueError(f"{response.id} has no text to embed")
        for lang, text in items:
            texts.append(matching_text(text))
            owners.append(row)
            langs.append(lang)
        original = response.original_lang
        readable = chosen is None or original in chosen
        if (
            dictionary_signal
            and dictionary is not None
            and original
            and readable
            and "id" not in response.texts
        ):
            rendering = dictionary.substitute(matching_text(response.original_text), original)
            if rendering:
                texts.append(rendering)
                owners.append(row)
                langs.append(RENDERING)
    vectors = embedder.encode(texts, batch_size=batch_size).astype(np.float64)
    if centre:
        vectors = centre_by_language(vectors, langs)
    sums = np.zeros((len(responses), vectors.shape[1]), dtype=np.float64)
    np.add.at(sums, np.array(owners), vectors)
    norms = np.linalg.norm(sums, axis=1, keepdims=True)
    return (sums / np.where(norms > 0, norms, 1.0)).astype(np.float32)


def similarity_matrix(vectors: np.ndarray) -> np.ndarray:
    sims = np.clip(vectors.astype(np.float64) @ vectors.T.astype(np.float64), -1.0, 1.0)
    np.fill_diagonal(sims, 1.0)
    return sims


def _linkage(distances: np.ndarray) -> np.ndarray:
    tree: np.ndarray = linkage(squareform(distances, checks=False), method="average")
    return tree


def cut(tree: np.ndarray, threshold: float) -> np.ndarray:
    """Cluster labels for a similarity threshold (labels start at 1)."""
    # A tiny tolerance keeps a pair exactly at the threshold together despite rounding.
    labels: np.ndarray = fcluster(tree, t=1.0 - threshold + 1e-9, criterion="distance")
    return labels


def distance_matrix(sims: np.ndarray) -> np.ndarray:
    distances = np.clip(1.0 - sims, 0.0, 2.0)
    np.fill_diagonal(distances, 0.0)
    return distances


def silhouette(distances: np.ndarray, labels: np.ndarray) -> float:
    """Mean silhouette over all responses on cosine distance, unique voices counting 0.

    Returns 0 when there is no group at all or everything is in one group.
    """
    n = len(labels)
    ids, inverse, counts = np.unique(labels, return_inverse=True, return_counts=True)
    if len(ids) < 2 or len(ids) == n:
        return 0.0
    members = np.zeros((n, len(ids)))
    members[np.arange(n), inverse] = 1.0
    totals = distances @ members  # summed distance from each response to each cluster
    own = inverse
    sizes = counts[own]
    a = np.where(sizes > 1, totals[np.arange(n), own] / np.maximum(sizes - 1, 1), 0.0)
    means = totals / counts[None, :]
    means[np.arange(n), own] = np.inf
    b = means.min(axis=1)
    scores = np.where(sizes > 1, (b - a) / np.maximum(np.maximum(a, b), 1e-12), 0.0)
    return float(scores.mean())


def same_grouping(first: np.ndarray, second: np.ndarray) -> bool:
    """Whether two label arrays put the responses in the same groups, whatever the numbers."""
    pairs = np.unique(np.stack([first, second]), axis=1)
    return len(pairs[0]) == len(np.unique(pairs[0])) == len(np.unique(pairs[1]))


@dataclass(frozen=True)
class ThresholdChoice:
    value: float
    mode: str
    """``auto`` or ``fixed``."""
    prior: float | None = None
    prior_source: str | None = None
    """``registry`` for a calibrated threshold, ``quantile`` for the fallback."""
    silhouette: float | None = None
    candidates: tuple[float, float] | None = None
    """Lowest and highest threshold tried."""
    stable: tuple[float, float] | None = None
    """Lowest and highest threshold tried that give the chosen groups."""
    floor: float | None = None
    """No threshold is lower: below it two proposals are no closer than unrelated sentences."""

    def settings(self) -> dict[str, object]:
        out: dict[str, object] = {"mode": self.mode, "value": round(self.value, 4)}
        out["floor"] = self.floor
        if self.mode == "auto":
            out["prior"] = round(self.prior, 4) if self.prior is not None else None
            out["prior_source"] = self.prior_source
            out["silhouette"] = round(self.silhouette, 4) if self.silhouette is not None else None
            if self.candidates:
                out["searched"] = [round(c, 4) for c in self.candidates]
            if self.stable:
                out["stable"] = [round(c, 4) for c in self.stable]
        return out


def choose_threshold(
    sims: np.ndarray, tree: np.ndarray, calibrated: float | None, floor: float | None = None
) -> ThresholdChoice:
    """The automatic threshold, as the module docstring describes it."""
    n = len(sims)
    if calibrated is not None:
        prior, source = calibrated, "registry"
    else:
        upper = sims[np.triu_indices(n, k=1)] if n > 1 else np.array([1.0])
        prior, source = float(np.quantile(upper, FALLBACK_QUANTILE)), "quantile"
    top = round(1 / STEP) - 1  # thresholds stay strictly between -1 and 1
    lowest = -top if floor is None else min(max(math.ceil(floor / STEP - 1e-9), -top), top)
    start = min(max(round(prior / STEP), lowest), top)
    steps = [k for k in range(start - WINDOW, start + WINDOW + 1) if lowest <= k <= top]
    candidates = [round(k * STEP, 6) for k in steps]
    labels = [cut(tree, value) for value in candidates]
    ranges: list[list[int]] = []
    for index in range(len(candidates)):
        if ranges and same_grouping(labels[ranges[-1][-1]], labels[index]):
            ranges[-1].append(index)
        else:
            ranges.append([index])
    distances = distance_matrix(sims)
    scores = [silhouette(distances, labels[run[0]]) for run in ranges]
    home = next(r for r, run in enumerate(ranges) if steps.index(start) in run)
    kept = home
    for r in sorted(range(len(ranges)), key=lambda r: (scores[r], r), reverse=True):
        if r == home:
            break
        if scores[r] > scores[home] + (STRICTER_MARGIN if r > home else LOOSER_MARGIN):
            kept = r
            break
    run = ranges[kept]
    return ThresholdChoice(
        value=candidates[run[len(run) // 2]],
        mode="auto",
        prior=prior,
        prior_source=source,
        silhouette=float(scores[kept]),
        candidates=(candidates[0], candidates[-1]),
        stable=(candidates[run[0]], candidates[run[-1]]),
        floor=floor,
    )


@dataclass(frozen=True)
class Grouping:
    labels: np.ndarray
    """One cluster label per response; labels that occur once are unique voices."""
    sims: np.ndarray
    threshold: ThresholdChoice
    stricter: np.ndarray
    """Labels one step above the threshold, to see which groups would split."""
    looser: np.ndarray
    """Labels one step below the threshold, to see which groups would take in more proposals."""

    def borderline(self, rows: Sequence[int]) -> dict[str, bool]:
        """Whether the group of ``rows`` would split, or join other proposals, one step away."""
        split = len({int(self.stricter[row]) for row in rows}) > 1
        join = int(np.count_nonzero(self.looser == self.looser[rows[0]])) > len(rows)
        return {"split": split, "join": join}


def with_copies_together(sims: np.ndarray, copies: Sequence[Sequence[int]]) -> np.ndarray:
    """``sims`` with every two rows of one set of ``copies`` at similarity 1.

    Average linkage then joins copies before anything else, at distance 0, so
    they share a group at every threshold."""
    joined = sims.copy()
    for rows in copies:
        index = np.asarray(rows, dtype=int)
        joined[np.ix_(index, index)] = 1.0
    return joined


def group(
    vectors: np.ndarray,
    threshold: float | str,
    calibrated: float | None,
    *,
    floor: float | None = None,
    copies: Sequence[Sequence[int]] = (),
) -> Grouping:
    """Cluster unit ``vectors`` at a fixed similarity ``threshold`` or ``"auto"``.

    No threshold is lower than ``floor``, and the rows of each set of
    ``copies`` always end up in one group."""
    n = len(vectors)
    sims = similarity_matrix(vectors)
    if n < 2:
        choice = ThresholdChoice(
            value=float(threshold) if threshold != "auto" else (calibrated or 1.0),
            mode="auto" if threshold == "auto" else "fixed",
            floor=floor,
        )
        alone = np.arange(1, n + 1)
        return Grouping(alone, sims, choice, alone, alone)
    joined = with_copies_together(sims, copies) if copies else sims
    tree = _linkage(distance_matrix(joined))
    if threshold == "auto":
        choice = choose_threshold(joined, tree, calibrated, floor)
    else:
        value = float(threshold)
        if not -1.0 <= value <= 1.0:
            raise ValueError("a fixed threshold is a cosine similarity between -1 and 1")
        choice = ThresholdChoice(
            value=value if floor is None else max(value, floor), mode="fixed", floor=floor
        )
    return Grouping(
        cut(tree, choice.value),
        sims,
        choice,
        cut(tree, min(choice.value + STEP, 1.0)),
        cut(tree, max(choice.value - STEP, -1.0)),
    )
