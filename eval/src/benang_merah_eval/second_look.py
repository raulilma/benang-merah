"""A second look: a small model that reads the closest proposals two at a time (issue #367).

The engine compares proposals through one vector each. On the synthetic
Wikithon that finds few of the pairs that share an idea in different words
(pair recall 0.10). Here ``e5-small`` still says which proposals lie closest,
and a second model then reads those pairs, both texts at once, and says how
alike they are. The candidates are in ``second_models``. The data, the
measures and what counts as passing were fixed in the issue before any run:

How the engine would use it (:class:`SecondLook`):

1. ``e5-small`` embeds and centres the proposals, as the engine ships. Each
   proposal's :data:`NEIGHBOURS` nearest others are read. Copies of one
   proposal share a group anyway, so they are not read against each other and
   do not count among the ten.
2. The score of a pair is the model's log-odds, the mean over both orders and
   over every text of one proposal with every text of the other.
3. One straight line (:class:`Line`) puts the scores on the scale of
   ``e5-small``'s similarity: pairs of different NusaX sentences in different
   languages get the same median, and their 99th percentile lands on the
   engine's floor, which is the 99th percentile of those pairs for
   ``e5-small``. So the threshold is set the way the engine sets it, from text
   without the synthetic labels.
4. A pair that was read takes its score, cut to the range of a cosine
   similarity; every other pair keeps ``e5-small``'s similarity. The engine's
   own grouping does the rest: copies together, average linkage, and the
   automatic threshold, never below the floor.

Measures, each beside the shipped rule on the same vectors in the same run:

a. Average precision over the pairs of the scored synthetic proposals, with
   every pair read: all pairs, pairs in one language, pairs in two.
b. Pair precision, recall and F1 and the adjusted Rand index of the grouping.
c. The guards of #136: no invented groups on the 40 unrelated proposals, ten
   versions with their words shuffled and ten with their order shuffled;
   copies together; and the NusaX grouping, for the focus languages together
   and for Buginese and Madurese on their own, each with Indonesian.
d. Cost, in ``second_look_cost``.

The intervals for a and b come from a percentile bootstrap over the intended
ideas, not over pairs or proposals: an idea is drawn with all its proposals.
A pair inside one idea then counts as often as the idea is drawn, and a pair
of two ideas as often as both are, multiplied. Two draws of one idea make no
pairs with each other. For b the interval over proposals of #136 stands
beside it, but the one over ideas decides.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from benang_merah.embed import Embedder
from benang_merah.grouping import (
    _linkage,
    choose_threshold,
    cut,
    distance_matrix,
    similarity_matrix,
    with_copies_together,
)
from benang_merah.matching import matching_text

from benang_merah_eval import rules
from benang_merah_eval.metrics import CONFIDENCE, RESAMPLES, bootstrap_counts
from benang_merah_eval.nusax import PIVOT, SETTINGS, Split
from benang_merah_eval.second_models import PairReader, RememberingReader
from benang_merah_eval.texts import VARIANTS, by_language
from benang_merah_eval.threshold import GRID, pair_similarities

NEIGHBOURS = 10
"""Nearest proposals of each proposal that the second model reads. 1,000 proposals
then give at most 10,000 pairs."""
SETTING = "focus"
"""The NusaX languages of the line and of the first NusaX guard."""
SENTENCE_PAIRS = 1000
"""Pairs of different NusaX sentences drawn from each combination of two languages, for the line."""
PERCENTILE = 99.0
"""The percentile of those pairs that the engine's floor is for ``e5-small``."""
MIN_PRECISION = 0.80
"""Pass criterion 2."""
ALONE: tuple[str, ...] = ("bug", "mad")
"""The languages the NusaX guard also shows on their own, each with Indonesian."""
KINDS: tuple[str, ...] = ("original", "words", "order")
"""The kinds of unrelated proposals the first guard looks at, as the rules step names them."""
PAIR_KINDS: tuple[str, ...] = ("all", "one_language", "two_languages")
SHIPPED = rules.SHIPPED
SECOND = "second_look"
CHUNK = 1000
"""Resamples weighed at once, to keep memory small."""

Log = Callable[[str], None]


# The scale.


@dataclass(frozen=True)
class Line:
    """The straight line that puts a second model's scores on the engine's similarity scale."""

    first_median: float
    """Median similarity of different NusaX sentences in two languages, by ``e5-small``."""
    floor: float
    """The engine's floor for the same kind of vectors."""
    second_median: float
    """Median score of such pairs by the second model."""
    second_percentile: float
    """Their 99th percentile, which lands on the floor."""

    def similarity(self, scores: np.ndarray) -> np.ndarray:
        spread = self.second_percentile - self.second_median
        if spread <= 0:
            raise ValueError("the second model gives different sentences one score")
        slope = (self.floor - self.first_median) / spread
        return np.asarray(
            np.clip(self.first_median + (scores - self.second_median) * slope, -1.0, 1.0)
        )


def different_sentences(split: Split, seed: int) -> list[tuple[str, str]]:
    """:data:`SENTENCE_PAIRS` pairs of different sentences from every two languages."""
    count = len(split)
    rng = np.random.default_rng(seed)
    found = []
    for first, second in itertools.combinations(SETTINGS[SETTING], 2):
        size = min(SENTENCE_PAIRS, count * (count - 1))
        drawn = rng.choice(count * (count - 1), size=size, replace=False)
        for left, rest in zip(*np.divmod(drawn, count - 1), strict=True):
            right = rest + (rest >= left)  # skips the sentence itself
            found.append((split.texts[first][int(left)], split.texts[second][int(right)]))
    return found


def read_texts(reader: PairReader, pairs: Sequence[tuple[str, str]]) -> np.ndarray:
    """The score of each pair of texts: the mean of both orders."""
    ordered = [pair for first, second in pairs for pair in ((first, second), (second, first))]
    return np.asarray(reader.read(ordered).reshape(-1, 2).mean(axis=1))


def floors_of(embedder: Embedder) -> dict[str, float]:
    spec = embedder.spec
    found = {"centred": spec.group_floor, "raw": spec.raw_group_floor}
    missing = [variant for variant, floor in found.items() if floor is None]
    if missing:
        raise ValueError(f"{spec.name} has no floor for {', '.join(missing)} vectors")
    return {variant: float(floor) for variant, floor in found.items() if floor is not None}


def draw_lines(
    embedder: Embedder, reader: PairReader, valid: Split, seed: int
) -> tuple[dict[str, Line], dict[str, Any]]:
    """The line for centred and for raw vectors, and what it was drawn from."""
    langs = SETTINGS[SETTING]
    scores = read_texts(reader, different_sentences(valid, seed))
    median, percentile = (float(v) for v in np.percentile(scores, [50.0, PERCENTILE]))
    floors = floors_of(embedder)
    lines = {}
    about: dict[str, Any] = {
        "pairs": len(scores),
        "second": {"median": median, "p99": percentile, "mean": float(scores.mean())},
        "first": {},
    }
    for variant in VARIANTS:
        vectors = by_language(embedder, valid, langs, variant)
        sims, s_left, s_right, l_left, l_right = pair_similarities(vectors, langs)
        cross = sims[(s_left != s_right) & (l_left != l_right)]
        lines[variant] = Line(float(np.median(cross)), floors[variant], median, percentile)
        about["first"][variant] = {
            "median": lines[variant].first_median,
            "p99": float(np.percentile(cross, PERCENTILE)),
            "floor": floors[variant],
        }
    return lines, about


def lines_from(result: Mapping[str, Any]) -> dict[str, Line]:
    """The lines a finished run recorded, for the cost step."""
    second = result["line"]["second"]
    return {
        variant: Line(found["median"], found["floor"], second["median"], second["p99"])
        for variant, found in result["line"]["first"].items()
    }


# Which pairs are read, and how they are grouped.


def texts_read(case: rules.Case) -> list[list[str]]:
    """The texts of each proposal as the engine reads them: every field the model can read."""
    fields = case.options.get("fields")
    found = []
    for response in case.responses:
        kept = response.texts if fields is None else fields[response.id]
        found.append([matching_text(response.texts[lang]) for lang in kept])
    return found


def nearest_pairs(
    sims: np.ndarray, copies: Sequence[Sequence[int]] = (), count: int = NEIGHBOURS
) -> np.ndarray:
    """Every pair in which one row is among the ``count`` nearest others of the other.

    Copies of one proposal are left out. Equal similarities go to the earliest
    row. One line per pair, the earlier row first."""
    rows = np.arange(len(sims))
    ranked = sims.astype(np.float64).copy()
    np.fill_diagonal(ranked, -np.inf)
    for found in copies:
        index = np.asarray(found, dtype=int)
        ranked[np.ix_(index, index)] = -np.inf
    chosen: set[tuple[int, int]] = set()
    for row in rows:
        for other in np.lexsort((rows, -ranked[row]))[:count]:
            if np.isfinite(ranked[row, other]):
                chosen.add((min(int(row), int(other)), max(int(row), int(other))))
    return np.array(sorted(chosen), dtype=int).reshape(-1, 2)


def read_pairs(reader: PairReader, texts: Sequence[Sequence[str]], pairs: np.ndarray) -> np.ndarray:
    """One score per pair of proposals: the mean over both orders and over every text
    of one with every text of the other."""
    wanted: list[tuple[str, str]] = []
    owners: list[int] = []
    for index, (left, right) in enumerate(pairs):
        for first in texts[left]:
            for second in texts[right]:
                wanted += [(first, second), (second, first)]
                owners += [index, index]
    if not wanted:
        return np.zeros(0)
    totals = np.bincount(owners, weights=reader.read(wanted), minlength=len(pairs))
    return np.asarray(totals / np.bincount(owners, minlength=len(pairs)))


def group_similarities(
    sims: np.ndarray, floor: float, copies: Sequence[Sequence[int]] = ()
) -> tuple[np.ndarray, float]:
    """The engine's grouping of a similarity matrix: labels and the threshold it chose.

    The steps of ``benang_merah.grouping.group`` with ``"auto"``, which starts
    from vectors; a test holds the two to the same groups."""
    joined = with_copies_together(sims, copies) if copies else sims
    tree = _linkage(distance_matrix(joined))
    choice = choose_threshold(joined, tree, None, floor)
    return np.asarray(cut(tree, choice.value)), choice.value


@dataclass(frozen=True)
class SecondLook:
    """The engine's grouping with a second model reading the nearest pairs."""

    reader: PairReader
    lines: Mapping[str, Line]

    def similarities(self, case: rules.Case) -> tuple[np.ndarray, np.ndarray]:
        """The similarity matrix that is grouped, and the pairs that were read."""
        sims = similarity_matrix(case.vectors)
        pairs = nearest_pairs(sims, case.copies)
        found = read_pairs(self.reader, texts_read(case), pairs)
        left, right = pairs.T
        sims[left, right] = sims[right, left] = self.lines[case.variant].similarity(found)
        return sims, pairs

    def rule(self, case: rules.Case, context: rules.Context) -> rules.Grouped:
        """This grouping as a rule of the rules step, so its code can judge it."""
        sims, pairs = self.similarities(case)
        floor = rules.shipped_floor(case, context)
        labels, threshold = group_similarities(sims, floor, case.copies)
        return labels, {"threshold": threshold, "floor": floor, "pairs_read": len(pairs)}


def counted(rule: rules.Rule) -> rules.Rule:
    """``rule``, also saying how many proposals it puts in groups."""

    def wrapped(case: rules.Case, context: rules.Context) -> rules.Grouped:
        labels, used = rule(case, context)
        _, sizes = np.unique(labels, return_counts=True)
        return labels, {**used, "in_groups": int(sizes[sizes > 1].sum())}

    return wrapped


# Scores over pairs, and their intervals over ideas.


@dataclass(frozen=True)
class ScoredPairs:
    """Every pair of the scored proposals of the synthetic Wikithon."""

    rows: np.ndarray
    """The scored proposals, as rows of the case."""
    ideas: np.ndarray
    """The intended idea of each, as a number."""
    left: np.ndarray
    right: np.ndarray
    """Both ends of each pair, as places in ``rows``."""
    langs: np.ndarray

    @property
    def same_idea(self) -> np.ndarray:
        return np.asarray(self.ideas[self.left] == self.ideas[self.right])

    def of_kind(self, kind: str) -> np.ndarray:
        """Which pairs are of ``kind``: all, in one language, or in two."""
        same = np.asarray(self.langs[self.left] == self.langs[self.right])
        kinds = {"all": np.ones_like(same), "one_language": same, "two_languages": ~same}
        return np.asarray(kinds[kind])

    def weights(self, counts: np.ndarray) -> np.ndarray:
        """How often each pair counts in each resample of the ideas (one row per resample)."""
        drawn = np.atleast_2d(counts).astype(np.float64)
        first, second = drawn[:, self.ideas[self.left]], drawn[:, self.ideas[self.right]]
        return np.asarray(np.where(self.same_idea, first, first * second))


def scored_pairs(case: rules.Case, answers: Sequence[str | None]) -> ScoredPairs:
    rows = np.array([row for row, answer in enumerate(answers) if answer is not None])
    names = {answer: i for i, answer in enumerate(sorted({str(answers[row]) for row in rows}))}
    left, right = np.triu_indices(len(rows), k=1)
    return ScoredPairs(
        rows=rows,
        ideas=np.array([names[str(answers[row])] for row in rows]),
        left=left,
        right=right,
        langs=np.array([case.langs[row] for row in rows]),
    )


def average_precision(scores: np.ndarray, right: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """Average precision of ``scores`` for each row of ``weights``.

    The pairs are taken from the highest score down, pairs with one score at
    once: the sum over these steps of the recall gained, times the precision
    so far. NaN where no pair with the same idea has a weight."""
    order = np.argsort(-scores, kind="stable")
    ranked = scores[order]
    steps = np.flatnonzero(np.append(ranked[1:] != ranked[:-1], True))
    drawn = np.atleast_2d(weights)[:, order]
    hits = np.cumsum(drawn * right[order], axis=1)[:, steps]
    taken = np.cumsum(drawn, axis=1)[:, steps]
    gained = np.diff(hits, axis=1, prepend=0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        precision = np.where(taken > 0, hits / taken, 0.0)
        found = (gained * precision).sum(axis=1) / hits[:, -1]
    return np.asarray(np.where(hits[:, -1] > 0, found, np.nan))


def grouping_scores(
    right: np.ndarray, linked: np.ndarray, weights: np.ndarray
) -> dict[str, np.ndarray]:
    """Pair precision, recall, F1 and ARI for each row of ``weights``, as in the rules step,
    which weighs proposals instead of pairs."""
    drawn = np.atleast_2d(weights)
    shared, joined, hits = drawn @ right, drawn @ linked, drawn @ (right & linked)
    total = drawn.sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        precision = np.where(joined > 0, hits / joined, np.nan)
        recall = np.where(shared > 0, hits / shared, np.nan)
        f1 = np.where(shared + joined > 0, 2 * hits / (shared + joined), np.nan)
        expected = np.where(total > 0, shared * joined / total, 0.0)
        maximum = (shared + joined) / 2
        ari = np.where(maximum != expected, (hits - expected) / (maximum - expected), 1.0)
    return {"precision": precision, "recall": recall, "f1": f1, "ari": ari}


def resampled(
    pairs: ScoredPairs, seed: int, score: Callable[[np.ndarray], np.ndarray]
) -> np.ndarray:
    """``score`` of the pair weights of every resample of the ideas, a chunk at a time."""
    counts = bootstrap_counts(int(pairs.ideas.max()) + 1, RESAMPLES, seed)
    parts = [
        score(pairs.weights(counts[start : start + CHUNK]))
        for start in range(0, len(counts), CHUNK)
    ]
    return np.concatenate(parts, axis=-1)


def rank(pairs: ScoredPairs, scores: Mapping[str, np.ndarray], seed: int) -> dict[str, Any]:
    """Measure a: the average precision of each model's scores, with intervals over ideas,
    and of the last model's minus the first's when there are two."""
    names = list(scores)
    out: dict[str, Any] = {"pairs": {}, "average_precision": {name: {} for name in names}}
    if len(names) > 1:
        out["difference"] = {}
    for kind in PAIR_KINDS:
        kept = pairs.of_kind(kind)
        right = pairs.same_idea[kept]
        out["pairs"][kind] = {"pairs": int(kept.sum()), "same_idea": int(right.sum())}
        ones = np.ones((1, int(kept.sum())))
        drawn = {}
        for name in names:
            values = scores[name][kept]

            def precision(
                weights: np.ndarray, values: np.ndarray = values, kept: np.ndarray = kept
            ) -> np.ndarray:
                return average_precision(values, pairs.same_idea[kept], weights[:, kept])

            drawn[name] = resampled(pairs, seed, precision)
            out["average_precision"][name][kind] = {
                "value": float(average_precision(values, right, ones)[0]),
                "interval": rules.interval(drawn[name]),
            }
        if len(names) > 1:
            first, last = names[0], names[-1]
            found = out["average_precision"]
            out["difference"][kind] = {
                "value": found[last][kind]["value"] - found[first][kind]["value"],
                "interval": rules.interval(drawn[last] - drawn[first]),
            }
    return out


def over_ideas(
    pairs: ScoredPairs, labels: Mapping[str, Sequence[int]], seed: int
) -> dict[str, Any]:
    """The intervals of measure b over ideas, for each rule and for the F1 of the second
    look minus the shipped rule's, from the labels of the scored proposals."""
    drawn: dict[str, dict[str, np.ndarray]] = {}
    keys = ("precision", "recall", "f1", "ari")
    for name, found in labels.items():
        numbers = np.asarray(found)
        linked = numbers[pairs.left] == numbers[pairs.right]

        def scores(weights: np.ndarray, linked: np.ndarray = linked) -> np.ndarray:
            values = grouping_scores(pairs.same_idea, linked, weights)
            return np.stack([values[key] for key in keys])

        drawn[name] = dict(zip(keys, resampled(pairs, seed, scores), strict=True))
    out: dict[str, Any] = {
        name: {f"{key}_interval": rules.interval(values) for key, values in found.items()}
        for name, found in drawn.items()
    }
    difference = rules.interval(drawn[SECOND]["f1"] - drawn[SHIPPED]["f1"])
    out["f1_minus_shipped_interval"] = difference
    return out


def sweep(case: rules.Case, sims: np.ndarray, pairs: ScoredPairs) -> list[dict[str, Any]]:
    """The scores of the second look's grouping at every threshold. Not part of the decision."""
    joined = with_copies_together(sims, case.copies) if case.copies else sims
    tree = _linkage(distance_matrix(joined))
    ones = np.ones((1, len(pairs.left)))
    out = []
    for threshold in GRID:
        labels = np.asarray(cut(tree, float(threshold)))
        scored = labels[pairs.rows]
        linked = scored[pairs.left] == scored[pairs.right]
        point = grouping_scores(pairs.same_idea, linked, ones)
        out.append(
            {
                "threshold": float(threshold),
                **rules.sizes_of(labels),
                **{key: rules.defined(values) for key, values in point.items()},
            }
        )
    return out


# The guards, and the verdict on everything but the cost.


def unrelated_summary(found: Mapping[str, Any]) -> dict[str, Any]:
    """For each kind of unrelated proposals and each rule: the mean number of proposals in
    groups over the versions, and the largest group in any of them."""
    out: dict[str, Any] = {}
    for kind in KINDS:
        versions = [entry["rules"] for entry in found.values() if entry["kind"] == kind]
        out[kind] = {
            "versions": len(versions),
            **{
                name: {
                    "in_groups": float(np.mean([entry[name]["in_groups"] for entry in versions])),
                    "largest": max(entry[name]["largest"] for entry in versions),
                }
                for name in (SHIPPED, SECOND)
            },
        }
    return out


def verdict(
    synthetic: Mapping[str, Any],
    unrelated: Mapping[str, Any],
    copies: Mapping[str, Any],
    nusax: Mapping[str, Any],
) -> dict[str, Any]:
    """Pass criteria 1 to 3 of the issue. Criteria 4 and 5 are in ``second_look_cost``."""
    difference = synthetic["over_ideas"]["f1_minus_shipped_interval"]
    precision = synthetic["rules"][SECOND]["precision"]
    guards = {
        f"unrelated_{kind}": all(
            unrelated[kind][SECOND][key] <= unrelated[kind][SHIPPED][key] + 1e-12
            for key in ("in_groups", "largest")
        )
        for kind in KINDS
    }
    guards["copies"] = all(all(found["rules"][SECOND]["together"]) for found in copies.values())
    for name, found in nusax.items():
        guards[f"nusax_{name}"] = (
            found["rules"][SECOND]["ari"] >= found["rules"][SHIPPED]["ari"] - 1e-12
        )
    first = difference is not None and difference[0] > 0
    second = precision is not None and precision >= MIN_PRECISION
    return {
        "f1_above_shipped": first,
        "precision_enough": second,
        "guards": guards,
        "no_guard_worse": all(guards.values()),
        "meets_1_to_3": first and second and all(guards.values()),
    }


def nusax_settings() -> dict[str, tuple[str, ...]]:
    """The languages of each NusaX guard."""
    return {SETTING: SETTINGS[SETTING], **{lang: (PIVOT, lang) for lang in ALONE}}


# The two kinds of run.


def reference(embedder: Embedder, seed: int) -> dict[str, Any]:
    """Measure a for an embedding model: the engine's similarity, centred by language."""
    case, answers, _ = rules.synthetic_case(embedder)
    pairs = scored_pairs(case, answers)
    sims = similarity_matrix(case.vectors)[pairs.rows][:, pairs.rows][pairs.left, pairs.right]
    return {
        "scored": [case.responses[row].id for row in pairs.rows],
        "ranking": rank(pairs, {embedder.name: sims}, seed),
        "scores": {embedder.name: sims.tolist()},
    }


def run(
    embedder: Embedder, reader: PairReader, test: Split, valid: Split, seed: int, log: Log
) -> dict[str, Any]:
    """Measures a to c for one second model, and the verdict on them."""
    reader = RememberingReader(reader)
    log(f"{reader.name}: drawing the line from different NusaX sentences")
    lines, about_line = draw_lines(embedder, reader, valid, seed)
    look = SecondLook(reader, lines)
    judged = {SHIPPED: counted(rules.at_floor(None)), SECOND: counted(look.rule)}
    context = rules.Context(embedder, {}, seed)

    log(f"{reader.name}: reading every pair of the synthetic Wikithon")
    case, answers, about = rules.synthetic_case(embedder)
    document = about.pop("document")
    pairs = scored_pairs(case, answers)
    ends = np.stack([pairs.rows[pairs.left], pairs.rows[pairs.right]], axis=1)
    sims = similarity_matrix(case.vectors)
    scores = {
        embedder.name: sims[ends[:, 0], ends[:, 1]],
        reader.name: read_pairs(reader, texts_read(case), ends),
    }
    synthetic, _ = rules.run_synthetic(judged, case, answers, document, context)
    labels = {name: synthetic["rules"][name]["labels"] for name in judged}
    looked, read = look.similarities(case)
    were_read = {(int(a), int(b)) for a, b in read}
    reached = [tuple(int(end) for end in pair) in were_read for pair in ends[pairs.same_idea]]
    synthetic = {
        **about,
        "scored": synthetic["scored"],
        "rules": synthetic["rules"],
        "over_ideas": over_ideas(pairs, labels, seed),
        "same_idea_pairs": {"pairs": len(reached), "read": sum(reached)},
        "sweep": sweep(case, looked, pairs),
    }

    log(f"{reader.name}: the unrelated proposals and the copies")
    found_wikithon = rules.wikithon()
    inputs = {
        name: found for name, found in rules.no_structure_inputs(seed).items() if found[0] in KINDS
    }
    no_structure = rules.run_inputs(judged, inputs, embedder, context, found_wikithon)
    copies = rules.run_copies(judged, rules.copy_inputs(), embedder, context, found_wikithon, case)
    nusax = {}
    for name, langs in nusax_settings().items():
        log(f"{reader.name}: NusaX, {' '.join(langs)}")
        cases = rules.nusax_cases(embedder, test, seed, langs)
        nusax[name] = {
            "languages": list(langs),
            "rules": rules.run_nusax(judged, cases, context),
        }
    unrelated = unrelated_summary(no_structure)
    return {
        "method": {
            "neighbours": NEIGHBOURS,
            "sentence_pairs_per_two_languages": SENTENCE_PAIRS,
            "percentile": PERCENTILE,
            "min_precision": MIN_PRECISION,
            "resamples": RESAMPLES,
            "confidence": CONFIDENCE,
        },
        "line": about_line,
        "ranking": rank(pairs, scores, seed),
        "scores": {name: values.tolist() for name, values in scores.items()},
        "synthetic": synthetic,
        "unrelated": unrelated,
        "no_structure": no_structure,
        "copies": copies,
        "nusax": nusax,
        "verdict": verdict(synthetic, unrelated, copies, nusax),
    }
