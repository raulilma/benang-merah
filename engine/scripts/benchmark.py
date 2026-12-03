"""Measure the time and peak memory of grouping, for the engine README.

Every run starts a fresh Python process, so its peak memory covers one whole
grouping from start to finish: imports, model loading, embedding, grouping
and writing the JSON. There are two inputs:

* ``synthetic``: the 72 responses in data/synthetic/.
* ``1000``: 1,000 responses made by recombining sentences of the synthetic
  answers with a fixed seed. Each new response copies the language fields of
  a random synthetic response and fills each field with one to three random
  sentences in that language. The result reads as nonsense; it exists only
  to time a larger input.

Each input is run ``--repeat`` times; the README quotes the median.

Usage, from engine/ (the model must be downloaded already)::

    uv run python scripts/benchmark.py --model e5-small --threads 2 \\
        --output benchmarks/cpu.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import random
import re
import resource
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime, timedelta
from importlib import metadata
from pathlib import Path
from typing import Any

ENGINE = Path(__file__).resolve().parents[1]
SYNTHETIC = ENGINE.parent / "data" / "synthetic"
SEED = 2027
FIXED_TIME = datetime(2026, 12, 3, 15, 0, tzinfo=UTC)
"""A fixed generated_at, so the output of repeated runs can be compared byte for byte."""
LARGE = 1000
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_THREAD_VARIABLES = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
)


def recombined(count: int, seed: int = SEED) -> list[dict[str, Any]]:
    """``count`` response records built from sentences of the synthetic answers."""
    wikithon = json.loads((SYNTHETIC / "wikithon.json").read_text(encoding="utf-8"))["id"]
    lines = (SYNTHETIC / "responses.jsonl").read_text(encoding="utf-8").splitlines()
    pools: dict[str, list[str]] = {}
    layouts: list[list[str]] = []
    for line in lines:
        if not line.strip():
            continue
        fields = {k: v.strip() for k, v in json.loads(line)["text"].items() if v.strip()}
        if not fields:
            continue
        layouts.append(list(fields))
        for lang, text in fields.items():
            pools.setdefault(lang, []).extend(s for s in _SENTENCE.split(text) if s)
    rng = random.Random(seed)
    start = datetime.fromisoformat("2026-11-17T08:00:00+07:00")
    records = []
    for n in range(count):
        text = {
            lang: " ".join(rng.sample(pools[lang], k=min(rng.randint(1, 3), len(pools[lang]))))
            for lang in rng.choice(layouts)
        }
        created = (start + timedelta(minutes=7 * n)).isoformat()
        records.append(
            {"id": f"bench_{n:04d}", "wikithon": wikithon, "text": text, "created": created}
        )
    return records


def peak_rss_bytes() -> int:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(peak if sys.platform == "darwin" else peak * 1024)  # Linux reports KiB


def run_child(responses_path: str, model: str, threads: int | None) -> dict[str, Any]:
    """One grouping run, in this process. Prints its measurements as JSON."""
    wall0, cpu0 = time.perf_counter(), time.process_time()
    from benang_merah.dictionary import load_dictionary
    from benang_merah.embed import load_embedder
    from benang_merah.pipeline import Options, build_document
    from benang_merah.responses import load_responses, load_wikithon

    responses = load_responses(responses_path)
    wikithon = load_wikithon(SYNTHETIC / "wikithon.json")
    dictionary = load_dictionary(SYNTHETIC / "dictionary.tsv")
    wall1, cpu1 = time.perf_counter(), time.process_time()
    embedder = load_embedder(model, threads=threads)
    wall2, cpu2 = time.perf_counter(), time.process_time()
    embedded = 0
    encode = embedder.encode

    def counting(texts: Any, batch_size: int = 32) -> Any:
        nonlocal embedded
        embedded += len(texts)
        return encode(texts, batch_size=batch_size)

    embedder.encode = counting  # type: ignore[method-assign]
    options = Options(dictionary=dictionary)
    doc = build_document(responses, wikithon, embedder, options, generated_at=FIXED_TIME)
    text = json.dumps(doc, ensure_ascii=False, indent=2)
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "out.clusters.json").write_text(text, encoding="utf-8")
    wall3, cpu3 = time.perf_counter(), time.process_time()
    return {
        "responses": len(responses),
        "texts_embedded": embedded,
        "groups": len(doc["groups"]),
        "unique": doc["summary"]["responses_unique"],
        "flagged": doc["summary"]["responses_flagged"],
        "threshold": doc["generator"]["settings"]["threshold"]["value"],
        "seconds": {
            phase: {"wall": round(wall, 3), "cpu": round(cpu, 3)}
            for phase, wall, cpu in (
                ("imports_and_input", wall1 - wall0, cpu1 - cpu0),
                ("model_load", wall2 - wall1, cpu2 - cpu1),
                ("grouping", wall3 - wall2, cpu3 - cpu2),
                ("total", wall3 - wall0, cpu3 - cpu0),
            )
        },
        "peak_rss_mb": round(peak_rss_bytes() / 1e6, 1),
        "output_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }


def cpu_name() -> str:
    if sys.platform == "darwin":
        found = subprocess.run(
            ["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True
        )
        return found.stdout.strip()
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        for line in cpuinfo.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor()


def machine(threads: int | None) -> dict[str, Any]:
    versions = {
        name: metadata.version(name)
        for name in ("benang-merah", "onnxruntime", "numpy", "scipy", "tokenizers")
    }
    return {
        "cpu": cpu_name(),
        "logical_cores": os.cpu_count(),
        "system": f"{platform.system()} {platform.release()} {platform.machine()}",
        "os_version": platform.mac_ver()[0] or platform.version(),
        "python": {
            "implementation": platform.python_implementation(),
            "version": platform.python_version(),
            "build": platform.python_build()[1],
            "compiler": platform.python_compiler(),
        },
        "packages": versions,
        "threads": threads,
        "load_average_at_start": [round(x, 1) for x in os.getloadavg()],
    }


def summarise(runs: list[dict[str, Any]]) -> dict[str, Any]:
    first = runs[0]
    phases = first["seconds"].keys()
    return {
        "case": first["case"],
        "responses": first["responses"],
        "texts_embedded": first["texts_embedded"],
        "groups": first["groups"],
        "unique": first["unique"],
        "flagged": first["flagged"],
        "median_seconds": {
            phase: {
                kind: round(statistics.median(r["seconds"][phase][kind] for r in runs), 2)
                for kind in ("wall", "cpu")
            }
            for phase in phases
        },
        "median_peak_rss_mb": round(statistics.median(r["peak_rss_mb"] for r in runs), 1),
        "identical_output": len({r["output_sha256"] for r in runs}) == 1,
    }


def table(summary: list[dict[str, Any]]) -> str:
    rows = [
        "| Input | Responses | Texts embedded | Wall time | CPU time | Peak memory |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for item in summary:
        total = item["median_seconds"]["total"]
        memory = item["median_peak_rss_mb"]
        rows.append(
            f"| {item['case']} | {item['responses']:,} | {item['texts_embedded']:,} "
            f"| {total['wall']:.1f} s | {total['cpu']:.1f} s | {memory:.0f} MB |"
        )
    return "\n".join(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--model", default="e5-small")
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--child", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.child:
        result = run_child(args.child, args.model, args.threads)
        print(json.dumps(result))
        return 0

    about = machine(args.threads)
    env = dict(os.environ)
    env.update({name: str(args.threads) for name in _THREAD_VARIABLES})
    runs: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as folder:
        large = Path(folder) / "responses.jsonl"
        large.write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recombined(LARGE)),
            encoding="utf-8",
        )
        cases = {"synthetic": SYNTHETIC / "responses.jsonl", f"{LARGE:,} recombined": large}
        for case, path in cases.items():
            for attempt in range(args.repeat):
                command = [
                    sys.executable,
                    __file__,
                    "--child",
                    str(path),
                    "--model",
                    args.model,
                    "--threads",
                    str(args.threads),
                ]
                done = subprocess.run(command, env=env, capture_output=True, text=True, check=True)
                result = json.loads(done.stdout.strip().splitlines()[-1])
                runs.append({"case": case, "attempt": attempt + 1, **result})
                print(f"{case} run {attempt + 1}: {result['seconds']['total']}", file=sys.stderr)

    summary = [summarise([r for r in runs if r["case"] == case]) for case in cases]
    report = {
        "script": "engine/scripts/benchmark.py",
        "model": args.model,
        "seed": SEED,
        "machine": {**about, "load_average_at_end": [round(x, 1) for x in os.getloadavg()]},
        "summary": summary,
        "runs": runs,
    }
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(table(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
