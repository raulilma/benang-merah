"""Encode NusaX splits with an engine embedder, keeping the vectors in eval/.work.

Vectors are cached by a fingerprint of the model files, the batch size and the
exact texts, so an experiment can be repeated, or a later step such as the
explorer can run, without the model on disk. Texts are encoded with the
engine's own default batch size, one text at a time. The 8-bit models give a
text a slightly different vector when it shares a batch with others, so a
vector encoded in a batch is never served as one encoded on its own.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

import numpy as np
from benang_merah.embed import DEFAULT_BATCH_SIZE, Embedder

from benang_merah_eval.nusax import Split
from benang_merah_eval.paths import WORK_DIR

Vectors = dict[str, np.ndarray]
Transform = Callable[[str, str], str]


def _key(model_fingerprint: str, texts: Mapping[str, Sequence[str]], batch_size: int) -> str:
    digest = hashlib.sha256(model_fingerprint.encode("utf-8"))
    digest.update(f"\x1dbatch_size={batch_size}".encode())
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
    batch_size: int = DEFAULT_BATCH_SIZE,
    work_dir: Path = WORK_DIR,
) -> Vectors | None:
    """Vectors stored by an earlier encode_split call with the same batch size, or None."""
    texts = texts_for(split, langs, transform)
    key = _key(model_fingerprint, texts, batch_size)
    path = cache_file(model, split.name, variant, key, work_dir)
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
    batch_size: int = DEFAULT_BATCH_SIZE,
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
        batch_size=batch_size,
        work_dir=work_dir,
    )
    if found is not None:
        return found
    texts = texts_for(split, langs, transform)
    key = _key(model_fingerprint, texts, batch_size)
    path = cache_file(embedder.name, split.name, variant, key, work_dir)
    flat = [text for lang in langs for text in texts[lang]]
    started = time.perf_counter()
    matrix = embedder.encode(flat, batch_size=batch_size)
    log(
        f"{embedder.name}: encoded {len(flat)} {split.name} texts ({variant}, "
        f"batch size {batch_size}) in {time.perf_counter() - started:.1f} s"
    )
    n = len(split)
    vectors = {
        lang: np.ascontiguousarray(matrix[i * n : (i + 1) * n]) for i, lang in enumerate(langs)
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, np.stack([vectors[lang] for lang in sorted(langs)]))
    return vectors
