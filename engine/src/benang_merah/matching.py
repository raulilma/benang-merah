"""What the model reads: each text as its author wrote it, made readable for matching.

Every renderer shows the author's own words. Matching, that is the embedder
and the check of what the model can read below, uses :func:`matching_text`
instead: a short pipeline of steps, each a plain function from text to text,
applied in the order of ``STEPS``. Today there is one step:

``transliterate``
    Balinese, Javanese, Buginese (Lontara) and Makasar script are written in
    Latin letters by rule (:mod:`benang_merah.aksara`). The model's tokenizer
    knows no letter of these scripts.

A text field is then checked against the model's tokenizer
(:meth:`~benang_merah.embed.Embedder.unknown_shares`). When at least
``UNREADABLE_SHARE`` of its letters fall in tokens the model does not know,
the field is not used for matching: every word of it would look the same to
the model. A proposal with no field the model can read is kept out of the
groups, listed as a unique voice and flagged ``unreadable_script``, so that a
person reads it.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from . import aksara
from .embed import Embedder
from .responses import Response

TRANSLITERATED: tuple[str, ...] = ("bali", "jawa", "lontara", "makasar")
"""Scripts read in Latin letters, as keys of :data:`benang_merah.aksara.SCRIPTS`."""

UNREADABLE_SHARE = 0.5
"""Share of a field's letters in unknown tokens from which the field is not
used for matching. Text in a script the tokenizer does not know scores 1;
an Indonesian sentence with a word or two in such a script, about 0.2."""


def transliterate(text: str) -> str:
    """Runs of the scripts in ``TRANSLITERATED`` in Latin letters; the rest as it is."""
    return aksara.read(text, TRANSLITERATED)


STEPS: tuple[tuple[str, Callable[[str], str]], ...] = (("transliterate", transliterate),)


def matching_text(text: str) -> str:
    """``text`` as the model reads it, after every step in ``STEPS``."""
    for _, step in STEPS:
        text = step(text)
    return text


def readable_fields(
    responses: Sequence[Response], embedder: Embedder
) -> dict[str, tuple[str, ...]]:
    """For each response id, the language keys of the text fields the model can read."""
    keys: list[tuple[str, str]] = []
    texts: list[str] = []
    for response in responses:
        for lang, text in response.texts.items():
            keys.append((response.id, lang))
            texts.append(matching_text(text))
    found: dict[str, list[str]] = {response.id: [] for response in responses}
    for (response_id, lang), share in zip(keys, embedder.unknown_shares(texts), strict=True):
        if share < UNREADABLE_SHARE:
            found[response_id].append(lang)
    return {response_id: tuple(langs) for response_id, langs in found.items()}


def settings() -> dict[str, object]:
    """The matching settings, as recorded in ``generator.settings``."""
    return {
        "steps": [name for name, _ in STEPS],
        "transliterated": list(TRANSLITERATED),
        "unreadable_share": UNREADABLE_SHARE,
    }
