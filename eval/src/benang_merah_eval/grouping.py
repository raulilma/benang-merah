"""Experiment c: does the engine put the same sentence, written in several languages, in one group?

The 400 test sentences are split into five disjoint samples of 80. In each
sample every text is a response of its own, and the engine groups them as it
would group one Wikithon: vectors centred by language over the sample (or
raw, for comparison), then average linkage, either at the translation
threshold that experiment b found on the validation split for that kind of
vector (``fixed``), or with the engine's default ``auto`` threshold, as it
ships. ``auto`` tries the multiples of 0.01 within 0.05 of a prior and keeps
the middle of the range of thresholds that give the same groups as the prior,
unless another range has a clearly higher silhouette; as no registry model has
a threshold, the prior is the similarity that only 5% of the pairs in the
sample reach. Where the registry gives the model a floor for that kind of
vector, ``auto`` tries no threshold below it, as in the engine.

Different NusaX sentences can share an idea (two reviews can both say the
food was good), so sentence id is a strict ground truth: a group that joins
two such sentences counts as an error here.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
from benang_merah.dictionary import Dictionary
from benang_merah.embed import Embedder

from benang_merah_eval import engine
from benang_merah_eval.metrics import (
    adjusted_rand_index,
    normalised_mutual_information,
    pair_scores,
)
from benang_merah_eval.nusax import PIVOT, SETTINGS, Split
from benang_merah_eval.texts import VARIANTS, Item, item_vectors, items

SAMPLES = 5
MODES: tuple[str, ...] = ("fixed", "auto")
SCORE_KEYS = ("ari", "nmi", "cross_language_pair_recall", "pair_precision", "grouped_share")


def partition(count: int, seed: int, samples: int = SAMPLES) -> list[list[int]]:
    """Split sentence positions into disjoint samples of (nearly) equal size, in a fixed order."""
    if not 0 < samples <= count:
        raise ValueError(f"cannot split {count} sentences into {samples} samples")
    order = np.random.default_rng(seed).permutation(count)
    return [sorted(int(p) for p in part) for part in np.array_split(order, samples)]


def score(labels: np.ndarray, chosen: Sequence[Item]) -> dict[str, Any]:
    """Grouping quality against the sentence ids. A label used once is a unique voice."""
    if len(labels) != len(chosen):
        raise ValueError("one label per item is needed")
    truth = [item.sentence for item in chosen]
    predicted = [int(label) for label in labels]
    langs = [item.lang for item in chosen]
    sizes = Counter(predicted)
    languages_in: dict[int, set[str]] = {}
    for label, lang in zip(predicted, langs, strict=True):
        languages_in.setdefault(label, set()).add(lang)
    groups = [label for label, size in sizes.items() if size > 1]
    return {
        "responses": len(chosen),
        "ari": adjusted_rand_index(truth, predicted),
        "nmi": normalised_mutual_information(truth, predicted),
        **pair_scores(truth, predicted, langs),
        "groups": len(groups),
        "groups_with_several_languages": sum(1 for g in groups if len(languages_in[g]) > 1),
        "grouped_share": sum(sizes[label] for label in groups) / len(chosen),
    }


def mean_scores(runs: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Mean, lowest and highest of each score over runs, and the mean group count."""
    summary: dict[str, Any] = {}
    for key in SCORE_KEYS:
        values = [run[key] for run in runs if run[key] is not None]
        summary[key] = float(np.mean(values)) if values else None
        summary[f"{key}_min"] = float(np.min(values)) if values else None
        summary[f"{key}_max"] = float(np.max(values)) if values else None
    summary["groups"] = float(np.mean([run["groups"] for run in runs]))
    if all("threshold" in run for run in runs):
        summary["threshold"] = float(np.mean([run["threshold"] for run in runs]))
    return summary


def group_sample(
    embedder: Embedder,
    chosen: Sequence[Item],
    variant: str,
    threshold: float,
    modes: Sequence[str] = MODES,
    dictionary: Dictionary | None = None,
) -> dict[str, dict[str, Any]]:
    """Group one sample with the engine in every mode and score each grouping.

    Auto never goes below the model's floor, as in the engine, and records it.
    A fixed threshold is used as given."""
    vectors = item_vectors(embedder, chosen, variant, dictionary)
    floor = engine.group_floor(embedder, variant)
    out: dict[str, dict[str, Any]] = {}
    for mode in modes:
        if mode == "fixed":
            labels, used = engine.cluster(vectors, threshold)
            out[mode] = {**score(labels, chosen), "threshold": used}
        else:
            labels, used = engine.cluster(vectors, "auto", floor=floor)
            out[mode] = {**score(labels, chosen), "threshold": used, "floor": floor}
    return out


def run(
    embedder: Embedder, split: Split, thresholds: Mapping[str, float], seed: int
) -> dict[str, Any]:
    """Score the engine's grouping on disjoint samples, per setting, variant and mode."""
    samples = partition(len(split), seed)
    settings: dict[str, Any] = {}
    for name, langs in SETTINGS.items():
        entry: dict[str, Any] = {"languages": list(langs)}
        for variant in VARIANTS:
            runs: dict[str, list[dict[str, Any]]] = {mode: [] for mode in MODES}
            for positions in samples:
                found = group_sample(
                    embedder, items(split, positions, langs), variant, thresholds[variant]
                )
                for mode in MODES:
                    runs[mode].append(found[mode])
            entry[variant] = {
                mode: {"mean": mean_scores(found), "runs": found} for mode, found in runs.items()
            }
        settings[name] = entry
    pairs_with_id: dict[str, Any] = {}
    for lang in split.languages:
        if lang == PIVOT:
            continue
        pairs_with_id[lang] = {
            variant: mean_scores(
                [
                    group_sample(
                        embedder,
                        items(split, positions, (PIVOT, lang)),
                        variant,
                        thresholds[variant],
                        ("fixed",),
                    )["fixed"]
                    for positions in samples
                ]
            )
            for variant in VARIANTS
        }
    return {
        "samples": [len(positions) for positions in samples],
        "thresholds": dict(thresholds),
        "settings": settings,
        "pairs_with_id": pairs_with_id,
    }
