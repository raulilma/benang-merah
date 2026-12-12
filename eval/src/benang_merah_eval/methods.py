"""Grouping methods: the engine's grouping next to HDBSCAN and k-means, on the same vectors.

The engine groups proposals by average linkage on cosine distance, cut at a
similarity threshold that it finds in the data (``benang_merah.grouping``).
HDBSCAN, the density clustering behind BERTopic, also leaves what fits no
group on its own, much as the engine keeps unique voices; k-means is the
simplest reference. This step runs all three on exactly the vectors the
engine groups on: the model's vectors, centred by language.

Data:

* ``nusax``: the five disjoint samples of 80 test sentences of experiment c,
  in the six focus languages (480 texts each, every text a proposal of its
  own, centred over the sample), scored against the sentence ids;
* ``synthetic``: the proposals of the synthetic Wikithon that the engine
  groups, with the vectors recorded as its pipeline hands them to its
  grouping step, scored against the intended ideas of those that are not
  noise. The noise it groups (duplicates, proposals in an unexpected field) is
  grouped by every method but not scored, as in the synthetic step.

Methods, and how their settings are chosen:

* ``engine``: ``auto``, as it ships, without the answers and never below the
  model's floor; fixed at the translation threshold of experiment b, chosen
  on the NusaX validation split; and the threshold from 0.00 to 0.99 with
  the best ARI on the set itself, below the floor too.
* ``hdbscan``: scikit-learn's HDBSCAN on the engine's cosine distance
  (precomputed), every point it labels noise a unique voice. The sweep
  crosses ``min_cluster_size`` and ``min_samples`` with both ways of
  selecting clusters, ``eom`` (the default) and ``leaf``. Settings:
  scikit-learn's defaults; the highest silhouette in the sweep, chosen on
  each set without the answers; the best ARI on the NusaX validation split;
  the best ARI on the set itself.
* ``kmeans``: scikit-learn's k-means on the unit vectors, with the k of the
  highest silhouette, chosen on each set without the answers, or the k with
  the best ARI on the set itself.

The best ARI on the set itself uses the answers the method is scored
against, so it is an upper bound for the method, not a way to run it. The
silhouette is the engine's own (cosine distance, unique voices counting 0),
the score the engine uses to choose between ranges of thresholds.

Measures: the ARI against the answers (for NusaX the mean of the five
samples, with the lowest and highest, as in experiment c), the number of
groups and of unique voices (proposals in no group), and stability. For
stability a random tenth of the proposals is left out, the method runs again
on the rest, choosing its settings again where it chooses them on the set,
and the ARI between that grouping and its grouping of the same proposals
with nobody left out is recorded; seeded, many times. The vectors stay as
they are, so only the grouping can move. The ARI against the answers in the
same runs shows how much a score depends on who happens to be in the set,
and, run by run, how often a method scores above the engine as it ships.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

import numpy as np
from benang_merah import pipeline
from benang_merah.embed import Embedder
from benang_merah.grouping import (
    distance_matrix,
    response_vectors,
    silhouette,
    similarity_matrix,
)
from benang_merah.responses import Response
from sklearn.cluster import HDBSCAN, KMeans  # type: ignore[import-untyped]

from benang_merah_eval import engine
from benang_merah_eval import synthetic as synthetic_step
from benang_merah_eval.grouping import partition
from benang_merah_eval.metrics import adjusted_rand_index, best_index
from benang_merah_eval.nusax import SETTINGS, Split
from benang_merah_eval.texts import item_vectors, items
from benang_merah_eval.threshold import GRID

SETTING = "focus"
"""The NusaX languages grouped, as in the headline of experiment c."""
MIN_CLUSTER_SIZES: tuple[int, ...] = (2, 3, 4, 5, 6, 8, 10)
"""HDBSCAN's smallest group. 2 is the engine's, 5 scikit-learn's default and
10 BERTopic's (``min_topic_size``)."""
MIN_SAMPLES: tuple[int, ...] = (1, 2, 3, 4, 5, 6, 8, 10)
"""How many neighbours, the point itself included, make a point dense. 1 is
single linkage, and higher values leave more points as noise."""
SELECTIONS: tuple[str, ...] = ("eom", "leaf")
"""``eom`` keeps the most persistent clusters (the default, and BERTopic's);
``leaf`` the smallest ones at the bottom of the tree."""
LEAVE_OUT = 0.1
"""Share of the proposals left out in each stability run."""
RUNS = {"nusax": 20, "synthetic": 100}
"""Stability runs per NusaX sample (100 in all) and on the synthetic Wikithon."""
KMEANS_STARTS = 10
"""k-means keeps the best of this many k-means++ starts for every k."""
COARSE = 24
"""Values of k tried first, spread evenly on a log scale from 2 to n - 1."""


@dataclass(frozen=True)
class Setting:
    """One HDBSCAN setting. ``min_samples`` counts the point itself, as scikit-learn does."""

    min_cluster_size: int
    min_samples: int
    selection: str = "eom"

    def labels(self, distances: np.ndarray) -> np.ndarray:
        """Labels on a precomputed distance matrix; every noise point a unique voice."""
        if len(distances) <= max(self.min_cluster_size, self.min_samples):
            return np.arange(len(distances))
        model = HDBSCAN(
            min_cluster_size=self.min_cluster_size,
            min_samples=self.min_samples,
            metric="precomputed",
            cluster_selection_method=self.selection,
            copy=True,
        )
        return unique_voices(model.fit_predict(distances))

    def describe(self) -> dict[str, Any]:
        return {
            "min_cluster_size": self.min_cluster_size,
            "min_samples": self.min_samples,
            "selection": self.selection,
        }


DEFAULTS = Setting(5, 5, "eom")
"""scikit-learn's defaults: ``min_samples`` None means ``min_cluster_size``."""
SWEEP: tuple[Setting, ...] = tuple(
    Setting(size, samples, selection)
    for selection in SELECTIONS
    for size in MIN_CLUSTER_SIZES
    for samples in MIN_SAMPLES
)
"""Every setting tried. On a tie the earlier one wins: ``eom`` first, then the
smaller ``min_cluster_size``, then the smaller ``min_samples``."""


def unique_voices(labels: np.ndarray) -> np.ndarray:
    """Labels with each noise point (-1) given a label of its own: a unique voice."""
    found = np.asarray(labels, dtype=np.int64).copy()
    noise = np.flatnonzero(found < 0)
    found[noise] = found.max(initial=-1) + 1 + np.arange(len(noise))
    return found


def counts(labels: np.ndarray) -> dict[str, int]:
    """Groups (labels used more than once) and unique voices (labels used once)."""
    _, sizes = np.unique(labels, return_counts=True)
    return {"groups": int(np.sum(sizes > 1)), "unique": int(np.sum(sizes == 1))}


def distances_of(vectors: np.ndarray) -> np.ndarray:
    """The engine's cosine distance between unit vectors."""
    return distance_matrix(similarity_matrix(vectors))


@dataclass(frozen=True)
class Proposals:
    """Unit vectors of one set of proposals, and the answer of each one that is scored."""

    vectors: np.ndarray
    answers: tuple[str | None, ...]
    """The sentence id or intended idea; None for a proposal that is not scored."""

    def __post_init__(self) -> None:
        if len(self.vectors) != len(self.answers):
            raise ValueError("one answer (or None) per vector is needed")

    def ari(self, labels: np.ndarray) -> float:
        """ARI against the answers, over the scored proposals."""
        scored = [row for row, answer in enumerate(self.answers) if answer is not None]
        truth = [self.answers[row] for row in scored]
        return adjusted_rand_index(truth, [int(labels[row]) for row in scored])

    def subset(self, rows: np.ndarray) -> Proposals:
        return Proposals(self.vectors[rows], tuple(self.answers[int(row)] for row in rows))


Method = Callable[[np.ndarray, np.ndarray], tuple[np.ndarray, dict[str, Any]]]
"""Unit vectors and their distances in; labels and the settings it used out."""


def engine_auto(floor: float | None) -> Method:
    """The engine as it ships: ``auto``, starting from the data, never below ``floor``."""

    def run(vectors: np.ndarray, distances: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
        labels, used = engine.cluster(vectors, "auto", floor=floor)
        return labels, {"threshold": used}

    return run


def engine_at(threshold: float) -> Method:
    """The engine at a fixed threshold."""

    def run(vectors: np.ndarray, distances: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
        labels, used = engine.cluster(vectors, threshold)
        return labels, {"threshold": used}

    return run


def hdbscan_with(setting: Setting) -> Method:
    def run(vectors: np.ndarray, distances: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
        return setting.labels(distances), setting.describe()

    return run


def hdbscan_by_silhouette(
    vectors: np.ndarray, distances: np.ndarray
) -> tuple[np.ndarray, dict[str, Any]]:
    """HDBSCAN with the setting of the sweep whose grouping has the highest silhouette."""
    found = [setting.labels(distances) for setting in SWEEP]
    scores = [silhouette(distances, labels) for labels in found]
    best = int(np.argmax(scores))
    return found[best], {**SWEEP[best].describe(), "silhouette": scores[best]}


def kmeans_labels(vectors: np.ndarray, k: int, seed: int) -> np.ndarray:
    """k-means on the unit vectors; a group of one is a unique voice."""
    if k >= len(vectors):
        return np.arange(len(vectors))
    model = KMeans(n_clusters=k, n_init=KMEANS_STARTS, random_state=seed)
    return np.asarray(model.fit_predict(vectors.astype(np.float64)), dtype=np.int64)


def best_k(score: Callable[[int], float], count: int) -> int:
    """The k from 2 to ``count - 1`` with the highest score, the smaller on a tie.

    :data:`COARSE` values spread on a log scale come first, then every k
    between the two neighbours of the best of them.
    """
    if count < 3:
        return 1
    tried: dict[int, float] = {}

    def best() -> int:
        return max(tried, key=lambda k: (tried[k], -k))

    grid = sorted({int(k) for k in np.round(np.geomspace(2, count - 1, COARSE))})
    for k in grid:
        tried[k] = score(k)
    at = grid.index(best())
    for k in range(grid[max(at - 1, 0)], grid[min(at + 1, len(grid) - 1)] + 1):
        if k not in tried:
            tried[k] = score(k)
    return best()


def kmeans_by_silhouette(seed: int) -> Method:
    """k-means with the k whose grouping has the highest silhouette."""

    def run(vectors: np.ndarray, distances: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
        found: dict[int, np.ndarray] = {}

        def score(k: int) -> float:
            found[k] = kmeans_labels(vectors, k, seed)
            return silhouette(distances, found[k])

        k = best_k(score, len(vectors))
        labels = found[k] if k in found else kmeans_labels(vectors, k, seed)
        return labels, {"k": k, "silhouette": silhouette(distances, labels)}

    return run


def kmeans_with(k: int, seed: int) -> Method:
    def run(vectors: np.ndarray, distances: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
        return kmeans_labels(vectors, k, seed), {"k": k}

    return run


def _mean_ari(sets: Sequence[Proposals], labels: Callable[[int], np.ndarray]) -> float:
    return float(np.mean([found.ari(labels(index)) for index, found in enumerate(sets)]))


def engine_sweep(sets: Sequence[Proposals]) -> dict[str, Any]:
    """The engine at every threshold of experiment b's grid, averaged over the sets."""
    runs = [[engine.cluster(found.vectors, float(t))[0] for found in sets] for t in GRID]
    ari = [float(np.mean([s.ari(lab) for s, lab in zip(sets, row, strict=True)])) for row in runs]
    return {
        "threshold": [float(t) for t in GRID],
        "ari": ari,
        "groups": [float(np.mean([counts(lab)["groups"] for lab in row])) for row in runs],
        "unique": [float(np.mean([counts(lab)["unique"] for lab in row])) for row in runs],
        # On a tie the stricter threshold, as for the translation threshold.
        "best": float(GRID[best_index(ari)]),
    }


def hdbscan_sweep(sets: Sequence[Proposals]) -> dict[str, Any]:
    """Every HDBSCAN setting, averaged over the sets, and the one with the best ARI."""
    distances = [distances_of(found.vectors) for found in sets]
    rows = []
    for setting in SWEEP:
        found = [setting.labels(d) for d in distances]
        ari = [s.ari(labels) for s, labels in zip(sets, found, strict=True)]
        rows.append(
            {
                **setting.describe(),
                "ari": float(np.mean(ari)),
                "ari_min": float(np.min(ari)),
                "ari_max": float(np.max(ari)),
                "groups": float(np.mean([counts(labels)["groups"] for labels in found])),
                "unique": float(np.mean([counts(labels)["unique"] for labels in found])),
                "silhouette": float(
                    np.mean([silhouette(d, lab) for d, lab in zip(distances, found, strict=True)])
                ),
            }
        )
    best = int(np.argmax([row["ari"] for row in rows]))
    return {"settings": rows, "best": SWEEP[best].describe()}


def kmeans_sweep(sets: Sequence[Proposals], seed: int) -> dict[str, Any]:
    """The k with the best mean ARI, searched as k is searched by silhouette."""
    tried: dict[int, float] = {}

    def score(k: int) -> float:
        tried[k] = _mean_ari(sets, lambda index: kmeans_labels(sets[index].vectors, k, seed))
        return tried[k]

    best = best_k(score, min(len(found.vectors) for found in sets))
    ks = sorted(tried)
    return {"k": ks, "ari": [tried[k] for k in ks], "best": best}


def setting_of(described: Mapping[str, Any]) -> Setting:
    return Setting(
        int(described["min_cluster_size"]),
        int(described["min_samples"]),
        str(described["selection"]),
    )


def methods_for(
    translation_threshold: float,
    validation: Setting,
    sweeps: Mapping[str, Any],
    seed: int,
    floor: float | None,
) -> dict[str, tuple[str, str, Method]]:
    """Every method compared on one data set: its family, how it was chosen, and the method."""
    return {
        "engine": ("engine", "as shipped", engine_auto(floor)),
        "engine_translation_threshold": (
            "engine",
            "validation",
            engine_at(translation_threshold),
        ),
        "engine_best": ("engine", "answers", engine_at(sweeps["engine"]["best"])),
        "hdbscan_defaults": ("hdbscan", "defaults", hdbscan_with(DEFAULTS)),
        "hdbscan_silhouette": ("hdbscan", "silhouette", hdbscan_by_silhouette),
        "hdbscan_validation": ("hdbscan", "validation", hdbscan_with(validation)),
        "hdbscan_best": (
            "hdbscan",
            "answers",
            hdbscan_with(setting_of(sweeps["hdbscan"]["best"])),
        ),
        "kmeans_silhouette": ("kmeans", "silhouette", kmeans_by_silhouette(seed)),
        "kmeans_best": ("kmeans", "answers", kmeans_with(sweeps["kmeans"]["best"], seed)),
    }


def left_out_rows(count: int, runs: int, rng: np.random.Generator) -> list[np.ndarray]:
    """The rows kept in each stability run: all but a random tenth, in order."""
    keep = count - round(LEAVE_OUT * count)
    return [np.sort(rng.choice(count, size=keep, replace=False)) for _ in range(runs)]


def _spread(values: Sequence[float], low: float, high: float) -> list[float]:
    return [float(v) for v in np.quantile(np.asarray(values, dtype=np.float64), [low, high])]


def compare(
    methods: Mapping[str, tuple[str, str, Method]],
    sets: Sequence[Proposals],
    runs: int,
    seed: int,
) -> dict[str, Any]:
    """Run every method on every set, then again in the stability runs, the same for all."""
    full: dict[str, list[np.ndarray]] = {name: [] for name in methods}
    found: dict[str, list[dict[str, Any]]] = {name: [] for name in methods}
    for proposals in sets:
        distances = distances_of(proposals.vectors)
        for name, (_, _, method) in methods.items():
            labels, used = method(proposals.vectors, distances)
            full[name].append(labels)
            found[name].append({**used, "ari": proposals.ari(labels), **counts(labels)})
    rng = np.random.default_rng(seed)
    stability: dict[str, list[float]] = {name: [] for name in methods}
    scores: dict[str, list[float]] = {name: [] for name in methods}
    for index, proposals in enumerate(sets):
        for rows in left_out_rows(len(proposals.vectors), runs, rng):
            kept = proposals.subset(rows)
            distances = distances_of(kept.vectors)
            for name, (_, _, method) in methods.items():
                labels, _ = method(kept.vectors, distances)
                before = [int(label) for label in full[name][index][rows]]
                stability[name].append(adjusted_rand_index(before, [int(x) for x in labels]))
                scores[name].append(kept.ari(labels))
    reference = np.asarray(scores["engine"])
    out: dict[str, Any] = {}
    for name, (family, chosen, _) in methods.items():
        ari = [run["ari"] for run in found[name]]
        mine = np.asarray(scores[name])
        out[name] = {
            "method": family,
            "chosen": chosen,
            "ari": float(np.mean(ari)),
            "ari_min": float(np.min(ari)),
            "ari_max": float(np.max(ari)),
            "groups": float(np.mean([run["groups"] for run in found[name]])),
            "unique": float(np.mean([run["unique"] for run in found[name]])),
            "runs": found[name],
            "left_out": {
                "stability": float(np.mean(stability[name])),
                "stability_p05": float(np.quantile(stability[name], 0.05)),
                "ari": float(np.mean(scores[name])),
                "ari_middle_95": _spread(scores[name], 0.025, 0.975),
                "above_engine": float(np.mean(mine > reference + 1e-12)),
                "below_engine": float(np.mean(mine < reference - 1e-12)),
            },
        }
    return out


def evaluate(
    sets: Sequence[Proposals],
    translation_threshold: float,
    validation: Setting,
    runs: int,
    seed: int,
    *,
    floor: float | None,
) -> dict[str, Any]:
    """The sweeps with the answers, then every method with its stability runs.

    ``floor`` is the engine's floor for these vectors, which only the engine as
    it ships keeps to.
    """
    sweeps = {
        "engine": engine_sweep(sets),
        "hdbscan": hdbscan_sweep(sets),
        "kmeans": kmeans_sweep(sets, seed),
    }
    methods = methods_for(translation_threshold, validation, sweeps, seed, floor)
    return {
        "methods": compare(methods, sets, runs, seed),
        "sweeps": sweeps,
    }


def nusax_sets(
    embedder: Embedder, split: Split, positions: Sequence[Sequence[int]]
) -> list[Proposals]:
    """Each sample of sentences in the focus languages, centred over the sample."""
    found = []
    for chosen_positions in positions:
        chosen = items(split, chosen_positions, SETTINGS[SETTING])
        vectors = item_vectors(embedder, chosen, "centred")
        found.append(Proposals(vectors, tuple(item.sentence for item in chosen)))
    return found


def validation_setting(embedder: Embedder, valid: Split) -> dict[str, Any]:
    """The HDBSCAN setting with the best ARI on the validation split, as experiment b
    chooses the translation threshold: focus languages, centred, every sentence."""
    found = nusax_sets(embedder, valid, [range(len(valid))])
    sweep = hdbscan_sweep(found)
    return {
        "texts": len(found[0].vectors),
        "setting": sweep["best"],
        "ari": [row["ari"] for row in sweep["settings"]],
    }


@contextmanager
def recorded_vectors() -> Iterator[dict[str, Any]]:
    """Record the proposals and vectors the engine's pipeline hands to its grouping step."""
    recorded: dict[str, Any] = {}

    def recording(pool: Sequence[Response], *args: Any, **kwargs: Any) -> np.ndarray:
        vectors: np.ndarray = response_vectors(pool, *args, **kwargs)
        recorded["ids"] = [response.id for response in pool]
        recorded["vectors"] = vectors
        return vectors

    # build_document calls the name it imported from benang_merah.grouping.
    pipeline.response_vectors = recording  # type: ignore[attr-defined, assignment]
    try:
        yield recorded
    finally:
        pipeline.response_vectors = response_vectors  # type: ignore[attr-defined]


def synthetic_set(embedder: Embedder) -> tuple[Proposals, dict[str, Any]]:
    """The synthetic proposals the engine groups, with the vectors it groups them on.

    The engine's own grouping of the document must be what ``engine_auto``
    gives on the recorded vectors, at the floor the document records;
    anything else means they are not the vectors it grouped on.
    """
    responses, wikithon, ideas = synthetic_step.load()
    with recorded_vectors() as recorded:
        document = engine.clusters_document(responses, wikithon, embedder)
    ids: list[str] = recorded["ids"]
    vectors: np.ndarray = recorded["vectors"]
    noise = synthetic_step.NOISE_PREFIX
    answers = tuple(None if ideas[rid].startswith(noise) else ideas[rid] for rid in ids)
    floor = document["generator"]["settings"]["threshold"]["floor"]
    labels, _ = engine_auto(floor)(vectors, distances_of(vectors))
    mates = {rid: int(label) for rid, label in zip(ids, labels, strict=True)}
    shipped = {frozenset(member for member in group["members"]) for group in document["groups"]}
    again = {
        frozenset(rid for rid in ids if mates[rid] == label)
        for label, size in zip(*np.unique(labels, return_counts=True), strict=True)
        if size > 1
    }
    if shipped != again:
        raise RuntimeError("the recorded vectors do not give the engine's own groups")
    texted = sum(1 for response in responses if not response.is_empty)
    about = {
        "responses": len(responses),
        "grouped_by_the_engine": len(ids),
        "left_out": texted - len(ids),
        "scored": sum(1 for answer in answers if answer is not None),
        "ideas": len({answer for answer in answers if answer is not None}),
        "floor": floor,
    }
    return Proposals(vectors, answers), about


def run(
    embedder: Embedder,
    test: Split,
    valid: Split,
    loaded: Embedder,
    translation_threshold: float,
    seed: int,
) -> dict[str, Any]:
    """Every method on the NusaX samples and on the synthetic Wikithon.

    ``embedder`` serves the cached NusaX vectors; ``loaded`` runs the engine's
    pipeline on the synthetic Wikithon, as the synthetic step does.
    """
    validation = validation_setting(embedder, valid)
    setting = setting_of(validation["setting"])
    samples = partition(len(test), seed)
    nusax = nusax_sets(embedder, test, samples)
    floor = engine.group_floor(embedder, "centred")
    proposals, about = synthetic_set(loaded)
    return {
        "sweep": {
            "min_cluster_size": list(MIN_CLUSTER_SIZES),
            "min_samples": list(MIN_SAMPLES),
            "selection": list(SELECTIONS),
            "defaults": DEFAULTS.describe(),
        },
        "translation_threshold": translation_threshold,
        "validation": validation,
        "leave_out": {"share": LEAVE_OUT, "runs": dict(RUNS)},
        "kmeans": {"starts": KMEANS_STARTS, "coarse": COARSE},
        "nusax": {
            "setting": SETTING,
            "languages": list(SETTINGS[SETTING]),
            "samples": [len(positions) for positions in samples],
            "texts": [len(found.vectors) for found in nusax],
            "floor": floor,
            **evaluate(nusax, translation_threshold, setting, RUNS["nusax"], seed, floor=floor),
        },
        "synthetic": {
            **about,
            **evaluate(
                [proposals],
                translation_threshold,
                setting,
                RUNS["synthetic"],
                seed,
                floor=about["floor"],
            ),
        },
    }
