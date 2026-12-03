"""Experiment d: does a word list help where the model is weak?

NusaX-Lexicon maps words of each local language to Indonesian. With glosses
on, every local language text is followed by the Indonesian glosses of the
words the lexicon knows, in brackets, and that is embedded instead of the text
alone. Indonesian and English texts stay as they are. Retrieval against
Indonesian is then compared with glosses off and on, on the same test
sentences.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

import numpy as np

from benang_merah_eval import retrieval
from benang_merah_eval.lexicon import coverage, glosses_in, load_lexicon
from benang_merah_eval.nusax import LOCAL, Split

Lexicons = Mapping[str, Mapping[str, tuple[str, ...]]]
MODE = "local language text followed by the Indonesian glosses of known words, in brackets"


def load_lexicons() -> dict[str, dict[str, tuple[str, ...]]]:
    return {lang: load_lexicon(lang) for lang in LOCAL}


def glossing(lexicons: Lexicons) -> Callable[[str, str], str]:
    """A text transform that appends Indonesian glosses to local language text."""

    def transform(lang: str, text: str) -> str:
        if lang not in lexicons:
            return text
        found = glosses_in(text, lexicons[lang])
        return f"{text} ({' '.join(found)})" if found else text

    return transform


def _change(on: Mapping[str, float], off: Mapping[str, float]) -> dict[str, float]:
    return {key: on[key] - off[key] for key in ("top1", "top5", "mrr")}


def run(
    split: Split,
    plain: Mapping[str, np.ndarray],
    glossed: Mapping[str, np.ndarray],
    lexicons: Lexicons,
) -> dict[str, Any]:
    """Compare retrieval with plain local language vectors and with glossed ones."""
    with_glosses = {**plain, **{lang: glossed[lang] for lang in LOCAL}}
    off = retrieval.evaluate(plain, split.languages)
    on = retrieval.evaluate(with_glosses, split.languages)
    languages = {}
    for lang in LOCAL:
        before, after = off["languages"][lang], on["languages"][lang]
        languages[lang] = {
            "lexicon_headwords": len(lexicons[lang]),
            "coverage": coverage(split.texts[lang], lexicons[lang]),
            "off": before,
            "on": after,
            "change": {
                way: _change(after[way], before[way]) for way in ("to_id", "from_id", "mean")
            },
        }
    macro = {
        group: {
            "off": off["macro"][group]["mean"],
            "on": on["macro"][group]["mean"],
            "change": _change(on["macro"][group]["mean"], off["macro"][group]["mean"]),
        }
        for group in ("focus", "local")
    }
    return {
        "mode": MODE,
        "languages": languages,
        "macro": macro,
        "headline": {
            "retrieval_top1_focus_off": macro["focus"]["off"]["top1"],
            "retrieval_top1_focus_on": macro["focus"]["on"]["top1"],
            "retrieval_top1_local_off": macro["local"]["off"]["top1"],
            "retrieval_top1_local_on": macro["local"]["on"]["top1"],
        },
    }
