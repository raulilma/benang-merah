"""Choosing the grouping rule by criteria fixed before any run (issue #136).

The floor of #126 stopped unrelated proposals from forming groups, and made
the engine much more careful on the synthetic Wikithon. This step runs every
candidate rule for drawing the groups on the vectors the engine groups on
(the model's vectors, centred by language from 20 proposals up, as the
engine ships), against the criteria of the issue, written there before any
run:

1. No invented groups. On every no-structure input (the 40 unrelated
   proposals and shuffled versions of them), no group larger than 2, and at
   most 10% of the proposals in pairs.
2. Copies stay together. Every set of identical proposals forms one group.
3. Translations still group. The NusaX grouping score does not fall below
   what the engine ships now.
4. Then, the synthetic Wikithon. Among the rules that meet 1 to 3, prefer the
   higher pair F1 (precision and recall reported separately). A difference
   inside the bootstrap interval counts as a tie, and a tie goes to the
   simpler rule and to the one already shipped.

How each criterion is read here, fixed with the code before its first run:

* No-structure inputs: ``data/synthetic/responses.unrelated.jsonl``, 40
  invented sentences each on a topic of its own; :data:`SHUFFLES` versions
  with the words of all 40 shuffled across them, each keeping its number of
  words; and :data:`SHUFFLES` versions with the 40 in a shuffled order. Each
  runs through the engine's whole pipeline. A proposal is in a pair when its
  group has two members; the share is of the 40.
* Copies: :data:`COPY_COUNTS` copies of one invented proposal, run through
  the pipeline, and the sets of near copies the engine flags in the synthetic
  Wikithon. A set stays together when all its members share one group.
* NusaX: the mean ARI over the five test samples of experiment c (focus
  languages, centred) may not be lower than the shipped rule's, computed by
  the same code in the same run.
* The interval: a percentile bootstrap over the scored synthetic proposals,
  :data:`~benang_merah_eval.metrics.RESAMPLES` resamples drawn once with the
  evaluation's seed and shared by every rule. Each rule's groups stay as it
  drew them on the whole set, and a pair of two draws of one proposal is not
  counted. A candidate beats the shipped rule only when the 95% interval of
  its pair F1 minus the shipped rule's, on the same resamples, lies wholly
  above zero; anything else is a tie.
* The engine changes only for a candidate that meets 1 to 3 and beats the
  shipped rule so (the issue's reporting rule).

Candidates, simplest first (:data:`CANDIDATES`); every one keeps copies of a
proposal in one group, as the engine does since #126:

* ``floor``: the engine as it ships. Its threshold search starts from the
  data and never goes below the model's floor, the 99th percentile of the
  similarity of different NusaX sentences in different languages
  (validation split, focus languages), measured on centred and on raw
  vectors.
* ``floor_p95`` and the like: the same search, with the floor at another
  percentile of the same pairs (:data:`PERCENTILES`).
* ``floor_check``: the floor as shipped, and no groups at all, copies apart,
  when the proposals look no more alike than chance (:func:`chance`).
* ``no_floor_check``: the search as before #126, with no floor, and the same
  check.
* ``null``: a floor built inside each set of proposals, as #119 suggests:
  their words shuffled across them, within each language, :data:`NULL_DRAWS`
  times, embedded and centred as the engine does, and the
  :data:`NULL_PERCENTILE` th percentile of the similarity of the shuffled
  proposals' pairs, rounded to 0.01.
* ``hdbscan``: HDBSCAN with the setting the methods step chose on the NusaX
  validation split, (3, 1, eom), on the engine's cosine distance with copies
  at distance 0. Noise is a unique voice, and copies left apart join the
  group of the first of them that has one, or form a group of their own.

``no_floor``, the search as before #126 without any check, runs as a
reference and is not a candidate.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np
from benang_merah import pipeline
from benang_merah.embed import Embedder
from benang_merah.grouping import (
    Grouping,
    distance_matrix,
    group,
    response_vectors,
    similarity_matrix,
    with_copies_together,
)
from benang_merah.responses import Response

from benang_merah_eval import engine
from benang_merah_eval import synthetic as synthetic_step
from benang_merah_eval.grouping import partition, score
from benang_merah_eval.methods import Setting
from benang_merah_eval.metrics import CONFIDENCE, RESAMPLES, bootstrap_counts
from benang_merah_eval.nusax import SETTINGS, Split
from benang_merah_eval.paths import SYNTHETIC_DIR
from benang_merah_eval.texts import VARIANTS, by_language, item_vectors, items
from benang_merah_eval.threshold import GRID, pair_similarities

SETTING = "focus"
"""The NusaX languages grouped, as in the headline of experiment c."""
MAX_GROUP = 2
"""Criterion 1: no group larger than this on a no-structure input."""
MAX_PAIRED_SHARE = 0.10
"""Criterion 1: at most this share of the proposals in pairs."""
SHUFFLES = 10
"""Versions of the unrelated proposals with their words shuffled across them,
and as many with the proposals in a shuffled order."""
SUBSETS = (10, 19)
"""The first proposals of the unrelated set, too few to centre: reported, not
part of criterion 1."""
COPY_COUNTS = (2, 10, 30)
"""Copies of one proposal, for criterion 2. 30 are enough to centre, which
turns every copy into a zero vector."""
COPY_TEXT = "Sekolah perlu ruang BK yang nyaman dan guru yang mau mendengarkan tanpa menghakimi."
"""An invented proposal, copied for criterion 2."""
PERCENTILES: dict[str, float] = {
    "floor_p95": 95.0,
    "floor_p97_5": 97.5,
    "floor_p99_5": 99.5,
    "floor_p99_9": 99.9,
}
"""Other percentiles of the pairs the shipped floor comes from (the 99th)."""
SHIPPED_PERCENTILE = 99.0
CPU_TOLERANCE = 0.01
"""How far the percentile measured here may lie from the registry's floor. The
floors were measured on one Mac; on another CPU the 8-bit models round a little
differently, and the percentile can land on the other side of a hundredth."""
NULL_DRAWS = 5
"""Shuffles of a set's words pooled into its null."""
NULL_PERCENTILE = 99.0
"""The null floor is this percentile of the shuffled proposals' pairs, as the
shipped floor is of different NusaX sentences."""
ALPHA = 0.05
"""The check finds structure only when chance would give as many pairs at or
above the floor with a probability below this."""
HDBSCAN_SETTING = Setting(3, 1, "eom")
"""The HDBSCAN setting the methods step chose on the NusaX validation split."""
UNRELATED = SYNTHETIC_DIR / "responses.unrelated.jsonl"

SHIPPED = "floor"
CANDIDATES: tuple[str, ...] = (
    SHIPPED,
    *PERCENTILES,
    "floor_check",
    "no_floor_check",
    "null",
    "hdbscan",
)
"""Every candidate, simplest first: a tie goes to the one earlier here."""
REFERENCE = "no_floor"
RULES: tuple[str, ...] = (*CANDIDATES, REFERENCE)


@dataclass(frozen=True)
class Case:
    """One set of proposals, as the engine's grouping step sees it."""

    responses: tuple[Response, ...]
    """The proposals the engine groups, in order."""
    vectors: np.ndarray
    centred: bool
    copies: tuple[tuple[int, ...], ...]
    """Rows of the proposals that are copies of one another, one tuple per set."""
    options: Mapping[str, Any]
    """Keyword arguments of ``response_vectors``, to embed a null the same way."""

    @property
    def variant(self) -> str:
        return "centred" if self.centred else "raw"

    @property
    def langs(self) -> tuple[str, ...]:
        return tuple(response.original_lang or "" for response in self.responses)


@dataclass(frozen=True)
class Calibration:
    """What the rules take from different NusaX sentences, for one kind of vectors."""

    floors: Mapping[str, float]
    """The floor of each percentile rule, and of the shipped one."""
    same_language: float
    """Share of pairs of different sentences in one language at or above the shipped floor."""
    cross_language: float
    """The same, for pairs in two languages."""
    measured: float
    """The percentile the shipped floor rounds, as measured on this machine."""


@dataclass(frozen=True)
class Context:
    embedder: Embedder
    """The model itself, to embed shuffled words."""
    calibration: Mapping[str, Calibration]
    """By kind of vectors: centred and raw."""
    seed: int


Grouped = tuple[np.ndarray, dict[str, Any]]
Rule = Callable[[Case, Context], Grouped]


def shipped_floor(case: Case, context: Context) -> float:
    """The model's floor for the case's kind of vectors, from the registry."""
    spec = context.embedder.spec
    floor = spec.group_floor if case.centred else spec.raw_group_floor
    if floor is None:
        raise ValueError(f"{spec.name} has no floor for {case.variant} vectors")
    return floor


def searched(case: Case, floor: float | None) -> Grouped:
    """The engine's threshold search, never below ``floor``, copies together."""
    found = group(case.vectors, "auto", None, floor=floor, copies=case.copies)
    return np.asarray(found.labels), {"threshold": found.threshold.value, "floor": floor}


def copies_only(case: Case) -> np.ndarray:
    """Every proposal on its own, but copies of one proposal together."""
    return np.asarray(group(case.vectors, 1.0, None, copies=case.copies).labels)


def at_floor(name: str | None) -> Rule:
    """The search above the shipped floor, or above the floor of percentile rule ``name``."""

    def rule(case: Case, context: Context) -> Grouped:
        if name is None:
            return searched(case, shipped_floor(case, context))
        return searched(case, context.calibration[case.variant].floors[name])

    return rule


def poisson_tail(observed: int, expected: float) -> float:
    """The probability that a Poisson count with mean ``expected`` is at least ``observed``."""
    if observed <= 0:
        return 1.0
    if expected <= 0:
        return 0.0
    log_mean = math.log(expected)
    below = math.fsum(
        math.exp(k * log_mean - expected - math.lgamma(k + 1)) for k in range(observed)
    )
    return max(0.0, 1.0 - below)


def chance(case: Case, context: Context) -> dict[str, Any]:
    """Whether the proposals look no more alike than chance.

    Every pair of proposals that are not copies of each other counts with the
    share of different NusaX sentences that reach the shipped floor, in one
    language or in two; summed, that is how many pairs chance would bring to
    the floor. The proposals look unrelated unless more pairs reach it than a
    Poisson count with that mean reaches with a probability of :data:`ALPHA`.
    """
    floor = shipped_floor(case, context)
    rates = context.calibration[case.variant]
    n = len(case.vectors)
    left, right = np.triu_indices(n, k=1)
    owner = np.arange(n)
    for index, rows in enumerate(case.copies):
        owner[list(rows)] = n + index
    kept = owner[left] != owner[right]
    langs = np.asarray(case.langs)
    same = (langs[left] == langs[right])[kept]
    sims = similarity_matrix(case.vectors)[left, right][kept]
    observed = int(np.count_nonzero(sims >= floor - 1e-9))
    expected = float(np.where(same, rates.same_language, rates.cross_language).sum())
    p = poisson_tail(observed, expected)
    return {
        "pairs": int(np.count_nonzero(kept)),
        "at_or_above_floor": observed,
        "by_chance": expected,
        "p": p,
        "unrelated": p >= ALPHA,
    }


def checked(search: Rule) -> Rule:
    """``search``, unless the proposals look no more alike than chance: then copies only."""

    def rule(case: Case, context: Context) -> Grouped:
        found = chance(case, context)
        if found["unrelated"]:
            return copies_only(case), {"threshold": None, "check": found}
        labels, used = search(case, context)
        return labels, {**used, "check": found}

    return rule


def no_floor(case: Case, context: Context) -> Grouped:
    """The search as before #126: from the data, with no floor."""
    return searched(case, None)


def shuffled_words(responses: Sequence[Response], rng: np.random.Generator) -> list[Response]:
    """``responses`` with their words shuffled across them, language by language.

    Every text keeps its language and its number of words (split on white
    space), and every word its spelling; only which text holds it changes."""
    words: dict[str, list[str]] = {}
    for response in responses:
        for lang, value in response.texts.items():
            words.setdefault(lang, []).extend(value.split())
    pools = {lang: [found[i] for i in rng.permutation(len(found))] for lang, found in words.items()}
    taken = dict.fromkeys(pools, 0)
    out = []
    for response in responses:
        shuffled: dict[str, str] = {}
        for lang, value in response.texts.items():
            count = len(value.split())
            shuffled[lang] = " ".join(pools[lang][taken[lang] : taken[lang] + count])
            taken[lang] += count
        out.append(replace(response, text=shuffled))
    return out


def null_floor(case: Case, context: Context) -> tuple[float, dict[str, Any]]:
    """The floor of the ``null`` rule: how alike this set's words make proposals by chance."""
    rng = np.random.default_rng(context.seed)
    left, right = np.triu_indices(len(case.responses), k=1)
    found = []
    for _ in range(NULL_DRAWS):
        shuffled = shuffled_words(case.responses, rng)
        vectors = response_vectors(shuffled, context.embedder, **case.options)
        found.append(similarity_matrix(vectors)[left, right])
    pooled = np.concatenate(found)
    if not pooled.size:
        return 1.0, {"pairs": 0}
    value = float(np.percentile(pooled, NULL_PERCENTILE))
    return round(value, 2), {"pairs": int(pooled.size), "percentile": value}


def null(case: Case, context: Context) -> Grouped:
    floor, about = null_floor(case, context)
    labels, used = searched(case, floor)
    return labels, {**used, "null": about}


def with_copies(labels: np.ndarray, copies: Sequence[Sequence[int]]) -> np.ndarray:
    """``labels`` with each set of copies in one group: the group of the first copy in
    a group, or a group of their own when none is."""
    out = np.asarray(labels, dtype=np.int64).copy()
    sizes = Counter(out.tolist())
    fresh = int(out.max(initial=-1)) + 1
    for rows in copies:
        grouped = [row for row in rows if sizes[int(labels[row])] > 1]
        if grouped:
            target = int(labels[grouped[0]])
        else:
            target, fresh = fresh, fresh + 1
        out[list(rows)] = target
    return out


def hdbscan(case: Case, context: Context) -> Grouped:
    """HDBSCAN with a fixed setting on the engine's distance, copies together."""
    sims = similarity_matrix(case.vectors)
    if case.copies:
        sims = with_copies_together(sims, case.copies)
    labels = HDBSCAN_SETTING.labels(distance_matrix(sims))
    return with_copies(labels, case.copies), {"setting": HDBSCAN_SETTING.describe()}


def rules() -> dict[str, Rule]:
    """Every rule by name: the candidates, simplest first, then the reference."""
    found: dict[str, Rule] = {SHIPPED: at_floor(None)}
    found.update({name: at_floor(name) for name in PERCENTILES})
    found["floor_check"] = checked(at_floor(None))
    found["no_floor_check"] = checked(no_floor)
    found["null"] = null
    found["hdbscan"] = hdbscan
    found[REFERENCE] = no_floor
    assert tuple(found) == RULES
    return found


# What the rules take from NusaX.


def calibrate(embedder: Embedder, valid: Split, variant: str, shipped: float) -> Calibration:
    """Floors at every percentile, and how often different sentences reach the shipped floor,
    on the validation split, focus languages, as the shipped floor was measured."""
    langs = SETTINGS[SETTING]
    vectors = by_language(embedder, valid, langs, variant)
    sims, s_left, s_right, l_left, l_right = pair_similarities(vectors, langs)
    other = s_left != s_right
    cross = sims[other & (l_left != l_right)]
    same = sims[other & (l_left == l_right)]
    floors = {name: round(float(np.percentile(cross, q)), 2) for name, q in PERCENTILES.items()}
    measured = float(np.percentile(cross, SHIPPED_PERCENTILE))
    if abs(measured - shipped) > CPU_TOLERANCE:
        raise RuntimeError(f"the {variant} floor is {shipped}, but its pairs give {measured:.4f}")
    # The shipped rule keeps to the registry's floor, as the engine does.
    floors[SHIPPED] = shipped
    return Calibration(
        floors=floors,
        same_language=float(np.mean(same >= shipped - 1e-9)),
        cross_language=float(np.mean(cross >= shipped - 1e-9)),
        measured=measured,
    )


def describe_calibration(found: Calibration) -> dict[str, Any]:
    return {
        "floors": dict(found.floors),
        "measured_floor": found.measured,
        "same_language_at_or_above_floor": found.same_language,
        "cross_language_at_or_above_floor": found.cross_language,
    }


# The sets of proposals, as the engine's pipeline hands them to its grouping step.


@contextmanager
def recorded() -> Iterator[dict[str, Any]]:
    """Record what the engine's pipeline hands to its grouping step."""
    found: dict[str, Any] = {}

    def vectors(pool: Sequence[Response], embedder: Embedder, **options: Any) -> np.ndarray:
        out: np.ndarray = response_vectors(pool, embedder, **options)
        found.update(pool=tuple(pool), options=dict(options), vectors=out)
        return out

    def grouping(
        vectors: np.ndarray,
        threshold: float | str,
        calibrated: float | None,
        *,
        floor: float | None = None,
        copies: Sequence[Sequence[int]] = (),
    ) -> Grouping:
        found["copies"] = tuple(tuple(int(row) for row in rows) for rows in copies)
        return group(vectors, threshold, calibrated, floor=floor, copies=copies)

    # build_document calls the names it imported from benang_merah.grouping.
    pipeline.response_vectors = vectors  # type: ignore[attr-defined, assignment]
    pipeline.group = grouping  # type: ignore[attr-defined]
    try:
        yield found
    finally:
        pipeline.response_vectors = response_vectors  # type: ignore[attr-defined]
        pipeline.group = group  # type: ignore[attr-defined]


def pipeline_case(
    responses: Sequence[Response], wikithon: Mapping[str, Any], embedder: Embedder
) -> tuple[Case, dict[str, Any]]:
    """The case the engine's pipeline groups for ``responses``, and its own document."""
    with recorded() as found:
        document = engine.clusters_document(responses, wikithon, embedder)
    case = Case(
        responses=found["pool"],
        vectors=found["vectors"],
        centred=bool(found["options"]["centre"]),
        copies=found["copies"],
        options=found["options"],
    )
    return case, document


def same_groups(case: Case, labels: np.ndarray, document: Mapping[str, Any]) -> bool:
    """Whether ``labels`` give the groups of the engine's own document."""
    ids = [response.id for response in case.responses]
    mine: dict[int, set[str]] = {}
    for rid, label in zip(ids, labels, strict=True):
        mine.setdefault(int(label), set()).add(rid)
    drawn = {frozenset(members) for members in mine.values() if len(members) > 1}
    return drawn == {frozenset(found["members"]) for found in document["groups"]}


def unrelated(path: Path = UNRELATED) -> list[Response]:
    return engine.wikithon_responses(path)


def wikithon() -> dict[str, Any]:
    _, found, _ = synthetic_step.load()
    return found


def no_structure_inputs(seed: int) -> dict[str, tuple[str, list[Response]]]:
    """Every no-structure input by name, with its kind: the 40 unrelated proposals,
    their shuffled versions, and the first 10 and 19 of them."""
    base = unrelated()
    found: dict[str, tuple[str, list[Response]]] = {"unrelated": ("original", base)}
    for version in range(SHUFFLES):
        rng = np.random.default_rng([seed, version])
        found[f"words_{version}"] = ("words", shuffled_words(base, rng))
    for version in range(SHUFFLES):
        order = np.random.default_rng([seed, SHUFFLES + version]).permutation(len(base))
        found[f"order_{version}"] = (
            "order",
            [replace(base[int(row)], index=index) for index, row in enumerate(order)],
        )
    for size in SUBSETS:
        found[f"first_{size}"] = ("subset", base[:size])
    return found


def copy_inputs() -> dict[str, list[Response]]:
    """Copies of one invented proposal, :data:`COPY_COUNTS` of them each time."""
    first = unrelated()[0]
    return {
        f"copies_{count}": [
            Response(
                id=f"WikithonResponse:Sintetis_Salinan_{index:02}",
                wikithon=first.wikithon,
                text={"id": COPY_TEXT},
                index=index,
            )
            for index in range(count)
        ]
        for count in COPY_COUNTS
    }


def nusax_cases(
    embedder: Embedder, test: Split, seed: int, langs: Sequence[str] = SETTINGS[SETTING]
) -> list[tuple[Case, list[Any]]]:
    """The five test samples of experiment c in ``langs``, centred over each, with their items."""
    found = []
    for positions in partition(len(test), seed):
        chosen = items(test, positions, langs)
        responses = engine.responses([(item.key, item.lang, item.text) for item in chosen])
        case = Case(
            responses=tuple(responses),
            vectors=item_vectors(embedder, chosen, "centred"),
            centred=True,
            copies=(),
            options={"centre": True},
        )
        found.append((case, chosen))
    return found


# Scores.


def pair_scores(truth: Sequence[str], labels: np.ndarray, counts: np.ndarray) -> dict[str, Any]:
    """Pair precision, recall, F1 and ARI for each row of ``counts``.

    ``counts`` says how often each proposal is drawn in each resample (one row
    of ones is the set itself). A pair of two different proposals counts as
    often as their counts multiplied; a pair of two draws of one proposal does
    not count. With every count 1 these are the usual scores.
    """
    answers = np.asarray(truth)
    found = np.asarray(labels)
    same_truth = (answers[:, None] == answers[None, :]).astype(np.float64)
    same_group = (found[:, None] == found[None, :]).astype(np.float64)
    np.fill_diagonal(same_truth, 0.0)
    np.fill_diagonal(same_group, 0.0)
    weights = np.atleast_2d(counts).astype(np.float64)

    def pairs(matrix: np.ndarray) -> np.ndarray:
        return np.asarray(0.5 * np.sum((weights @ matrix) * weights, axis=1))

    shared, linked, hits = pairs(same_truth), pairs(same_group), pairs(same_truth * same_group)
    total = 0.5 * (weights.sum(axis=1) ** 2 - (weights**2).sum(axis=1))
    with np.errstate(divide="ignore", invalid="ignore"):
        precision = np.where(linked > 0, hits / linked, np.nan)
        recall = np.where(shared > 0, hits / shared, np.nan)
        f1 = np.where(shared + linked > 0, 2 * hits / (shared + linked), np.nan)
        expected = np.where(total > 0, shared * linked / total, 0.0)
        maximum = (shared + linked) / 2
        ari = np.where(maximum != expected, (hits - expected) / (maximum - expected), 1.0)
    return {"precision": precision, "recall": recall, "f1": f1, "ari": ari}


def interval(values: np.ndarray) -> list[float] | None:
    """The middle :data:`CONFIDENCE` of the resampled values that are defined, or None
    when none is (pair precision, when a rule puts no two scored proposals together)."""
    tail = (1.0 - CONFIDENCE) / 2.0
    kept = values[~np.isnan(values)]
    if not kept.size:
        return None
    return [float(v) for v in np.quantile(kept, [tail, 1.0 - tail])]


def defined(values: np.ndarray) -> float | None:
    """The score of the whole set, or None when it is not defined."""
    value = float(values[0])
    return None if math.isnan(value) else value


def canonical(labels: np.ndarray) -> list[int]:
    """Group labels numbered in order of first appearance, so one grouping always reads the same."""
    seen: dict[int, int] = {}
    return [seen.setdefault(int(label), len(seen)) for label in labels]


def sizes_of(labels: np.ndarray) -> dict[str, int]:
    """Groups, unique voices, the largest group and the proposals in pairs."""
    _, sizes = np.unique(labels, return_counts=True)
    return {
        "groups": int(np.sum(sizes > 1)),
        "unique": int(np.sum(sizes == 1)),
        "largest": int(sizes.max(initial=0)),
        "in_pairs": int(2 * np.sum(sizes == 2)),
    }


def mean_of(runs: Sequence[Mapping[str, Any]], key: str) -> float | None:
    """The mean of a score over the samples where it is defined."""
    values = [run[key] for run in runs if run[key] is not None]
    return float(np.mean(values)) if values else None


def run_nusax(
    all_rules: Mapping[str, Rule], cases: Sequence[tuple[Case, list[Any]]], context: Context
) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name, rule in all_rules.items():
        runs = []
        for case, chosen in cases:
            labels, used = rule(case, context)
            found = score(labels, chosen)
            runs.append(
                {
                    **used,
                    "ari": found["ari"],
                    "pair_precision": found["pair_precision"],
                    "cross_language_pair_recall": found["cross_language_pair_recall"],
                    **sizes_of(labels),
                }
            )
        ari = [run["ari"] for run in runs]
        out[name] = {
            "ari": float(np.mean(ari)),
            "ari_min": float(np.min(ari)),
            "ari_max": float(np.max(ari)),
            "pair_precision": mean_of(runs, "pair_precision"),
            "cross_language_pair_recall": mean_of(runs, "cross_language_pair_recall"),
            "runs": runs,
        }
    return out


def run_inputs(
    all_rules: Mapping[str, Rule],
    inputs: Mapping[str, tuple[str, Sequence[Response]]],
    embedder: Embedder,
    context: Context,
    wikithon_found: Mapping[str, Any],
) -> dict[str, Any]:
    """Every rule on each no-structure input, through the engine's pipeline."""
    out: dict[str, Any] = {}
    for name, (kind, responses) in inputs.items():
        case, document = pipeline_case(responses, wikithon_found, embedder)
        texted = sum(1 for response in responses if not response.is_empty)
        found: dict[str, Any] = {}
        for rule_name, rule in all_rules.items():
            labels, used = rule(case, context)
            if rule_name == SHIPPED and not same_groups(case, labels, document):
                raise RuntimeError(f"{name}: the shipped rule does not give the engine's groups")
            sizes = sizes_of(labels)
            found[rule_name] = {
                **used,
                **sizes,
                "share_in_pairs": sizes["in_pairs"] / texted,
            }
        out[name] = {
            "kind": kind,
            "proposals": texted,
            "centred": case.centred,
            "rules": found,
        }
    return out


def together(case: Case, labels: np.ndarray) -> list[bool]:
    """Whether each set of copies shares one group."""
    return [len({int(labels[row]) for row in rows}) == 1 for rows in case.copies]


def run_copies(
    all_rules: Mapping[str, Rule],
    inputs: Mapping[str, Sequence[Response]],
    embedder: Embedder,
    context: Context,
    wikithon_found: Mapping[str, Any],
    synthetic: Case,
) -> dict[str, Any]:
    """Every rule on copies of one proposal, and on the copies in the synthetic Wikithon."""
    cases = {
        name: pipeline_case(responses, wikithon_found, embedder)[0]
        for name, responses in inputs.items()
    }
    cases["synthetic"] = synthetic
    out: dict[str, Any] = {}
    for name, case in cases.items():
        if not case.copies:
            raise RuntimeError(f"{name}: the engine found no copies")
        found = {}
        for rule_name, rule in all_rules.items():
            labels, _ = rule(case, context)
            found[rule_name] = {"together": together(case, labels), **sizes_of(labels)}
        out[name] = {
            "proposals": len(case.responses),
            "centred": case.centred,
            "sets": [len(rows) for rows in case.copies],
            "rules": found,
        }
    return out


def synthetic_case(embedder: Embedder) -> tuple[Case, tuple[str | None, ...], dict[str, Any]]:
    """The synthetic Wikithon as the engine groups it, the intended idea of each scored
    proposal (None for noise), and what the engine's own document says."""
    responses, found_wikithon, ideas = synthetic_step.load()
    case, document = pipeline_case(responses, found_wikithon, embedder)
    noise = synthetic_step.NOISE_PREFIX
    answers = tuple(
        None if ideas[response.id].startswith(noise) else ideas[response.id]
        for response in case.responses
    )
    texted = sum(1 for response in responses if not response.is_empty)
    about = {
        "responses": len(responses),
        "grouped_by_the_engine": len(case.responses),
        "left_out": texted - len(case.responses),
        "ideas": len({answer for answer in answers if answer is not None}),
        "threshold": document["generator"]["settings"]["threshold"]["value"],
    }
    return case, answers, {**about, "document": document}


def run_synthetic(
    all_rules: Mapping[str, Rule],
    case: Case,
    answers: Sequence[str | None],
    document: Mapping[str, Any],
    context: Context,
) -> tuple[dict[str, Any], dict[str, np.ndarray]]:
    """Every rule on the synthetic Wikithon, with bootstrap intervals, and the sweep."""
    scored = [row for row, answer in enumerate(answers) if answer is not None]
    truth = [str(answers[row]) for row in scored]
    counts = bootstrap_counts(len(scored), RESAMPLES, context.seed)
    ones = np.ones((1, len(scored)))
    drawn: dict[str, dict[str, Any]] = {}
    resampled: dict[str, dict[str, np.ndarray]] = {}
    for name, rule in all_rules.items():
        labels, used = rule(case, context)
        if name == SHIPPED and not same_groups(case, labels, document):
            raise RuntimeError("synthetic: the shipped rule does not give the engine's groups")
        point = pair_scores(truth, labels[scored], ones)
        resampled[name] = pair_scores(truth, labels[scored], counts)
        drawn[name] = {
            **used,
            **sizes_of(labels),
            **{key: defined(values) for key, values in point.items()},
            "labels": canonical(labels[scored]),
        }
    shipped = resampled[SHIPPED]["f1"]
    for name, found in drawn.items():
        for key in ("precision", "recall", "f1", "ari"):
            found[f"{key}_interval"] = interval(resampled[name][key])
        found["f1_minus_shipped"] = found["f1"] - drawn[SHIPPED]["f1"]
        found["f1_minus_shipped_interval"] = interval(resampled[name]["f1"] - shipped)
    sweep = []
    for threshold in GRID:
        labels = np.asarray(group(case.vectors, float(threshold), None, copies=case.copies).labels)
        point = pair_scores(truth, labels[scored], ones)
        sweep.append(
            {
                "threshold": float(threshold),
                **sizes_of(labels),
                **{key: defined(values) for key, values in point.items()},
            }
        )
    f1 = {name: found["f1"] for name, found in resampled.items()}
    # The scored proposals, in the order of the labels and of the resamples.
    ids = [case.responses[row].id for row in scored]
    return {"scored": ids, "rules": drawn, "sweep": sweep}, f1


# The decision, as the criteria say.


def verdicts(
    nusax: Mapping[str, Any],
    no_structure: Mapping[str, Any],
    copies: Mapping[str, Any],
    synthetic: Mapping[str, Any],
    f1: Mapping[str, np.ndarray],
) -> dict[str, Any]:
    """Which rules meet criteria 1 to 3, which beat the shipped rule, and the choice.

    Of the candidates that meet 1 to 3 and beat the shipped rule, the simplest
    is taken first; a later one replaces it only when its pair F1 is higher
    outside the interval of the two, on the same resamples. With none, the
    engine keeps the shipped rule."""
    judged = [found for found in no_structure.values() if found["kind"] != "subset"]
    bar = nusax[SHIPPED]["ari"]
    out: dict[str, Any] = {}
    for name in RULES:
        first = all(
            found["rules"][name]["largest"] <= MAX_GROUP
            and found["rules"][name]["share_in_pairs"] <= MAX_PAIRED_SHARE + 1e-12
            for found in judged
        )
        second = all(all(found["rules"][name]["together"]) for found in copies.values())
        third = nusax[name]["ari"] >= bar - 1e-12
        difference = synthetic[name]["f1_minus_shipped_interval"]
        out[name] = {
            "no_structure": first,
            "copies": second,
            "nusax": third,
            "meets_1_to_3": first and second and third,
            "beats_shipped": name != SHIPPED and difference is not None and difference[0] > 0,
        }
    better = [
        name for name in CANDIDATES if out[name]["meets_1_to_3"] and out[name]["beats_shipped"]
    ]
    chosen = SHIPPED
    compared = []
    for name in better:
        if chosen == SHIPPED:
            chosen = name
            continue
        found = interval(f1[name] - f1[chosen])
        compared.append({"rule": name, "against": chosen, "f1_difference_interval": found})
        if found is not None and found[0] > 0:
            chosen = name
    return {
        "rules": out,
        "nusax_bar": bar,
        "eligible": [name for name in CANDIDATES if out[name]["meets_1_to_3"]],
        "better_than_shipped": better,
        "compared": compared,
        "chosen": chosen,
        "engine_changes": chosen != SHIPPED,
    }


# Another model, with its own floor, against the engine's default model as it ships.


def against_default(
    found: Mapping[str, Any], default: Mapping[str, Any], seed: int
) -> dict[str, Any]:
    """Criteria 1 to 3 for the shipped rule with another model, and its pair F1 on the
    synthetic Wikithon against the default model's, on the same resamples.

    ``found`` and ``default`` are results of :func:`run`. Criteria 1 and 2 are the
    model's own. Criterion 3 compares its NusaX score with the default model's as
    shipped, and the model beats the default only when the 95% interval of the
    difference in pair F1 lies wholly above zero, as a rule beats the shipped one."""
    scored = found["synthetic"]["scored"]
    if scored != default["synthetic"]["scored"]:
        raise ValueError("the two results scored different proposals")
    _, _, ideas = synthetic_step.load()
    truth = [ideas[rid] for rid in scored]
    counts = bootstrap_counts(len(scored), RESAMPLES, seed)
    mine, theirs = (entry["synthetic"]["rules"][SHIPPED] for entry in (found, default))
    f1 = pair_scores(truth, np.asarray(mine["labels"]), counts)["f1"]
    f1_default = pair_scores(truth, np.asarray(theirs["labels"]), counts)["f1"]
    difference = interval(f1 - f1_default)
    verdict = found["verdict"]["rules"][SHIPPED]
    bar = default["nusax"]["rules"][SHIPPED]["ari"]
    nusax = found["nusax"]["rules"][SHIPPED]["ari"] >= bar - 1e-12
    first, second = verdict["no_structure"], verdict["copies"]
    return {
        "no_structure": first,
        "copies": second,
        "nusax": nusax,
        "nusax_bar": bar,
        "meets_1_to_3": first and second and nusax,
        "f1_minus_default": mine["f1"] - theirs["f1"],
        "f1_minus_default_interval": difference,
        "beats_default": difference is not None and difference[0] > 0,
    }


def run(
    embedder: Embedder, test: Split, valid: Split, loaded: Embedder, seed: int
) -> dict[str, Any]:
    """Every rule on every input; ``embedder`` serves the cached NusaX vectors and
    ``loaded`` runs the engine's pipeline and embeds shuffled words."""
    spec = loaded.spec
    floors = {"centred": spec.group_floor, "raw": spec.raw_group_floor}
    calibration = {}
    for variant in VARIANTS:
        floor = floors[variant]
        if floor is None:
            raise ValueError(f"{spec.name} has no {variant} floor to compare with")
        calibration[variant] = calibrate(embedder, valid, variant, floor)
    context = Context(loaded, calibration, seed)
    all_rules = rules()
    found_wikithon = wikithon()
    case, answers, about = synthetic_case(loaded)
    document = about.pop("document")
    synthetic, f1 = run_synthetic(all_rules, case, answers, document, context)
    nusax = run_nusax(all_rules, nusax_cases(embedder, test, seed), context)
    no_structure = run_inputs(all_rules, no_structure_inputs(seed), loaded, context, found_wikithon)
    copies = run_copies(all_rules, copy_inputs(), loaded, context, found_wikithon, case)
    return {
        "criteria": {
            "max_group": MAX_GROUP,
            "max_paired_share": MAX_PAIRED_SHARE,
            "shuffled_versions": SHUFFLES,
            "subsets": list(SUBSETS),
            "copy_counts": list(COPY_COUNTS),
            "resamples": RESAMPLES,
            "confidence": CONFIDENCE,
        },
        "candidates": list(CANDIDATES),
        "reference": REFERENCE,
        "settings": {
            "percentiles": dict(PERCENTILES),
            "shipped_percentile": SHIPPED_PERCENTILE,
            "null_draws": NULL_DRAWS,
            "null_percentile": NULL_PERCENTILE,
            "alpha": ALPHA,
            "hdbscan": HDBSCAN_SETTING.describe(),
        },
        "calibration": {
            variant: describe_calibration(found) for variant, found in calibration.items()
        },
        "synthetic": {**about, **synthetic},
        "nusax": {"setting": SETTING, "rules": nusax},
        "no_structure": no_structure,
        "copies": copies,
        "verdict": verdicts(nusax, no_structure, copies, synthetic["rules"], f1),
    }
