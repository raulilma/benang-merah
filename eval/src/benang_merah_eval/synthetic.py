"""Smoke check on the synthetic Wikithon: where should the engine's threshold search start?

``data/synthetic`` holds 72 invented proposals for one question, written for this
repository: none is a real Wikithon proposal. 63 of them carry one of 14
intended ideas in ``meta.intended_idea``, which only this check and the
engine's own centring check read; the others are deliberate noise (empty,
placeholder, duplicate, too short, a field that does not match), which the
engine should flag. Unlike the NusaX translations, proposals that share an idea
here say it in their own words.

The engine's whole pipeline (flags, centring, grouping) runs twice, with its
default options:

* ``data_driven``: as the engine ships. No registry model has a threshold, so
  the auto search starts from the similarity that 5% of the pairs of
  proposals reach;
* ``translation_threshold``: as it would run if the registry held the model's
  translation threshold for centred vectors, from experiment b.

Each grouping is scored against the intended ideas of the 63 proposals that
are not noise; a proposal outside every group counts as a group of one. The
set is small and was written for this repository, so this is a smoke check,
not a benchmark.

The check runs the engine's pipeline on the model itself, as a wiki would,
rather than on the cached NusaX vectors, which do not hold these proposals. The
engine encodes each text on its own (issue #28), so a text's vector does not
depend on the other proposals; in batches, as the engine used to run, the 8-bit
models gave it a vector that depended slightly on its batch mates.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from benang_merah.embed import Embedder
from benang_merah.responses import Response

from benang_merah_eval import engine
from benang_merah_eval.metrics import (
    adjusted_rand_index,
    normalised_mutual_information,
    pair_scores,
)
from benang_merah_eval.paths import SYNTHETIC_DIR

NOISE_PREFIX = "noise"
STARTS = ("data_driven", "translation_threshold")


def load(
    directory: Path = SYNTHETIC_DIR,
) -> tuple[list[Response], dict[str, Any], dict[str, str]]:
    """The responses (read by the engine), the Wikithon, and each response's intended idea."""
    path = directory / "responses.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    records = [json.loads(line) for line in lines if line.strip()]
    ideas = {record["id"]: record["meta"]["intended_idea"] for record in records}
    wikithon = json.loads((directory / "wikithon.json").read_text(encoding="utf-8"))
    return engine.wikithon_responses(path), wikithon, ideas


def score(document: Mapping[str, Any], ideas: Mapping[str, str]) -> dict[str, Any]:
    """Score a clusters document against the intended ideas of the proposals that are not noise."""
    label: dict[str, str] = {}
    for found in document["groups"]:
        for member in found["members"]:
            label[member] = found["id"]
    scored = sorted(rid for rid, idea in ideas.items() if not idea.startswith(NOISE_PREFIX))
    truth = [ideas[rid] for rid in scored]
    predicted = [label.get(rid, f"alone:{rid}") for rid in scored]
    # A distinct key per response makes every pair count, not only pairs across languages.
    pairs = pair_scores(truth, predicted, scored)
    threshold = document["generator"]["settings"]["threshold"]
    return {
        "threshold": threshold["value"],
        "prior": threshold.get("prior"),
        "prior_source": threshold.get("prior_source"),
        "centred": document["generator"]["settings"]["centre"]["applied"],
        "groups": len(document["groups"]),
        "grouped_responses": sum(len(found["members"]) for found in document["groups"]),
        "unique": len(document["unique"]),
        "ari": adjusted_rand_index(truth, predicted),
        "nmi": normalised_mutual_information(truth, predicted),
        "pair_recall": pairs["cross_language_pair_recall"],
        "pair_precision": pairs["pair_precision"],
    }


def run(embedder: Embedder, translation_threshold: float) -> dict[str, Any]:
    """Group the synthetic Wikithon from both starts and score each grouping."""
    responses, wikithon, ideas = load()
    starts: dict[str, float | None] = {
        "data_driven": None,
        "translation_threshold": translation_threshold,
    }
    found = {
        start: score(
            engine.clusters_document(responses, wikithon, engine.with_threshold(embedder, value)),
            ideas,
        )
        for start, value in starts.items()
    }
    kept = [idea for idea in ideas.values() if not idea.startswith(NOISE_PREFIX)]
    return {
        "responses": len(responses),
        "scored_responses": len(kept),
        "ideas": len(set(kept)),
        "starts": found,
    }
