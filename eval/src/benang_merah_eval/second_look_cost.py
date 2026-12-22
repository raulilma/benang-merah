"""What a second look costs on a small server (issue #367, measure d).

One fresh process with 2 threads groups the 1,000 recombined proposals of the
engine's own benchmark (``engine/scripts/benchmark.py``) from start to finish:

1. ``e5-small`` runs the engine's pipeline as it ships: it reads the file,
   flags, embeds, centres and groups.
2. ``e5-small`` is released, so the two models are never in memory together.
3. The second model loads and reads the nearest pairs, one call per pair of
   texts and order, without keeping scores of texts it has met before.
4. The engine's grouping runs again on the new similarities.

The time runs from the start of the process, so it counts the imports and
loading both models, but no download. The peak memory is the largest resident
set size of the process, the number a server's limit applies to; on Linux it
is also kept for each stage. Three runs are made and their median counts, or
one run when the first takes more than :data:`ONE_RUN_SECONDS`. The shipped
rule runs beside it on the same machine, for scale.

Run one measurement by hand with:
    python -m benang_merah_eval.second_look_cost NAME --input FILE --threads 2
"""

from __future__ import annotations

import argparse
import contextlib
import ctypes
import gc
import importlib.util
import json
import re
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from benang_merah_eval import cost
from benang_merah_eval.jsonio import read_json
from benang_merah_eval.paths import EVAL_ROOT, RESULTS_DIR

THREADS = 2
REPEATS = 3
ONE_RUN_SECONDS = 20 * 60
"""A first run longer than this is the only one."""
MAX_SECONDS = 10 * 60
"""Pass criterion 5."""
MAX_PEAK_BYTES = 1_000_000_000
"""Pass criterion 4."""
BENCHMARK = EVAL_ROOT.parent / "engine" / "scripts" / "benchmark.py"
_STATUS = Path("/proc/self/status")
_CLEAR = Path("/proc/self/clear_refs")


def recombined() -> list[dict[str, Any]]:
    """The 1,000 recombined proposals of the engine's benchmark, by its own code."""
    spec = importlib.util.spec_from_file_location("engine_benchmark", BENCHMARK)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {BENCHMARK}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    found: list[dict[str, Any]] = module.recombined(module.LARGE)
    return found


# Memory.


def _status(field: str) -> int | None:
    """A field of /proc/self/status that is given in kB, in bytes. None without /proc."""
    try:
        text = _STATUS.read_text(encoding="utf-8")
    except OSError:
        return None
    found = re.search(rf"^{field}:\s+(\d+) kB$", text, re.MULTILINE)
    return int(found.group(1)) * 1024 if found else None


class Stages:
    """The peak resident memory of each stage of a run, and of the whole run."""

    def __init__(self) -> None:
        self.peaks: dict[str, int] = {}
        self.peak = 0

    def end(self, stage: str) -> None:
        """Note the peak since the last stage ended, and start again from here."""
        peak = _status("VmHWM") or cost.peak_memory_bytes()
        self.peaks[stage] = peak
        self.peak = max(self.peak, peak)
        with contextlib.suppress(OSError):
            _CLEAR.write_text("5", encoding="ascii")  # sets VmHWM to what is resident now


def release_memory() -> None:
    """Give memory that Python and the C library no longer use back to the system."""
    gc.collect()
    if sys.platform == "linux":
        ctypes.CDLL("libc.so.6").malloc_trim(0)


# One run, in a process of its own.


def measure(
    name: str | None, source: Path, threads: int, cache_dir: str | None, started: float
) -> dict[str, Any]:
    """Group the proposals of ``source`` with second model ``name``, or as shipped with None."""
    from benang_merah_eval import engine, rules, second_look, second_models

    stages = Stages()
    seconds: dict[str, float] = {}
    last = started

    def end(stage: str) -> None:
        nonlocal last
        now = time.time()
        seconds[stage] = now - last
        last = now
        stages.end(stage)

    responses = engine.wikithon_responses(source)
    found_wikithon = rules.wikithon()
    end("start")
    embedder = engine.load(engine.default_model(), cache_dir, threads=threads)
    case, document = rules.pipeline_case(responses, found_wikithon, embedder)
    out: dict[str, Any] = {
        "threads": threads,
        "proposals": len(responses),
        "compared": len(case.responses),
        "groups_as_shipped": len(document["groups"]),
    }
    end("first_model")
    if name is not None:
        entry = read_json(RESULTS_DIR / "second_look.json")["models"].get(name)
        if entry is None:
            raise RuntimeError(f"no line for {name}: run the second_look step first")
        floor = rules.shipped_floor(case, rules.Context(embedder, {}, 0))
        lines = second_look.lines_from(entry["result"])
        del embedder, document
        release_memory()
        out["memory_after_release_bytes"] = _status("VmRSS")
        end("release")
        reader = second_models.load(name, cache_dir, threads=threads)
        end("second_model_load")
        sims, pairs = second_look.SecondLook(reader, lines).similarities(case)
        end("reading")
        labels, _ = second_look.group_similarities(sims, floor, case.copies)
        out.update(
            pairs_read=len(pairs),
            model_calls=reader.calls,
            mean_tokens=reader.tokens / max(reader.calls, 1),
            groups=rules.sizes_of(labels)["groups"],
        )
        end("grouping")
    out["seconds"] = {**seconds, "total": last - started}
    out["peak_memory_by_stage_bytes"] = stages.peaks
    out["peak_memory_bytes"] = stages.peak
    return out


def _in_new_process(
    name: str | None, source: Path, threads: int, cache_dir: str | None
) -> dict[str, Any]:
    command = [sys.executable, "-m", "benang_merah_eval.second_look_cost", name or "shipped"]
    command += ["--input", str(source), "--threads", str(threads)]
    if cache_dir:
        command += ["--cache-dir", cache_dir]
    command += ["--started", repr(time.time())]
    done = subprocess.run(command, stdout=subprocess.PIPE, text=True, check=True)
    found: dict[str, Any] = json.loads(done.stdout.strip().splitlines()[-1])
    return found


def summarise(runs: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The median time and peak of the runs, and pass criteria 4 and 5 on them."""
    seconds = statistics.median(run["seconds"]["total"] for run in runs)
    peak = int(statistics.median(run["peak_memory_bytes"] for run in runs))
    return {
        "seconds": seconds,
        "peak_memory_bytes": peak,
        "under_1_gb": peak < MAX_PEAK_BYTES,
        "under_10_minutes": seconds < MAX_SECONDS,
        "runs": [dict(run) for run in runs],
    }


def run(name: str, cache_dir: str | None) -> dict[str, Any]:
    """Measure second model ``name``, and the shipped rule on the same machine."""
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "responses.jsonl"
        source.write_text(
            "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in recombined()),
            encoding="utf-8",
        )
        found: dict[str, Any] = {}
        for key, second in (("shipped", None), ("second_look", name)):
            runs = [_in_new_process(second, source, THREADS, cache_dir)]
            while len(runs) < REPEATS and runs[0]["seconds"]["total"] <= ONE_RUN_SECONDS:
                runs.append(_in_new_process(second, source, THREADS, cache_dir))
            found[key] = summarise(runs)
    return {
        "limits": {"seconds": MAX_SECONDS, "peak_memory_bytes": MAX_PEAK_BYTES},
        "threads": THREADS,
        **found,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("name", help='a second model, or "shipped" for the engine as it is')
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--threads", type=int, default=THREADS)
    parser.add_argument("--cache-dir")
    parser.add_argument("--started", type=float, help="when the process was started (Unix time)")
    args = parser.parse_args(argv)
    found = measure(
        None if args.name == "shipped" else args.name,
        args.input,
        args.threads,
        args.cache_dir,
        args.started or time.time(),
    )
    print(json.dumps(found))
    return 0


if __name__ == "__main__":
    sys.exit(main())
