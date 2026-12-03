"""NusaX sentences as engine responses, and their vectors.

Every text becomes a response of its own with a single language, so the
engine has to link languages on meaning alone. Centring by language is
computed over exactly the texts passed in, as the engine computes it over
the responses of one Wikithon. Each result is reported for raw vectors and
for centred ones (the engine's default).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np
from benang_merah.dictionary import Dictionary
from benang_merah.embed import Embedder

from benang_merah_eval import engine
from benang_merah_eval.nusax import Split

VARIANTS: tuple[str, ...] = ("raw", "centred")


@dataclass(frozen=True)
class Item:
    key: str
    """Response id."""
    sentence: str
    """NusaX sentence id: texts with the same id are one idea, translated."""
    lang: str
    text: str


def items(split: Split, positions: Sequence[int], langs: Sequence[str]) -> list[Item]:
    """One item per sentence position and language, sentence by sentence."""
    return [
        Item(f"{split.name}-{split.ids[p]}-{lang}", split.ids[p], lang, split.texts[lang][p])
        for p in positions
        for lang in langs
    ]


def item_vectors(
    embedder: Embedder,
    chosen: Sequence[Item],
    variant: str,
    dictionary: Dictionary | None = None,
) -> np.ndarray:
    """The engine's response vector of every item, raw or centred over ``chosen``."""
    if variant not in VARIANTS:
        raise ValueError(f"unknown variant {variant!r}")
    return engine.vectors(
        embedder,
        [(item.key, item.lang, item.text) for item in chosen],
        centre=variant == "centred",
        dictionary=dictionary,
    )


def by_language(
    embedder: Embedder,
    split: Split,
    langs: Sequence[str],
    variant: str,
    dictionary: Dictionary | None = None,
) -> dict[str, np.ndarray]:
    """Vectors of every sentence of ``split`` in ``langs``: one array per language, rows by id."""
    chosen = items(split, range(len(split)), langs)
    matrix = item_vectors(embedder, chosen, variant, dictionary)
    return {lang: matrix[index :: len(langs)] for index, lang in enumerate(langs)}


def rendering_transform(dictionary: Dictionary) -> Callable[[str, str], str]:
    """Each text's dictionary rendering, or the text itself when no word is known.

    Used to encode every rendering the engine may ask for while the model is
    on disk; texts without a rendering are encoded as themselves, which the
    engine never asks for but which keeps one row per text.
    """

    def transform(lang: str, text: str) -> str:
        return engine.rendering(dictionary, lang, text) or text

    return transform
