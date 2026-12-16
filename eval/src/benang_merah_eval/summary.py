"""Choose the recommended model from the measured numbers and write summary.json.

The engine's default model is kept unless another model meets all three
conditions:

1. It fits a small server with 2 vCPUs: while encoding 1,000 sentences with 2
   threads, a peak of less than 1 GB of memory and less than 30 seconds.
2. It retrieves better on NusaX: a higher mean top 1 over the five focus
   languages (Balinese, Banjar, Buginese, Javanese and Madurese, each with
   Indonesian, centred vectors, both directions), and no focus language lower
   than with the default.
3. It groups the synthetic Wikithon at least as well: an adjusted Rand index
   at least as high as the default's, with the engine as it ships. A model
   that was not run on it cannot replace the default.

If several models qualify, the one with the best mean top 1 is chosen. The
hash backend is a baseline, not a language model, and is never chosen.

LoraxBench numbers, when loraxbench.json holds them, are reported next to the
NusaX ones for every model, but they take no part in the choice.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from benang_merah_eval import loraxbench
from benang_merah_eval.engine import default_model, in_registry_order
from benang_merah_eval.grouping import MODES
from benang_merah_eval.jsonio import read_json
from benang_merah_eval.nusax import FOCUS, LANGUAGE_NAMES, LANGUAGES, attribution
from benang_merah_eval.paths import RESULTS_DIR
from benang_merah_eval.texts import VARIANTS

MEMORY_BUDGET_BYTES = 1_000_000_000
TIME_BUDGET_SECONDS = 30.0
MB = 1_000_000
STEPS = ("retrieval", "threshold", "grouping", "ablation", "stress", "cost")
OPTIONAL_STEPS = ("synthetic", "loraxbench")
RULE = (
    "Keep the engine's default model unless another one fits 2 vCPUs (1,000 sentences with "
    "2 threads: peak memory under 1 GB, under 30 s), has a higher mean top 1 retrieval over "
    "the focus languages with no focus language lower, and groups the synthetic Wikithon "
    "with an adjusted Rand index at least as high."
)
GROUPING_KEYS = ("ari", "nmi", "cross_language_pair_recall", "pair_precision")
SYNTHETIC_KEYS = (
    "threshold",
    "groups",
    "unique",
    "ari",
    "nmi",
    "pair_recall",
    "pair_precision",
)

LIMITS = [
    {
        "id": "NusaX berisi ulasan produk, makanan, dan tempat, "
        "bukan tulisan warga tentang isu publik.",
        "en": "NusaX holds product, food and place reviews, not civic writing.",
    },
    {
        "id": "Bahasa Sasak tidak ada di NusaX, jadi diukur di LoraxBench, pada kalimat Wikipedia "
        "dan berita yang diterjemahkan. Bahasa Makassar belum diukur: kalimat yang diberi label "
        "Makassar di LoraxBench sebagian besar berbahasa Bugis.",
        "en": "Sasak is not in NusaX, so it is measured on LoraxBench, on translated Wikipedia and "
        "news sentences. Makassarese is still not measured: the LoraxBench sentences labelled "
        "Makassarese are mostly Buginese.",
    },
    {
        "id": "Kalimat yang sama dalam bahasa lain adalah terjemahan, sedangkan usulan "
        "anak muda yang berbagi gagasan biasanya ditulis dengan kata yang berbeda.",
        "en": "The same sentence in another language is a translation; young people who "
        "share an idea usually write it in different words.",
    },
    {
        "id": "Di NusaX setiap bahasa memuat kalimat yang sama, keadaan yang menguntungkan "
        "pemusatan per bahasa. Uji tekanan dengan isi yang berbeda per bahasa ada di laporan.",
        "en": "In NusaX every language holds the same sentences, which flatters centring by "
        "language. A stress test with different content per language is in the write-up.",
    },
    {
        "id": "Skor pada data sintetis bukan bukti bahwa alat ini bekerja pada Wikithon sungguhan.",
        "en": "Scores on synthetic data are not evidence that the tool works on real Wikithons.",
    },
]


def _load(name: str) -> dict[str, Any]:
    path = RESULTS_DIR / f"{name}.json"
    models: dict[str, Any] = read_json(path)["models"] if path.exists() else {}
    return models


def _mb(value: int | None) -> float | None:
    return None if value is None else value / MB


def _focus_top1(row: Mapping[str, Any]) -> list[float]:
    by_language = row["retrieval_by_language"]
    return [float(by_language[lang]["centred"]["mean"]["top1"]) for lang in FOCUS]


def fits(row: Mapping[str, Any]) -> bool:
    """Condition 1: fits a server with 2 vCPUs."""
    seconds = row["encode_1000_seconds"]["2"]
    return bool(row["peak_memory_bytes"] < MEMORY_BUDGET_BYTES and seconds < TIME_BUDGET_SECONDS)


def retrieves_better(row: Mapping[str, Any], default: Mapping[str, Any]) -> bool:
    """Condition 2: a higher mean top 1 over the focus languages, none of them lower."""
    mine, theirs = _focus_top1(row), _focus_top1(default)
    return sum(mine) > sum(theirs) and all(a >= b for a, b in zip(mine, theirs, strict=True))


def groups_synthetic_as_well(row: Mapping[str, Any], default: Mapping[str, Any]) -> bool | None:
    """Condition 3, or None when either model was not run on the synthetic Wikithon."""
    if row["synthetic"] is None or default["synthetic"] is None:
        return None
    return bool(
        row["synthetic"]["data_driven"]["ari"] >= default["synthetic"]["data_driven"]["ari"]
    )


def checks(row: Mapping[str, Any], default: Mapping[str, Any]) -> dict[str, bool | None]:
    """The three conditions for ``row`` against the default model."""
    return {
        "fits_2_vcpus": fits(row),
        "retrieves_better_than_default": retrieves_better(row, default),
        "groups_synthetic_at_least_as_well": groups_synthetic_as_well(row, default),
    }


def choose(rows: list[dict[str, Any]], default: str) -> tuple[dict[str, Any], str]:
    """Apply the rule in the module docstring to one row per model."""
    incumbent = next(row for row in rows if row["name"] == default)
    challengers = [
        row
        for row in rows
        if not row["baseline"]
        and row["name"] != default
        and all(value is True for value in checks(row, incumbent).values())
    ]
    if not challengers:
        return incumbent, (
            "The engine's default: no other model fits 2 vCPUs, retrieves better in the focus "
            "languages and groups the synthetic Wikithon at least as well."
        )
    best = max(challengers, key=lambda row: sum(_focus_top1(row)))
    return best, (
        "Fits 2 vCPUs, retrieves better than the default in the focus languages and groups "
        "the synthetic Wikithon at least as well."
    )


def _pick(scores: Mapping[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    return {key: scores[key] for key in keys}


def _with_intervals(scores: Mapping[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    """The scores named in ``keys``, each followed by its interval where the result has one."""
    found: dict[str, Any] = {}
    for key in keys:
        found[key] = scores[key]
        if f"{key}_interval" in scores:
            found[f"{key}_interval"] = scores[f"{key}_interval"]
    return found


def _bootstrap() -> dict[str, Any] | None:
    """Resamples and confidence of the NusaX retrieval intervals, or None without them."""
    path = RESULTS_DIR / "retrieval.json"
    found: dict[str, Any] | None = read_json(path).get("bootstrap") if path.exists() else None
    return found


def _loraxbench_row(entry: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """Centred LoraxBench retrieval, both ways averaged, with its interval."""
    if entry is None:
        return None
    found = entry["result"]["centred"]["languages"]
    both = {lang: found[lang]["mean"] for lang in loraxbench.LOCAL}
    return {lang: {"top1": s["top1"], "interval": s["top1_interval"]} for lang, s in both.items()}


def _loraxbench(default: str) -> dict[str, Any] | None:
    """What the site needs to show the LoraxBench numbers, or None without them."""
    path = RESULTS_DIR / "loraxbench.json"
    if not path.exists():
        return None
    found = read_json(path)
    if default not in found["models"]:
        return None
    data = found["data"]
    environment = found["models"][default]["environment"]
    marks = data["checks"]["function_words"]
    return {
        "sentences": data["sentences"],
        "bootstrap": found["bootstrap"],
        "languages": [
            {
                "code": lang,
                "name": loraxbench.LANGUAGE_NAMES[lang],
                "in_nusax": loraxbench.IN_NUSAX.get(lang),
                "matches_label": marks[lang]["matches_label"],
            }
            for lang in loraxbench.LOCAL
        ],
        "checks": data["checks"],
        "machine": environment["machine"],
        "measured_at": environment["measured_at"],
        "attribution": loraxbench.attribution(),
    }


def _row(name: str, results: dict[str, dict[str, Any]]) -> dict[str, Any]:
    card = results["retrieval"][name]["model"]
    found = results["retrieval"][name]["result"]
    calibrated = results["threshold"][name]["result"]["translation_threshold"]
    grouped = results["grouping"][name]["result"]
    glossed = results["ablation"][name]["result"]
    stressed = results["stress"][name]["result"]["samples"]
    smoke = results["synthetic"].get(name)
    spent = results["cost"][name]["result"]
    sentences = spent["threads"]
    focus = grouped["settings"]["focus"]
    return {
        "name": name,
        "baseline": card["baseline"],
        "description": card["description"],
        "licence": card["licence"],
        "upstream": card["upstream"] or None,
        "onnx_mb": _mb(spent["onnx_bytes"]),
        "download_mb": _mb(spent["download_bytes"]),
        "peak_memory_bytes": sentences["2"]["peak_memory_bytes"],
        "peak_memory_mb": _mb(sentences["2"]["peak_memory_bytes"]),
        "encode_1000_seconds": {k: v["encode_seconds_median"] for k, v in sentences.items()},
        "paragraphs_by_batch_size": {
            size: {
                "texts": run["texts"],
                "mean_tokens": run["mean_tokens"],
                "encode_seconds": run["encode_seconds_median"],
                "peak_memory_mb": _mb(run["peak_memory_bytes"]),
            }
            for size, run in spent["paragraphs"].items()
        },
        "translation_threshold": {variant: calibrated[variant] for variant in VARIANTS},
        "grouping": {
            variant: {mode: _pick(focus[variant][mode]["mean"], GROUPING_KEYS) for mode in MODES}
            for variant in VARIANTS
        },
        "grouping_by_language": {
            lang: {variant: grouped["pairs_with_id"][lang][variant]["ari"] for variant in VARIANTS}
            for lang in LANGUAGES
            if lang in grouped["pairs_with_id"]
        },
        "retrieval": {
            variant: {
                group: {k: found[variant]["macro"][group]["mean"][k] for k in ("top1", "top5")}
                for group in ("focus", "local", "all")
            }
            for variant in VARIANTS
        },
        "retrieval_by_language": {
            lang: {
                variant: {
                    way: _with_intervals(found[variant]["languages"][lang][way], ("top1", "top5"))
                    for way in ("to_id", "from_id", "mean")
                }
                for variant in VARIANTS
            }
            for lang in LANGUAGES
            if lang in found["raw"]["languages"]
        },
        "dictionary": {
            variant: {
                "retrieval_top1_focus_off": glossed[variant]["retrieval"]["macro"]["focus"]["off"][
                    "top1"
                ],
                "retrieval_top1_focus_on": glossed[variant]["retrieval"]["macro"]["focus"]["on"][
                    "top1"
                ],
                "grouping_ari_off": glossed[variant]["grouping"]["off"]["ari"],
                "grouping_ari_on": glossed[variant]["grouping"]["on"]["ari"],
                "grouping_ari_on_recalibrated": glossed[variant]["grouping"]["on_recalibrated"][
                    "ari"
                ],
            }
            for variant in VARIANTS
        },
        "stress": {
            kind: {
                variant: {
                    "ari": stressed[kind][variant]["fixed"]["ari"],
                    "auc": stressed[kind][variant]["auc"],
                }
                for variant in VARIANTS
            }
            for kind in ("control", "confounded")
        },
        "synthetic": None
        if smoke is None
        else {
            start: _pick(found, SYNTHETIC_KEYS)
            for start, found in smoke["result"]["starts"].items()
        },
        "loraxbench": _loraxbench_row(results["loraxbench"].get(name)),
    }


def build() -> dict[str, Any]:
    results = {step: _load(step) for step in (*STEPS, *OPTIONAL_STEPS)}
    found = results["retrieval"]
    names = in_registry_order(name for name in found if all(name in results[s] for s in STEPS))
    default = default_model()
    if default not in names or default not in results["synthetic"]:
        raise RuntimeError(f"summary needs every step for {default}, the engine's default")
    rows = [_row(name, results) for name in names]
    incumbent = next(row for row in rows if row["name"] == default)
    for row in rows:
        challenger = not row["baseline"] and row["name"] != default
        row["checks"] = checks(row, incumbent) if challenger else None
    chosen, reason = choose(rows, default)
    environment = results["cost"][chosen["name"]]["environment"]
    hidden = ("peak_memory_bytes",)
    return {
        "question": (
            "Can a small multilingual model on CPU put the same idea written in Balinese, Banjar, "
            "Buginese, Javanese, Madurese and Indonesian into the same group?"
        ),
        "recommended": {
            "model": chosen["name"],
            "translation_threshold": chosen["translation_threshold"]["centred"],
            "reason": reason,
            "rule": RULE,
            "budget": {
                "threads": 2,
                "peak_memory_mb": MEMORY_BUDGET_BYTES / MB,
                "encode_1000_seconds": TIME_BUDGET_SECONDS,
            },
            "engine_default": default,
        },
        "headline": {k: v for k, v in chosen.items() if k not in hidden},
        "models": [{k: v for k, v in row.items() if k not in hidden} for row in rows],
        "languages": [
            {"code": lang, "name": LANGUAGE_NAMES[lang], "focus": lang in FOCUS}
            for lang in LANGUAGES
        ],
        "bootstrap": _bootstrap(),
        "limits": LIMITS,
        "machine": environment["machine"],
        "measured_at": environment["measured_at"],
        "attribution": attribution(),
        "loraxbench": _loraxbench(default),
        "details": "https://github.com/raulilma/benang-merah/blob/main/docs/evaluation.md",
    }
