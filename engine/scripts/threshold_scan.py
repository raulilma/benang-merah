"""See where the automatic threshold lands on different machines, from saved vectors.

``save`` groups the synthetic Wikithon with the engine, as the command line
does with the synthetic dictionary, and writes the response vectors that the
engine hands to its grouping step to a ``.npz`` file, with the response ids,
the copies among them, the CPU, its vector instruction flags and the ONNX
Runtime version. With
``--input 1000`` it does the same for the 1,000 recombined responses of
scripts/benchmark.py. The benchmark workflow runs ``save`` on every runner.

``--ort-option KEY=VALUE`` (repeatable) opens the model's ONNX Runtime
session with an option, to see whether one makes the vectors the same on
every CPU (#69): ``use_deterministic_compute=1``,
``graph_optimization_level=disabled`` (or ``basic``, ``extended``, ``all``),
or any session config entry, such as ``mlas.disable_kleidiai=1``.

``compare`` reads saved files from any number of machines. For each it prints
the threshold the engine chooses, the grouping at every step of the grid
around it, and how close the nearest merge comes to a threshold tried; then,
for each two machines, how far apart their vectors are, and which proposals
end up with other group mates. Grouping saved vectors gives exactly what the
engine would give on the machine that made them: everything after the model
runs in double precision. Both inputs have enough responses to be centred, so
the model's floor for centred vectors applies, as in the engine.

Usage, from engine/ (the model must be downloaded already)::

    uv run python scripts/threshold_scan.py save --model e5-small -o mac.npz
    uv run python scripts/threshold_scan.py compare mac.npz runner-1.npz runner-2.npz
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
import tempfile
from importlib import metadata
from pathlib import Path
from typing import Any

import numpy as np

from benang_merah import grouping, pipeline
from benang_merah.machine import cpu_features, cpu_name
from benang_merah.models import MODELS

ENGINE = Path(__file__).resolve().parents[1]
SYNTHETIC = ENGINE.parent / "data" / "synthetic"
SEED = 24
LEVELS = {
    "disabled": "ORT_DISABLE_ALL",
    "basic": "ORT_ENABLE_BASIC",
    "extended": "ORT_ENABLE_EXTENDED",
    "all": "ORT_ENABLE_ALL",
}
MOST = 30
"""Responses placed differently that ``compare`` lists one by one, at most."""


def with_session_options(pairs: list[str]) -> None:
    """Open every ONNX Runtime session of this process with the options in ``pairs``."""
    if not pairs:
        return
    import onnxruntime as ort

    plain = ort.SessionOptions

    def configured() -> Any:
        options = plain()
        for pair in pairs:
            key, _, value = pair.partition("=")
            if key == "use_deterministic_compute":
                options.use_deterministic_compute = value == "1"
            elif key == "graph_optimization_level":
                level = getattr(ort.GraphOptimizationLevel, LEVELS[value])
                options.graph_optimization_level = level
            else:
                options.add_session_config_entry(key, value)
        return options

    ort.SessionOptions = configured  # type: ignore[assignment,misc]


def save(args: argparse.Namespace) -> int:
    from benang_merah.dictionary import load_dictionary
    from benang_merah.embed import load_embedder
    from benang_merah.responses import load_responses, load_wikithon

    with_session_options(args.ort_option)
    captured: dict[str, Any] = {}
    engine_vectors, engine_group = pipeline.response_vectors, pipeline.group

    def recording(pool: Any, *rest: Any, **options: Any) -> np.ndarray:
        found: np.ndarray = engine_vectors(pool, *rest, **options)
        captured["ids"] = [response.id for response in pool]
        captured["vectors"] = found
        return found

    def grouping_with(vectors: np.ndarray, *rest: Any, **options: Any) -> grouping.Grouping:
        sets = np.full(len(vectors), -1)
        for number, rows in enumerate(options.get("copies", ())):
            sets[list(rows)] = number
        captured["copies"] = sets
        return engine_group(vectors, *rest, **options)

    pipeline.response_vectors = recording  # type: ignore[assignment]
    pipeline.group = grouping_with  # type: ignore[assignment]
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
        copies=captured["copies"],
        cpu=np.array(cpu_name()),
        features=np.array(" ".join(cpu_features())),
        flags=np.array(all_flags()),
        onnxruntime=np.array(metadata.version("onnxruntime")),
        model=np.array(args.model),
        options=np.array(" ".join(args.ort_option)),
    )
    summary = doc["summary"]
    print(
        f"{cpu_name()}, {args.model} {' '.join(args.ort_option)}: "
        f"{len(captured['ids'])} responses grouped, threshold "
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


def regroup(data: dict[str, Any], rows: np.ndarray | None = None) -> grouping.Grouping:
    """The engine's grouping of saved vectors, or of some of their rows, at its own floor.

    Copies share a group, as in the engine. Files saved before the copies were
    recorded have none.
    """
    chosen = np.arange(len(data["vectors"])) if rows is None else rows
    sets = data["copies"][chosen] if "copies" in data else np.full(len(chosen), -1)
    numbers = np.unique(sets[sets >= 0])
    copies = [[int(row) for row in np.flatnonzero(sets == number)] for number in numbers]
    return grouping.group(
        data["vectors"][chosen],
        "auto",
        None,
        floor=MODELS[str(data["model"])].group_floor,
        copies=[rows for rows in copies if len(rows) > 1],
    )


def placements(ids: list[str], found: grouping.Grouping) -> dict[str, frozenset[str]]:
    """Each response's group as a set of ids (itself alone for a unique voice)."""
    by_label: dict[int, set[str]] = {}
    labels = [int(label) for label in found.labels]
    for response, label in zip(ids, labels, strict=True):
        by_label.setdefault(label, set()).add(response)
    return {r: frozenset(by_label[label]) for r, label in zip(ids, labels, strict=True)}


def borderline_ids(ids: list[str], found: grouping.Grouping) -> set[str]:
    """Responses in a group that would split, or take in more proposals, one step away."""
    rows: dict[int, list[int]] = {}
    for row, label in enumerate(found.labels):
        rows.setdefault(int(label), []).append(row)
    return {
        ids[row]
        for members in rows.values()
        if len(members) > 1 and any(found.borderline(members).values())
        for row in members
    }


def closest_merge(found: grouping.Grouping) -> tuple[float, float]:
    """How close a merge of the tree comes to a threshold tried, and that threshold.

    The thresholds are those the search tried and one step either side, where
    the borderline marks look. Vectors that move every similarity by less than
    this cannot change the groups at any of them.
    """
    tree = grouping._linkage(grouping.distance_matrix(found.sims))
    merges = 1.0 - tree[:, 2]
    low, high = found.threshold.candidates or (found.threshold.value, found.threshold.value)
    steps = range(round(low / grouping.STEP) - 1, round(high / grouping.STEP) + 2)
    gaps = [(float(np.min(np.abs(merges - k * grouping.STEP))), k * grouping.STEP) for k in steps]
    return min(gaps)


def differing_pairs(first: dict[str, frozenset[str]], second: dict[str, frozenset[str]]) -> int:
    """Pairs of responses that share a group in one grouping but not in the other."""
    shared = [
        {
            pair
            for members in set(where.values())
            for pair in itertools.combinations(sorted(members), 2)
        }
        for where in (first, second)
    ]
    return len(shared[0] ^ shared[1])


def compare(args: argparse.Namespace) -> int:
    names = [path.name for path in args.files]
    saved = {
        path.name if names.count(path.name) == 1 else f"{path.parent.name}/{path.name}": load(path)
        for path in args.files
    }
    ids = [str(i) for i in next(iter(saved.values()))["ids"]]
    if any([str(i) for i in data["ids"]] != ids for data in saved.values()):
        raise SystemExit("the files hold different responses")
    found = {name: regroup(data) for name, data in saved.items()}
    where = {name: placements(ids, result) for name, result in found.items()}
    for name, data in saved.items():
        result = found[name]
        settings = result.threshold.settings()
        groups = {members for members in where[name].values() if len(members) > 1}
        gap, at = closest_merge(result)
        options = str(data["options"]) if "options" in data else ""
        print(
            f"{name}: {data['model']}{' with ' + options if options else ''} on {data['cpu']} "
            f"({data['features'] or 'no listed features'}), "
            f"ONNX Runtime {data['onnxruntime']}, {len(ids)} responses grouped\n"
            f"  threshold {settings['value']} (prior {settings['prior']}, same groups from "
            f"{settings['stable'][0]} to {settings['stable'][1]}), {len(groups)} groups, "
            f"{sum(len(m) == 1 for m in where[name].values())} unique, "
            f"{len(borderline_ids(ids, result))} responses in borderline groups; "
            f"the closest merge is {gap:.2e} from {at:.2f}"
        )
    upper = np.triu_indices(len(ids), k=1)
    for first, second in itertools.combinations(saved, 2):
        moved = sorted(r for r in ids if where[first][r] != where[second][r])
        gaps = np.abs(found[first].sims - found[second].sims)[upper]
        print(
            f"{first} and {second}: {vector_gap(saved[first], saved[second])}; the similarity "
            f"of two responses differs by a median of {np.median(gaps):.2e} and at most "
            f"{gaps.max():.2e}; {differing_pairs(where[first], where[second])} pairs differ, "
            f"{len(moved)} responses placed differently"
        )
        if len(moved) > args.most:
            print(f"  (the first {args.most} of them below)")
        for response in moved[: args.most]:
            marked = [n for n in (first, second) if response in borderline_ids(ids, found[n])]
            print(
                f"  {response}: with {len(where[first][response]) - 1} in {first}, "
                f"{len(where[second][response]) - 1} in {second}"
                + (f"; borderline in {', '.join(marked)}" if marked else "")
            )
        for one, other in itertools.combinations(moved[: args.most], 2):
            a, b = ids.index(one), ids.index(other)
            print(
                f"  similarity of {one} and {other}: {found[first].sims[a, b]:.4f} in {first}, "
                f"{found[second].sims[a, b]:.4f} in {second}"
            )
    if args.subsets:
        subsets(saved, ids, args.subsets)
    return 0


def vector_gap(first: dict[str, Any], second: dict[str, Any]) -> str:
    """How far apart two machines' vectors of the same responses are."""
    a, b = first["vectors"], second["vectors"]
    if a.tobytes() == b.tobytes():
        return "the vectors are the same, byte for byte"
    cosines = np.sum(a.astype(np.float64) * b.astype(np.float64), axis=1)
    differ = int(np.count_nonzero(np.any(a != b, axis=1)))
    return (
        f"{differ} of {len(a)} vectors differ, by at most {np.max(np.abs(a - b)):.2e} in one "
        f"coordinate (lowest cosine {math.floor(cosines.min() * 1e6) / 1e6:.6f})"
    )


def subsets(saved: dict[str, dict[str, Any]], ids: list[str], count: int) -> None:
    """Group random subsets on every machine's vectors (centred over the whole set)."""
    rng = np.random.default_rng(SEED)
    names = list(saved)
    same_value = same_groups = moved = covered = 0
    pairs: dict[tuple[str, str], list[int]] = {}
    spread: list[float] = []
    for _ in range(count):
        size = int(rng.integers(max(2, (2 * len(ids)) // 3), len(ids) + 1))
        rows = np.sort(rng.choice(len(ids), size=size, replace=False))
        chosen = [ids[row] for row in rows]
        found = {n: regroup(saved[n], rows) for n in names}
        where = {n: placements(chosen, result) for n, result in found.items()}
        marked = {n: borderline_ids(chosen, result) for n, result in found.items()}
        same_value += len({found[n].threshold.value for n in names}) == 1
        same_groups += all(where[n] == where[names[0]] for n in names)
        for first, second in itertools.combinations(names, 2):
            pairs.setdefault((first, second), []).append(
                differing_pairs(where[first], where[second])
            )
            for response in chosen:
                if where[first][response] != where[second][response]:
                    moved += 1
                    covered += response in marked[first] | marked[second]
        trees = {n: grouping._linkage(grouping.distance_matrix(found[n].sims)) for n in names}
        low, high = found[names[0]].threshold.candidates or (0.0, 0.0)
        for step in range(round(low * 100), round(high * 100) + 1):
            values = [
                grouping.silhouette(
                    grouping.distance_matrix(found[n].sims), grouping.cut(trees[n], step / 100)
                )
                for n in names
            ]
            spread.append(max(values) - min(values))
    print(f"{count} random subsets of {max(2, (2 * len(ids)) // 3)} to {len(ids)} responses:")
    print(f"  same threshold on every machine: {same_value / count:.0%}")
    print(f"  same groups on every machine: {same_groups / count:.0%}")
    for (first, second), found_pairs in pairs.items():
        print(f"  {first} and {second}: {np.mean(found_pairs):.1f} pairs differ on average")
    if moved:
        print(
            f"  responses placed differently that sit in a borderline group: {covered / moved:.0%}"
        )
    quantiles = np.quantile(spread, [0.5, 0.95, 0.99])
    print(
        "  silhouette of one threshold, highest minus lowest machine: median "
        f"{quantiles[0]:.4f}, 95% below {quantiles[1]:.4f}, 99% below {quantiles[2]:.4f}, "
        f"highest {max(spread):.4f}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    saving = commands.add_parser("save", help="save the response vectors made on this machine")
    saving.add_argument("--model", default="e5-small")
    saving.add_argument("--input", choices=("synthetic", "1000"), default="synthetic")
    saving.add_argument("-o", "--output", type=Path, required=True)
    saving.add_argument(
        "--ort-option",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="open the ONNX Runtime session with this option (repeatable)",
    )
    comparing = commands.add_parser("compare", help="compare saved vectors from several machines")
    comparing.add_argument("files", type=Path, nargs="+")
    comparing.add_argument(
        "--subsets", type=int, default=0, help="also group this many random subsets"
    )
    comparing.add_argument(
        "--most",
        type=int,
        default=MOST,
        help=f"list at most this many responses placed differently (default {MOST})",
    )
    args = parser.parse_args()
    return save(args) if args.command == "save" else compare(args)


if __name__ == "__main__":
    sys.exit(main())
