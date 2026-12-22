"""Which ONNX file of a second model to use (issue #367), decided before any measure.

As for the engine's registry, it is the smallest export that still matches the
model its authors published. The upstream model is run once with
``transformers`` by ``scripts/upstream_scores.py``, on the 400 pairs of
:func:`probe_pairs`: NusaX validation sentences, 200 translations and 200
different sentences, each pair in two of the focus languages, read in one
order. An export matches when the Pearson correlation of its scores with the
upstream model's is at least :data:`MATCH`.

Exports are tried in the order fixed in the issue: 8-bit, 16-bit, 32-bit. Some
8-bit files lose accuracy on a CPU without VNNI instructions, so both 8-bit
files are always checked, the check runs on more than one kind of CPU, and
each run is kept. The export used is the first one that passed on every CPU
it was checked on (:func:`choose`). A larger file is only checked where no
smaller one passed.
"""

from __future__ import annotations

import itertools
import time
from collections.abc import Mapping, Sequence
from importlib import metadata
from typing import Any

import numpy as np
from benang_merah.machine import cpu_features, cpu_name

from benang_merah_eval import second_models
from benang_merah_eval.nusax import SETTINGS, Split

PAIRS = 200
"""Pairs of each kind: translations, and different sentences."""
MATCH = 0.98
"""The least correlation with the upstream model's scores."""


def probe_pairs(valid: Split, seed: int) -> list[tuple[str, str]]:
    """The pairs that are read: translations first, then different sentences."""
    combinations = list(itertools.combinations(SETTINGS["focus"], 2))
    count = len(valid)
    rng = np.random.default_rng(seed)
    found = []
    for translations in (True, False):
        for _ in range(PAIRS):
            first, second = combinations[int(rng.integers(len(combinations)))]
            left = int(rng.integers(count))
            right = left if translations else (left + int(rng.integers(1, count))) % count
            found.append((valid.texts[first][left], valid.texts[second][right]))
    return found


def compare(found: np.ndarray, upstream: np.ndarray) -> dict[str, Any]:
    """How far an export's scores are from the upstream model's."""
    if not np.all(np.isfinite(found)):
        return {"pearson": None, "passes": False, "problem": "scores that are not numbers"}
    pearson = float(np.corrcoef(found, upstream)[0, 1])
    return {
        "pearson": pearson,
        "largest_difference": float(np.max(np.abs(found - upstream))),
        "passes": bool(pearson >= MATCH),
    }


def check(
    name: str,
    pairs: Sequence[tuple[str, str]],
    upstream: np.ndarray,
    cache_dir: second_models.CacheDir,
    threads: int,
) -> dict[str, Any]:
    """Every export of one second model, tried in order on this machine."""
    model = second_models.get(name)
    checks: list[dict[str, Any]] = []
    for export in model.candidates:
        if export.bits > 8 and any(found["passes"] for found in checks):
            break
        entry: dict[str, Any] = second_models.describe_export(export)
        try:
            reader = second_models.OnnxPairReader(model, export, cache_dir, threads=threads)
            entry["graph_optimization"] = reader.graph_optimization
            started = time.perf_counter()
            found = reader.read(pairs)
            entry["milliseconds_per_pair"] = 1000 * (time.perf_counter() - started) / len(pairs)
            entry.update(compare(found, upstream))
            del reader
        except Exception as error:  # an export that cannot run is a result, not a crash
            problem = str(error).strip().splitlines()[0] if str(error).strip() else "no message"
            entry.update(pearson=None, passes=False, problem=f"{type(error).__name__}: {problem}")
        checks.append(entry)
        if not entry["passes"]:
            second_models.remove(export.files, cache_dir)
    return {
        "cpu": cpu_name(),
        "cpu_features": cpu_features(),
        "onnxruntime": metadata.version("onnxruntime"),
        "threads": threads,
        "checks": checks,
    }


def choose(name: str, runs: Sequence[Mapping[str, Any]]) -> str | None:
    """The first export, in the order of the issue, that passed in every run that checked it."""
    for export in second_models.get(name).candidates:
        passed = [
            found["passes"]
            for run in runs
            for found in run["checks"]
            if (found["repo"], found["path"]) == (export.onnx.repo, export.path)
        ]
        if passed and all(passed):
            return export.path
    return None


def result(
    name: str, earlier: Sequence[Mapping[str, Any]], run: Mapping[str, Any]
) -> dict[str, Any]:
    """The entry of the results file: every run so far, and the export they choose together."""
    runs = [*earlier, run]
    return {"pairs": 2 * PAIRS, "match": MATCH, "runs": runs, "chosen": choose(name, runs)}


def here(
    reader: second_models.PairReader, pairs: Sequence[tuple[str, str]], upstream: np.ndarray
) -> dict[str, Any]:
    """The same comparison for the chosen export on the machine of a measuring run."""
    return {
        **compare(reader.read(pairs), upstream),
        "cpu": cpu_name(),
        "cpu_features": cpu_features(),
    }
