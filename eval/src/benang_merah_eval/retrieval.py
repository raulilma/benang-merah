"""Experiment a: bitext retrieval between each language and Indonesian.

For every sentence in language L, rank the 400 Indonesian test sentences by
cosine similarity and check whether its own translation comes first (top 1) or
among the first five (top 5). Then the other way round, from Indonesian to L.
Done with raw vectors and with vectors centred by language over all test
texts, as the engine centres them. Each score by language comes with a
percentile bootstrap interval over the sentences, drawn as for LoraxBench.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
from benang_merah.embed import Embedder

from benang_merah_eval.metrics import (
    CONFIDENCE,
    RESAMPLES,
    bootstrap_counts,
    bootstrap_interval,
    per_query,
    retrieval_ranks,
    top_k,
)
from benang_merah_eval.nusax import FOCUS, LOCAL, PIVOT, Split
from benang_merah_eval.texts import VARIANTS, by_language

GROUPS: dict[str, tuple[str, ...]] = {"focus": FOCUS, "local": LOCAL}


def _scores(ranks: np.ndarray) -> dict[str, float]:
    return {"top1": top_k(ranks, 1), "top5": top_k(ranks, 5), "mrr": float(np.mean(1.0 / ranks))}


def _with_intervals(
    scores: Mapping[str, float], values: Mapping[str, np.ndarray], counts: np.ndarray
) -> dict[str, Any]:
    """Each score followed by its interval, from the per sentence ``values`` it is the mean of."""
    found: dict[str, Any] = {}
    for metric, score in scores.items():
        found[metric] = score
        found[f"{metric}_interval"] = list(bootstrap_interval(values[metric], counts, CONFIDENCE))
    return found


def evaluate(
    vectors: Mapping[str, np.ndarray],
    languages: Sequence[str],
    counts: np.ndarray | None = None,
) -> dict[str, Any]:
    """Both directions between each language and Indonesian, their mean, and macro means.

    With ``counts`` from bootstrap_counts over the sentences, every score by
    language gets its interval. The scores themselves are computed the same
    way with or without them.
    """
    pivot = vectors[PIVOT]
    per_language: dict[str, dict[str, dict[str, Any]]] = {}
    for lang in languages:
        if lang == PIVOT:
            continue
        to_ranks = retrieval_ranks(vectors[lang], pivot)
        from_ranks = retrieval_ranks(pivot, vectors[lang])
        to_pivot = _scores(to_ranks)
        from_pivot = _scores(from_ranks)
        both = {key: (to_pivot[key] + from_pivot[key]) / 2 for key in to_pivot}
        found: dict[str, dict[str, Any]] = {"to_id": to_pivot, "from_id": from_pivot, "mean": both}
        if counts is not None:
            ways = {"to_id": per_query(to_ranks), "from_id": per_query(from_ranks)}
            ways["mean"] = {m: (ways["to_id"][m] + ways["from_id"][m]) / 2 for m in to_pivot}
            found = {way: _with_intervals(found[way], ways[way], counts) for way in found}
        per_language[lang] = found
    groups = {**GROUPS, "all": tuple(per_language)}
    macro = {}
    for group, members in groups.items():
        present = [lang for lang in members if lang in per_language]
        macro[group] = {
            "languages": present,
            **{
                direction: {
                    key: float(np.mean([per_language[lang][direction][key] for lang in present]))
                    for key in ("top1", "top5", "mrr")
                }
                for direction in ("to_id", "from_id", "mean")
            },
        }
    return {"sentences": int(pivot.shape[0]), "languages": per_language, "macro": macro}


def run(embedder: Embedder, split: Split, seed: int) -> dict[str, Any]:
    """Retrieval with raw and centred vectors, every score by language with its interval.

    Every resample draws the same sentences for every language, direction and
    vector variant, and for every model run with the same seed, so intervals
    can be compared side by side.
    """
    counts = bootstrap_counts(len(split), RESAMPLES, seed)
    return {
        variant: evaluate(
            by_language(embedder, split, split.languages, variant), split.languages, counts
        )
        for variant in VARIANTS
    }
