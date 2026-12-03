"""The one place where the evaluation calls the engine.

Embeddings come from benang_merah.embed and the model list from
benang_merah.models, so every number measures what the engine ships.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from benang_merah import models as registry
from benang_merah.download import is_cached, local_path, remove_model, resolve_cache_dir
from benang_merah.embed import Embedder, load_embedder

CacheDir = str | os.PathLike[str] | None


def evaluated_models() -> list[str]:
    """Every model in the registry, in registry order.

    The hash backend is included as a baseline: it sees spelling, not meaning,
    so it shows how much of a score shared words and names alone can earn.
    """
    return list(registry.MODELS)


def is_baseline(name: str) -> bool:
    return registry.get_model(name).backend != "onnx"


def default_model() -> str:
    return registry.DEFAULT_MODEL


def model_card(name: str) -> dict[str, Any]:
    """What a reader needs to know about a model, taken from the registry."""
    spec = registry.get_model(name)
    card: dict[str, Any] = {
        "name": spec.name,
        "backend": spec.backend,
        "baseline": spec.backend != "onnx",
        "description": spec.description,
        "licence": spec.licence,
        "upstream": spec.upstream,
        "upstream_revision": spec.upstream_revision,
        "dim": spec.dim,
        "pooling": spec.pooling,
        "prefix": spec.prefix,
        "max_tokens": spec.max_tokens,
        "download_bytes": spec.download_size,
        "registry_threshold": spec.threshold,
    }
    if spec.onnx is not None:
        card["onnx"] = {
            "repo": spec.onnx.repo,
            "revision": spec.onnx.revision,
            "path": spec.onnx.path,
            "bytes": spec.onnx.size,
            "sha256": spec.onnx.sha256,
        }
    return card


def fingerprint(name: str) -> str:
    """Changes whenever the model files change, so cached vectors are never reused by mistake."""
    spec = registry.get_model(name)
    parts = [spec.name, spec.prefix, str(spec.max_tokens), spec.pooling]
    parts += [f"{f.repo}@{f.revision}:{f.path}:{f.sha256}" for f in spec.files]
    return "|".join(parts)


def token_counts(name: str, texts: Sequence[str], cache_dir: CacheDir = None) -> list[int] | None:
    """Tokens per text as the engine feeds them to the model (prefix added, truncated)."""
    spec = registry.get_model(name)
    if spec.tokenizer is None:
        return None
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(local_path(spec.tokenizer, cache_dir)))
    tokenizer.no_padding()
    tokenizer.enable_truncation(max_length=spec.max_tokens)
    return [len(e.ids) for e in tokenizer.encode_batch([spec.prefix + t for t in texts])]


def load(name: str, cache_dir: CacheDir = None, threads: int | None = None) -> Embedder:
    return load_embedder(name, cache_dir, threads=threads)


def cached(name: str, cache_dir: CacheDir = None) -> bool:
    return is_cached(registry.get_model(name), cache_dir)


def remove(name: str, cache_dir: CacheDir = None) -> int:
    """Delete a model's files from the cache and return the bytes freed."""
    return remove_model(registry.get_model(name), cache_dir)


def cache_path(cache_dir: CacheDir = None) -> Path:
    return resolve_cache_dir(cache_dir)
