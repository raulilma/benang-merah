"""Experiment d: does a community word list help where the model is weak?

The engine can use a dictionary as an extra signal: a local language proposal
with no Indonesian version from its author also contributes its word by word
rendering into Indonesian, made from the dictionary, as one more text of the
proposal (centred as a language of its own). NusaX-Lexicon is loaded into
the engine's own Dictionary for this, so the experiment measures the engine's
mechanism with an openly licensed word list.

On the test split, with raw and with centred vectors, the signal is switched
off and on for retrieval against Indonesian, and for the engine's grouping on
the focus setting. Grouping with the signal on is scored twice: at the
translation threshold found without it (what happens when a curator switches
the signal on), and at one found with it on the validation split in the same
way (the signal at its best).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from benang_merah.dictionary import Dictionary
from benang_merah.embed import Embedder

from benang_merah_eval import engine, retrieval
from benang_merah_eval.grouping import group_sample, mean_scores, partition
from benang_merah_eval.lexicon import coverage, lexicon_rows, load_lexicon
from benang_merah_eval.nusax import LOCAL, SETTINGS, Split
from benang_merah_eval.texts import VARIANTS, by_language, item_vectors, items
from benang_merah_eval.threshold import grouping_sweep

MODE = (
    "the engine's dictionary signal: a local language text also contributes its word by "
    "word rendering into Indonesian, as one more text of the response"
)
GROUPING_SETTING = "focus"
METRICS = ("top1", "top5", "mrr")


def nusax_dictionary() -> Dictionary:
    """NusaX-Lexicon as an engine Dictionary: the first gloss of a headword wins."""
    return engine.dictionary(
        (lang, headword, gloss) for lang in LOCAL for headword, gloss in lexicon_rows(lang)
    )


def word_list_coverage(split: Split, dictionary: Dictionary) -> dict[str, Any]:
    """Per local language: lexicon size, share of words it knows, share of texts it renders."""
    out = {}
    for lang in LOCAL:
        texts = split.texts[lang]
        rendered = [engine.rendering(dictionary, lang, text) for text in texts]
        out[lang] = {
            "lexicon_headwords": len(load_lexicon(lang)),
            "coverage": coverage(texts, load_lexicon(lang)),
            "texts_with_rendering": sum(r is not None for r in rendered) / len(texts),
        }
    return out


def _change(on: Mapping[str, float], off: Mapping[str, float]) -> dict[str, float]:
    return {key: on[key] - off[key] for key in METRICS}


def retrieval_with_signal(
    embedder: Embedder, split: Split, dictionary: Dictionary, variant: str
) -> dict[str, Any]:
    off = retrieval.evaluate(
        by_language(embedder, split, split.languages, variant), split.languages
    )
    on = retrieval.evaluate(
        by_language(embedder, split, split.languages, variant, dictionary), split.languages
    )
    languages = {
        lang: {
            "off": off["languages"][lang]["mean"],
            "on": on["languages"][lang]["mean"],
            "change": _change(on["languages"][lang]["mean"], off["languages"][lang]["mean"]),
        }
        for lang in LOCAL
    }
    macro = {
        group: {
            "off": off["macro"][group]["mean"],
            "on": on["macro"][group]["mean"],
            "change": _change(on["macro"][group]["mean"], off["macro"][group]["mean"]),
        }
        for group in ("focus", "local")
    }
    return {"languages": languages, "macro": macro}


def grouping_with_signal(
    embedder: Embedder,
    test: Split,
    valid: Split,
    dictionary: Dictionary,
    variant: str,
    threshold: float,
    seed: int,
) -> dict[str, Any]:
    langs = SETTINGS[GROUPING_SETTING]
    calibration = items(valid, range(len(valid)), langs)
    swept = grouping_sweep(calibration, item_vectors(embedder, calibration, variant, dictionary))
    recalibrated = float(swept["best"]["threshold"])
    settings = {
        "off": (threshold, None),
        "on": (threshold, dictionary),
        "on_recalibrated": (recalibrated, dictionary),
    }
    runs: dict[str, list[dict[str, Any]]] = {name: [] for name in settings}
    for positions in partition(len(test), seed):
        chosen = items(test, positions, langs)
        for name, (value, used) in settings.items():
            found = group_sample(embedder, chosen, variant, value, ("fixed",), used)
            runs[name].append(found["fixed"])
    scores = {name: mean_scores(found) for name, found in runs.items()}
    return {
        "setting": GROUPING_SETTING,
        "threshold": threshold,
        "recalibrated_threshold": recalibrated,
        **scores,
        "change": _grouping_change(scores["on"], scores["off"]),
        "change_recalibrated": _grouping_change(scores["on_recalibrated"], scores["off"]),
    }


def _grouping_change(on: Mapping[str, Any], off: Mapping[str, Any]) -> dict[str, float]:
    return {key: on[key] - off[key] for key in ("ari", "nmi", "cross_language_pair_recall")}


def run(
    embedder: Embedder,
    test: Split,
    valid: Split,
    dictionary: Dictionary,
    thresholds: Mapping[str, float],
    seed: int,
) -> dict[str, Any]:
    return {
        "mode": MODE,
        "coverage": word_list_coverage(test, dictionary),
        **{
            variant: {
                "retrieval": retrieval_with_signal(embedder, test, dictionary, variant),
                "grouping": grouping_with_signal(
                    embedder, test, valid, dictionary, variant, thresholds[variant], seed
                ),
            }
            for variant in VARIANTS
        },
    }
