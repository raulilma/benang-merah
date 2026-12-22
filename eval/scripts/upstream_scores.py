"""Score the probe pairs of issue #367 with the second models as their authors published them.

``second_look_parity`` compares every ONNX export of a second model with these
scores, to choose the smallest one that still matches. This runs the upstream
repository and commit pinned in ``benang_merah_eval.second_models`` with
transformers, in 32-bit, and runs no code from the model's repository. It
needs torch, so it is not a project dependency; run it in a throwaway
environment, from the ``eval`` folder. GitHub's runner does so in the eval
workflow, with ``parity`` switched on:

    uv run --no-project --python 3.12 --with torch --with transformers \\
        python scripts/upstream_scores.py --models mmarco-minilm

Scores of other models already in the output file are kept.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import sys
from pathlib import Path

EVAL = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(EVAL / "src"), str(EVAL.parent / "engine" / "src")]

from benang_merah_eval.jsonio import update_model  # noqa: E402
from benang_merah_eval.nusax import load_split  # noqa: E402
from benang_merah_eval.paths import RESULTS_DIR  # noqa: E402
from benang_merah_eval.second_look_parity import PAIRS, probe_pairs  # noqa: E402
from benang_merah_eval.second_models import (  # noqa: E402
    MAX_TOKENS,
    SECOND_MODELS,
    log_odds,
)

OUT = RESULTS_DIR / "second_look_upstream.json"
SEED = 20261203
"""The evaluation's seed (``benang_merah_eval.run.SEED``)."""
HEADER = {
    "experiment": "Second look: the upstream models' scores",
    "description": (
        "The score (log-odds) that each second model of issue #367, run with transformers as its "
        f"authors published it, gives {2 * PAIRS} pairs of NusaX validation sentences: "
        f"{PAIRS} translations, then {PAIRS} different sentences, each pair in two focus "
        "languages. Made by scripts/upstream_scores.py."
    ),
    "split": "valid",
    "seed": SEED,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--models", nargs="+", choices=list(SECOND_MODELS), required=True)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()

    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    pairs = probe_pairs(load_split("valid"), SEED)
    versions = {name: importlib.metadata.version(name) for name in ("torch", "transformers")}
    for name in args.models:
        spec = SECOND_MODELS[name]
        pinned = {"revision": spec.upstream_revision, "trust_remote_code": False}
        tokenizer = AutoTokenizer.from_pretrained(spec.upstream, **pinned)
        model = AutoModelForSequenceClassification.from_pretrained(
            spec.upstream, dtype=torch.float32, **pinned
        )
        model.eval()
        labels = {int(key): str(value) for key, value in model.config.id2label.items()}
        scores = []
        with torch.no_grad():
            for first, second in pairs:
                inputs = tokenizer(
                    first,
                    second,
                    truncation="longest_first",
                    max_length=MAX_TOKENS,
                    return_tensors="pt",
                )
                logits = model(**inputs).logits[0].float().numpy()
                scores.append(log_odds(logits, spec.kind))
        update_model(
            args.out,
            HEADER,
            name,
            {
                "upstream": spec.upstream,
                "revision": spec.upstream_revision,
                "labels": [labels[key] for key in sorted(labels)],
                "versions": versions,
                "scores": scores,
            },
        )
        print(f"{name}: {len(scores)} pairs, labels {labels}", flush=True)
        del model
    return 0


if __name__ == "__main__":
    sys.exit(main())
