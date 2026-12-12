"""Turn text into vectors, with a small ONNX model on CPU or with offline hashing.

Usage::

    from benang_merah.embed import load_embedder

    embedder = load_embedder("e5-small")
    vectors = embedder.encode(["Sekolah perlu ruang BK yang nyaman.", "..."])

``encode`` returns a float32 array of shape ``(len(texts), embedder.dim)`` whose
rows have length 1, so the dot product of two rows is their cosine similarity.

By default each text is encoded on its own (``batch_size=1``), so its vector
depends only on that text. The 8-bit ONNX files quantise activations
dynamically, with one scale for everything in a model call, so a text encoded
in a batch gets a vector that depends slightly on its batch mates. Larger
batches are faster, but give that independence up.

Two backends share this interface:

``onnx``
    A quantized multilingual sentence embedding model run by ONNX Runtime on
    CPU, with the model's own tokenizer. Files are downloaded once and checked
    against the hashes in :mod:`benang_merah.models`.
``hash``
    Character n-gram feature hashing. Deterministic, offline and instant, so
    the tests and CI need no model. It only sees shared spelling: it cannot
    tell that two proposals in different languages mean the same thing.
"""

from __future__ import annotations

import functools
import hashlib
import json
import math
import os
import re
import struct
import unicodedata
from abc import ABC, abstractmethod
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from .download import ensure_model
from .models import DEFAULT_MODEL, ModelSpec, get_model
from .textutil import MARKS

if TYPE_CHECKING:
    import onnxruntime
    import tokenizers

DEFAULT_BATCH_SIZE = 1
"""Texts per model call: one, so no text's vector depends on the others."""


class Embedder(ABC):
    """Common interface of every backend."""

    spec: ModelSpec

    @property
    def name(self) -> str:
        """Short registry name, for example ``e5-small`` or ``hash``."""
        return self.spec.name

    @property
    def dim(self) -> int:
        """Length of each vector."""
        return self.spec.dim

    def encode(self, texts: Sequence[str], batch_size: int = DEFAULT_BATCH_SIZE) -> np.ndarray:
        """Embed ``texts`` and return a float32 array of L2 normalised rows.

        By default each text is encoded on its own, so adding or removing a
        text never changes the vector of another. A larger ``batch_size`` runs
        several texts per model call, which is faster, but with the 8-bit
        models each vector then depends slightly on the texts in its batch.
        """
        if isinstance(texts, str):
            raise TypeError("encode() takes a sequence of strings, not a single string")
        items = list(texts)
        for item in items:
            if not isinstance(item, str):
                raise TypeError(f"encode() takes strings, got {type(item).__name__}")
        if batch_size < 1:
            raise ValueError("batch_size must be at least 1")
        if not items:
            return np.zeros((0, self.dim), dtype=np.float32)
        return _normalise(self._encode(items, batch_size))

    @abstractmethod
    def _encode(self, texts: list[str], batch_size: int) -> np.ndarray:
        """Return one row per text, before normalisation."""

    def unknown_shares(self, texts: Sequence[str]) -> list[float]:
        """For each text, the share of its letters that the model reads as unknown.

        Letters and the marks on them count (Unicode categories L and M);
        digits, punctuation and spaces do not. A text without letters scores
        0. This backend reads every character, so every share is 0.
        """
        return [0.0 for _ in texts]


def _letter_share(text: str, spans: Sequence[tuple[int, int]]) -> float:
    """Share of the letters of ``text`` inside the character ``spans``."""
    letters = [i for i, char in enumerate(text) if unicodedata.category(char)[0] in "LM"]
    if not letters:
        return 0.0
    inside = bytearray(len(text))
    for start, end in spans:
        inside[start:end] = b"\x01" * (end - start)
    return sum(inside[i] for i in letters) / len(letters)


def _normalise(vectors: np.ndarray) -> np.ndarray:
    vectors = np.asarray(vectors, dtype=np.float32)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.where(norms > 0, norms, 1.0)


# Hash backend

_WORD = re.compile(rf"(?:\w|[{MARKS}])+")
_NGRAMS = (3, 4, 5)
_EMPTY = "\x00empty"


@functools.lru_cache(maxsize=1 << 16)
def _bucket(feature: str, dim: int) -> tuple[int, float]:
    """Stable bucket and sign of a feature (Python's own hash() changes per process)."""
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    value = int.from_bytes(digest, "little")
    return value % dim, -1.0 if value >> 63 else 1.0


def hash_features(text: str) -> Counter[str]:
    """Words and character n-grams (3 to 5, with word boundaries) of normalised text."""
    features: Counter[str] = Counter()
    for word in _WORD.findall(unicodedata.normalize("NFKC", text).casefold()):
        features["w:" + word] += 1
        padded = f"<{word}>"
        for n in _NGRAMS:
            for start in range(len(padded) - n + 1):
                features["c:" + padded[start : start + n]] += 1
    return features


class HashEmbedder(Embedder):
    """Signed feature hashing of words and character n-grams, weighted 1 + log(count).

    A text without any word maps to one fixed unit vector, so every row can be
    normalised and all empty texts are identical to each other.
    """

    def __init__(self, spec: ModelSpec) -> None:
        self.spec = spec

    def _vector(self, text: str) -> np.ndarray:
        vector = np.zeros(self.dim, dtype=np.float64)
        features = hash_features(text) or Counter({_EMPTY: 1})
        for feature, count in features.items():
            index, sign = _bucket(feature, self.dim)
            vector[index] += sign * (1.0 + math.log(count))
        if not vector.any():  # every feature cancelled out, which is possible but rare
            index, sign = _bucket(_EMPTY, self.dim)
            vector[index] = sign
        return vector

    def _encode(self, texts: list[str], batch_size: int) -> np.ndarray:
        return np.stack([self._vector(text) for text in texts])


# ONNX backend

_ONNX_INT_TYPES = {"tensor(int64)": np.int64, "tensor(int32)": np.int32}
_ONNX_FLOAT_TYPES = {"tensor(float)": np.float32, "tensor(float16)": np.float16}
_TEXT_INPUTS = ("input_ids", "attention_mask", "token_type_ids", "position_ids")


def read_safetensors(path: Path) -> dict[str, np.ndarray]:
    """Read float32 tensors from a safetensors file without needing torch.

    The format is an 8 byte little-endian header length, a JSON header that
    gives each tensor's dtype, shape and byte range, then the raw data.
    """
    data = path.read_bytes()
    if len(data) < 8:
        raise ValueError(f"{path}: not a safetensors file")
    (length,) = struct.unpack("<Q", data[:8])
    header = json.loads(data[8 : 8 + length])
    base = 8 + length
    tensors: dict[str, np.ndarray] = {}
    for key, info in header.items():
        if key == "__metadata__":
            continue
        if info["dtype"] != "F32":
            raise ValueError(f"{path}: tensor {key} is {info['dtype']}, expected F32")
        start, end = info["data_offsets"]
        count = math.prod(info["shape"])
        if end - start != 4 * count or base + end > len(data):
            raise ValueError(f"{path}: tensor {key} has an inconsistent byte range")
        array = np.frombuffer(data, dtype="<f4", count=count, offset=base + start)
        tensors[key] = array.reshape(info["shape"]).astype(np.float32)
    return tensors


def _pad_id(tokenizer: tokenizers.Tokenizer) -> int:
    padding = tokenizer.padding
    if padding and padding.get("pad_id") is not None:
        return int(padding["pad_id"])
    for token in ("<pad>", "[PAD]", "<|endoftext|>"):
        token_id = tokenizer.token_to_id(token)
        if token_id is not None:
            return token_id
    raise ValueError("the tokenizer has no padding token")


class OnnxEmbedder(Embedder):
    """A sentence embedding model run by ONNX Runtime on CPU.

    Texts are tokenized once and, by default, run one at a time without
    padding. With a larger ``batch_size`` they are sorted by length and run
    in batches padded only to the longest text in each batch; the dynamic
    8-bit quantisation then takes one scale per batch, so a vector depends
    slightly on its batch mates. The output is pooled (mean over real
    tokens, the first token, or the last real one), passed through the
    optional dense layer, and normalised.

    A decoder exported with a key and value cache (Qwen3) gets an empty
    cache and the position of each token, so it reads each text from the
    start, as it was trained to.
    """

    def __init__(
        self, spec: ModelSpec, paths: dict[str, Path], *, threads: int | None = None
    ) -> None:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        # Telemetry is already off when the engine was imported first (see
        # __init__.py); this also stops the events of a runtime that someone
        # imported before the engine.
        ort.disable_telemetry_events()

        self.spec = spec
        options = ort.SessionOptions()
        if threads:
            options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        options.log_severity_level = 3
        if spec.graph_optimization == "basic":
            options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
        self._session: onnxruntime.InferenceSession = ort.InferenceSession(
            str(paths["onnx"]), sess_options=options, providers=["CPUExecutionProvider"]
        )
        self._inputs = {
            i.name: _ONNX_INT_TYPES.get(i.type, np.int64)
            for i in self._session.get_inputs()
            if i.name in _TEXT_INPUTS
        }
        # An empty cache for each layer of a decoder: (batch, heads, 0, size).
        self._cache = {
            i.name: (_ONNX_FLOAT_TYPES[i.type], [d if isinstance(d, int) else 0 for d in i.shape])
            for i in self._session.get_inputs()
            if i.name.startswith("past_key_values")
        }
        unknown_inputs = {i.name for i in self._session.get_inputs()} - {
            *self._inputs,
            *self._cache,
        }
        if unknown_inputs:
            raise ValueError(
                f"{spec.name}: the model takes inputs the engine cannot give: "
                f"{', '.join(sorted(unknown_inputs))}"
            )
        outputs = [o.name for o in self._session.get_outputs()]
        self._output = "last_hidden_state" if "last_hidden_state" in outputs else outputs[0]

        tokenizer = Tokenizer.from_file(str(paths["tokenizer"]))
        self._pad = _pad_id(tokenizer)
        unknown = (tokenizer.token_to_id(token) for token in ("<unk>", "[UNK]"))
        self._unknown = next((token_id for token_id in unknown if token_id is not None), None)
        tokenizer.no_padding()
        tokenizer.enable_truncation(max_length=spec.max_tokens)
        self._tokenizer = tokenizer

        self._dense: tuple[np.ndarray, np.ndarray] | None = None
        if "dense" in paths:
            tensors = read_safetensors(paths["dense"])
            weight, bias = tensors["linear.weight"], tensors["linear.bias"]
            if weight.shape != (spec.dim, weight.shape[1]) or bias.shape != (spec.dim,):
                raise ValueError(f"{paths['dense']}: unexpected dense layer shape")
            self._dense = (weight, bias)

    def unknown_shares(self, texts: Sequence[str]) -> list[float]:
        """For each text, the share of its letters inside unknown tokens.

        Only the part of a text the model reads (its first ``max_tokens``
        tokens) is looked at. A script the tokenizer does not know becomes one
        unknown token per word, so such a text scores 1.
        """
        if self._unknown is None:
            return [0.0 for _ in texts]
        shares = []
        for text, encoding in zip(texts, self._tokenizer.encode_batch(list(texts)), strict=True):
            read = text[: max((end for _, end in encoding.offsets), default=0)]
            unknown = [
                span
                for token, span in zip(encoding.ids, encoding.offsets, strict=True)
                if token == self._unknown
            ]
            shares.append(_letter_share(read, unknown))
        return shares

    def _pool(self, hidden: np.ndarray, mask: np.ndarray) -> np.ndarray:
        if self.spec.pooling == "cls":
            pooled = hidden[:, 0, :]
        elif self.spec.pooling == "last":
            last = np.maximum(mask.sum(axis=1) - 1, 0)
            pooled = hidden[np.arange(len(hidden)), last, :]
        else:
            weights = mask[:, :, None].astype(np.float32)
            pooled = (hidden * weights).sum(axis=1) / np.maximum(weights.sum(axis=1), 1e-9)
        if self._dense is not None:
            weight, bias = self._dense
            pooled = np.tanh(pooled @ weight.T + bias)
        return pooled

    def _encode(self, texts: list[str], batch_size: int) -> np.ndarray:
        encodings = self._tokenizer.encode_batch([self.spec.prefix + t for t in texts])
        lengths = np.array([len(e.ids) for e in encodings])
        order = np.argsort(-lengths, kind="stable")
        out = np.empty((len(texts), self.dim), dtype=np.float32)
        for start in range(0, len(order), batch_size):
            rows = order[start : start + batch_size]
            width = int(lengths[rows].max())
            ids = np.full((len(rows), width), self._pad, dtype=np.int64)
            mask = np.zeros((len(rows), width), dtype=np.int64)
            for row, index in enumerate(rows):
                sequence = encodings[index].ids
                ids[row, : len(sequence)] = sequence
                mask[row, : len(sequence)] = 1
            feeds: dict[str, Any] = {
                "input_ids": ids,
                "attention_mask": mask,
                "token_type_ids": np.zeros_like(ids),
                "position_ids": np.maximum(np.cumsum(mask, axis=1) - 1, 0),
            }
            feeds = {k: v.astype(self._inputs[k]) for k, v in feeds.items() if k in self._inputs}
            for name, (dtype, shape) in self._cache.items():
                feeds[name] = np.zeros([len(rows), *shape[1:]], dtype=dtype)
            hidden = np.asarray(self._session.run([self._output], feeds)[0], dtype=np.float32)
            out[rows] = self._pool(hidden, mask)
        return out


def load_embedder(
    name: str = DEFAULT_MODEL,
    cache_dir: str | os.PathLike[str] | None = None,
    *,
    threads: int | None = None,
) -> Embedder:
    """Return a ready embedder for registry model ``name``.

    ONNX model files are downloaded into ``cache_dir`` (default: see
    :func:`benang_merah.download.default_cache_dir`) on first use. ``threads``
    sets ONNX Runtime's intra-op thread count; ``None`` lets it choose.
    """
    spec = get_model(name)
    if spec.backend == "hash":
        return HashEmbedder(spec)
    if threads is not None and threads < 1:
        raise ValueError("threads must be at least 1")
    return OnnxEmbedder(spec, ensure_model(spec, cache_dir), threads=threads)
