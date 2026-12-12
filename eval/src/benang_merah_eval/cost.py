"""Experiment e: what a model costs on CPU.

The main measurement is the time to encode 1,000 NusaX test sentences with
ONNX Runtime limited to 1 thread and to 2 threads (a small droplet), with the
peak memory and the size of the model files. Texts are encoded one at a time,
as the engine ships. Each measurement runs in a fresh Python process, so the
peak memory belongs to one model and one setting.

Wikithon proposals can be much longer than a NusaX sentence, and memory grows
with the number of tokens encoded at once, so a second, smaller measurement
encodes 100 paragraphs of eight consecutive test sentences with 2 threads,
one at a time (the engine's default) and in batches of 32 (its default before
issue #28), to show what the batch size does to the peak.

Run a single measurement by hand with:
    python -m benang_merah_eval.cost e5-small --threads 1
"""

from __future__ import annotations

import argparse
import json
import os
import resource
import statistics
import subprocess
import sys
import time
from typing import Any

import numpy as np
from benang_merah.embed import DEFAULT_BATCH_SIZE

from benang_merah_eval.nusax import Split, load_split

SENTENCES = 1000
PARAGRAPHS = 100
PARAGRAPH_SENTENCES = 8
THREADS = (1, 2)
REPEATS = 3
WARM_UP = 32
BATCH_SIZE = DEFAULT_BATCH_SIZE
PARAGRAPH_BATCH_SIZES = (DEFAULT_BATCH_SIZE, 32)


def sample_sentences(split: Split, seed: int, count: int = SENTENCES) -> list[str]:
    """A fixed sample of sentences drawn from every language of the split."""
    pool = [(lang, index) for lang in split.languages for index in range(len(split))]
    chosen = np.sort(np.random.default_rng(seed).choice(len(pool), size=count, replace=False))
    return [split.texts[pool[k][0]][pool[k][1]] for k in chosen]


def sample_paragraphs(split: Split, seed: int, count: int = PARAGRAPHS) -> list[str]:
    """A fixed sample of paragraphs, each eight consecutive sentences in one language."""
    starts = range(0, len(split) - PARAGRAPH_SENTENCES + 1, PARAGRAPH_SENTENCES)
    pool = [(lang, start) for lang in split.languages for start in starts]
    chosen = np.sort(np.random.default_rng(seed).choice(len(pool), size=count, replace=False))
    return [
        " ".join(split.texts[pool[k][0]][pool[k][1] : pool[k][1] + PARAGRAPH_SENTENCES])
        for k in chosen
    ]


WORKLOADS = {"sentences": sample_sentences, "paragraphs": sample_paragraphs}


def peak_rss_bytes() -> int:
    """Peak resident set size of this process (macOS reports bytes, Linux kibibytes)."""
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(peak if sys.platform == "darwin" else peak * 1024)


# struct rusage_info_v4 from <sys/resource.h>: a 16 byte UUID, then 64-bit counters.
_RUSAGE_INFO_V4 = 4
_RUSAGE_V4_FIELDS = (
    "user_time",
    "system_time",
    "pkg_idle_wkups",
    "interrupt_wkups",
    "pageins",
    "wired_size",
    "resident_size",
    "phys_footprint",
    "proc_start_abstime",
    "proc_exit_abstime",
    "child_user_time",
    "child_system_time",
    "child_pkg_idle_wkups",
    "child_interrupt_wkups",
    "child_pageins",
    "child_elapsed_abstime",
    "diskio_bytesread",
    "diskio_byteswritten",
    "cpu_time_qos_default",
    "cpu_time_qos_maintenance",
    "cpu_time_qos_background",
    "cpu_time_qos_utility",
    "cpu_time_qos_legacy",
    "cpu_time_qos_user_initiated",
    "cpu_time_qos_user_interactive",
    "billed_system_time",
    "serviced_system_time",
    "logical_writes",
    "lifetime_max_phys_footprint",
    "instructions",
    "cycles",
    "billed_energy",
    "serviced_energy",
    "interval_max_phys_footprint",
    "runnable_time",
)


def peak_footprint_bytes() -> int | None:
    """Peak physical footprint of this process on macOS, else None.

    The footprint counts memory that macOS has compressed as well as resident
    pages, so it does not shrink when the machine is under memory pressure,
    unlike the resident set size.
    """
    if sys.platform != "darwin":
        return None
    import ctypes

    class RusageInfoV4(ctypes.Structure):
        _fields_ = [("uuid", ctypes.c_uint8 * 16)] + [
            (name, ctypes.c_uint64) for name in _RUSAGE_V4_FIELDS
        ]

    info = RusageInfoV4()
    libc = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
    if libc.proc_pid_rusage(os.getpid(), _RUSAGE_INFO_V4, ctypes.byref(info)) != 0:
        return None
    return int(info.lifetime_max_phys_footprint)


def peak_memory_bytes() -> int:
    """The larger of the peak resident set size and, on macOS, the peak physical footprint."""
    return max(peak_rss_bytes(), peak_footprint_bytes() or 0)


def measure(
    model: str,
    threads: int,
    cache_dir: str | None,
    seed: int,
    repeats: int,
    workload: str = "sentences",
    batch_size: int = BATCH_SIZE,
) -> dict[str, Any]:
    """One measurement, meant to run in its own process."""
    # Imported before the baseline, so the runtime itself is not counted as model memory.
    import onnxruntime  # noqa: F401
    import tokenizers  # noqa: F401

    from benang_merah_eval import engine

    texts = WORKLOADS[workload](load_split("test"), seed)
    load_before = os.getloadavg()[0]
    baseline = peak_memory_bytes()
    started = time.perf_counter()
    embedder = engine.load(model, cache_dir, threads=threads)
    load_seconds = time.perf_counter() - started
    after_load = peak_memory_bytes()
    embedder.encode(texts[:WARM_UP], batch_size=batch_size)
    runs = []
    for _ in range(repeats):
        started = time.perf_counter()
        embedder.encode(texts, batch_size=batch_size)
        runs.append(time.perf_counter() - started)
    peak_rss = peak_rss_bytes()
    peak = max(peak_rss, peak_footprint_bytes() or 0)
    median = statistics.median(runs)
    counts = engine.token_counts(model, texts, cache_dir)
    return {
        "workload": workload,
        "threads": threads,
        "texts": len(texts),
        "batch_size": batch_size,
        "mean_characters": float(np.mean([len(t) for t in texts])),
        "mean_tokens": float(np.mean(counts)) if counts else None,
        "load_seconds": load_seconds,
        "encode_seconds": runs,
        "encode_seconds_median": median,
        "texts_per_second": len(texts) / median,
        "baseline_memory_bytes": baseline,
        "memory_after_load_bytes": after_load,
        "peak_memory_bytes": peak,
        "peak_rss_bytes": peak_rss,
        "load_average_1min": {"before": load_before, "after": os.getloadavg()[0]},
    }


def _measure_in_new_process(
    model: str,
    threads: int,
    cache_dir: str | None,
    seed: int,
    repeats: int,
    workload: str,
    batch_size: int = BATCH_SIZE,
) -> dict[str, Any]:
    command = [sys.executable, "-m", "benang_merah_eval.cost", model, "--threads", str(threads)]
    command += ["--seed", str(seed), "--repeats", str(repeats), "--workload", workload]
    command += ["--batch-size", str(batch_size)]
    if cache_dir:
        command += ["--cache-dir", cache_dir]
    out = subprocess.run(command, capture_output=True, text=True, check=True)
    result: dict[str, Any] = json.loads(out.stdout.strip().splitlines()[-1])
    return result


def _onnx_bytes(card: dict[str, Any]) -> int | None:
    """The size of the ONNX export, with the weights file beside it if it has one."""
    found = card.get("onnx")
    if found is None:
        return None
    return int(found["bytes"]) + int(found.get("data", {}).get("bytes", 0))


def run(model: str, cache_dir: str | None, seed: int, repeats: int = REPEATS) -> dict[str, Any]:
    """Measure ``model`` per thread setting, and on paragraphs per batch size, in new processes."""
    from benang_merah_eval import engine

    card = engine.model_card(model)
    threads = {
        str(n): _measure_in_new_process(model, n, cache_dir, seed, repeats, "sentences")
        for n in THREADS
    }
    paragraphs = {
        str(size): _measure_in_new_process(model, 2, cache_dir, seed, 1, "paragraphs", size)
        for size in PARAGRAPH_BATCH_SIZES
    }
    return {
        "onnx_bytes": _onnx_bytes(card),
        "download_bytes": card["download_bytes"],
        "threads": threads,
        "paragraphs": paragraphs,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("model")
    parser.add_argument("--threads", type=int, required=True)
    parser.add_argument("--cache-dir")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--repeats", type=int, default=REPEATS)
    parser.add_argument("--workload", choices=sorted(WORKLOADS), default="sentences")
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    args = parser.parse_args(argv)
    result = measure(
        args.model,
        args.threads,
        args.cache_dir,
        args.seed,
        args.repeats,
        args.workload,
        args.batch_size,
    )
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
