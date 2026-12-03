"""Run the NusaX evaluation of Benang Merah.

    uv run benang-merah-eval all                      every step, every model in the registry
    uv run benang-merah-eval retrieval --models e5-small
    uv run benang-merah-eval summary                  rebuild summary.json and explorer.json

Results are written to eval/results/. Vectors are cached in eval/.work/, so a
step can be repeated without encoding again, and a model is only loaded when
its vectors are missing or its cost is measured. Unless --keep-models is
given, each model other than the engine's default is deleted from the model
cache after its run, to keep disk use small.
"""

from __future__ import annotations

import argparse
import gc
import sys
from collections.abc import Sequence
from typing import Any

from benang_merah.embed import Embedder

from benang_merah_eval import ablation, cost, engine, environment, explorer, retrieval
from benang_merah_eval import summary as summary_step
from benang_merah_eval import threshold as threshold_step
from benang_merah_eval.embeddings import Transform, Vectors, cached_vectors, encode_split
from benang_merah_eval.jsonio import update_model, write_json
from benang_merah_eval.nusax import LOCAL, NUSAX_COMMIT, Split, load_split, recorded_checksums
from benang_merah_eval.paths import RESULTS_DIR

SEED = 20261203
MODEL_STEPS = ("retrieval", "threshold", "ablation", "cost")
# Threads for encoding the accuracy vectors. The count does not change what is
# measured; a fixed one keeps the run polite on a shared machine. The cost step
# sets its own thread counts.
ENCODE_THREADS = 4


def log(message: str) -> None:
    print(message, flush=True)


def header(experiment: str, split: str, description: str) -> dict[str, Any]:
    sums = recorded_checksums()
    return {
        "experiment": experiment,
        "description": description,
        "split": split,
        "seed": SEED,
        "data": {
            "nusax_commit": NUSAX_COMMIT,
            "sha256": {name: digest for name, digest in sums.items() if name.endswith(".csv")},
        },
    }


HEADERS = {
    "retrieval": header(
        "a. Bitext retrieval",
        "test",
        "For each language and Indonesian, the share of sentences whose translation is the nearest "
        "(top1) or among the five nearest (top5) of the 400 test sentences, in both directions.",
    ),
    "threshold": header(
        "b. Threshold calibration",
        "valid",
        "Cosine similarity of parallel and non-parallel pairs, and the grouping threshold "
        "recommended for each model, on the validation split.",
    ),
    "ablation": header(
        "d. Dictionary ablation",
        "test",
        "Retrieval against Indonesian with and without Indonesian glosses from NusaX-Lexicon.",
    ),
    "cost": header(
        "e. CPU cost",
        "test",
        "Time to encode 1,000 test sentences with 1 and 2 threads, peak memory and file size, "
        "and 100 paragraphs of eight sentences with 2 threads in batches of 32 and 8.",
    ),
}


class Vectorizer:
    """Vectors of one model for every text the steps need, loading the model only on a miss."""

    def __init__(self, model: str, cache_dir: str | None) -> None:
        self.model = model
        self.cache_dir = cache_dir
        self.fingerprint = engine.fingerprint(model)
        self._embedder: Embedder | None = None

    def vectors(
        self,
        split: Split,
        langs: Sequence[str],
        variant: str = "plain",
        transform: Transform | None = None,
    ) -> Vectors:
        found = cached_vectors(
            self.model, self.fingerprint, split, langs, variant=variant, transform=transform
        )
        if found is not None:
            return found
        if self._embedder is None:
            log(f"{self.model}: loading")
            self._embedder = engine.load(self.model, self.cache_dir, threads=ENCODE_THREADS)
        return encode_split(
            self._embedder,
            self.fingerprint,
            split,
            langs,
            variant=variant,
            transform=transform,
            log=log,
        )

    def close(self) -> None:
        self._embedder = None
        gc.collect()


def evaluate_model(model: str, steps: Sequence[str], cache_dir: str | None) -> None:
    card = engine.model_card(model)
    env = environment.describe()

    def save(step: str, result: dict[str, Any]) -> None:
        entry = {"model": card, "environment": env, "result": result}
        update_model(RESULTS_DIR / f"{step}.json", HEADERS[step], model, entry)
        log(f"{model}: {step} written")

    test, valid_split = load_split("test"), load_split("valid")
    vectorizer = Vectorizer(model, cache_dir)
    lexicons = ablation.load_lexicons()
    plain = vectorizer.vectors(test, test.languages)
    valid = vectorizer.vectors(valid_split, valid_split.languages)
    glossed = vectorizer.vectors(test, LOCAL, "glossed", ablation.glossing(lexicons))
    vectorizer.close()
    if "retrieval" in steps:
        save("retrieval", retrieval.evaluate(plain, test.languages))
    if "threshold" in steps:
        save("threshold", threshold_step.run(valid))
    if "ablation" in steps:
        save("ablation", ablation.run(test, plain, glossed, lexicons))
    if "cost" in steps:
        log(f"{model}: measuring cost")
        save("cost", cost.run(model, cache_dir, SEED))


def write_summary() -> None:
    summary = summary_step.build()
    write_json(RESULTS_DIR / "summary.json", summary)
    model = summary["recommended"]["model"]
    test = load_split("test")
    vectors = cached_vectors(model, engine.fingerprint(model), test, test.languages)
    if vectors is None:
        raise RuntimeError(f"no cached test vectors for {model}: run its retrieval step first")
    card = engine.model_card(model)
    data = explorer.build(test, vectors, card, summary["recommended"]["threshold"], SEED)
    write_json(RESULTS_DIR / "explorer.json", data, compact=True, digits=3)
    log(f"summary and explorer written for {model}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="benang-merah-eval", description=(__doc__ or "").splitlines()[0]
    )
    parser.add_argument("step", choices=("all", *MODEL_STEPS, "summary"))
    parser.add_argument("--models", help="comma separated registry names (default: every model)")
    parser.add_argument("--cache-dir", help="model cache folder (default: the engine's)")
    parser.add_argument(
        "--keep-models", action="store_true", help="do not delete models after their run"
    )
    parser.add_argument(
        "--no-summary", action="store_true", help="with all: skip summary.json and explorer.json"
    )
    args = parser.parse_args(argv)

    models = args.models.split(",") if args.models else engine.evaluated_models()
    steps = MODEL_STEPS if args.step == "all" else (args.step,)
    if args.step != "summary":
        for model in models:
            evaluate_model(model, steps, args.cache_dir)
            keep = args.keep_models or model == engine.default_model() or engine.is_baseline(model)
            if not keep and engine.cached(model, args.cache_dir):
                freed = engine.remove(model, args.cache_dir)
                log(f"{model}: removed from the model cache ({freed / 1e6:.0f} MB)")
    if args.step == "summary" or (args.step == "all" and not args.no_summary):
        write_summary()
    log("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
