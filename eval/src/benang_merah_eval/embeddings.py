"""Encode NusaX splits with an engine embedder, keeping the vectors in eval/.work.

Vectors are cached by a fingerprint of the model files and the exact texts, so
an experiment can be repeated, or a later step such as the explorer can run,
without the model on disk.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

import numpy as np
from benang_merah.embed import Embedder

from benang_merah_eval.nusax import Split
from benang_merah_eval.paths import WORK_DIR

Vectors = dict[str, np.ndarray]
Transform = Callable[[str, str], str]


def _key(model_fingerprint: str, texts: Mapping[str, Sequence[str]]) -> str:
    digest = hashlib.sha256(model_fingerprint.encode("utf-8"))
    for lang in sorted(texts):
        digest.update(b"\x1e" + lang.encode("utf-8"))
        for text in texts[lang]:
            digest.update(b"\x1f" + text.encode("utf-8"))
    return digest.hexdigest()[:20]


def texts_for(
    split: Split, langs: Sequence[str], transform: Transform | None = None
) -> dict[str, list[str]]:
    return {
        lang: [transform(lang, text) if transform else text for text in split.texts[lang]]
        for lang in langs
    }


def cache_file(model: str, split: str, variant: str, key: str, work_dir: Path = WORK_DIR) -> Path:
    return work_dir / "embeddings" / model / f"{split}-{variant}-{key}.npy"


def cached_vectors(
    model: str,
    model_fingerprint: str,
    split: Split,
    langs: Sequence[str],
    *,
    variant: str = "plain",
    transform: Transform | None = None,
    work_dir: Path = WORK_DIR,
) -> Vectors | None:
    """Vectors stored by an earlier encode_split call, or None."""
    texts = texts_for(split, langs, transform)
    path = cache_file(model, split.name, variant, _key(model_fingerprint, texts), work_dir)
    if not path.exists():
        return None
    stored = np.load(path)
    return {lang: stored[index] for index, lang in enumerate(sorted(langs))}


def encode_split(
    embedder: Embedder,
    model_fingerprint: str,
    split: Split,
    langs: Sequence[str],
    *,
    variant: str = "plain",
    transform: Transform | None = None,
    work_dir: Path = WORK_DIR,
    log: Callable[[str], None] = print,
) -> Vectors:
    """Vectors of every sentence of ``split`` in ``langs``: one array per language, rows by id."""
    found = cached_vectors(
        embedder.name,
        model_fingerprint,
        split,
        langs,
        variant=variant,
        transform=transform,
        work_dir=work_dir,
    )
    if found is not None:
        return found
    texts = texts_for(split, langs, transform)
    path = cache_file(embedder.name, split.name, variant, _key(model_fingerprint, texts), work_dir)
    flat = [text for lang in langs for text in texts[lang]]
    started = time.perf_counter()
    matrix = embedder.encode(flat)
    log(
        f"{embedder.name}: encoded {len(flat)} {split.name} texts ({variant}) "
        f"in {time.perf_counter() - started:.1f} s"
    )
    n = len(split)
    vectors = {
        lang: np.ascontiguousarray(matrix[i * n : (i + 1) * n]) for i, lang in enumerate(langs)
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, np.stack([vectors[lang] for lang in sorted(langs)]))
    return vectors
