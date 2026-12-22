"""The one place where the evaluation calls the engine.

Embeddings come from benang_merah.embed, the model list from
benang_merah.models, and response vectors (with centring by language and the
optional dictionary signal) and grouping from benang_merah.grouping, so every
number measures what the engine ships.
"""

from __future__ import annotations

import copy
import os
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from benang_merah import models as registry
from benang_merah.dictionary import Dictionary
from benang_merah.download import is_cached, local_path, remove_model, resolve_cache_dir
from benang_merah.embed import Embedder, load_embedder
from benang_merah.grouping import group, response_vectors
from benang_merah.pipeline import Options, build_document
from benang_merah.responses import Response, load_responses

from benang_merah_eval import second_models

CacheDir = str | os.PathLike[str] | None


def evaluated_models() -> list[str]:
    """Every model in the registry, in registry order.

    The hash backend is included as a baseline: it sees spelling, not meaning,
    so it shows how much of a score shared words and names alone can earn.
    """
    return list(registry.MODELS)


def in_registry_order(names: Iterable[str]) -> list[str]:
    """``names`` in registry order, so tables do not follow the order of the runs.

    Names the registry does not know keep their order, after the others.
    """
    rank = {name: index for index, name in enumerate(registry.MODELS)}
    return sorted(names, key=lambda name: rank.get(name, len(rank)))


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
        if spec.onnx_data is not None:
            card["onnx"]["data"] = {
                "path": spec.onnx_data.path,
                "bytes": spec.onnx_data.size,
                "sha256": spec.onnx_data.sha256,
            }
    return card


def fingerprint(name: str) -> str:
    """Changes whenever the model files change, so cached vectors are never reused by mistake."""
    if second_models.is_second(name):
        return second_models.fingerprint(name)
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


# Grouping, through the engine's own code.

WIKITHON = "nusax"


class CachedEmbedder(Embedder):
    """The engine's embedder interface, serving vectors the evaluation already computed.

    The engine's grouping code asks an embedder for vectors. Grouping runs many
    times on the same texts (once per threshold and sample), and models are
    deleted after their run, so this serves that model's cached vectors
    instead. A text without a cached vector is an error, never a guess.
    """

    def __init__(self, name: str, vectors: Mapping[str, np.ndarray]) -> None:
        self.spec = registry.get_model(name)
        self._vectors = vectors

    def _encode(self, texts: list[str], batch_size: int) -> np.ndarray:
        missing = [text for text in texts if text not in self._vectors]
        if missing:
            raise KeyError(f"{self.name}: no cached vector for {len(missing)} texts")
        return np.stack([self._vectors[text] for text in texts])


def responses(items: Iterable[tuple[str, str, str]]) -> list[Response]:
    """One single-language response per (response id, language, text)."""
    return [
        Response(id=key, wikithon=WIKITHON, text={lang: text}, index=index)
        for index, (key, lang, text) in enumerate(items)
    ]


def vectors(
    embedder: Embedder,
    items: Sequence[tuple[str, str, str]],
    *,
    centre: bool,
    dictionary: Dictionary | None = None,
) -> np.ndarray:
    """The engine's vector for each response, centred by language or raw.

    With a dictionary, a local language text also contributes its word by
    word rendering into Indonesian, as the engine does with its dictionary
    signal switched on.
    """
    found: np.ndarray = response_vectors(
        responses(items),
        embedder,
        centre=centre,
        dictionary=dictionary,
        dictionary_signal=dictionary is not None,
    )
    return found


def cluster(
    unit_vectors: np.ndarray,
    threshold: float | str,
    prior: float | None = None,
    floor: float | None = None,
) -> tuple[np.ndarray, float]:
    """Group labels from the engine (a label used once is a unique voice) and the threshold used.

    ``threshold`` is a cosine similarity or ``"auto"``. Auto starts its search
    from ``prior`` when one is given, as the engine would from a threshold in
    its registry, and otherwise from the engine's data-driven start, which is
    what it ships: no registry model has a threshold. No threshold is lower
    than ``floor``, as in the engine (:func:`group_floor`).
    """
    grouping = group(unit_vectors, threshold, prior, floor=floor)
    return np.asarray(grouping.labels), float(grouping.threshold.value)


def group_floor(embedder: Embedder, variant: str) -> float | None:
    """The engine's floor for grouping vectors of ``variant`` (centred or raw) with this model."""
    spec = embedder.spec
    return spec.group_floor if variant == "centred" else spec.raw_group_floor


# The synthetic Wikithon, grouped by the engine's whole pipeline.

GENERATED_AT = datetime(2026, 12, 3, tzinfo=UTC)
"""Fixed timestamp for clusters documents made here, so a rerun gives the same output."""


def wikithon_responses(path: Path) -> list[Response]:
    """Responses read by the engine's own reader."""
    return load_responses(path)


def with_threshold(embedder: Embedder, threshold: float | None) -> Embedder:
    """A copy of ``embedder`` whose registry entry holds ``threshold``."""
    changed = copy.copy(embedder)
    changed.spec = replace(embedder.spec, threshold=threshold)
    return changed


def clusters_document(
    responses: Sequence[Response], wikithon: Mapping[str, Any], embedder: Embedder
) -> dict[str, Any]:
    """The engine's clusters document, with its default options."""
    document: dict[str, Any] = build_document(
        responses, dict(wikithon), embedder, Options(), generated_at=GENERATED_AT
    )
    return document


def dictionary(rows: Iterable[tuple[str, str, str]]) -> Dictionary:
    """An engine dictionary from (language, headword, Indonesian gloss) rows, first row wins."""
    found = Dictionary()
    for lang, headword, gloss in rows:
        found.add(lang, headword, gloss)
    return found


def rendering(found: Dictionary, lang: str, text: str) -> str | None:
    """The engine's word by word rendering of ``text`` into Indonesian, if any word is known."""
    rendered: str | None = found.substitute(text, lang)
    return rendered
