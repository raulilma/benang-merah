"""The small models of issue #367 that read two proposals together, pinned to exact files.

None of them is part of the engine. They are pinned the way
``benang_merah.models`` pins its models: a commit, a size and a SHA-256 for
every file, and the licence that the upstream model card declares, with the
upstream repository and commit next to it. The candidates, their files and
the order the files are tried in were fixed in the issue before any run.

Two kinds:

``reranker``
    A cross-encoder with one output, trained to say how well a passage answers
    a query. Its output is a log-odds.
``entailment``
    A natural language inference model with three outputs: whether the first
    text entails the second, is neutral to it, or contradicts it. Its score is
    the log-odds of entailment against the two others together.

A reader (:class:`PairReader`) gives the score of ordered pairs of texts, one
pair per model call, so that a score never depends on the other pairs, as the
engine encodes one text per call.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
from benang_merah.download import fetch, local_path
from benang_merah.models import RemoteFile

Kind = Literal["reranker", "entailment"]
CacheDir = str | os.PathLike[str] | None

MAX_TOKENS = 512
"""Tokens read of the two texts together, special tokens included, as in the issue."""
ENTAILMENT = 0
"""The place of "entailment" among the outputs, from the model's own configuration
(``id2label``: entailment, neutral, contradiction)."""


@dataclass(frozen=True)
class OnnxFile:
    """One ONNX export of a second model."""

    onnx: RemoteFile
    bits: int
    """Bits per weight: 8, 16 or 32."""
    data: RemoteFile | None = None
    """The weights of an export kept beside it in a second file."""

    @property
    def path(self) -> str:
        return self.onnx.path

    @property
    def files(self) -> tuple[RemoteFile, ...]:
        return (self.onnx,) if self.data is None else (self.onnx, self.data)

    @property
    def size(self) -> int:
        return sum(file.size for file in self.files)


@dataclass(frozen=True)
class SecondModel:
    """A model that reads two texts together, and the files that can run it."""

    name: str
    kind: Kind
    licence: str
    """SPDX identifier of the model licence, as declared upstream."""
    upstream: str
    upstream_revision: str
    tokenizer: RemoteFile
    candidates: tuple[OnnxFile, ...]
    """The exports, in the order they are tried."""
    chosen: str | None = None
    """Path of the export that the check against the upstream model chose
    (``second_look_parity``), and that every measure uses. None before the check."""

    @property
    def export(self) -> OnnxFile:
        """The export that every measure uses."""
        for file in self.candidates:
            if file.path == self.chosen:
                return file
        raise ValueError(f"{self.name}: no export has been chosen yet, run second_look_parity")


_MMARCO = ("cross-encoder/mmarco-mMiniLMv2-L12-H384-v1", "1427fd652930e4ba29e8149678df786c240d8825")
_GTE = (
    "onnx-community/gte-multilingual-reranker-base",
    "ee64367e35a2db0da46bb6497e13a18f8bd585cb",
)
_BGE = ("onnx-community/bge-reranker-v2-m3-ONNX", "6f5ff65298512715a1e669753bc754d2bc8f367b")
_NLI = (
    "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7",
    "b5113eb38ab63efdd7f280f8c144ea8b13f978ce",
)
_NLI_CONVERTED = (
    "onnx-community/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7-ONNX",
    "cdc8277b4682665e2f2e87cd83da7da07b153d75",
)

SECOND_MODELS: dict[str, SecondModel] = {
    model.name: model
    for model in (
        SecondModel(
            name="mmarco-minilm",
            kind="reranker",
            licence="Apache-2.0",
            upstream=_MMARCO[0],
            upstream_revision=_MMARCO[1],
            tokenizer=RemoteFile(
                *_MMARCO,
                "tokenizer.json",
                17082660,
                "62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626",
            ),
            candidates=(
                OnnxFile(
                    RemoteFile(
                        *_MMARCO,
                        "onnx/model_qint8_avx512_vnni.onnx",
                        118620017,
                        "1825907d6c1a9001ff78124780bbde20a614a8c3df3b63409cf3c72c6fe5c8b4",
                    ),
                    bits=8,
                ),
                OnnxFile(
                    RemoteFile(
                        *_MMARCO,
                        "onnx/model_quint8_avx2.onnx",
                        118620016,
                        "6c2513767fb63d008a4377bef7a7a3555433d9436342bb53e35a3a72ffc52d4b",
                    ),
                    bits=8,
                ),
                OnnxFile(
                    RemoteFile(
                        *_MMARCO,
                        "onnx/model_O4.onnx",
                        235460006,
                        "613b96ad598e707de925349280296d3fe0f792a03bb17ff4661b11781380a0c3",
                    ),
                    bits=16,
                ),
                OnnxFile(
                    RemoteFile(
                        *_MMARCO,
                        "onnx/model.onnx",
                        470883696,
                        "3e9a03ed1e966f7c5288dd4230e3d6a9bf5e3a170a06f1f4241c5bca12c6487c",
                    ),
                    bits=32,
                ),
            ),
            chosen="onnx/model_qint8_avx512_vnni.onnx",
        ),
        SecondModel(
            name="gte-reranker",
            kind="reranker",
            licence="Apache-2.0",
            upstream="Alibaba-NLP/gte-multilingual-reranker-base",
            upstream_revision="9ba3cad4568fc0c9299265c963d1eb11df23840d",
            tokenizer=RemoteFile(
                *_GTE,
                "tokenizer.json",
                17082999,
                "3ffb37461c391f096759f4a9bbbc329da0f36952f88bab061fcf84940c022e98",
            ),
            candidates=(
                OnnxFile(
                    RemoteFile(
                        *_GTE,
                        "onnx/model_quantized.onnx",
                        340858200,
                        "ccf51dba7f8aa9205753761cfaa68c55f741792501463a3bf25d7e5bcdac7c35",
                    ),
                    bits=8,
                ),
                OnnxFile(
                    RemoteFile(
                        *_GTE,
                        "onnx/model_uint8.onnx",
                        340858200,
                        "42593339249e2d0c3e3e0a28fe12c0b099d78ebc594e6d710db00d941580063f",
                    ),
                    bits=8,
                ),
                OnnxFile(
                    RemoteFile(
                        *_GTE,
                        "onnx/model_fp16.onnx",
                        629118152,
                        "baba50ee1c61dfc47601ca54518d325eab03560fd06c4b45685cc4ecc4514df4",
                    ),
                    bits=16,
                ),
                OnnxFile(
                    RemoteFile(
                        *_GTE,
                        "onnx/model.onnx",
                        1257814850,
                        "4712afa6eed2ba8c3f00bf5b90f37fa2c58e60f4f22cf37763d4a48f523ffcc9",
                    ),
                    bits=32,
                ),
            ),
            chosen="onnx/model_fp16.onnx",
        ),
        SecondModel(
            name="bge-reranker",
            kind="reranker",
            licence="Apache-2.0",
            upstream="BAAI/bge-reranker-v2-m3",
            upstream_revision="953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e",
            tokenizer=RemoteFile(
                *_BGE,
                "tokenizer.json",
                17082900,
                "8bf8afbfd11306bd872018c53bfdf2e160a56f8edbcf49933324404791c148d3",
            ),
            candidates=(
                OnnxFile(
                    RemoteFile(
                        *_BGE,
                        "onnx/model_quantized.onnx",
                        570727094,
                        "912fc1215c2dbff6499700534bd8d31253af01573861abbfc43afd1fab6cce5d",
                    ),
                    bits=8,
                ),
                OnnxFile(
                    RemoteFile(
                        *_BGE,
                        "onnx/model_uint8.onnx",
                        570727094,
                        "753fd4a83b13c66f06c3cdc8734397399b7301274900f34a36afa68589a4c1f9",
                    ),
                    bits=8,
                ),
                OnnxFile(
                    RemoteFile(
                        *_BGE,
                        "onnx/model_fp16.onnx",
                        1136209678,
                        "9b26f9185d2d26051f724c9fc3565e5d9614a9dd459b784c806c246232a70fe3",
                    ),
                    bits=16,
                ),
                OnnxFile(
                    RemoteFile(
                        *_BGE,
                        "onnx/model.onnx",
                        656891,
                        "faae32b124a9d54afb7e89b5e9896e03c18a9552d56d1d6b273a709a83012486",
                    ),
                    bits=32,
                    data=RemoteFile(
                        *_BGE,
                        "onnx/model.onnx_data",
                        2271088656,
                        "f009aa6c6cf21986fd7e0021fa66b20ccce27abc6900a57c7109c8496811bcbe",
                    ),
                ),
            ),
            chosen="onnx/model_quantized.onnx",
        ),
        SecondModel(
            name="mdeberta-nli",
            kind="entailment",
            licence="MIT",
            upstream=_NLI[0],
            upstream_revision=_NLI[1],
            tokenizer=RemoteFile(
                *_NLI,
                "tokenizer.json",
                16316151,
                "e23095eb61ba944c7be3a5d3e8ec19e37ce7ced0daa03550bde03e83c21b3f8a",
            ),
            candidates=(
                OnnxFile(
                    RemoteFile(
                        *_NLI,
                        "onnx/model_quantized.onnx",
                        338679133,
                        "18307c3bcb5d896a624c077af061b259d341829f3d13c8b3d49a044e28d4fe6a",
                    ),
                    bits=8,
                ),
                OnnxFile(
                    RemoteFile(
                        *_NLI_CONVERTED,
                        "onnx/model_uint8.onnx",
                        338341647,
                        "ff86c77b089dcef4d46e7ed9d3659c643f0f1bc9b09d6c04cb0a524dca353003",
                    ),
                    bits=8,
                ),
                OnnxFile(
                    RemoteFile(
                        *_NLI_CONVERTED,
                        "onnx/model_fp16.onnx",
                        558876618,
                        "270f13492e854826361b5cba565941f34318e9a0f55ffa021728b54eaa72db9c",
                    ),
                    bits=16,
                ),
                OnnxFile(
                    RemoteFile(
                        *_NLI,
                        "onnx/model.onnx",
                        1116115065,
                        "e9238a33e07411eae1d1cef1d5f22e5f556717ce586c827581bb59598a45fe37",
                    ),
                    bits=32,
                ),
            ),
            chosen="onnx/model.onnx",
        ),
    )
}
"""Every candidate of the issue, in its order."""


def get(name: str) -> SecondModel:
    try:
        return SECOND_MODELS[name]
    except KeyError:
        known = ", ".join(SECOND_MODELS)
        raise ValueError(f"unknown second model {name!r}; known: {known}") from None


def is_second(name: str) -> bool:
    return name in SECOND_MODELS


def describe_file(file: RemoteFile) -> dict[str, Any]:
    return {
        "repo": file.repo,
        "revision": file.revision,
        "path": file.path,
        "bytes": file.size,
        "sha256": file.sha256,
    }


def describe_export(export: OnnxFile) -> dict[str, Any]:
    found = {**describe_file(export.onnx), "bits": export.bits}
    if export.data is not None:
        found["data"] = describe_file(export.data)
    return found


def model_card(name: str) -> dict[str, Any]:
    """What a reader needs to know about a second model, taken from the pins above."""
    model = get(name)
    card: dict[str, Any] = {
        "name": model.name,
        "kind": model.kind,
        "licence": model.licence,
        "upstream": model.upstream,
        "upstream_revision": model.upstream_revision,
        "max_tokens": MAX_TOKENS,
        "tokenizer": describe_file(model.tokenizer),
    }
    if model.chosen is not None:
        card["onnx"] = describe_export(model.export)
        card["download_bytes"] = model.export.size + model.tokenizer.size
    return card


def files(name: str) -> tuple[RemoteFile, ...]:
    """The tokenizer, and the chosen export, or every export before one is chosen."""
    model = get(name)
    exports = model.candidates if model.chosen is None else (model.export,)
    return (model.tokenizer, *(file for export in exports for file in export.files))


def fingerprint(name: str) -> str:
    """Changes whenever the files of the model change."""
    return "|".join([name, *(f"{f.repo}@{f.revision}:{f.path}:{f.sha256}" for f in files(name))])


def remove(found: Sequence[RemoteFile], cache_dir: CacheDir = None) -> int:
    """Delete ``found`` from the model cache, with the notes beside them, and return the bytes."""
    freed = 0
    for file in found:
        path = local_path(file, cache_dir)
        for name in (path.name, f"{path.name}.lock", f"{path.name}.verified"):
            beside = path.with_name(name)
            if beside.is_file():
                freed += beside.stat().st_size
                beside.unlink()
    return freed


# Reading a pair.


def log_odds(logits: np.ndarray, kind: Kind) -> float:
    """The score of one pair from the model's outputs, as the module docstring says."""
    values = np.asarray(logits, dtype=np.float64).ravel()
    if kind == "reranker":
        if values.size != 1:
            raise ValueError(f"a reranker has one output, not {values.size}")
        return float(values[0])
    if values.size != 3:
        raise ValueError(f"an entailment model has three outputs, not {values.size}")
    others = np.delete(values, ENTAILMENT)
    return float(values[ENTAILMENT] - np.logaddexp.reduce(others))


class PairReader(ABC):
    """Something that reads two texts together and says how alike they are."""

    name: str

    @abstractmethod
    def read(self, pairs: Sequence[tuple[str, str]]) -> np.ndarray:
        """The log-odds of every ordered pair of texts."""


class RememberingReader(PairReader):
    """Reads every ordered pair of texts once, however often it is asked for.

    The score of a pair does not depend on the other pairs, so this changes
    nothing but the time. The cost step does not use it."""

    def __init__(self, reader: PairReader) -> None:
        self.name = reader.name
        self._reader = reader
        self._seen: dict[tuple[str, str], float] = {}

    def read(self, pairs: Sequence[tuple[str, str]]) -> np.ndarray:
        missing = [pair for pair in dict.fromkeys(pairs) if pair not in self._seen]
        if missing:
            found = self._reader.read(missing)
            self._seen.update(zip(missing, (float(value) for value in found), strict=True))
        return np.array([self._seen[pair] for pair in pairs], dtype=np.float64)


class OnnxPairReader(PairReader):
    """A second model run by ONNX Runtime on CPU, with the model's own tokenizer.

    The session has the options of the engine's embedder. A 16-bit export can
    fail to load with every graph optimisation on, as one in the engine's
    registry does; it is then opened with the basic ones, which
    ``graph_optimization`` records.

    With ``workers`` above 1, that many pairs are read at the same time, each
    still in a model call of its own. That only saves time, on a machine with
    cores to spare; the cost step reads one pair after the other.
    """

    def __init__(
        self,
        model: SecondModel,
        export: OnnxFile,
        cache_dir: CacheDir = None,
        *,
        threads: int | None = None,
        workers: int = 1,
    ) -> None:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        ort.disable_telemetry_events()
        self.name = model.name
        self.kind = model.kind
        paths = [fetch(file, cache_dir, model=model.name) for file in export.files]
        self.graph_optimization = "all"
        try:
            self._session = self._open(paths[0], threads, ort.GraphOptimizationLevel.ORT_ENABLE_ALL)
        except Exception:
            self.graph_optimization = "basic"
            self._session = self._open(
                paths[0], threads, ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
            )
        self._inputs = {i.name: i.type for i in self._session.get_inputs()}
        unknown = set(self._inputs) - {"input_ids", "attention_mask", "token_type_ids"}
        if unknown:
            raise ValueError(f"{model.name}: inputs it cannot be given: {', '.join(unknown)}")
        self._output = self._session.get_outputs()[0].name
        tokenizer = Tokenizer.from_file(str(fetch(model.tokenizer, cache_dir, model=model.name)))
        tokenizer.no_padding()
        tokenizer.enable_truncation(max_length=MAX_TOKENS, strategy="longest_first")
        self._tokenizer = tokenizer
        self._workers = workers
        self.calls = 0
        """Model calls so far: one for each ordered pair of texts."""
        self.tokens = 0
        """Tokens read in them, both texts together."""

    @staticmethod
    def _open(path: Path, threads: int | None, level: Any) -> Any:
        import onnxruntime as ort

        options = ort.SessionOptions()
        if threads:
            options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        options.log_severity_level = 3
        options.graph_optimization_level = level
        return ort.InferenceSession(
            str(path), sess_options=options, providers=["CPUExecutionProvider"]
        )

    def _read_one(self, pair: tuple[str, str]) -> tuple[float, int]:
        """The score of one ordered pair, and the tokens read for it."""
        encoding = self._tokenizer.encode(*pair)
        given = {
            "input_ids": encoding.ids,
            "attention_mask": encoding.attention_mask,
            "token_type_ids": encoding.type_ids,
        }
        feeds = {
            name: np.array([given[name]], dtype=np.int32 if kind == "tensor(int32)" else np.int64)
            for name, kind in self._inputs.items()
        }
        logits = self._session.run([self._output], feeds)[0]
        return log_odds(logits, self.kind), len(encoding.ids)

    def read(self, pairs: Sequence[tuple[str, str]]) -> np.ndarray:
        if self._workers > 1:
            with ThreadPoolExecutor(self._workers) as pool:
                found = list(pool.map(self._read_one, pairs))
        else:
            found = [self._read_one(pair) for pair in pairs]
        self.calls += len(found)
        self.tokens += sum(tokens for _, tokens in found)
        return np.array([score for score, _ in found], dtype=np.float64)


def load(
    name: str, cache_dir: CacheDir = None, threads: int | None = None, workers: int = 1
) -> OnnxPairReader:
    """The chosen export of second model ``name``, ready to read pairs."""
    model = get(name)
    return OnnxPairReader(model, model.export, cache_dir, threads=threads, workers=workers)
