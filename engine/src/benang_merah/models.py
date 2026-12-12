"""Embedding models that Benang Merah can use, pinned to exact files.

Every ONNX model names the Hugging Face repository that holds its ONNX export,
the commit it is pinned to, and the size and SHA-256 of each file the engine
downloads, so a run can be repeated byte for byte and a changed file is
caught before it is used.

The ONNX repositories (Xenova/...) are conversions of upstream models. The
licence recorded here is the licence the upstream model card declares; the
upstream repository and commit are kept next to it so the claim can be
checked, and so the reference vectors in the tests can be made from the same
weights.

Each model uses the smallest export whose output still matches the upstream
model run through sentence-transformers (cosine 0.98 or more on every test
sentence, see ``tests/test_onnx_parity.py``). That is the default 8-bit file
(``model_quantized.onnx``) for E5 and BGE M3, the unsigned 8-bit file for
MiniLM, whose default 8-bit file falls short, and the 16-bit file for LaBSE,
whose 8-bit files all fall far short.

``e5-small-fp32`` is the same model as ``e5-small`` in its full precision
(32-bit) export. The 8-bit file rounds a little differently on different
CPUs, so the same proposals can form slightly different groups on another
machine; the 32-bit file gave the same groups on every CPU measured, for
about three and a half times the download, about 365 MB more memory and
about twice the time (#69, engine README).

Next to each floor, a model can carry the shares of pairs of different NusaX
sentences that reach it, in one language and in two (``ChanceShares``). The
engine compares each Wikithon with them, to say when its proposals look no
more alike than chance (``chance``). A model without them records that the
check is not available.

The ``hash`` entry is not a language model. It is a deterministic character
n-gram embedding that needs no download, used by the tests and by CI.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Backend = Literal["onnx", "hash"]
Pooling = Literal["mean", "cls"]
GraphOptimization = Literal["all", "basic"]

DEFAULT_MODEL = "e5-small"
"""Model used when none is named. The evaluation in issue #2 kept it: no other
model in the registry fits a 2 vCPU server and beats it both on NusaX retrieval
and on the synthetic Wikithon (see docs/evaluation.md)."""


@dataclass(frozen=True)
class RemoteFile:
    """One file in a Hugging Face repository, pinned to a commit."""

    repo: str
    revision: str
    path: str
    size: int
    sha256: str


@dataclass(frozen=True)
class ChanceShares:
    """How often pairs of different NusaX sentences reach a model's floor.

    Measured on the validation split, focus languages, as the floor was, by
    the evaluation's choice of grouping rule (docs/evaluation.md#the-candidates),
    and rounded to 0.0001. The engine's check of ``chance`` counts each pair of
    proposals with one of the two."""

    same_language: float
    """Share of the pairs of different sentences in one language that reach the floor."""
    cross_language: float
    """Share of the pairs of different sentences in two languages that reach it."""


@dataclass(frozen=True)
class ModelSpec:
    """Everything the engine needs to turn text into vectors with one model."""

    name: str
    """Short name used on the command line and in results."""
    backend: Backend
    dim: int
    """Length of each output vector."""
    description: str
    licence: str
    """SPDX identifier of the model licence, as declared upstream."""
    upstream: str = ""
    """Hugging Face repository of the original model, where the licence is declared."""
    upstream_revision: str = ""
    onnx: RemoteFile | None = None
    tokenizer: RemoteFile | None = None
    dense: RemoteFile | None = None
    """Optional linear layer with tanh applied after pooling (LaBSE)."""
    pooling: Pooling = "mean"
    prefix: str = ""
    """Text put before every input, as the model's authors recommend."""
    max_tokens: int = 512
    """Inputs are truncated to this many tokens, special tokens included."""
    graph_optimization: GraphOptimization = "all"
    """ONNX Runtime graph optimisation level. ``basic`` skips the layer fusions,
    which failed to load LaBSE's 16-bit export in the x86_64 build of ONNX
    Runtime under Rosetta 2."""
    threshold: float | None = None
    """Cosine similarity that the auto threshold search starts from, for
    vectors centred by language. None, as for every model today, means a
    data-driven start (see ``grouping``). A threshold calibrated on NusaX
    translations is a ceiling for grouping by idea, not a start (see
    docs/evaluation.md); a prior will come from proposals that speakers have
    labelled by idea, which is on the roadmap."""
    group_floor: float | None = None
    """Least cosine similarity, on vectors centred by language, at which two
    proposals can share a group, whatever the threshold (see ``grouping``).
    Below it two proposals are no closer than unrelated sentences: it is the
    similarity that only one pair in a hundred of different sentences in
    different languages reaches, the rule of ``neighbour_floor``. None sets no
    floor. A model gets one once its grouping results have been measured with
    it (docs/evaluation.md)."""
    raw_group_floor: float | None = None
    """The same floor for vectors that are not centred (fewer than
    ``MIN_CENTRE_RESPONSES`` proposals, or centring switched off), measured
    the same way on them."""
    chance_shares: ChanceShares | None = None
    """How often pairs of different NusaX sentences reach ``group_floor``, on
    centred vectors, for the check that says when a Wikithon's proposals look
    no more alike than chance (see ``chance``). None, as for a model whose
    shares are not measured yet, records that the check is not available."""
    raw_chance_shares: ChanceShares | None = None
    """The same for ``raw_group_floor``, on vectors that are not centred."""
    neighbour_floor: float | None = None
    """Least cosine similarity, on vectors centred by language, at which another
    proposal is recorded as one of a proposal's closest in other languages (see
    ``neighbours``). It is the similarity that only one pair in a hundred of
    different sentences in different languages reaches: the 99th percentile on
    the NusaX validation split, focus languages, centred, rounded to 0.01
    (docs/evaluation.md). None records no neighbours."""

    @property
    def files(self) -> tuple[RemoteFile, ...]:
        """Files to download, in a stable order."""
        return tuple(f for f in (self.onnx, self.tokenizer, self.dense) if f is not None)

    @property
    def download_size(self) -> int:
        """Total size in bytes of the files to download."""
        return sum(f.size for f in self.files)


def _onnx(
    repo: str, revision: str, size: int, sha256: str, path: str = "onnx/model_quantized.onnx"
) -> RemoteFile:
    return RemoteFile(repo, revision, path, size, sha256)


def _tokenizer(repo: str, revision: str, size: int, sha256: str) -> RemoteFile:
    return RemoteFile(repo, revision, "tokenizer.json", size, sha256)


_E5_SMALL = ("Xenova/multilingual-e5-small", "761b726dd34fb83930e26aab4e9ac3899aa1fa78")
_E5_SMALL_UPSTREAM = ("intfloat/multilingual-e5-small", "614241f622f53c4eeff9890bdc4f31cfecc418b3")
_E5_SMALL_TOKENIZER = _tokenizer(
    *_E5_SMALL, 17082730, "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"
)
_E5_BASE = ("Xenova/multilingual-e5-base", "1ec9243030a27d1a115d5c340572074c125b58b2")
_MINILM = (
    "Xenova/paraphrase-multilingual-MiniLM-L12-v2",
    "2c4055b12046f11709e9df2c122e59ffbdc2f900",
)
_LABSE = ("Xenova/LaBSE", "147002d501fc76ecd313c631999ea796520fea74")
_LABSE_UPSTREAM = ("sentence-transformers/LaBSE", "836121a0533e5664b21c7aacc5d22951f2b8b25b")
_BGE_M3 = ("Xenova/bge-m3", "4de13258303883538bd53b696b452bf8099f0858")

MODELS: dict[str, ModelSpec] = {
    spec.name: spec
    for spec in (
        ModelSpec(
            name="e5-small",
            backend="onnx",
            dim=384,
            description="Multilingual E5 small: 12 layers, 384 dimensions, mean pooling.",
            licence="MIT",
            upstream=_E5_SMALL_UPSTREAM[0],
            upstream_revision=_E5_SMALL_UPSTREAM[1],
            onnx=_onnx(
                *_E5_SMALL,
                118308185,
                "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
            ),
            tokenizer=_E5_SMALL_TOKENIZER,
            pooling="mean",
            prefix="query: ",
            max_tokens=512,
            group_floor=0.28,
            raw_group_floor=0.90,
            chance_shares=ChanceShares(same_language=0.0198, cross_language=0.0101),
            raw_chance_shares=ChanceShares(same_language=0.0623, cross_language=0.0100),
            neighbour_floor=0.28,
        ),
        ModelSpec(
            name="e5-small-fp32",
            backend="onnx",
            dim=384,
            description=(
                "Multilingual E5 small in full precision: the same model as e5-small, "
                "without its 8-bit rounding."
            ),
            licence="MIT",
            upstream=_E5_SMALL_UPSTREAM[0],
            upstream_revision=_E5_SMALL_UPSTREAM[1],
            onnx=_onnx(
                *_E5_SMALL,
                470268533,
                "4aa845c27760e06e9a686b9d8b5d440eae4b6612cd09e5b522b716d3941f77ff",
                path="onnx/model.onnx",
            ),
            tokenizer=_E5_SMALL_TOKENIZER,
            pooling="mean",
            prefix="query: ",
            max_tokens=512,
            # Measured like those of e5-small (#69): the 99th percentiles,
            # 0.2771 centred and 0.8965 raw, round to the same floors.
            group_floor=0.28,
            raw_group_floor=0.90,
            chance_shares=ChanceShares(same_language=0.0194, cross_language=0.0093),
            raw_chance_shares=ChanceShares(same_language=0.0518, cross_language=0.0061),
            neighbour_floor=0.28,
        ),
        ModelSpec(
            name="minilm-l12",
            backend="onnx",
            dim=384,
            description=(
                "Paraphrase multilingual MiniLM L12 v2: 12 layers, 384 dimensions, mean pooling."
            ),
            licence="Apache-2.0",
            upstream="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
            upstream_revision="e8f8c211226b894fcb81acc59f3b34ba3efd5f42",
            onnx=_onnx(
                *_MINILM,
                118054642,
                "1f42405ae914f29d805ecc81b1917d93e4dc06eaa5b326f937500373efe3703f",
                path="onnx/model_uint8.onnx",
            ),
            tokenizer=_tokenizer(
                *_MINILM,
                17082913,
                "b60b6b43406a48bf3638526314f3d232d97058bc93472ff2de930d43686fa441",
            ),
            pooling="mean",
            max_tokens=128,
            group_floor=0.41,
            raw_group_floor=0.69,
            neighbour_floor=0.41,
        ),
        ModelSpec(
            name="labse",
            backend="onnx",
            dim=768,
            description=(
                "LaBSE: 12 layers, 768 dimensions, CLS token through a dense layer with tanh."
            ),
            licence="Apache-2.0",
            upstream=_LABSE_UPSTREAM[0],
            upstream_revision=_LABSE_UPSTREAM[1],
            onnx=_onnx(
                *_LABSE,
                940997455,
                "8e6edab7ab97a2794d674d757b039bfb461b8a648063c47f1375d888b03eb534",
                path="onnx/model_fp16.onnx",
            ),
            tokenizer=_tokenizer(
                *_LABSE,
                13631919,
                "09216b42d2697b7b4a26ac05ff09ba8bf52dc19b896c5ceee8bbff9f39055322",
            ),
            dense=RemoteFile(
                *_LABSE_UPSTREAM,
                "2_Dense/model.safetensors",
                2362528,
                "f866c945fa2147ce4940c8ead0b4b20af4217e0f4664bd35f41c2a0967c4fe77",
            ),
            pooling="cls",
            max_tokens=256,
            graph_optimization="basic",
            group_floor=0.28,
            raw_group_floor=0.48,
            neighbour_floor=0.28,
        ),
        ModelSpec(
            name="e5-base",
            backend="onnx",
            dim=768,
            description="Multilingual E5 base: 12 layers, 768 dimensions, mean pooling.",
            licence="MIT",
            upstream="intfloat/multilingual-e5-base",
            upstream_revision="d128750597153bb5987e10b1c3493a34e5a4502a",
            onnx=_onnx(
                *_E5_BASE,
                278647662,
                "df7a9a29309e3ad491e1783adf8baee710262cc06079c7cbab63c630277fac94",
            ),
            tokenizer=_tokenizer(
                *_E5_BASE,
                17082660,
                "62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626",
            ),
            pooling="mean",
            prefix="query: ",
            max_tokens=512,
            group_floor=0.25,
            raw_group_floor=0.89,
            neighbour_floor=0.25,
        ),
        ModelSpec(
            name="bge-m3",
            backend="onnx",
            dim=1024,
            description="BGE M3: 24 layers, 1024 dimensions, CLS pooling.",
            licence="MIT",
            upstream="BAAI/bge-m3",
            upstream_revision="5617a9f61b028005a4858fdac845db406aefb181",
            onnx=_onnx(
                *_BGE_M3,
                569694530,
                "0826f8c1ab9edf1801db86c61919d4d108e8bfc0b809ec823ad366882ff0b77d",
            ),
            tokenizer=_tokenizer(
                *_BGE_M3,
                17082821,
                "6710678b12670bc442b99edc952c4d996ae309a7020c1fa0096dd245c2faf790",
            ),
            pooling="cls",
            # The model accepts 8192 tokens. Capping inputs at 512 keeps memory
            # bounded on a small server; Wikithon proposals are far shorter.
            max_tokens=512,
            group_floor=0.23,
            raw_group_floor=0.64,
            neighbour_floor=0.23,
        ),
        ModelSpec(
            name="hash",
            backend="hash",
            dim=512,
            description=(
                "Deterministic character n-gram hashing, offline and without a model. "
                "For tests and CI: it sees shared spelling, not shared meaning."
            ),
            licence="Apache-2.0",
            group_floor=0.13,
            raw_group_floor=0.24,
            neighbour_floor=0.13,
        ),
    )
}


def get_model(name: str) -> ModelSpec:
    """Return the registry entry for ``name``, or raise ``ValueError`` listing the choices."""
    try:
        return MODELS[name]
    except KeyError:
        choices = ", ".join(sorted(MODELS))
        raise ValueError(f"unknown embedding model {name!r}; choose one of: {choices}") from None
