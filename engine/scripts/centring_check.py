"""Sanity check of per-language centring on the synthetic Wikithon.

Each synthetic response carries ``meta.intended_idea``, the idea its invented
proposal was written to express. This script compares response vectors built
without and with centring (the engine's own ``response_vectors``), on the 63
responses that are not deliberate noise:

* pair AUC: the chance that a random pair with the same intended idea is
  more similar than a random pair with different ideas;
* nearest neighbour: among responses whose idea has at least one other
  response, the share whose most similar other response has the same idea;
* mean similarity of pairs with the same idea in different languages, and of
  pairs with different ideas in the same language. When the second is higher,
  the model is grouping by language rather than by idea.

The scores describe invented proposals only. As data/synthetic/README.md says,
they are not evidence that the tool works on real Wikithons; the evaluation
in issue #2 is where models are measured. The engine itself never reads
``meta``; only this script does.

Usage, from engine/ (models other than hash must be downloaded already)::

    uv run python scripts/centring_check.py e5-small hash --output benchmarks/centring.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from benang_merah.embed import load_embedder
from benang_merah.grouping import CENTRE_PRIOR, response_vectors
from benang_merah.responses import load_responses

ENGINE = Path(__file__).resolve().parents[1]
RESPONSES = ENGINE.parent / "data" / "synthetic" / "responses.jsonl"


def intended_ideas() -> dict[str, str]:
    lines = RESPONSES.read_text(encoding="utf-8").splitlines()
    records = [json.loads(line) for line in lines if line.strip()]
    return {r["id"]: r["meta"]["intended_idea"] for r in records}


def scores(vectors: np.ndarray, ideas: list[str], langs: list[str]) -> dict[str, float]:
    sims = vectors.astype(np.float64) @ vectors.T.astype(np.float64)
    n = len(ideas)
    idea = np.array(ideas)
    lang = np.array(langs)
    same_idea = idea[:, None] == idea[None, :]
    same_lang = lang[:, None] == lang[None, :]
    upper = np.triu_indices(n, k=1)
    pair_sims, pair_idea, pair_lang = sims[upper], same_idea[upper], same_lang[upper]
    positive, negative = pair_sims[pair_idea], pair_sims[~pair_idea]
    auc = float(
        (positive[:, None] > negative[None, :]).mean()
        + 0.5 * (positive[:, None] == negative[None, :]).mean()
    )
    np.fill_diagonal(sims, -np.inf)
    nearest = sims.argmax(axis=1)
    has_mate = same_idea.sum(axis=1) > 1
    hits = idea[nearest] == idea
    return {
        "pair_auc": round(auc, 3),
        "nearest_neighbour": round(float(hits[has_mate].mean()), 3),
        "same_idea_other_language": round(float(pair_sims[pair_idea & ~pair_lang].mean()), 3),
        "other_idea_same_language": round(float(pair_sims[~pair_idea & pair_lang].mean()), 3),
    }


def check(model: str) -> dict[str, Any]:
    ideas = intended_ideas()
    responses = [
        r
        for r in load_responses(RESPONSES)
        if not r.is_empty and not ideas[r.id].startswith("noise")
    ]
    embedder = load_embedder(model, threads=2)
    labels = [ideas[r.id] for r in responses]
    langs = [r.original_lang or "" for r in responses]
    return {
        "responses": len(responses),
        "ideas": len(set(labels)),
        "raw": scores(response_vectors(responses, embedder, centre=False), labels, langs),
        "centred": scores(response_vectors(responses, embedder, centre=True), labels, langs),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("models", nargs="+")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    results = {model: check(model) for model in args.models}
    report = {
        "script": "engine/scripts/centring_check.py",
        "data": "data/synthetic/responses.jsonl (invented proposals, sanity check only)",
        "centre_prior": CENTRE_PRIOR,
        "results": results,
    }
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        "| Model | Vectors | Pair AUC | Nearest neighbour | Same idea, other language |"
        " Other idea, same language |"
    )
    print("|---|---|---:|---:|---:|---:|")
    for model, result in results.items():
        for kind in ("raw", "centred"):
            s = result[kind]
            print(
                f"| {model} | {kind} | {s['pair_auc']:.3f} | {s['nearest_neighbour']:.3f} "
                f"| {s['same_idea_other_language']:.3f} | {s['other_idea_same_language']:.3f} |"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
