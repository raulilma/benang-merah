"""Stress test: does centring by language hurt when language and content go together?

Centring subtracts each language's mean vector. In NusaX every language holds
the same sentences, so the language means differ by language alone and
centring removes nothing else. That flatters centring. In a real Wikithon the
people who write in one language may also write about different things, and
then part of what centring removes is content.

Each repeat draws two samples of the focus languages (Indonesian, Balinese,
Banjar, Buginese, Javanese and Madurese) from the test split, with 48 texts
per language:

* 12 shared sentence ids, written in every language (4 positive, 4 neutral
  and 4 negative by the NusaX sentiment labels): the only true groups that
  span languages;
* 36 ids per language that no other language has.

In the control sample each language's 36 ids are 18 positive and 18
negative sentences. In the confounded sample three languages, chosen at
random, get 36 positive sentences and the other three 36 negative ones, so
a language's mean carries sentiment as well as language. Both samples hold
the same number of positive and negative sentences overall.

Raw and centred vectors are grouped by the engine at their translation
thresholds (fixed) and with its auto threshold as it ships, and scored
against the sentence ids. The area under the ROC curve of parallel pairs
against all other pairs is reported too, as it needs no threshold.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
from benang_merah.embed import Embedder

from benang_merah_eval.grouping import MODES, group_sample, mean_scores
from benang_merah_eval.metrics import roc_auc
from benang_merah_eval.nusax import SENTIMENTS, SETTINGS, Split
from benang_merah_eval.texts import VARIANTS, Item, item_vectors

LANGS = SETTINGS["focus"]
SHARED_PER_LABEL = 4
SPECIFIC = 36
REPEATS = 10
SKEWED: tuple[str, str] = ("positive", "negative")
KINDS: tuple[str, ...] = ("control", "confounded")
CHANGE_KEYS = ("ari", "nmi", "cross_language_pair_recall", "pair_precision")


def draw(
    labels: Sequence[str], rng: np.random.Generator, kind: str, langs: Sequence[str] = LANGS
) -> tuple[dict[str, list[int]], dict[str, str]]:
    """Sentence positions per language for one sample, and the sentiment each language leans to."""
    if kind not in KINDS:
        raise ValueError(f"unknown sample kind {kind!r}")
    by_label = {
        label: [p for p, found in enumerate(labels) if found == label] for label in SENTIMENTS
    }
    shared = sorted(
        int(p)
        for label in SENTIMENTS
        for p in rng.choice(by_label[label], SHARED_PER_LABEL, replace=False)
    )
    pools = {
        label: [int(p) for p in rng.permutation([p for p in by_label[label] if p not in shared])]
        for label in SKEWED
    }
    lean: dict[str, str] = {}
    if kind == "confounded":
        order = [int(k) for k in rng.permutation(len(langs))]
        for rank, index in enumerate(order):
            lean[langs[index]] = SKEWED[0] if rank < len(langs) // 2 else SKEWED[1]
    positions: dict[str, list[int]] = {}
    for lang in langs:
        if kind == "confounded":
            wanted = {lean[lang]: SPECIFIC}
        else:
            wanted = {label: SPECIFIC // len(SKEWED) for label in SKEWED}
        specific: list[int] = []
        for label, count in wanted.items():
            if len(pools[label]) < count:
                raise ValueError(f"not enough {label} sentences for the {kind} sample")
            specific += pools[label][:count]
            pools[label] = pools[label][count:]
        positions[lang] = shared + sorted(specific)
    return positions, lean


def sample_items(split: Split, positions: Mapping[str, Sequence[int]]) -> list[Item]:
    return [
        Item(f"{split.name}-{split.ids[p]}-{lang}", split.ids[p], lang, split.texts[lang][p])
        for lang, chosen in positions.items()
        for p in chosen
    ]


def parallel_auc(chosen: Sequence[Item], vectors: np.ndarray) -> float:
    """ROC AUC of pairs that share a sentence id against all other pairs."""
    sims = vectors.astype(np.float64) @ vectors.T.astype(np.float64)
    left, right = np.triu_indices(len(chosen), k=1)
    sentence = np.array([item.sentence for item in chosen])
    same = sentence[left] == sentence[right]
    values = sims[left, right]
    return roc_auc(values[same], values[~same])


def _mean_change(
    centred: Sequence[Mapping[str, Any]], raw: Sequence[Mapping[str, Any]], key: str
) -> float | None:
    """Mean of centred minus raw over repeats where both have a value."""
    changes = [
        c[key] - r[key]
        for c, r in zip(centred, raw, strict=True)
        if c[key] is not None and r[key] is not None
    ]
    return float(np.mean(changes)) if changes else None


def run(
    embedder: Embedder,
    split: Split,
    labels: Sequence[str],
    thresholds: Mapping[str, float],
    seed: int,
    repeats: int = REPEATS,
) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    runs: dict[str, dict[str, dict[str, list[dict[str, Any]]]]] = {
        kind: {variant: {mode: [] for mode in (*MODES, "auc")} for variant in VARIANTS}
        for kind in KINDS
    }
    leans: list[dict[str, str]] = []
    for _ in range(repeats):
        for kind in KINDS:
            positions, lean = draw(labels, rng, kind)
            if lean:
                leans.append(lean)
            chosen = sample_items(split, positions)
            for variant in VARIANTS:
                found = group_sample(embedder, chosen, variant, thresholds[variant])
                for mode in MODES:
                    runs[kind][variant][mode].append(found[mode])
                vectors = item_vectors(embedder, chosen, variant)
                runs[kind][variant]["auc"].append({"auc": parallel_auc(chosen, vectors)})
    results: dict[str, Any] = {}
    for kind in KINDS:
        entry: dict[str, Any] = {}
        for variant in VARIANTS:
            kept = runs[kind][variant]
            aucs = [scores["auc"] for scores in kept["auc"]]
            entry[variant] = {
                **{mode: mean_scores(kept[mode]) for mode in MODES},
                "auc": float(np.mean(aucs)),
                "auc_min": float(np.min(aucs)),
                "auc_max": float(np.max(aucs)),
            }
        raw, centred = runs[kind]["raw"], runs[kind]["centred"]
        entry["centring_change"] = {
            **{
                mode: {key: _mean_change(centred[mode], raw[mode], key) for key in CHANGE_KEYS}
                for mode in MODES
            },
            "auc": _mean_change(centred["auc"], raw["auc"], "auc"),
        }
        results[kind] = entry
    return {
        "languages": list(LANGS),
        "repeats": repeats,
        "texts_per_language": SHARED_PER_LABEL * len(SENTIMENTS) + SPECIFIC,
        "shared_sentences": SHARED_PER_LABEL * len(SENTIMENTS),
        "thresholds": dict(thresholds),
        "confounded_leanings": leans,
        "samples": results,
    }
