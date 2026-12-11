"""See where the automatic threshold lands on different machines, from saved vectors.

``save`` groups the synthetic Wikithon with the engine, as the command line
does with the synthetic dictionary, and writes the response vectors that the
engine hands to its grouping step to a ``.npz`` file, with the response ids,
the CPU, its vector instruction flags and the ONNX Runtime version. With
``--input 1000`` it does the same for the 1,000 recombined responses of
scripts/benchmark.py. The benchmark workflow runs ``save`` on every runner.

``compare`` reads saved files from any number of machines. For each it prints
the threshold the engine chooses, the grouping at every step of the grid
around it, and then which machines end up with the same groups. Grouping
saved vectors gives exactly what the engine would give on the machine that
made them: everything after the model runs in double precision.

Usage, from engine/ (the model must be downloaded already)::

    uv run python scripts/threshold_scan.py save --model e5-small -o mac.npz
    uv run python scripts/threshold_scan.py compare mac.npz runner-1.npz runner-2.npz
"""

from __future__ import annotations

import argparse
import itertools
import json
import sys
import tempfile
from importlib import metadata
from pathlib import Path
from typing import Any

import numpy as np

from benang_merah import grouping, pipeline
from benang_merah.machine import cpu_features, cpu_name

ENGINE = Path(__file__).resolve().parents[1]
SYNTHETIC = ENGINE.parent / "data" / "synthetic"


def save(args: argparse.Namespace) -> int:
    from benang_merah.dictionary import load_dictionary
    from benang_merah.embed import load_embedder
    from benang_merah.responses import load_responses, load_wikithon

    captured: dict[str, Any] = {}
    engine_vectors = pipeline.response_vectors

    def recording(pool: Any, *rest: Any, **options: Any) -> np.ndarray:
        found: np.ndarray = engine_vectors(pool, *rest, **options)
        captured["ids"] = [response.id for response in pool]
        captured["vectors"] = found
        return found

    pipeline.response_vectors = recording  # type: ignore[assignment]
    with tempfile.TemporaryDirectory() as folder:
        source = SYNTHETIC / "responses.jsonl"
        if args.input == "1000":
            sys.path.insert(0, str(Path(__file__).parent))
            from benchmark import LARGE, recombined

            source = Path(folder) / "responses.jsonl"
            source.write_text(
                "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recombined(LARGE)),
                encoding="utf-8",
            )
        doc = pipeline.build_document(
            load_responses(source),
            load_wikithon(SYNTHETIC / "wikithon.json"),
            load_embedder(args.model),
            pipeline.Options(dictionary=load_dictionary(SYNTHETIC / "dictionary.tsv")),
        )
    np.savez_compressed(
        args.output,
        ids=np.array(captured["ids"]),
        vectors=captured["vectors"],
        cpu=np.array(cpu_name()),
        features=np.array(" ".join(cpu_features())),
        flags=np.array(all_flags()),
        onnxruntime=np.array(metadata.version("onnxruntime")),
        model=np.array(args.model),
    )
    summary = doc["summary"]
    print(
        f"{cpu_name()}: {len(captured['ids'])} responses grouped, threshold "
        f"{doc['generator']['settings']['threshold']['value']}, {len(doc['groups'])} groups, "
        f"{summary['responses_unique']} unique"
    )
    return 0


def all_flags() -> str:
    """Every flag the CPU reports on Linux, to look for the one that changes the result."""
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        for line in cpuinfo.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith(("flags", "Features")):
                return line.split(":", 1)[1].strip()
    return ""


def load(path: Path) -> dict[str, Any]:
    with np.load(path, allow_pickle=False) as data:
        return {key: data[key] for key in data.files}


def partition(ids: list[str], labels: np.ndarray) -> frozenset[frozenset[str]]:
    by_label: dict[int, set[str]] = {}
    for response, label in zip(ids, labels, strict=True):
        by_label.setdefault(int(label), set()).add(response)
    return frozenset(frozenset(members) for members in by_label.values() if len(members) > 1)


def pairs(groups: frozenset[frozenset[str]]) -> set[tuple[str, str]]:
    return {pair for members in groups for pair in itertools.combinations(sorted(members), 2)}


def compare(args: argparse.Namespace) -> int:
    chosen: dict[str, frozenset[frozenset[str]]] = {}
    for path in args.files:
        data = load(path)
        ids = [str(i) for i in data["ids"]]
        found = grouping.group(data["vectors"], "auto", None)
        sims = found.sims
        tree = grouping._linkage(grouping.distance_matrix(sims))
        name = f"{path.name} ({data['cpu']})"
        print(f"{name}: {found.threshold.settings()}")
        value = found.threshold.value
        low, high = found.threshold.candidates or (value, value)
        distances = grouping.distance_matrix(sims)
        for step in np.arange(round(low, 2) - 0.02, high + 0.025, 0.01):
            labels = grouping.cut(tree, float(step))
            groups = partition(ids, labels)
            alone = len(ids) - sum(len(g) for g in groups)
            mark = " <" if abs(step - found.threshold.value) < 1e-9 else ""
            print(
                f"  {step:.2f}: {len(groups):3d} groups, {alone:3d} unique, "
                f"silhouette {grouping.silhouette(distances, labels):.4f}{mark}"
            )
        chosen[name] = partition(ids, found.labels)
    names = list(chosen)
    for first, second in itertools.combinations(names, 2):
        a, b = pairs(chosen[first]), pairs(chosen[second])
        verdict = "same groups" if chosen[first] == chosen[second] else "differ"
        print(f"{first} / {second}: {verdict}, {len(a & b)} shared pairs of {len(a)} and {len(b)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    saving = commands.add_parser("save", help="save the response vectors made on this machine")
    saving.add_argument("--model", default="e5-small")
    saving.add_argument("--input", choices=("synthetic", "1000"), default="synthetic")
    saving.add_argument("-o", "--output", type=Path, required=True)
    comparing = commands.add_parser("compare", help="compare saved vectors from several machines")
    comparing.add_argument("files", type=Path, nargs="+")
    args = parser.parse_args()
    return save(args) if args.command == "save" else compare(args)


if __name__ == "__main__":
    sys.exit(main())
