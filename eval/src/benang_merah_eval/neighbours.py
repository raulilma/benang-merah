"""Neighbours: is a sentence's translation among the closest proposals the engine records?

For each proposal it compared, the engine records up to three proposals whose
original language is another one, closest first, each at least as similar as
the model's floor (``closest_in_other_languages`` in ``benang_merah.neighbours``,
on the centred vectors it groups on). NusaX knows the translation of every
sentence, so it shows how often the true one is among them. Every text is a
proposal of its own, and the vectors are centred over the texts of each run, as
the engine centres one Wikithon.

* ``with_id``: each language with Indonesian, the 400 test sentences in both.
  For every text, in either language: ``found``, its translation is among its
  neighbours; ``first``, the translation is the first one; ``none``, no
  neighbour is recorded. Then the same with the translation taken out of the
  candidates, as for a proposal whose idea nobody wrote in the other language:
  ``alone``, no neighbour is recorded, so nothing misleading is shown.
* ``together``: the focus languages with Indonesian, then all twelve, at once.
  ``found`` is then at least one translation among the neighbours,
  ``precision`` the share of recorded neighbours that are a translation, and
  ``alone`` is measured with every translation of the sentence taken out.
* ``floor``: the model's floor, and the 99th percentile it comes from: the
  similarity of different sentences in different languages on the validation
  split, focus languages, centred, as experiment b measures it.
* ``synthetic``: the engine's whole pipeline on the synthetic Wikithon, scored
  against the intended ideas of the proposals that are not noise.

Sentence id is a strict truth: two different reviews can say the same thing, so
a neighbour that is another sentence is not always a wrong one.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
from benang_merah.embed import Embedder
from benang_merah.grouping import similarity_matrix
from benang_merah.neighbours import MOST, closest_in_other_languages

from benang_merah_eval import engine
from benang_merah_eval import synthetic as synthetic_step
from benang_merah_eval.nusax import FOCUS, LANGUAGES, LOCAL, PIVOT, SETTINGS, Split
from benang_merah_eval.texts import by_language, item_vectors, items
from benang_merah_eval.threshold import pair_similarities, pair_statistics

FLOOR_RULE = (
    "99th percentile of the cosine similarity of different sentences in different languages, "
    "validation split, focus languages, centred, rounded to 0.01"
)
GROUPS: dict[str, tuple[str, ...]] = {"focus": FOCUS, "local": LOCAL}


def _record(
    split: Split, embedder: Embedder, langs: Sequence[str], floor: float
) -> tuple[list[list[tuple[int, float]]], list[list[tuple[int, float]]], list[str], list[str]]:
    """The neighbours the engine records for every text of ``split`` in ``langs``, then
    the ones it records once each text's translations are taken out of the candidates."""
    chosen = items(split, range(len(split)), langs)
    sims = similarity_matrix(item_vectors(embedder, chosen, "centred"))
    item_langs = [item.lang for item in chosen]
    sentences = [item.sentence for item in chosen]
    found = closest_in_other_languages(sims, item_langs, floor)
    codes = np.unique(sentences, return_inverse=True)[1]
    same = codes[:, None] == codes[None, :]
    np.fill_diagonal(same, False)
    sims[same] = -np.inf
    alone = closest_in_other_languages(sims, item_langs, floor)
    return found, alone, item_langs, sentences


def _shares(
    found: Sequence[Sequence[tuple[int, float]]],
    alone: Sequence[Sequence[tuple[int, float]]],
    sentences: Sequence[str],
    rows: Sequence[int],
) -> dict[str, float]:
    hits = [[sentences[other] == sentences[row] for other, _ in found[row]] for row in rows]
    recorded = sum(len(row) for row in hits)
    return {
        "texts": len(rows),
        "found": float(np.mean([any(row) for row in hits])),
        "first": float(np.mean([bool(row) and row[0] for row in hits])),
        "none": float(np.mean([not row for row in hits])),
        "precision": sum(sum(row) for row in hits) / recorded if recorded else 0.0,
        "mean_neighbours": recorded / len(rows),
        "alone": float(np.mean([not alone[row] for row in rows])),
    }


def with_id(embedder: Embedder, split: Split, floor: float) -> dict[str, Any]:
    """Each language with Indonesian: both directions together, and each on its own."""
    per_language: dict[str, dict[str, Any]] = {}
    for lang in [code for code in LANGUAGES if code != PIVOT and code in split.texts]:
        found, alone, item_langs, sentences = _record(split, embedder, (PIVOT, lang), floor)
        rows = range(len(item_langs))
        per_language[lang] = {
            "both": _shares(found, alone, sentences, rows),
            "to_id": _shares(found, alone, sentences, [r for r in rows if item_langs[r] == lang]),
            "from_id": _shares(
                found, alone, sentences, [r for r in rows if item_langs[r] == PIVOT]
            ),
        }
    macro = {
        group: {
            key: float(np.mean([per_language[lang]["both"][key] for lang in members]))
            for key in ("found", "first", "none", "alone")
        }
        for group, members in GROUPS.items()
        if all(lang in per_language for lang in members)
    }
    return {"languages": per_language, "macro": macro}


def together(embedder: Embedder, split: Split, floor: float) -> dict[str, Any]:
    """The focus languages with Indonesian, then all twelve, as one Wikithon each."""
    out: dict[str, Any] = {}
    for name, langs in SETTINGS.items():
        found, alone, item_langs, sentences = _record(split, embedder, langs, floor)
        out[name] = {
            "languages": list(langs),
            "all": _shares(found, alone, sentences, range(len(item_langs))),
            "by_language": {
                lang: _shares(
                    found,
                    alone,
                    sentences,
                    [r for r, code in enumerate(item_langs) if code == lang],
                )
                for lang in langs
            },
        }
    return out


def floor_source(embedder: Embedder, valid: Split, floor: float) -> dict[str, Any]:
    """The registry floor, the percentile the rule takes it from, and how the pairs of
    the validation split fall on either side of it."""
    langs = SETTINGS["focus"]
    vectors = by_language(embedder, valid, langs, "centred")
    pairs = pair_statistics(vectors, langs)["pairs"]
    sims, s_left, s_right, l_left, l_right = pair_similarities(vectors, langs)
    parallel = sims[s_left == s_right]
    other = sims[(s_left != s_right) & (l_left != l_right)]
    return {
        "value": floor,
        "rule": FLOOR_RULE,
        "other_cross_language_p99": pairs["other_cross_language"]["p99"],
        "other_cross_language_at_or_above": float(np.mean(other >= floor)),
        "parallel_below": float(np.mean(parallel < floor)),
    }


def synthetic(embedder: Embedder) -> dict[str, Any]:
    """The neighbours the engine records on the synthetic Wikithon, against the intended ideas."""
    responses, wikithon, ideas = synthetic_step.load()
    document = engine.clusters_document(responses, wikithon, embedder)
    recorded: Mapping[str, list[dict[str, Any]]] = document.get("neighbours", {})
    lang = {r.id: r.original_lang for r in responses}
    noise = synthetic_step.NOISE_PREFIX
    scored = [rid for rid in recorded if not ideas[rid].startswith(noise)]

    def shares_idea_elsewhere(rid: str) -> bool:
        return any(
            ideas[other] == ideas[rid] and lang[other] != lang[rid]
            for other in recorded
            if other != rid
        )

    pointers = [n["response_id"] for rid in scored for n in recorded[rid]]
    same = [
        n["response_id"]
        for rid in scored
        for n in recorded[rid]
        if ideas[n["response_id"]] == ideas[rid]
    ]
    matched = [rid for rid in scored if shares_idea_elsewhere(rid)]
    lonely = [rid for rid in scored if not shares_idea_elsewhere(rid)]
    return {
        "floor": document["generator"]["settings"]["neighbours"]["floor"],
        "compared": len(recorded),
        "scored": len(scored),
        "with_neighbours": sum(1 for rid in scored if recorded[rid]),
        "neighbours": len(pointers),
        "same_idea": len(same),
        "noise_neighbours": sum(1 for rid in pointers if ideas[rid].startswith(noise)),
        "idea_in_another_language": len(matched),
        "found": sum(
            1
            for rid in matched
            if any(ideas[n["response_id"]] == ideas[rid] for n in recorded[rid])
        ),
        "idea_nowhere_else": len(lonely),
        "nowhere_else_with_neighbours": sum(1 for rid in lonely if recorded[rid]),
    }


def run(embedder: Embedder, test: Split, valid: Split, loaded: Embedder) -> dict[str, Any]:
    """Every part of the step. ``loaded`` runs the engine's pipeline on the synthetic
    Wikithon, which the cached NusaX vectors do not hold."""
    floor = embedder.spec.neighbour_floor
    if floor is None:
        raise ValueError(f"{embedder.name} has no neighbour floor in the registry")
    return {
        "most": MOST,
        "floor": floor_source(embedder, valid, floor),
        "with_id": with_id(embedder, test, floor),
        "together": together(embedder, test, floor),
        "synthetic": synthetic(loaded),
    }
