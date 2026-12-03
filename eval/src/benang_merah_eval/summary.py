"""Choose the recommended model from the measured numbers and write summary.json.

The rule was fixed before any model was run:

1. A model must fit the memory budget: a peak of at most 1 GiB while encoding
   1,000 sentences with 2 threads, so the engine can run next to MediaWiki and
   its database on a droplet with 2 GB of memory.
2. Among those, the model with the best score wins. The score is the adjusted
   Rand index of the engine's grouping on the focus languages once the engine
   can group (issue #1); until then it is retrieval top 1 on the focus
   languages (Balinese, Banjar, Buginese, Javanese and Madurese against
   Indonesian, both directions).
3. A model within 0.01 of that score that needs less memory is preferred, as
   such a small difference is about the size of the sampling noise on 400
   test sentences.

The hash backend is a baseline, not a language model, and is never chosen.
"""

from __future__ import annotations

from typing import Any

from benang_merah_eval.engine import default_model
from benang_merah_eval.jsonio import read_json
from benang_merah_eval.nusax import FOCUS, LANGUAGE_NAMES, LANGUAGES, attribution
from benang_merah_eval.paths import RESULTS_DIR

MEMORY_BUDGET_BYTES = 1 << 30
NEAR_TIE = 0.01
MB = 1_000_000
STEPS = ("retrieval", "threshold", "ablation", "cost")

LIMITS = [
    {
        "id": "NusaX berisi ulasan produk, makanan dan tempat, "
        "bukan tulisan warga tentang isu publik.",
        "en": "NusaX holds product, food and place reviews, not civic writing.",
    },
    {
        "id": "Bahasa Sasak dan Makassar tidak ada di NusaX, jadi belum diukur.",
        "en": "Sasak and Makassarese are not in NusaX, so they are not measured.",
    },
    {
        "id": "Kalimat yang sama dalam bahasa lain adalah terjemahan, sedangkan jawaban "
        "anak muda yang berbagi gagasan biasanya ditulis dengan kata yang berbeda.",
        "en": "The same sentence in another language is a translation; young people who "
        "share an idea usually write it in different words.",
    },
    {
        "id": "Skor pada data sintetis bukan bukti bahwa alat ini bekerja pada Wikithon nyata.",
        "en": "Scores on synthetic data are not evidence that the tool works on real Wikithons.",
    },
]


def _load(name: str) -> dict[str, Any]:
    path = RESULTS_DIR / f"{name}.json"
    models: dict[str, Any] = read_json(path)["models"] if path.exists() else {}
    return models


def _mb(value: int | None) -> float | None:
    return None if value is None else value / MB


def choose(rows: list[dict[str, Any]]) -> tuple[dict[str, Any], str]:
    """Apply the rule in the module docstring to one row per model."""
    rows = [row for row in rows if not row.get("baseline")]
    fits = [row for row in rows if row["peak_memory_bytes"] <= MEMORY_BUDGET_BYTES]
    if not fits:
        cheapest = min(rows, key=lambda row: row["peak_memory_bytes"])
        return cheapest, "No model fits the memory budget, so the one that needs the least memory."
    best = max(fits, key=lambda row: row["score"])
    close = [row for row in fits if best["score"] - row["score"] <= NEAR_TIE]
    chosen = min(close, key=lambda row: row["peak_memory_bytes"])
    if chosen is best:
        reason = "Highest score among the models that fit the memory budget."
    else:
        reason = f"Within {NEAR_TIE} of the highest score ({best['name']}) and needs less memory."
    return chosen, reason


def _row(name: str, results: dict[str, dict[str, Any]]) -> dict[str, Any]:
    card = results["retrieval"][name]["model"]
    found = results["retrieval"][name]["result"]
    calibrated = results["threshold"][name]["result"]["recommended"]
    glossed = results["ablation"][name]["result"]["headline"]
    spent = results["cost"][name]["result"]
    sentences = spent["threads"]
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
        "retrieval": {
            group: {k: found["macro"][group]["mean"][k] for k in ("top1", "top5")}
            for group in ("focus", "local", "all")
        },
        "retrieval_by_language": {
            lang: {
                way: {k: found["languages"][lang][way][k] for k in ("top1", "top5")}
                for way in ("to_id", "from_id")
            }
            for lang in LANGUAGES
            if lang in found["languages"]
        },
        "threshold": calibrated["threshold"],
        "threshold_pairs": {
            k: calibrated[k] for k in ("f1", "precision", "recall", "false_positive_rate")
        },
        "dictionary": glossed,
    }


def build() -> dict[str, Any]:
    results = {step: _load(step) for step in STEPS}
    names = [name for name in results["retrieval"] if all(name in results[s] for s in STEPS)]
    if not names:
        raise RuntimeError("summary needs every model step; run them first")
    rows = [_row(name, results) for name in names]
    for row in rows:
        row["score"] = row["retrieval"]["focus"]["top1"]
    chosen, reason = choose(rows)
    environment = results["cost"][chosen["name"]]["environment"]
    hidden = ("peak_memory_bytes", "score")
    return {
        "question": (
            "Can a small multilingual model on CPU put the same idea written in Balinese, Banjar, "
            "Buginese, Javanese, Madurese and Indonesian into the same group?"
        ),
        "recommended": {
            "model": chosen["name"],
            "threshold": chosen["threshold"],
            "reason": reason,
            "score": "retrieval top 1 on the focus languages, both directions",
            "memory_budget_mb": MEMORY_BUDGET_BYTES / MB,
            "engine_default": default_model(),
        },
        "headline": {k: v for k, v in chosen.items() if k not in hidden},
        "models": [{k: v for k, v in row.items() if k not in hidden} for row in rows],
        "languages": [
            {"code": lang, "name": LANGUAGE_NAMES[lang], "focus": lang in FOCUS}
            for lang in LANGUAGES
        ],
        "limits": LIMITS,
        "machine": environment["machine"],
        "measured_at": environment["measured_at"],
        "attribution": attribution(),
        "details": "https://github.com/raulilma/benang-merah/blob/main/docs/evaluation.md",
    }
