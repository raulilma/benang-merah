"""Experiment a: bitext retrieval between each language and Indonesian.

For every sentence in language L, rank the 400 Indonesian test sentences by
cosine similarity and check whether its own translation comes first (top 1) or
among the first five (top 5). Then the other way round, from Indonesian to L.
Done with raw vectors and with vectors centred by language over all test
texts, as the engine centres them.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
from benang_merah.embed import Embedder

from benang_merah_eval.metrics import retrieval_ranks, top_k
from benang_merah_eval.nusax import FOCUS, LOCAL, PIVOT, Split
from benang_merah_eval.texts import VARIANTS, by_language

GROUPS: dict[str, tuple[str, ...]] = {"focus": FOCUS, "local": LOCAL}


def _scores(ranks: np.ndarray) -> dict[str, float]:
    return {"top1": top_k(ranks, 1), "top5": top_k(ranks, 5), "mrr": float(np.mean(1.0 / ranks))}


def evaluate(vectors: Mapping[str, np.ndarray], languages: Sequence[str]) -> dict[str, Any]:
    pivot = vectors[PIVOT]
    per_language: dict[str, dict[str, dict[str, float]]] = {}
    for lang in languages:
        if lang == PIVOT:
            continue
        to_pivot = _scores(retrieval_ranks(vectors[lang], pivot))
        from_pivot = _scores(retrieval_ranks(pivot, vectors[lang]))
        both = {key: (to_pivot[key] + from_pivot[key]) / 2 for key in to_pivot}
        per_language[lang] = {"to_id": to_pivot, "from_id": from_pivot, "mean": both}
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


def run(embedder: Embedder, split: Split) -> dict[str, Any]:
    return {
        variant: evaluate(by_language(embedder, split, split.languages, variant), split.languages)
        for variant in VARIANTS
    }
