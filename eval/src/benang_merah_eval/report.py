"""Markdown tables for docs/evaluation.md, built from the committed results.

    uv run benang-merah-eval report           print every table
    uv run benang-merah-eval report --write   refresh the tables in docs/evaluation.md

In the document each table follows a marker line such as
``<!-- table: retrieval -->``. A test checks that every table there is the
one these results give, so the write-up cannot drift from the results it
describes.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
from benang_merah import models as registry

from benang_merah_eval import aksara, loraxbench, rules, second_look, second_models
from benang_merah_eval import synthetic as synthetic_step
from benang_merah_eval.engine import default_model, in_registry_order
from benang_merah_eval.jsonio import read_json
from benang_merah_eval.nusax import FOCUS, LANGUAGE_NAMES, LANGUAGES, PIVOT
from benang_merah_eval.paths import EVAL_ROOT, RESULTS_DIR

STEPS = ("retrieval", "threshold", "grouping", "ablation", "stress", "cost")
MB = 1_000_000
DOCUMENT = EVAL_ROOT.parent / "docs" / "evaluation.md"
MARKER = re.compile(r"<!-- table: (\w+) -->")

Results = dict[str, dict[str, Any]]


def load() -> Results:
    found = {step: read_json(RESULTS_DIR / f"{step}.json")["models"] for step in STEPS}
    path = RESULTS_DIR / "synthetic.json"
    found["synthetic"] = read_json(path)["models"] if path.exists() else {}
    path = RESULTS_DIR / "summary.json"
    found["summary"] = (
        {row["name"]: row for row in read_json(path)["models"]} if path.exists() else {}
    )
    lorax = read_json(RESULTS_DIR / "loraxbench.json")
    found["loraxbench"] = lorax["models"]
    found["loraxbench_data"] = lorax["data"]
    found["aksara"] = read_json(RESULTS_DIR / "aksara.json")["models"]
    path = RESULTS_DIR / "neighbours.json"
    found["neighbours"] = read_json(path)["models"] if path.exists() else {}
    path = RESULTS_DIR / "methods.json"
    found["methods"] = read_json(path)["models"] if path.exists() else {}
    path = RESULTS_DIR / "rules.json"
    ruled = read_json(path) if path.exists() else {"models": {}, "seed": None}
    found["rules"] = ruled["models"]
    found["rules_header"] = {"seed": ruled["seed"]}
    for step in ("second_look_parity", "second_look", "second_look_cost"):
        path = RESULTS_DIR / f"{step}.json"
        found[step] = read_json(path)["models"] if path.exists() else {}
    return found


def models(results: Results) -> list[str]:
    found = results["retrieval"]
    return in_registry_order(name for name in found if all(name in results[s] for s in STEPS))


def _table(header: Sequence[str], rows: Sequence[Sequence[str]], left: int = 1) -> str:
    """A Markdown table: the first ``left`` columns are text, the others numbers."""
    align = ["---"] * left + ["---:"] * (len(header) - left)
    lines = [header, align, *rows]
    return "\n".join("| " + " | ".join(line) + " |" for line in lines)


def _label(results: Results, name: str) -> str:
    baseline = results["retrieval"][name]["model"]["baseline"]
    return f"`{name}` (baseline)" if baseline else f"`{name}`"


def _share(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.2f}"


def _pair(centred: float | None, raw: float | None) -> str:
    return f"{_share(centred)} ({_share(raw)})"


def _interval(score: Mapping[str, Any], metric: str = "top1") -> str:
    low, high = score[f"{metric}_interval"]
    return f"{score[metric]:.3f} ({low:.3f} to {high:.3f})"


def _mb(value: float | None) -> str:
    return "n/a" if value is None else f"{value / MB:,.0f}"


def model_table(results: Results) -> str:
    rows = []
    for name in models(results):
        card = results["retrieval"][name]["model"]
        onnx = card.get("onnx")
        weights = f"`{onnx['path'].rsplit('/', 1)[-1]}`" if onnx else "none"
        if onnx and "data" in onnx:
            weights += f" and `{onnx['data']['path'].rsplit('/', 1)[-1]}`"
        rows.append(
            [
                _label(results, name),
                weights,
                card["licence"],
                _mb(card["download_bytes"]) if card["download_bytes"] else "0",
                str(card["dim"]),
                str(card["max_tokens"]),
            ]
        )
    header = ["Model", "Weights", "Licence", "Download (MB)", "Dimensions", "Max tokens"]
    return _table(header, rows, left=3)


def retrieval_table(results: Results) -> str:
    rows = []
    for name in models(results):
        found = results["retrieval"][name]["result"]
        raw, centred = found["raw"]["macro"], found["centred"]["macro"]
        rows.append(
            [
                _label(results, name),
                _share(raw["focus"]["mean"]["top1"]),
                _share(centred["focus"]["mean"]["top1"]),
                _share(raw["focus"]["mean"]["top5"]),
                _share(centred["focus"]["mean"]["top5"]),
                _share(raw["local"]["mean"]["top1"]),
                _share(centred["local"]["mean"]["top1"]),
            ]
        )
    header = [
        "Model",
        "Focus top 1, raw",
        "Focus top 1, centred",
        "Focus top 5, raw",
        "Focus top 5, centred",
        "All local top 1, raw",
        "All local top 1, centred",
    ]
    return _table(header, rows)


def retrieval_language_table(results: Results) -> str:
    names = models(results)
    rows = []
    for lang in LANGUAGES:
        if lang == PIVOT:
            continue
        cells = []
        for name in names:
            found = results["retrieval"][name]["result"]
            cells.append(
                _pair(
                    found["centred"]["languages"][lang]["mean"]["top1"],
                    found["raw"]["languages"][lang]["mean"]["top1"],
                )
            )
        name_en = LANGUAGE_NAMES[lang]["en"]
        rows.append([f"**{name_en}**" if lang in FOCUS else name_en, *cells])
    return _table(["Language", *[f"`{name}`" for name in names]], rows)


def _has_intervals(results: Results, name: str) -> bool:
    found = results["retrieval"][name]["result"]["centred"]["languages"]
    return all("top1_interval" in ways["mean"] for ways in found.values())


def retrieval_interval_table(results: Results) -> str:
    """Centred top 1 by language with its interval, for the models whose results have one."""
    names = [name for name in models(results) if _has_intervals(results, name)]
    rows = []
    for lang in LANGUAGES:
        if lang == PIVOT:
            continue
        cells = [
            _interval(results["retrieval"][name]["result"]["centred"]["languages"][lang]["mean"])
            for name in names
        ]
        name_en = LANGUAGE_NAMES[lang]["en"]
        rows.append([f"**{name_en}**" if lang in FOCUS else name_en, *cells])
    return _table(["Language", *[f"`{name}`" for name in names]], rows)


def threshold_table(results: Results) -> str:
    rows = []
    for name in models(results):
        found = results["threshold"][name]["result"]
        focus = found["settings"]["focus"]
        rows.append(
            [
                _label(results, name),
                f"{found['translation_threshold']['raw']:.2f}",
                _share(focus["raw"]["grouping"]["best"]["ari"]),
                _share(focus["raw"]["auc"]["parallel_vs_other_same_language"]),
                f"{found['translation_threshold']['centred']:.2f}",
                _share(focus["centred"]["grouping"]["best"]["ari"]),
                _share(focus["centred"]["auc"]["parallel_vs_other_same_language"]),
            ]
        )
    header = [
        "Model",
        "Translation threshold, raw",
        "ARI there",
        "AUC, same language, raw",
        "Translation threshold, centred",
        "ARI there",
        "AUC, same language, centred",
    ]
    return _table(header, rows)


def grouping_table(results: Results) -> str:
    rows = []
    for name in models(results):
        focus = results["grouping"][name]["result"]["settings"]["focus"]
        auto = focus["centred"]["auto"]["mean"]
        rows.append(
            [
                _label(results, name),
                _share(focus["raw"]["fixed"]["mean"]["ari"]),
                _share(focus["raw"]["auto"]["mean"]["ari"]),
                _share(focus["centred"]["fixed"]["mean"]["ari"]),
                f"**{_share(auto['ari'])}**",
                _share(auto["nmi"]),
                _share(auto["cross_language_pair_recall"]),
                _share(auto["pair_precision"]),
            ]
        )
    header = [
        "Model",
        "ARI raw, fixed",
        "ARI raw, auto",
        "ARI centred, fixed",
        "ARI centred, auto (as shipped)",
        "NMI",
        "Pair recall",
        "Pair precision",
    ]
    return _table(header, rows)


def synthetic_table(results: Results) -> str:
    rows = []
    for name in models(results):
        if name not in results["synthetic"]:
            continue
        starts = results["synthetic"][name]["result"]["starts"]
        for start, label in (
            ("data_driven", "as shipped"),
            ("translation_threshold", "translation threshold"),
        ):
            found = starts[start]
            rows.append(
                [
                    _label(results, name),
                    label,
                    f"{found['prior']:.2f}",
                    f"{found['threshold']:.2f}",
                    str(found["groups"]),
                    str(found["unique"]),
                    _share(found["ari"]),
                    _share(found["pair_recall"]),
                    _share(found["pair_precision"]),
                ]
            )
    header = [
        "Model",
        "Start",
        "Prior",
        "Threshold used",
        "Groups",
        "Unique voices",
        "ARI",
        "Pair recall",
        "Pair precision",
    ]
    return _table(header, rows, left=2)


def _measured_neighbours(results: Results) -> dict[str, Any] | None:
    """The neighbours step of the engine's default model, the only one it was run for."""
    entry = results["neighbours"].get(default_model())
    return entry["result"] if entry else None


def neighbour_floor_table(results: Results) -> str:
    """Each model's floor, from the 99th percentile that experiment b measured."""
    rows = []
    for name in models(results):
        pairs = results["threshold"][name]["result"]["settings"]["focus"]["centred"]["pairs"]
        floor = registry.get_model(name).neighbour_floor
        rows.append(
            [
                _label(results, name),
                f"{pairs['other_cross_language']['p99']:.4f}",
                "none" if floor is None else f"{floor:.2f}",
            ]
        )
    header = ["Model", "99th percentile, different sentences", "Floor"]
    return _table(header, rows)


def neighbours_table(results: Results) -> str:
    """Each language with Indonesian, both directions together, for the default model."""
    found = _measured_neighbours(results)
    rows = []
    if found is not None:
        entries = [
            (LANGUAGE_NAMES[lang]["en"], lang in FOCUS, data["both"])
            for lang, data in found["with_id"]["languages"].items()
        ]
        entries += [
            ("Focus languages, mean", True, found["with_id"]["macro"]["focus"]),
            ("All local languages, mean", False, found["with_id"]["macro"]["local"]),
        ]
        for label, bold, data in entries:
            rows.append(
                [
                    f"**{label}**" if bold else label,
                    _share(data["found"]),
                    _share(data["first"]),
                    _share(data["none"]),
                    _share(data["alone"]),
                ]
            )
    header = [
        "Language",
        "Translation found",
        "Translation first",
        "No neighbour",
        "No neighbour, translation taken out",
    ]
    return _table(header, rows)


def neighbours_together_table(results: Results) -> str:
    found = _measured_neighbours(results)
    rows = []
    if found is not None:
        for name, label in (("focus", "Focus languages and Indonesian"), ("all", "All twelve")):
            data = found["together"][name]["all"]
            rows.append(
                [
                    label,
                    str(data["texts"]),
                    _share(data["found"]),
                    _share(data["precision"]),
                    f"{data['mean_neighbours']:.2f}",
                    _share(data["alone"]),
                ]
            )
    header = [
        "Languages",
        "Texts",
        "A translation found",
        "Neighbours that are translations",
        "Neighbours per text",
        "No neighbour, translations taken out",
    ]
    return _table(header, rows)


def neighbours_synthetic_table(results: Results) -> str:
    found = _measured_neighbours(results)
    rows = []
    if found is not None:
        data = found["synthetic"]
        rows.append(
            [
                f"{data['floor']:.2f}",
                str(data["scored"]),
                str(data["with_neighbours"]),
                str(data["neighbours"]),
                str(data["same_idea"]),
                f"{data['found']} of {data['idea_in_another_language']}",
                f"{data['nowhere_else_with_neighbours']} of {data['idea_nowhere_else']}",
            ]
        )
    header = [
        "Floor",
        "Proposals",
        "With a neighbour",
        "Neighbours",
        "Same intended idea",
        "Idea also in another language: one found",
        "Idea nobody else wrote: given a neighbour",
    ]
    return _table(header, rows)


METHOD_ROWS: tuple[tuple[str, str, str], ...] = (
    ("engine", "Engine", "as it ships: `auto`, from the data"),
    ("engine_translation_threshold", "Engine", "translation threshold, NusaX validation"),
    ("engine_best", "Engine", "best on this set, with the answers"),
    ("hdbscan_defaults", "HDBSCAN", "scikit-learn's defaults"),
    ("hdbscan_silhouette", "HDBSCAN", "highest silhouette"),
    ("hdbscan_validation", "HDBSCAN", "best on NusaX validation"),
    ("hdbscan_best", "HDBSCAN", "best on this set, with the answers"),
    ("kmeans_silhouette", "k-means", "highest silhouette"),
    ("kmeans_best", "k-means", "best on this set, with the answers"),
)
"""The rows of the method tables: the key in ``methods.json``, the method, how
its settings were chosen."""


def _measured_methods(results: Results) -> dict[str, Any] | None:
    """The methods step of the engine's default model, the only one it was run for."""
    entry = results["methods"].get(default_model())
    return entry["result"] if entry else None


def _span(values: Sequence[float], digits: int = 2) -> str:
    low, high = f"{min(values):.{digits}f}", f"{max(values):.{digits}f}"
    return low if low == high else f"{low} to {high}"


def _count(value: float) -> str:
    return f"{value:.0f}" if float(value).is_integer() else f"{value:.1f}"


def _method_settings(entry: Mapping[str, Any]) -> str:
    """The settings a method used, on every set it ran on."""
    runs = entry["runs"]
    if entry["method"] == "engine":
        return f"threshold {_span([run['threshold'] for run in runs])}"
    if entry["method"] == "kmeans":
        return f"k = {_span([run['k'] for run in runs], 0)}"
    found = Counter((run["min_cluster_size"], run["min_samples"], run["selection"]) for run in runs)
    if len(found) == 1:
        return "({}, {}, {})".format(*next(iter(found)))
    return ", ".join(
        "({}, {}, {}) in {} of {}".format(*setting, count, len(runs))
        for setting, count in found.most_common()
    )


def _method_rows(
    data: Mapping[str, Any],
    runs: int,
    ari: Callable[[Mapping[str, Any]], list[str]],
    left_out: int = 0,
) -> list[list[str]]:
    """One row per method. ``left_out`` proposals were never grouped, by any method:
    they are unique voices too, as the engine lists them."""
    rows = []
    for key, name, chosen in METHOD_ROWS:
        entry = data["methods"][key]
        runs_left_out = entry["left_out"]
        above = "n/a" if key == "engine" else str(round(runs_left_out["above_engine"] * runs))
        rows.append(
            [
                f"**{name}**" if key == "engine" else name,
                chosen,
                _method_settings(entry),
                *ari(entry),
                _count(entry["groups"]),
                _count(entry["unique"] + left_out),
                f"{runs_left_out['stability']:.2f}",
                above,
            ]
        )
    return rows


def methods_nusax_table(results: Results) -> str:
    """Every method on the five NusaX samples, focus languages, centred."""
    found = _measured_methods(results)
    rows = []
    if found is not None:
        data = found["nusax"]
        runs = found["leave_out"]["runs"]["nusax"] * len(data["samples"])

        def ari(entry: Mapping[str, Any]) -> list[str]:
            low, high = entry["ari_min"], entry["ari_max"]
            return [f"{entry['ari']:.2f} ({low:.2f} to {high:.2f})"]

        rows = _method_rows(data, runs, ari)
    header = [
        "Method",
        "Settings chosen",
        "Settings",
        "ARI (lowest to highest sample)",
        "Groups",
        "Unique voices",
        "Stability",
        "Runs above the engine",
    ]
    return _table(header, rows, left=3)


def methods_synthetic_table(results: Results) -> str:
    """Every method on the synthetic Wikithon."""
    found = _measured_methods(results)
    rows = []
    if found is not None:
        data = found["synthetic"]
        runs = found["leave_out"]["runs"]["synthetic"]

        def ari(entry: Mapping[str, Any]) -> list[str]:
            low, high = entry["left_out"]["ari_middle_95"]
            return [f"{entry['ari']:.2f}", f"{low:.2f} to {high:.2f}"]

        rows = _method_rows(data, runs, ari, data["left_out"])
    header = [
        "Method",
        "Settings chosen",
        "Settings",
        "ARI",
        "ARI with a tenth left out (middle 95%)",
        "Groups",
        "Unique voices",
        "Stability",
        "Runs above the engine",
    ]
    return _table(header, rows, left=3)


def methods_sweep_table(results: Results) -> str:
    """HDBSCAN's ARI by smallest group size, with ``eom`` as BERTopic and scikit-learn use it."""
    found = _measured_methods(results)
    rows = []
    if found is not None:
        sweeps = {
            data: {
                (row["min_cluster_size"], row["min_samples"], row["selection"]): row
                for row in found[data]["sweeps"]["hdbscan"]["settings"]
            }
            for data in ("nusax", "synthetic")
        }
        left_out = found["synthetic"]["left_out"]
        for size in found["sweep"]["min_cluster_size"]:
            cells = [str(size)]
            for samples in (1, size):
                for data in ("nusax", "synthetic"):
                    row = sweeps[data][(size, samples, "eom")]
                    unique = row["unique"] + (left_out if data == "synthetic" else 0)
                    cells.append(f"{row['ari']:.2f} ({_count(unique)})")
            rows.append(cells)
    header = [
        "`min_cluster_size`",
        "NusaX, `min_samples` 1",
        "Synthetic, `min_samples` 1",
        "NusaX, `min_samples` the same",
        "Synthetic, `min_samples` the same",
    ]
    return _table(header, rows)


RULE_LABELS: dict[str, str] = {
    "floor": "**Floor as shipped** (99th percentile)",
    "floor_p95": "Floor at the 95th percentile",
    "floor_p97_5": "Floor at the 97.5th percentile",
    "floor_p99_5": "Floor at the 99.5th percentile",
    "floor_p99_9": "Floor at the 99.9th percentile",
    "floor_check": "Floor as shipped, and the chance check",
    "no_floor_check": "No floor, and the chance check",
    "null": "Floor from each set's shuffled words",
    "hdbscan": "HDBSCAN (3, 1, eom)",
    "no_floor": "No floor, as before #109 (reference)",
}
"""How each rule of ``rules.json`` is named in the tables, in the order of the step."""


def _measured_rules(results: Results) -> dict[str, Any] | None:
    """The rules step of the engine's default model, the only one it was run for."""
    entry = results["rules"].get(default_model())
    return entry["result"] if entry else None


def _rule_names(found: Mapping[str, Any]) -> list[str]:
    return [*found["candidates"], found["reference"]]


def _rule_floor(found: Mapping[str, Any], name: str) -> str:
    """The floor a rule keeps to on centred vectors."""
    floors = found["calibration"]["centred"]["floors"]
    if name in ("floor", "floor_check"):
        return f"{floors['floor']:.2f}"
    if name in floors:
        return f"{floors[name]:.2f}"
    if name == "null":
        return "each set's own"
    return "none"


def _pairs(run: Mapping[str, Any], proposals: int) -> str:
    """The groups a rule draws on a set of proposals that share nothing."""
    if run["groups"] == 0:
        return "none"
    pairs = run["in_pairs"] // 2
    larger = run["groups"] - pairs
    parts = []
    if pairs:
        plural = "s" if pairs != 1 else ""
        parts.append(f"{pairs} pair{plural} ({run['in_pairs']} of {proposals})")
    if larger == 1:
        parts.append(f"a group of {run['largest']}")
    elif larger:
        parts.append(f"{larger} larger groups, the largest of {run['largest']}")
    return ", ".join(parts)


def _worst(found: Mapping[str, Any], name: str, kind: str) -> str:
    """The shuffled version of a kind on which a rule draws the most."""
    runs = [
        (entry["rules"][name], entry["proposals"])
        for entry in found["no_structure"].values()
        if entry["kind"] == kind
    ]
    run, proposals = max(runs, key=lambda item: (item[0]["largest"], item[0]["in_pairs"]))
    passing = sum(
        1
        for found_run, _ in runs
        if found_run["largest"] <= found["criteria"]["max_group"]
        and found_run["share_in_pairs"] <= found["criteria"]["max_paired_share"] + 1e-12
    )
    return f"{passing} of {len(runs)}; worst: {_pairs(run, proposals)}"


def rules_criteria_table(results: Results) -> str:
    """Criteria 1 to 3 for every rule."""
    found = _measured_rules(results)
    rows = []
    if found is not None:
        verdict = found["verdict"]["rules"]
        unrelated = found["no_structure"]["unrelated"]
        for name in _rule_names(found):
            rows.append(
                [
                    RULE_LABELS[name],
                    _rule_floor(found, name),
                    _pairs(unrelated["rules"][name], unrelated["proposals"]),
                    _worst(found, name, "words"),
                    _worst(found, name, "order"),
                    _check(verdict[name]["copies"]),
                    f"{found['nusax']['rules'][name]['ari']:.3f}",
                    "reference"
                    if name == found["reference"]
                    else _check(verdict[name]["meets_1_to_3"]),
                ]
            )
    header = [
        "Rule",
        "Floor, centred",
        "40 unrelated proposals",
        "Words shuffled: versions that pass",
        "Order shuffled: versions that pass",
        "Copies together",
        "NusaX ARI",
        "Meets 1 to 3",
    ]
    return _table(header, rows, left=len(header))


def _with_interval(entry: Mapping[str, Any], key: str) -> str:
    """A score with its interval; n/a where it is not defined (no pair put together)."""
    if entry[key] is None:
        return "n/a"
    low, high = entry[f"{key}_interval"]
    return f"{entry[key]:.2f} ({low:.2f} to {high:.2f})"


def rules_synthetic_table(results: Results) -> str:
    """Every rule on the synthetic Wikithon, with bootstrap intervals."""
    found = _measured_rules(results)
    rows = []
    if found is not None:
        data = found["synthetic"]
        for name in _rule_names(found):
            entry = data["rules"][name]
            low, high = entry["f1_minus_shipped_interval"]
            threshold = entry.get("threshold")
            rows.append(
                [
                    RULE_LABELS[name],
                    "n/a" if threshold is None else f"{threshold:.2f}",
                    str(entry["groups"]),
                    str(entry["unique"] + data["left_out"]),
                    _with_interval(entry, "precision"),
                    _with_interval(entry, "recall"),
                    _with_interval(entry, "f1"),
                    "n/a"
                    if name == "floor"
                    else f"{entry['f1_minus_shipped']:+.3f} ({low:+.3f} to {high:+.3f})",
                    _with_interval(entry, "ari"),
                ]
            )
    header = [
        "Rule",
        "Threshold",
        "Groups",
        "Unique voices",
        "Pair precision",
        "Pair recall",
        "Pair F1",
        "F1 minus the shipped rule",
        "ARI",
    ]
    return _table(header, rows)


def _models_ruled(results: Results) -> list[tuple[str, dict[str, Any], dict[str, Any] | None]]:
    """Each model the rules step ran for, in registry order, with the comparison of its
    shipped rule against the default model's (None for the default itself)."""
    default = results["rules"].get(default_model())
    if default is None:
        return []
    out = []
    for name in in_registry_order(results["rules"]):
        found = results["rules"][name]["result"]
        against = None
        if name != default_model():
            seed = results["rules_header"]["seed"]
            against = rules.against_default(found, default["result"], seed)
        out.append((name, found, against))
    return out


def _model_label(name: str) -> str:
    return f"`{name}` (default)" if name == default_model() else f"`{name}`"


def rules_models_criteria_table(results: Results) -> str:
    """Criteria 1 to 3 for the rule as shipped, with each model's own floor."""
    rows = []
    for name, found, against in _models_ruled(results):
        verdict = found["verdict"]["rules"][rules.SHIPPED]
        unrelated = found["no_structure"]["unrelated"]
        floors = found["calibration"]
        meets = verdict["meets_1_to_3"] if against is None else against["meets_1_to_3"]
        rows.append(
            [
                _model_label(name),
                f"{floors['centred']['floors']['floor']:.2f}",
                f"{floors['raw']['floors']['floor']:.2f}",
                _pairs(unrelated["rules"][rules.SHIPPED], unrelated["proposals"]),
                _worst(found, rules.SHIPPED, "words"),
                _worst(found, rules.SHIPPED, "order"),
                _check(verdict["copies"]),
                f"{found['nusax']['rules'][rules.SHIPPED]['ari']:.3f}",
                _check(meets),
            ]
        )
    header = [
        "Model",
        "Floor, centred",
        "Floor, raw",
        "40 unrelated proposals",
        "Words shuffled: versions that pass",
        "Order shuffled: versions that pass",
        "Copies together",
        "NusaX ARI",
        "Meets 1 to 3",
    ]
    return _table(header, rows, left=len(header))


def rules_models_synthetic_table(results: Results) -> str:
    """The rule as shipped with each model on the synthetic Wikithon, with bootstrap
    intervals, and its pair F1 against the default model's on the same resamples."""
    rows = []
    for name, found, against in _models_ruled(results):
        data = found["synthetic"]
        entry = data["rules"][rules.SHIPPED]
        difference = "n/a"
        if against is not None:
            low, high = against["f1_minus_default_interval"]
            difference = f"{against['f1_minus_default']:+.3f} ({low:+.3f} to {high:+.3f})"
        rows.append(
            [
                _model_label(name),
                f"{entry['threshold']:.2f}",
                str(entry["groups"]),
                str(entry["unique"] + data["left_out"]),
                _with_interval(entry, "precision"),
                _with_interval(entry, "recall"),
                _with_interval(entry, "f1"),
                difference,
                _with_interval(entry, "ari"),
            ]
        )
    header = [
        "Model",
        "Threshold",
        "Groups",
        "Unique voices",
        "Pair precision",
        "Pair recall",
        "Pair F1",
        f"F1 minus `{default_model()}`",
        "ARI",
    ]
    return _table(header, rows)


CHECKED = "floor_check"
"""The candidate rule that keeps to the floor after a check against chance (#119)."""


def _chance(check: Mapping[str, Any]) -> str:
    """Pairs at or above the floor against what chance brings, and the check's answer."""
    said = "no more than chance" if check["unrelated"] else "structure"
    return f"{check['at_or_above_floor']} against {check['by_chance']:.1f}: {said}"


def rules_models_chance_table(results: Results) -> str:
    """How often different NusaX sentences reach each model's floor, and what a check
    against those shares (#119) finds in the sets that share nothing and in the
    synthetic Wikithon."""
    rows = []
    for name, found, _ in _models_ruled(results):
        shares = found["calibration"]["centred"]
        inputs = found["no_structure"]

        def alike(key: str, inputs: Mapping[str, Any] = inputs) -> bool:
            return bool(inputs[key]["rules"][CHECKED]["check"]["unrelated"])

        shuffled = [key for key in inputs if key.startswith(("words_", "order_"))]
        found_in = [not alike(key) for key in shuffled]
        small = [size for size in (10, 19) if not alike(f"first_{size}")]
        rows.append(
            [
                _model_label(name),
                f"{shares['same_language_at_or_above_floor']:.2%}",
                f"{shares['cross_language_at_or_above_floor']:.2%}",
                _chance(inputs["unrelated"]["rules"][CHECKED]["check"]),
                f"{found_in.count(True)} of {len(shuffled)}",
                "both" if len(small) == 2 else f"the {small[0]}" if small else "neither",
                _chance(found["synthetic"]["rules"][CHECKED]["check"]),
            ]
        )
    header = [
        "Model",
        "Different sentences at the floor, one language",
        "In two languages",
        "40 unrelated proposals: pairs at the floor",
        "Shuffled versions with structure",
        "First 10 and 19, not centred, with structure",
        "Synthetic Wikithon: pairs at the floor",
    ]
    return _table(header, rows, left=len(header))


RULE_SWEEP = (0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40)
"""Thresholds shown in the sweep table, with those where a rule lands and the best ARI."""


def rules_threshold_table(results: Results) -> str:
    """ARI, pair precision and recall of the engine's groups at fixed thresholds on the
    synthetic Wikithon, and where each rule with a threshold lands."""
    found = _measured_rules(results)
    rows = []
    if found is not None:
        data = found["synthetic"]
        sweep = {round(row["threshold"], 2): row for row in data["sweep"]}
        landing: dict[float, list[str]] = {}
        for name in _rule_names(found):
            threshold = data["rules"][name].get("threshold")
            if threshold is not None:
                landing.setdefault(round(threshold, 2), []).append(RULE_LABELS[name])
        best = max(sweep.values(), key=lambda row: (row["ari"], row["threshold"]))
        shown = sorted({*RULE_SWEEP, *landing, round(best["threshold"], 2)})
        for threshold in shown:
            row = sweep[threshold]
            notes = list(landing.get(threshold, []))
            if threshold == round(best["threshold"], 2):
                notes.append("best ARI, found with the answers")
            rows.append(
                [
                    f"{threshold:.2f}",
                    "; ".join(notes),
                    str(row["groups"]),
                    str(row["unique"] + data["left_out"]),
                    _share(row["ari"]),
                    _share(row["precision"]),
                    _share(row["recall"]),
                    _share(row["f1"]),
                ]
            )
    header = [
        "Threshold",
        "Rules that land here",
        "Groups",
        "Unique voices",
        "ARI",
        "Pair precision",
        "Pair recall",
        "Pair F1",
    ]
    return _table(header, rows, left=2)


def _check(value: bool | None) -> str:
    return "not measured" if value is None else ("yes" if value else "no")


def default_table(results: Results) -> str:
    rows = []
    for name in models(results):
        row = results["summary"].get(name)
        if row is None or row["baseline"]:
            continue
        found = row["checks"]
        smoke = row["synthetic"]
        rows.append(
            [
                f"`{name}`",
                _mb(row["peak_memory_mb"] * MB),
                f"{row['encode_1000_seconds']['2']:.1f}",
                _share(row["retrieval"]["centred"]["focus"]["top1"]),
                "n/a" if smoke is None else _share(smoke["data_driven"]["ari"]),
                "default" if found is None else _check(found["fits_2_vcpus"]),
                "default" if found is None else _check(found["retrieves_better_than_default"]),
                "default" if found is None else _check(found["groups_synthetic_at_least_as_well"]),
            ]
        )
    header = [
        "Model",
        "Peak memory (MB)",
        "1,000 sentences, 2 threads (s)",
        "Focus top 1, centred",
        "Synthetic ARI, as shipped",
        "Fits 2 vCPUs",
        "Retrieves better",
        "Synthetic at least as well",
    ]
    return _table(header, rows)


def grouping_language_table(results: Results) -> str:
    names = models(results)
    rows = []
    for lang in LANGUAGES:
        if lang == PIVOT:
            continue
        cells = [
            _pair(
                results["grouping"][name]["result"]["pairs_with_id"][lang]["centred"]["ari"],
                results["grouping"][name]["result"]["pairs_with_id"][lang]["raw"]["ari"],
            )
            for name in names
        ]
        name_en = LANGUAGE_NAMES[lang]["en"]
        rows.append([f"**{name_en}**" if lang in FOCUS else name_en, *cells])
    return _table(["Language with Indonesian", *[f"`{name}`" for name in names]], rows)


def dictionary_table(results: Results) -> str:
    rows = []
    for name in models(results):
        found = results["ablation"][name]["result"]
        for variant in ("raw", "centred"):
            macro = found[variant]["retrieval"]["macro"]["focus"]
            grouped = found[variant]["grouping"]
            rows.append(
                [
                    _label(results, name),
                    variant,
                    _share(macro["off"]["top1"]),
                    _share(macro["on"]["top1"]),
                    _share(grouped["off"]["ari"]),
                    _share(grouped["on"]["ari"]),
                    f"{_share(grouped['on_recalibrated']['ari'])} at "
                    f"{grouped['recalibrated_threshold']:.2f}",
                ]
            )
    header = [
        "Model",
        "Vectors",
        "Retrieval top 1, off",
        "Retrieval top 1, on",
        "Grouping ARI, off",
        "Grouping ARI, on",
        "Grouping ARI, on, recalibrated",
    ]
    return _table(header, rows, left=2)


def coverage_table(results: Results) -> str:
    name = models(results)[0]
    coverage = results["ablation"][name]["result"]["coverage"]
    rows = []
    for lang in LANGUAGES:
        if lang not in coverage:
            continue
        stats = coverage[lang]
        name_en = LANGUAGE_NAMES[lang]["en"]
        rows.append(
            [
                f"**{name_en}**" if lang in FOCUS else name_en,
                f"{stats['lexicon_headwords']:,}",
                _share(stats["coverage"]["covered"]),
                _share(stats["coverage"]["covered_and_different"]),
                _share(stats["texts_with_rendering"]),
            ]
        )
    header = [
        "Language",
        "Headwords",
        "Words known",
        "Words known and not Indonesian",
        "Texts rendered",
    ]
    return _table(header, rows)


def stress_table(results: Results) -> str:
    rows = []
    for name in models(results):
        samples = results["stress"][name]["result"]["samples"]
        for kind in ("control", "confounded"):
            sample = samples[kind]
            change = sample["centring_change"]
            rows.append(
                [
                    _label(results, name),
                    kind,
                    _share(sample["raw"]["fixed"]["ari"]),
                    _share(sample["centred"]["fixed"]["ari"]),
                    f"{change['fixed']['ari']:+.2f}",
                    f"{sample['raw']['auc']:.3f}",
                    f"{sample['centred']['auc']:.3f}",
                    f"{change['auc']:+.3f}",
                ]
            )
    header = [
        "Model",
        "Sample",
        "ARI raw",
        "ARI centred",
        "Change",
        "AUC raw",
        "AUC centred",
        "Change",
    ]
    return _table(header, rows, left=2)


def _machine(entry: Mapping[str, Any]) -> str:
    """The CPU a result was measured on, without the count of cores or the
    trademark signs. Some Intel CPUs give their name in capitals
    (``INTEL(R) XEON(R) PLATINUM 8573C``); it is written as Intel writes it."""
    cpu = re.sub(r"\s+\d+-Core Processor$", "", str(entry["environment"]["machine"]["cpu"]))
    if cpu.startswith("INTEL(R)"):
        cpu = " ".join(w if any(c.isdigit() for c in w) else w.title() for w in cpu.split())
    return re.sub(r"\((R|TM)\)", "", cpu, flags=re.IGNORECASE)


def cost_table(results: Results) -> str:
    rows = []
    for name in models(results):
        spent = results["cost"][name]["result"]
        threads = spent["threads"]
        paragraphs = spent["paragraphs"]
        rows.append(
            [
                _label(results, name),
                _mb(spent["onnx_bytes"]),
                f"{threads['1']['encode_seconds_median']:.1f}",
                f"{threads['2']['encode_seconds_median']:.1f}",
                _mb(threads["2"]["peak_memory_bytes"]),
                _mb(paragraphs["1"]["peak_memory_bytes"]),
                _mb(paragraphs["32"]["peak_memory_bytes"]),
                _machine(results["cost"][name]),
            ]
        )
    header = [
        "Model",
        "ONNX file (MB)",
        "1,000 sentences, 1 thread (s)",
        "2 threads (s)",
        "Peak memory, 2 threads (MB)",
        "100 paragraphs, one at a time, peak (MB)",
        "In batches of 32, peak (MB)",
        "Measured on",
    ]
    return _table(header, rows)


def cost_beside_default_table(results: Results) -> str:
    """Models whose cost was measured with the default model beside them, on one machine."""
    rows = []
    for name in models(results):
        spent = results["cost"][name]["result"]
        beside = spent.get("default_on_this_machine")
        if beside is None:
            continue
        mine, theirs = spent["threads"]["2"], beside["threads"]["2"]
        rows.append(
            [
                _label(results, name),
                _machine(results["cost"][name]),
                f"{mine['encode_seconds_median']:.1f}",
                f"{theirs['encode_seconds_median']:.1f}",
                f"{mine['encode_seconds_median'] / theirs['encode_seconds_median']:.1f}",
                _mb(mine["peak_memory_bytes"]),
                _mb(theirs["peak_memory_bytes"]),
            ]
        )
    default = default_model()
    header = [
        "Model",
        "Machine",
        "1,000 sentences, 2 threads (s)",
        f"`{default}` there (s)",
        "Times as long",
        "Peak memory, 2 threads (MB)",
        f"`{default}` there (MB)",
    ]
    return _table(header, rows, left=2)


def _variety(lang: str, data: Mapping[str, Any]) -> str:
    name = loraxbench.LANGUAGE_NAMES[lang]["en"]
    if data["checks"]["function_words"][lang]["matches_label"] is False:
        return f"{name}, as labelled (see below)"
    return name


def loraxbench_table(results: Results) -> str:
    """Centred top 1 on LoraxBench. A language its own data contradicts comes last."""
    names = in_registry_order(results["loraxbench"])
    data = results["loraxbench_data"]
    doubted = [
        lang
        for lang in loraxbench.LOCAL
        if data["checks"]["function_words"][lang]["matches_label"] is False
    ]
    rows = []
    for lang in [*(lang for lang in loraxbench.LOCAL if lang not in doubted), *doubted]:
        cells = [
            _interval(results["loraxbench"][name]["result"]["centred"]["languages"][lang]["mean"])
            for name in names
        ]
        rows.append([_variety(lang, data), *cells])
    return _table(["Language", *[f"`{name}`" for name in names]], rows)


def loraxbench_nusax_table(results: Results) -> str:
    names = [
        name
        for name in in_registry_order(results["loraxbench"])
        if name == default_model() or results["loraxbench"][name]["model"]["baseline"]
    ]
    rows = []
    for lang, code in loraxbench.IN_NUSAX.items():
        cells = []
        for name in names:
            nusax = results["retrieval"][name]["result"]["centred"]["languages"][code]["mean"]
            lorax = results["loraxbench"][name]["result"]["centred"]["languages"][lang]["mean"]
            shown = _interval(nusax) if "top1_interval" in nusax else f"{nusax['top1']:.3f}"
            cells += [shown, _interval(lorax)]
        rows.append([loraxbench.LANGUAGE_NAMES[lang]["en"], *cells])
    header = ["Language"]
    for name in names:
        header += [f"`{name}`, NusaX", f"`{name}`, LoraxBench"]
    return _table(header, rows)


def loraxbench_checks_table(results: Results) -> str:
    data = results["loraxbench_data"]
    checks = data["checks"]
    rows = []
    for lang in loraxbench.LOCAL:
        found = checks["function_words"][lang]["sentences_with"]
        rows.append(
            [
                loraxbench.LANGUAGE_NAMES[lang]["en"],
                str(checks["same_as_indonesian"][lang]),
                str(found["mak"]),
                str(found["bug"]),
            ]
        )
    header = [
        "Language, as labelled",
        "Written as in Indonesian",
        "With a Makassarese function word",
        "With a Buginese function word",
    ]
    return _table(header, rows)


SCRIPT_NAMES = {"bali": "Balinese", "jawa": "Javanese", "lontara": "Lontara", "makasar": "Makasar"}


def _script_variety(lang: str, results: Results) -> str:
    name = loraxbench.LANGUAGE_NAMES[lang]["en"]
    if results["loraxbench_data"]["checks"]["function_words"][lang]["matches_label"] is False:
        return f"{name} as labelled, its words Buginese"
    return name


def aksara_table(results: Results) -> str:
    """Top 1 to Indonesian for each variety in each form, for the default model."""
    found = results["aksara"][default_model()]["result"]["languages"]
    rows = []
    for lang in aksara.IN_SCRIPT:
        entry = found[lang]
        name = _script_variety(lang, results)
        cells = [_interval(entry["to_id"][form]) for form in aksara.FORMS]
        rows.append([f"{name}, in {SCRIPT_NAMES[entry['script']]} script", *cells])
    header = [
        "Sentences",
        "Latin, as translated",
        "Script, read back",
        "Script without spaces, read back",
        "Script, not read",
    ]
    return _table(header, rows)


def aksara_words_table(results: Results) -> str:
    found = results["aksara"][default_model()]["result"]["languages"]
    rows = [
        [
            f"{_script_variety(lang, results)}, in {SCRIPT_NAMES[found[lang]['script']]} script",
            f"{found[lang]['words_read_back']:.3f}",
        ]
        for lang in aksara.IN_SCRIPT
    ]
    return _table(["Sentences", "Words that come back as written"], rows)


# A second look (issue #367).


def _second(results: Results, step: str = "second_look") -> list[tuple[str, dict[str, Any]]]:
    """Each second model that ``step`` was run for, in the order of the issue."""
    found = results[step]
    return [(name, found[name]["result"]) for name in second_models.SECOND_MODELS if name in found]


def second_look_files_table(results: Results) -> str:
    """Every ONNX file that was checked against the upstream model, and which one is used."""
    rows = []
    for name, found in _second(results, "second_look_parity"):
        for export in second_models.get(name).candidates:
            checks = [
                (check, run)
                for run in found["runs"]
                for check in run["checks"]
                if (check["repo"], check["path"]) == (export.onnx.repo, export.path)
            ]
            if not checks:
                continue
            scores = [check["pearson"] for check, _ in checks if check["pearson"] is not None]
            passed = sum(1 for check, _ in checks if check["passes"])
            times = [check["milliseconds_per_pair"] for check, _ in checks if check["pearson"]]
            rows.append(
                [
                    f"`{name}`",
                    f"`{export.path.rsplit('/', 1)[-1]}`",
                    str(export.bits),
                    _mb(export.size),
                    f"{min(scores):.4f}" if len(scores) == len(checks) else "does not run",
                    f"{passed} of {len(checks)}",
                    _from_to(times),
                    "yes" if export.path == found["chosen"] else "no",
                ]
            )
    header = [
        "Candidate",
        "File",
        "Bits",
        "Size (MB)",
        "Lowest correlation",
        "Runs that pass",
        "Time for a pair, 4 threads (ms)",
        "Used",
    ]
    return _table(header, rows, left=2)


def _from_to(values: Sequence[float]) -> str:
    """The lowest and the highest of some whole numbers, or the one there is."""
    if not values:
        return "n/a"
    low, high = f"{min(values):.0f}", f"{max(values):.0f}"
    return low if low == high else f"{low} to {high}"


def _signed(value: float, interval: Sequence[float], digits: int = 2) -> str:
    low, high = interval
    return f"{value:+.{digits}f} ({low:+.{digits}f} to {high:+.{digits}f})"


def _ideas_of_pairs(scored: Sequence[str]) -> tuple[np.ndarray, np.ndarray]:
    """The intended ideas of the two proposals of every pair, in the order of the scores."""
    ideas = synthetic_step.load()[2]
    left, right = np.triu_indices(len(scored), k=1)
    names = np.array([ideas[proposal] for proposal in scored])
    return names[left], names[right]


def _at_the_floor(scored: Sequence[str], similarities: np.ndarray, floor: float) -> list[str]:
    """How many pairs of the scored proposals reach the floor: with the same idea, and with
    different ideas. A second model's scores are first put on the engine's scale."""
    one, other = _ideas_of_pairs(scored)
    same = one == other
    reached = similarities >= floor
    return [f"{(reached & kind).sum():,} of {kind.sum():,}" for kind in (same, ~same)]


def second_look_ranking_table(results: Results) -> str:
    """Average precision over the pairs of the scored synthetic proposals, every pair read,
    and how many of them reach the floor."""
    first = default_model()
    found = results["second_look"]
    rows = []
    for name in in_registry_order(n for n in found if not second_models.is_second(n)):
        result = found[name]["result"]
        scores = result["ranking"]["average_precision"][name]
        floor = registry.get_model(name).group_floor
        assert floor is not None
        rows.append(
            [
                f"`{name}` (the engine's)" if name == first else f"`{name}`",
                *(_ranked(scores[kind]) for kind in second_look.PAIR_KINDS),
                "n/a",
                *_at_the_floor(result["scored"], np.array(result["scores"][name]), floor),
            ]
        )
    for name, result in _second(results):
        ranking = result["ranking"]
        scores = ranking["average_precision"][name]
        difference = ranking["difference"]["all"]
        line = second_look.lines_from(result)["centred"]
        similarities = line.similarity(np.array(result["scores"][name]))
        rows.append(
            [
                f"`{name}`",
                *(_ranked(scores[kind]) for kind in second_look.PAIR_KINDS),
                _signed(difference["value"], difference["interval"]),
                *_at_the_floor(result["synthetic"]["scored"], similarities, line.floor),
            ]
        )
    header = [
        "Model",
        "All pairs",
        "Pairs in one language",
        "Pairs in two languages",
        f"All pairs, minus `{first}`",
        "Same idea, at the floor or above",
        "Different ideas, at the floor or above",
    ]
    return _table(header, rows)


def _ranked(score: Mapping[str, Any]) -> str:
    low, high = score["interval"]
    return f"{score['value']:.2f} ({low:.2f} to {high:.2f})"


def _ideas_with_more_links(data: Mapping[str, Any]) -> str:
    """In how many of the ideas that more than one proposal holds the second model puts more
    of the pairs in one group than the shipped rule does."""
    one, other = _ideas_of_pairs(data["scored"])
    left, right = np.triu_indices(len(data["scored"]), k=1)

    def linked(rule: str) -> Counter[str]:
        labels = np.array(data["rules"][rule]["labels"])
        return Counter(one[(one == other) & (labels[left] == labels[right])].tolist())

    before, after = linked(second_look.SHIPPED), linked(second_look.SECOND)
    shared = sorted(set(one[one == other].tolist()))
    return f"{sum(after[idea] > before[idea] for idea in shared)} of {len(shared)}"


def _grouped_row(label: str, result: Mapping[str, Any], rule: str) -> list[str]:
    data = result["synthetic"]
    found, over_ideas = data["rules"][rule], data["over_ideas"]
    entry = {**found, **over_ideas[rule]}
    difference = over_proposals = more = "n/a"
    if rule == second_look.SECOND:
        difference = _signed(found["f1_minus_shipped"], over_ideas["f1_minus_shipped_interval"])
        low, high = found["f1_minus_shipped_interval"]
        over_proposals = f"{low:+.2f} to {high:+.2f}"
        more = _ideas_with_more_links(data)
    return [
        label,
        f"{entry['threshold']:.2f}",
        str(entry["groups"]),
        str(entry["unique"] + data["left_out"]),
        _with_interval(entry, "precision"),
        _with_interval(entry, "recall"),
        _with_interval(entry, "f1"),
        difference,
        over_proposals,
        more,
        _with_interval(entry, "ari"),
    ]


def _beside_shipped(
    results: Results, row: Callable[[str, Mapping[str, Any], str], list[str]]
) -> list[list[str]]:
    """The rows of the shipped rule, then one for each second model.

    The shipped rule is measured again in every job, and its 8-bit model rounds
    differently on some CPUs. It has one row for each different result, which
    names the candidates it stands beside when there is more than one."""
    beside: list[tuple[list[str], list[str]]] = []
    for name, result in _second(results):
        cells = row("", result, second_look.SHIPPED)
        for seen, names in beside:
            if seen == cells:
                names.append(name)
                break
        else:
            beside.append((cells, [name]))
    rows = []
    for cells, names in beside:
        label = "Shipped rule"
        if len(beside) > 1:
            label += ", beside " + " and ".join(f"`{name}`" for name in names)
        rows.append([label, *cells[1:]])
    return rows + [
        row(f"With `{name}`", result, second_look.SECOND) for name, result in _second(results)
    ]


def second_look_grouping_table(results: Results) -> str:
    """The grouping of the synthetic Wikithon, as shipped and with each second model."""
    header = [
        "Grouping",
        "Threshold",
        "Groups",
        "Unique voices",
        "Pair precision",
        "Pair recall",
        "Pair F1",
        "F1 minus the shipped rule",
        "The same interval over proposals",
        "Shared ideas with more links",
        "ARI",
    ]
    return _table(header, _beside_shipped(results, _grouped_row))


def second_look_thresholds_table(results: Results) -> str:
    """How far any threshold could take each grouping: the best pair F1, found with the
    answers. For the shipped rule it comes from the sweep of the rules step."""
    rows = []
    ruled = _measured_rules(results)
    sweeps = [("Shipped rule", None, ruled["synthetic"]["sweep"])] if ruled else []
    sweeps += [
        (f"With `{name}`", result["synthetic"]["same_idea_pairs"], result["synthetic"]["sweep"])
        for name, result in _second(results)
    ]
    for label, reached, sweep in sweeps:
        best = max(sweep, key=lambda point: (point["f1"] or 0.0, point["threshold"]))
        rows.append(
            [
                label,
                "n/a" if reached is None else f"{reached['read']} of {reached['pairs']}",
                f"{best['f1']:.2f}",
                f"{best['threshold']:.2f}",
                _share(best["precision"]),
                _share(best["recall"]),
            ]
        )
    header = [
        "Grouping",
        "Pairs with the same idea that were read",
        "Best pair F1 at any threshold",
        "At",
        "Pair precision there",
        "Pair recall there",
    ]
    return _table(header, rows)


def _in_groups(found: Mapping[str, Any]) -> str:
    """How many of the 40 unrelated proposals a rule puts in groups, and the largest group."""
    if found["in_groups"] == 0:
        return "none"
    return f"{found['in_groups']:g} of 40; largest group {found['largest']}"


def _guard_row(label: str, result: Mapping[str, Any], rule: str) -> list[str]:
    unrelated = [_in_groups(result["unrelated"][kind][rule]) for kind in second_look.KINDS]
    together = all(all(found["rules"][rule]["together"]) for found in result["copies"].values())
    nusax = [
        f"{found['rules'][rule]['ari']:.3f}"
        for found in (result["nusax"][name] for name in second_look.nusax_settings())
    ]
    worse = "n/a"
    if rule == second_look.SECOND:
        guards = result["verdict"]["guards"]
        failed = sum(1 for passed in guards.values() if not passed)
        worse = f"{failed} of {len(guards)}"
    return [label, *unrelated, _check(together), *nusax, worse]


def second_look_guards_table(results: Results) -> str:
    """The guards of #136, as shipped and with each second model."""
    header = [
        "Grouping",
        "40 unrelated proposals in groups",
        "Words shuffled, mean of 10",
        "Order shuffled, mean of 10",
        "Copies together",
        "NusaX ARI, focus languages",
        "Buginese",
        "Madurese",
        "Guards worse than shipped",
    ]
    return _table(header, _beside_shipped(results, _guard_row), left=len(header))


def second_look_cost_table(results: Results) -> str:
    """What grouping 1,000 proposals costs with each second model, beside the shipped rule."""
    rows = []
    for name, result in _second(results, "second_look_cost"):
        entry = results["second_look_cost"][name]
        spent, beside = result["second_look"], result["shipped"]
        runs = spent["runs"]
        rows.append(
            [
                f"`{name}`",
                _mb(entry["model"]["download_bytes"]),
                _mb(spent["peak_memory_bytes"]),
                f"{spent['seconds']:,.0f}",
                f"{runs[0]['pairs_read']:,}",
                f"{runs[0]['model_calls']:,}",
                str(len(runs)),
                _mb(beside["peak_memory_bytes"]),
                f"{beside['seconds']:,.0f}",
                _machine(entry),
            ]
        )
    header = [
        "Second model",
        "Download (MB)",
        "Peak memory (MB)",
        "1,000 proposals (s)",
        "Pairs read",
        "Model calls",
        "Runs",
        "Shipped rule there: peak (MB)",
        "Its time (s)",
        "Measured on",
    ]
    return _table(header, rows)


def second_look_verdict_table(results: Results) -> str:
    """The five criteria of the issue for each candidate."""
    spent = dict(_second(results, "second_look_cost"))
    rows = []
    for name, result in _second(results):
        found = result["verdict"]
        cost = spent.get(name, {}).get("second_look", {})
        answers = [
            found["f1_above_shipped"],
            found["precision_enough"],
            found["no_guard_worse"],
            cost.get("under_1_gb"),
            cost.get("under_10_minutes"),
        ]
        passes = None if None in answers else all(answers)
        rows.append([f"`{name}`", *(_check(answer) for answer in answers), _check(passes)])
    header = [
        "Candidate",
        "1. F1 above the shipped rule's, outside the interval",
        f"2. Pair precision at least {second_look.MIN_PRECISION:.2f}",
        "3. No guard worse",
        "4. Peak under 1 GB",
        "5. Under 10 minutes",
        "Passes",
    ]
    return _table(header, rows, left=len(header))


TABLES: dict[str, Callable[[Results], str]] = {
    "models": model_table,
    "retrieval": retrieval_table,
    "retrieval_by_language": retrieval_language_table,
    "retrieval_intervals": retrieval_interval_table,
    "threshold": threshold_table,
    "grouping": grouping_table,
    "grouping_by_language": grouping_language_table,
    "dictionary": dictionary_table,
    "coverage": coverage_table,
    "stress": stress_table,
    "synthetic": synthetic_table,
    "cost": cost_table,
    "cost_beside_default": cost_beside_default_table,
    "default": default_table,
    "loraxbench": loraxbench_table,
    "loraxbench_nusax": loraxbench_nusax_table,
    "loraxbench_checks": loraxbench_checks_table,
    "neighbour_floor": neighbour_floor_table,
    "neighbours": neighbours_table,
    "neighbours_together": neighbours_together_table,
    "neighbours_synthetic": neighbours_synthetic_table,
    "methods_nusax": methods_nusax_table,
    "methods_synthetic": methods_synthetic_table,
    "methods_sweep": methods_sweep_table,
    "rules_criteria": rules_criteria_table,
    "rules_synthetic": rules_synthetic_table,
    "rules_thresholds": rules_threshold_table,
    "rules_models_criteria": rules_models_criteria_table,
    "rules_models_synthetic": rules_models_synthetic_table,
    "rules_models_chance": rules_models_chance_table,
    "second_look_files": second_look_files_table,
    "second_look_ranking": second_look_ranking_table,
    "second_look_grouping": second_look_grouping_table,
    "second_look_thresholds": second_look_thresholds_table,
    "second_look_guards": second_look_guards_table,
    "second_look_cost": second_look_cost_table,
    "second_look_verdict": second_look_verdict_table,
    "aksara": aksara_table,
    "aksara_words": aksara_words_table,
}


def tables(results: Results | None = None) -> dict[str, str]:
    found = results if results is not None else load()
    return {name: build(found) for name, build in TABLES.items()}


def fill(document: str, found: Mapping[str, str]) -> str:
    """``document`` with the table after each marker replaced by the one in ``found``."""
    lines = document.split("\n")
    out: list[str] = []
    index = 0
    while index < len(lines):
        out.append(lines[index])
        match = MARKER.fullmatch(lines[index].strip())
        index += 1
        if match is None:
            continue
        name = match.group(1)
        if name not in found:
            raise KeyError(f"no table called {name!r}")
        while index < len(lines) and lines[index].startswith("|"):
            index += 1
        out.extend(found[name].split("\n"))
    return "\n".join(out)


def markers(document: str) -> list[str]:
    return [m.group(1) for line in document.split("\n") if (m := MARKER.fullmatch(line.strip()))]


def main(write: bool = False, document: Path = DOCUMENT) -> None:
    found = tables()
    if not write:
        for name, text in found.items():
            print(f"<!-- table: {name} -->\n{text}\n")
        return
    text = document.read_text(encoding="utf-8")
    document.write_text(fill(text, found), encoding="utf-8")
    missing = sorted(set(found) - set(markers(text)))
    print(f"{document.name}: tables refreshed" + (f"; no marker for {missing}" if missing else ""))
