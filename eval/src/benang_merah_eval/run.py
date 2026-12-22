"""Run the NusaX evaluation of Benang Merah.

    uv run benang-merah-eval all                      every step, every model in the registry
    uv run benang-merah-eval retrieval --models e5-small
    uv run benang-merah-eval loraxbench --models e5-small,hash
    uv run benang-merah-eval neighbours --models e5-small
    uv run benang-merah-eval aksara --models e5-small
    uv run benang-merah-eval methods --models e5-small
    uv run benang-merah-eval rules --models e5-small
    uv run benang-merah-eval second_look --models mmarco-minilm
    uv run benang-merah-eval summary                  rebuild summary.json and explorer.json
    uv run benang-merah-eval report                   Markdown tables for docs/evaluation.md

Results are written to eval/results/. Vectors are cached in eval/.work/, so a
step can be repeated without encoding again, and a model is only loaded when
its vectors are missing or its cost is measured. Unless --keep-models is
given, each model other than the engine's default is deleted from the model
cache after its run, to keep disk use small.

The grouping, ablation, stress, synthetic and methods steps use the
translation thresholds that the threshold step found for the same model, so
run threshold first. The synthetic, methods, rules and neighbours steps run
the engine on the model itself, so the model must be in the cache or
downloadable; the rules step runs only for a model with a floor. The
loraxbench step needs only the LoraxBench sentences, so it can run on its
own; so does the aksara step, which writes some of them in script and reads
them back.

The three second_look steps measure the small models of issue #367 that read
two proposals together (second_models.py), which are not in the engine's
registry and not part of all. second_look_parity chooses each model's ONNX
file, against the scores that scripts/upstream_scores.py makes; second_look
runs the measures, and takes an embedding model too, as a reference;
second_look_cost needs the line that second_look drew for the model.
"""

from __future__ import annotations

import argparse
import gc
import sys
from collections.abc import Callable, Sequence
from typing import Any

import numpy as np
from benang_merah.dictionary import Dictionary
from benang_merah.embed import Embedder

from benang_merah_eval import (
    ablation,
    aksara,
    cost,
    engine,
    environment,
    explorer,
    grouping,
    loraxbench,
    methods,
    neighbours,
    report,
    retrieval,
    rules,
    second_look,
    second_look_cost,
    second_look_parity,
    second_models,
)
from benang_merah_eval import stress as stress_step
from benang_merah_eval import summary as summary_step
from benang_merah_eval import synthetic as synthetic_step
from benang_merah_eval import threshold as threshold_step
from benang_merah_eval.embeddings import Transform, Vectors, cached_vectors, encode_split, texts_for
from benang_merah_eval.jsonio import read_json, update_model, write_json
from benang_merah_eval.metrics import CONFIDENCE, RESAMPLES
from benang_merah_eval.nusax import (
    LOCAL,
    NUSAX_COMMIT,
    Split,
    load_sentiment,
    load_split,
    recorded_checksums,
)
from benang_merah_eval.paths import RESULTS_DIR
from benang_merah_eval.texts import by_language, rendering_transform

SEED = 20261203
MODEL_STEPS = (
    "retrieval",
    "threshold",
    "grouping",
    "ablation",
    "stress",
    "synthetic",
    "methods",
    "rules",
    "neighbours",
    "loraxbench",
    "aksara",
    "cost",
)
# The steps that read NusaX, through the vector of every NusaX text.
NUSAX_STEPS = (
    "retrieval",
    "threshold",
    "grouping",
    "ablation",
    "stress",
    "synthetic",
    "methods",
    "rules",
    "neighbours",
)
# The steps of issue #367, for the models of second_models.py.
SECOND_STEPS = ("second_look_parity", "second_look", "second_look_cost")
SECOND_REFERENCE = "e5-large-instruct"
"""The embedding model that stands beside the second models, next to the default one."""
# Threads for encoding the accuracy vectors. The count does not change what is
# measured; a fixed one keeps the run polite on a shared machine. The cost step
# sets its own thread counts.
ENCODE_THREADS = 4


def log(message: str) -> None:
    print(message, flush=True)


def header(
    experiment: str, split: str, description: str, *, bootstrap: bool = False
) -> dict[str, Any]:
    sums = recorded_checksums()
    found: dict[str, Any] = {
        "experiment": experiment,
        "description": description,
        "split": split,
        "seed": SEED,
    }
    if bootstrap:
        found["bootstrap"] = {"resamples": RESAMPLES, "confidence": CONFIDENCE}
    found["data"] = {
        "nusax_commit": NUSAX_COMMIT,
        "sha256": {name: digest for name, digest in sums.items() if name.endswith(".csv")},
    }
    return found


HEADERS = {
    "retrieval": header(
        "a. Bitext retrieval",
        "test",
        "For each language and Indonesian, the share of sentences whose translation is the nearest "
        "(top1) or among the five nearest (top5) of the 400 test sentences, in both directions, "
        "with raw vectors and with vectors centred by language. Where an entry has them, each "
        f"score by language has a percentile bootstrap interval ({CONFIDENCE:.0%}) over the "
        "sentences.",
        bootstrap=True,
    ),
    "threshold": header(
        "b. Translation threshold",
        "valid",
        "Cosine similarity of parallel and non-parallel pairs, and the engine's grouping at "
        "every threshold from 0.00 to 0.99, with raw and centred vectors, on the validation "
        "split. The translation threshold is the one that best puts translations together; "
        "the engine does not start from it.",
    ),
    "grouping": header(
        "c. Cross-language grouping",
        "test",
        "The engine's grouping of five disjoint samples of 80 test sentences, every text a "
        "response of its own, scored against the sentence ids: adjusted Rand index, NMI, "
        "cross-language pair recall and pair precision, raw and centred, fixed and auto.",
    ),
    "ablation": header(
        "d. Dictionary ablation",
        "test",
        "Retrieval and the engine's grouping with the dictionary signal off and on, using "
        "NusaX-Lexicon as the engine's dictionary, raw and centred.",
    ),
    "stress": header(
        "Stress test for centring",
        "test",
        "Grouping when each language mostly holds sentences no other language has, drawn at "
        "random (control) or with each language leaning positive or negative (confounded), "
        "raw and centred.",
    ),
    "synthetic": header(
        "Synthetic Wikithon smoke check",
        "data/synthetic",
        "The engine's pipeline on the 72 invented proposals of the synthetic Wikithon, starting "
        "its threshold search as it ships and from the translation threshold, scored against "
        "the intended idea of the 63 proposals that are not noise. Not a benchmark.",
    ),
    "methods": header(
        "Grouping methods",
        "test",
        "The engine's grouping next to HDBSCAN and k-means from scikit-learn, on the vectors the "
        "engine groups on (centred by language): the five test samples of experiment c in the "
        "focus languages, against the sentence ids, and the synthetic Wikithon, against the "
        "intended ideas. Each method with its settings chosen without the answers, on the "
        "validation split, or with the answers of the set itself (an upper bound); ARI, groups, "
        "unique voices, and stability when a random tenth of the proposals is left out.",
    ),
    "rules": header(
        "Choosing the grouping rule",
        "test",
        "Candidate rules for drawing the engine's groups, on the vectors it groups on, against "
        "criteria fixed in issue #136 before the run: no group larger than 2 and at most 10% of "
        "the proposals in pairs on 40 unrelated proposals and shuffled versions of them; copies "
        "together; a NusaX grouping score (five test samples, focus languages, centred) no lower "
        "than the shipped rule's; then pair precision, recall, F1 and ARI on the synthetic "
        "Wikithon, with percentile bootstrap intervals over its proposals.",
        bootstrap=True,
    ),
    "neighbours": header(
        "Closest proposals in other languages",
        "test",
        "How often the engine records a sentence's translation among its closest proposals in "
        "other languages (at most three, from the model's floor up, on centred vectors): each "
        "language with Indonesian, the focus languages and all twelve together, and with the "
        "translation taken out; the floor's source on the validation split; and the "
        "neighbours of the synthetic Wikithon against the intended ideas.",
    ),
    "second_look": header(
        "A second look",
        "test",
        "A small model that reads two proposals together (issue #367, where the data, the measures "
        "and what counts as passing were fixed before the run). e5-small names each proposal's "
        "ten nearest others, the second model reads those pairs in both orders, one straight line "
        "drawn on different NusaX validation sentences puts its scores on the scale of "
        "e5-small's similarity, and the engine's own grouping does the rest. Average precision "
        "over the pairs of the synthetic Wikithon, with every pair read; pair precision, recall, "
        "F1 and ARI of the grouping; the guards of issue #136 and the NusaX grouping of the test "
        "split; each beside the shipped rule in the same run, with percentile bootstrap intervals "
        "over the intended ideas. An embedding model has only the average precision, as a "
        "reference.",
        bootstrap=True,
    ),
    "second_look_parity": header(
        "Second look: which ONNX file",
        "valid",
        "The exports of each second model, tried in the order of issue #367, against the scores "
        "of the model its authors published (second_look_upstream.json), on 400 pairs of NusaX "
        "validation sentences; every run is kept, with its CPU. The file used is the first that "
        "reaches a Pearson correlation of 0.98 in every run that checked it.",
    ),
    "second_look_cost": header(
        "Second look: CPU cost",
        "data/synthetic",
        "Grouping the 1,000 recombined proposals of engine/scripts/benchmark.py in a fresh "
        "process with 2 threads, as shipped and with the second model reading the nearest pairs "
        "after e5-small is released: time from the start of the process, and peak resident "
        "memory. The median of three runs, or one run when the first takes over 20 minutes.",
    ),
    "cost": header(
        "e. CPU cost",
        "test",
        "Time to encode 1,000 test sentences one at a time, as the engine ships, with 1 and 2 "
        "threads, peak memory and file size, and 100 paragraphs of eight sentences with 2 "
        "threads, one at a time and in batches of 32.",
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


def text_vectors(
    model: str, cache_dir: str | None, dictionary: Dictionary
) -> dict[str, np.ndarray]:
    """The vector of every text a step can ask for: each test and validation text, and the
    dictionary rendering of each local language text."""
    vectorizer = Vectorizer(model, cache_dir)
    rendered = rendering_transform(dictionary)
    memo: dict[str, np.ndarray] = {}
    for split in (load_split("test"), load_split("valid")):
        parts: tuple[tuple[Sequence[str], str, Transform | None], ...] = (
            (split.languages, "plain", None),
            (LOCAL, "rendered", rendered),
        )
        for langs, variant, transform in parts:
            found = vectorizer.vectors(split, langs, variant, transform)
            texts = texts_for(split, langs, transform)
            for lang in langs:
                for text, vector in zip(texts[lang], found[lang], strict=True):
                    memo.setdefault(text, vector)
    vectorizer.close()
    return memo


def loraxbench_vectors(
    model: str, cache_dir: str | None, split: loraxbench.Translation
) -> dict[str, np.ndarray]:
    """The vector of every LoraxBench sentence the loraxbench step reads."""
    vectorizer = Vectorizer(model, cache_dir)
    found = vectorizer.vectors(split, split.languages)
    vectorizer.close()
    return {
        text: vector
        for lang in split.languages
        for text, vector in zip(split.texts[lang], found[lang], strict=True)
    }


def thresholds_for(model: str) -> dict[str, float]:
    """The translation thresholds the threshold step found for ``model``: raw and centred."""
    path = RESULTS_DIR / "threshold.json"
    entry = read_json(path)["models"].get(model) if path.exists() else None
    if entry is None:
        raise RuntimeError(f"no translation threshold for {model}: run the threshold step first")
    found = entry["result"]["translation_threshold"]
    return {variant: float(found[variant]) for variant in ("raw", "centred")}


def evaluate_nusax(
    model: str, steps: Sequence[str], cache_dir: str | None, save: Callable[[str, Any], None]
) -> None:
    test, valid = load_split("test"), load_split("valid")
    dictionary = ablation.nusax_dictionary()
    embedder = engine.CachedEmbedder(model, text_vectors(model, cache_dir, dictionary))
    if "retrieval" in steps:
        save("retrieval", retrieval.run(embedder, test, SEED))
    if "threshold" in steps:
        save("threshold", threshold_step.run(embedder, valid))
    if {"grouping", "ablation", "stress", "synthetic", "methods"} & set(steps):
        thresholds = thresholds_for(model)
        if "grouping" in steps:
            save("grouping", grouping.run(embedder, test, thresholds, SEED))
        if "ablation" in steps:
            save("ablation", ablation.run(embedder, test, valid, dictionary, thresholds, SEED))
        if "stress" in steps:
            labels = load_sentiment(test)
            save("stress", stress_step.run(embedder, test, labels, thresholds, SEED))
        if "synthetic" in steps:
            log(f"{model}: grouping the synthetic Wikithon")
            loaded = engine.load(model, cache_dir, threads=ENCODE_THREADS)
            save("synthetic", synthetic_step.run(loaded, thresholds["centred"]))
            del loaded
            gc.collect()
        if "methods" in steps:
            log(f"{model}: comparing grouping methods")
            loaded = engine.load(model, cache_dir, threads=ENCODE_THREADS)
            found = methods.run(embedder, test, valid, loaded, thresholds["centred"], SEED)
            save("methods", found)
            del loaded
            gc.collect()
    if "rules" in steps:
        loaded = engine.load(model, cache_dir, threads=ENCODE_THREADS)
        if loaded.spec.group_floor is None or loaded.spec.raw_group_floor is None:
            log(f"{model}: no floor, so no rules to compare")
        else:
            log(f"{model}: comparing grouping rules")
            save("rules", rules.run(embedder, test, valid, loaded, SEED))
        del loaded
        gc.collect()
    if "neighbours" in steps:
        log(f"{model}: recording the closest proposals in other languages")
        loaded = engine.load(model, cache_dir, threads=ENCODE_THREADS)
        save("neighbours", neighbours.run(embedder, test, valid, loaded))
        del loaded
        gc.collect()


def evaluate_model(model: str, steps: Sequence[str], cache_dir: str | None) -> None:
    card = engine.model_card(model)
    env = environment.describe()

    def save(step: str, result: dict[str, Any], head: dict[str, Any] | None = None) -> None:
        entry = {"model": card, "environment": env, "result": result}
        update_model(RESULTS_DIR / f"{step}.json", head or HEADERS[step], model, entry)
        log(f"{model}: {step} written")

    if set(NUSAX_STEPS) & set(steps):
        evaluate_nusax(model, steps, cache_dir, save)
    if "loraxbench" in steps:
        split = loraxbench.load()
        embedder = engine.CachedEmbedder(model, loraxbench_vectors(model, cache_dir, split))
        save("loraxbench", loraxbench.run(embedder, split, SEED), loraxbench.header(split, SEED))
    if "aksara" in steps:
        log(f"{model}: reading LoraxBench sentences written in script")
        split = loraxbench.load()
        loaded = engine.load(model, cache_dir, threads=ENCODE_THREADS)
        save("aksara", aksara.run(loaded, split, SEED), aksara.header(split, SEED))
        del loaded
        gc.collect()
    if "cost" in steps:
        log(f"{model}: measuring cost")
        found = cost.run(model, cache_dir, SEED)
        default = engine.default_model()
        if model != default and not engine.is_baseline(model):
            # Times differ a lot between machines, even of one CPU name, so the
            # default model is measured beside every other one, for scale.
            log(f"{model}: measuring {default} on the same machine")
            found["default_on_this_machine"] = {
                "model": default,
                **cost.run(default, cache_dir, SEED),
            }
        save("cost", found)


def second_step_models(step: str) -> list[str]:
    """The models a step of issue #367 runs for when none is named."""
    references = [engine.default_model(), SECOND_REFERENCE] if step == "second_look" else []
    return [*second_models.SECOND_MODELS, *references]


def evaluate_second(model: str, step: str, cache_dir: str | None) -> None:
    """One step of issue #367, for a second model or for an embedding model as a reference."""
    path = RESULTS_DIR / f"{step}.json"
    env = environment.describe()
    if not second_models.is_second(model):
        if step != "second_look":
            raise ValueError(f"{step} runs only for {', '.join(second_models.SECOND_MODELS)}")
        log(f"{model}: ranking the pairs of the synthetic Wikithon, as a reference")
        card = engine.model_card(model)
        loaded = engine.load(model, cache_dir, threads=ENCODE_THREADS)
        result = second_look.reference(loaded, SEED)
    elif step == "second_look_cost":
        card = second_models.model_card(model)
        result = second_look_cost.run(model, cache_dir)
    else:
        card = second_models.model_card(model)
        valid = load_split("valid")
        probe = second_look_parity.probe_pairs(valid, SEED)
        scores = read_json(RESULTS_DIR / "second_look_upstream.json")["models"][model]["scores"]
        upstream = np.array(scores, dtype=np.float64)
        if step == "second_look_parity":
            entries = read_json(path)["models"] if path.exists() else {}
            earlier = entries[model]["result"]["runs"] if model in entries else []
            found = second_look_parity.check(model, probe, upstream, cache_dir, ENCODE_THREADS)
            result = second_look_parity.result(model, earlier, found)
        else:
            # Each thread reads a pair of its own, which is faster than sharing one pair.
            reader = second_models.load(model, cache_dir, threads=1, workers=ENCODE_THREADS)
            here = second_look_parity.here(reader, probe, upstream)
            loaded = engine.load(engine.default_model(), cache_dir, threads=ENCODE_THREADS)
            measured = second_look.run(loaded, reader, load_split("test"), valid, SEED, log)
            result = {"file_on_this_machine": here, **measured}
    update_model(path, HEADERS[step], model, {"model": card, "environment": env, "result": result})
    log(f"{model}: {step} written")


def write_summary(cache_dir: str | None = None) -> None:
    summary = summary_step.build()
    write_json(RESULTS_DIR / "summary.json", summary)
    model = summary["recommended"]["model"]
    test = load_split("test")
    memo = text_vectors(model, cache_dir, ablation.nusax_dictionary())
    vectors = by_language(engine.CachedEmbedder(model, memo), test, test.languages, "centred")
    card = engine.model_card(model)
    chosen = next(row for row in summary["models"] if row["name"] == model)
    data = explorer.build(test, vectors, card, chosen["translation_threshold"]["centred"], SEED)
    write_json(RESULTS_DIR / "explorer.json", data, compact=True, digits=3)
    log(f"summary and explorer written for {model}")


def remove_after_run(model: str, cache_dir: str | None) -> None:
    """Delete a model from the cache, unless it is the engine's default or needs no files."""
    if second_models.is_second(model):
        freed = second_models.remove(second_models.files(model), cache_dir)
    elif (
        model != engine.default_model()
        and not engine.is_baseline(model)
        and engine.cached(model, cache_dir)
    ):
        freed = engine.remove(model, cache_dir)
    else:
        return
    log(f"{model}: removed from the model cache ({freed / 1e6:.0f} MB)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="benang-merah-eval", description=(__doc__ or "").splitlines()[0]
    )
    parser.add_argument("step", choices=("all", *MODEL_STEPS, *SECOND_STEPS, "summary", "report"))
    parser.add_argument("--models", help="comma separated registry names (default: every model)")
    parser.add_argument("--cache-dir", help="model cache folder (default: the engine's)")
    parser.add_argument(
        "--keep-models", action="store_true", help="do not delete models after their run"
    )
    parser.add_argument(
        "--no-summary", action="store_true", help="with all: skip summary.json and explorer.json"
    )
    parser.add_argument(
        "--write", action="store_true", help="with report: refresh the tables in the write-up"
    )
    args = parser.parse_args(argv)
    if args.step == "report":
        report.main(write=args.write)
        return 0
    if args.step in SECOND_STEPS:
        for model in args.models.split(",") if args.models else second_step_models(args.step):
            evaluate_second(model, args.step, args.cache_dir)
            if not args.keep_models:
                remove_after_run(model, args.cache_dir)
        log("DONE")
        return 0

    models = args.models.split(",") if args.models else engine.evaluated_models()
    steps = MODEL_STEPS if args.step == "all" else (args.step,)
    if args.step != "summary":
        for model in models:
            evaluate_model(model, steps, args.cache_dir)
            if not args.keep_models:
                remove_after_run(model, args.cache_dir)
    if args.step == "summary" or (args.step == "all" and not args.no_summary):
        write_summary(args.cache_dir)
    log("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
