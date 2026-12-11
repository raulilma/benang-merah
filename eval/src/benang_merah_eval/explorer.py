"""Sentence explorer data for the demo site.

About 30 test sentences, each in every NusaX language. For each text:

* ``neighbours``: the three nearest texts written in other languages, searched
  among all 400 test sentences in every other language;
* ``to_id`` (local languages and English only): where the true Indonesian
  translation ranks among all 400 Indonesian test sentences, and which
  Indonesian sentence came first.

So the site can show where the model finds the true translation and where it
is pulled towards another sentence. The vectors passed in are centred by
language over all test texts, which is how the engine compares texts.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import numpy as np

from benang_merah_eval.nusax import FOCUS, LANGUAGE_NAMES, PIVOT, Split, attribution

EXPLORER_SENTENCES = 30
NEIGHBOURS = 3
DIGITS = 3


def choose_ids(split: Split, seed: int, count: int = EXPLORER_SENTENCES) -> list[int]:
    rng = np.random.default_rng(seed)
    return sorted(int(i) for i in rng.choice(len(split), size=count, replace=False))


def build(
    split: Split,
    vectors: Mapping[str, np.ndarray],
    model: Mapping[str, Any],
    translation_threshold: float | None,
    seed: int,
) -> dict[str, Any]:
    langs = split.languages
    n = len(split)
    matrix = np.concatenate([vectors[lang] for lang in langs])
    language_of = np.repeat(np.arange(len(langs)), n)
    sentence_of = np.tile(np.arange(n), len(langs))
    chosen = choose_ids(split, seed)
    needed: dict[int, set[str]] = {index: set(langs) for index in chosen}
    entries = []
    for index in chosen:
        neighbours: dict[str, list[dict[str, Any]]] = {}
        to_pivot: dict[str, dict[str, Any]] = {}
        for position, lang in enumerate(langs):
            query = vectors[lang][index]
            sims = matrix @ query
            sims[language_of == position] = -np.inf
            nearest = np.argsort(-sims, kind="stable")[:NEIGHBOURS]
            neighbours[lang] = [
                {
                    "id": split.ids[sentence_of[k]],
                    "lang": langs[language_of[k]],
                    "similarity": round(float(sims[k]), DIGITS),
                }
                for k in nearest
            ]
            for k in nearest:
                needed.setdefault(int(sentence_of[k]), set()).add(langs[language_of[k]])
            if lang != PIVOT:
                pivot_sims = vectors[PIVOT] @ query
                correct = pivot_sims[index]
                top = int(np.argmax(pivot_sims))
                to_pivot[lang] = {
                    "rank": int((pivot_sims >= correct).sum()),
                    "similarity": round(float(correct), DIGITS),
                    "nearest": split.ids[top],
                    "nearest_similarity": round(float(pivot_sims[top]), DIGITS),
                }
                needed.setdefault(top, set()).add(PIVOT)
        entries.append({"id": split.ids[index], "neighbours": neighbours, "to_id": to_pivot})
    sentences = {
        split.ids[index]: {lang: split.texts[lang][index] for lang in langs if lang in wanted}
        for index, wanted in sorted(needed.items())
    }
    return {
        "about": (
            "NusaX test sentences. Similarity is the cosine similarity of the model's vectors "
            "after centring by language, as the engine groups them. For each text, neighbours "
            "are the three nearest texts in other languages among all 400 test sentences, and "
            "to_id gives the rank of the true Indonesian translation among the 400 Indonesian "
            "sentences. A neighbour with the same id is the true translation. "
            "translation_threshold is the similarity at which the engine's grouping best puts "
            "the translations of one NusaX sentence together and keeps other sentences apart. "
            "It is not a threshold the engine uses: proposals that share an idea in different "
            "words are less alike than translations."
        ),
        "attribution": attribution(),
        "model": dict(model),
        "translation_threshold": translation_threshold,
        "languages": [
            {"code": lang, "name": LANGUAGE_NAMES[lang], "focus": lang in FOCUS} for lang in langs
        ],
        "candidates_per_language": n,
        "entries": entries,
        "sentences": sentences,
    }
