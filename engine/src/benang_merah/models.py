"""Embedding models that Benang Merah can use, pinned to exact files.

Every ONNX model names the Hugging Face repository that holds its ONNX export,
the commit it is pinned to, and the size and SHA-256 of each file the engine
downloads, so a run can be repeated byte for byte and a changed file is
caught before it is used.

The ONNX files of the first five models are conversions (Xenova/...) of
upstream models; those of the large models of issue #147 come from the
model's authors (E5 large, E5 large instruct, Arctic Embed) or from
onnx-community (Qwen3). The licence recorded here is the licence the upstream
model card declares; the upstream repository and commit are kept next to it
so the claim can be checked, and so the reference vectors in the tests can be
made from the same weights.

Each model uses the smallest export whose output still matches the upstream
model run through sentence-transformers (cosine 0.98 or more on every test
sentence, see ``tests/test_onnx_parity.py``). That is the default 8-bit file
(``model_quantized.onnx``) for E5, BGE M3, Arctic Embed and Qwen3, the
authors' 8-bit file for E5 large, the unsigned 8-bit file for MiniLM, whose
default 8-bit file falls short, and the 16-bit file for LaBSE, whose 8-bit
files all fall far short. The authors of E5 large instruct publish only a
32-bit export, with its weights in a second file.

``e5-small-fp32`` is the same model as ``e5-small`` in its full precision
(32-bit) export. The 8-bit file rounds a little differently on different
CPUs, so the same proposals can form slightly different groups on another
machine; the 32-bit file gave the same groups on every CPU measured, for
3.6 times the download, about 365 MB more memory and about twice the time
(#69, engine README).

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
Pooling = Literal["mean", "cls", "last"]
GraphOptimization = Literal["all", "basic"]

DEFAULT_MODEL = "e5-small"
"""Model used when none is named. The evaluation in issue #2 kept it: no other
model in the registry fits a 2 vCPU server and beats it both on NusaX retrieval
and on the synthetic Wikithon (see docs/evaluation.md)."""


INSTRUCTION = (
    "Given a proposal that a young person wrote for their region, "
    "find other proposals that put forward the same idea"
)
"""The task instruction for the models that take one, fixed in issue #147 before
any run, and put before both texts of every pair in each model's own format."""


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
    onnx_data: RemoteFile | None = None
    """The weights of an ONNX export kept beside it in a second file, as exports of
    more than 2 GB must be; ONNX Runtime reads it from the same folder."""
    tokenizer: RemoteFile | None = None
    dense: RemoteFile | None = None
    """Optional linear layer with tanh applied after pooling (LaBSE)."""
    pooling: Pooling = "mean"
    """Mean over the real tokens, the first token, or the last one (the end of text
    token that the tokenizer adds, for a decoder that reads left to right)."""
    prefix: str = ""
    """Text put before every input, as the model's authors recommend: a prefix, or a
    task instruction (:data:`INSTRUCTION`) in the model's format."""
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
        found = (self.onnx, self.onnx_data, self.tokenizer, self.dense)
        return tuple(f for f in found if f is not None)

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
_E5_LARGE = ("intfloat/multilingual-e5-large", "3d7cfbdacd47fdda877c5cd8a79fbcc4f2a574f3")
_E5_LARGE_INSTRUCT = (
    "intfloat/multilingual-e5-large-instruct",
    "274baa43b0e13e37fafa6428dbc7938e62e5c439",
)
_ARCTIC_L = ("Snowflake/snowflake-arctic-embed-l-v2.0", "ac6544c8a46e00af67e330e85a9028c66b8cfd9a")
_QWEN3 = ("onnx-community/Qwen3-Embedding-0.6B-ONNX", "c25a394dd583836952667c12f008335071b3f43d")
_QWEN3_UPSTREAM = ("Qwen/Qwen3-Embedding-0.6B", "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3")
_GTE_BASE = ("onnx-community/gte-multilingual-base", "2edbf5e672aab465f9ed4c154a8b61791c082c69")
_GTE_BASE_UPSTREAM = (
    "Alibaba-NLP/gte-multilingual-base",
    "6dde5e2ebcac02a5459a3cf310346901fa1dc8ff",
)
_ARCTIC_M = ("Snowflake/snowflake-arctic-embed-m-v2.0", "95c2741480856aa9666782eb4afe11959938017f")
_GRANITE_97M = (
    "ibm-granite/granite-embedding-97m-multilingual-r2",
    "d0638e6c9b1f30388df3fd3187951b547c422883",
)
_GRANITE_97M_ONNX = (
    "onnx-community/granite-embedding-97m-multilingual-r2-ONNX",
    "536a9f241cb3f02a9c5995a1e708c784bd274859",
)
_MPNET = (
    "sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
    "4328cf26390c98c5e3c738b4460a05b95f4911f5",
)
_MPNET_XENOVA = (
    "Xenova/paraphrase-multilingual-mpnet-base-v2",
    "e5d116277351513fd260955ece953ecddde7046e",
)
_EMBEDDINGGEMMA_2 = (
    "onnx-community/embeddinggemma-2-ONNX",
    "daa72c51243991dfcaf9f9137d2c573d8f7790c0",
)
_EMBEDDINGGEMMA_2_UPSTREAM = ("google/embeddinggemma-2", "f9972ac22e696a105c482202646979e33e4b5a1e")
CLUSTERING_PREFIX = "task: clustering | query: "
"""EmbeddingGemma 2's task prefix for clustering, fixed in issue #302 before any run: its
card puts the same task prefix before every text of a symmetric task."""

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
            chance_shares=ChanceShares(same_language=0.0177, cross_language=0.0096),
            raw_chance_shares=ChanceShares(same_language=0.0324, cross_language=0.0093),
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
            chance_shares=ChanceShares(same_language=0.0177, cross_language=0.0100),
            raw_chance_shares=ChanceShares(same_language=0.0393, cross_language=0.0102),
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
            chance_shares=ChanceShares(same_language=0.0283, cross_language=0.0101),
            raw_chance_shares=ChanceShares(same_language=0.0779, cross_language=0.0125),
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
            chance_shares=ChanceShares(same_language=0.0203, cross_language=0.0109),
            raw_chance_shares=ChanceShares(same_language=0.0438, cross_language=0.0115),
            neighbour_floor=0.23,
        ),
        ModelSpec(
            name="e5-large",
            backend="onnx",
            dim=1024,
            description="Multilingual E5 large: 24 layers, 1024 dimensions, mean pooling.",
            licence="MIT",
            upstream=_E5_LARGE[0],
            upstream_revision=_E5_LARGE[1],
            onnx=_onnx(
                *_E5_LARGE,
                561845741,
                "46f5d13dba7ade0160c67d346087d870162950882be17ff9319f873cf6fedff1",
                path="onnx/model_qint8_avx512_vnni.onnx",
            ),
            tokenizer=_tokenizer(
                *_E5_LARGE,
                17082660,
                "62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626",
            ),
            pooling="mean",
            prefix="query: ",
            max_tokens=512,
            group_floor=0.26,
            raw_group_floor=0.90,
            chance_shares=ChanceShares(same_language=0.0227, cross_language=0.0091),
            raw_chance_shares=ChanceShares(same_language=0.0405, cross_language=0.0050),
            neighbour_floor=0.26,
        ),
        ModelSpec(
            name="e5-large-instruct",
            backend="onnx",
            dim=1024,
            description=(
                "Multilingual E5 large instruct: 24 layers, 1024 dimensions, mean pooling, "
                "with a task instruction."
            ),
            licence="MIT",
            upstream=_E5_LARGE_INSTRUCT[0],
            upstream_revision=_E5_LARGE_INSTRUCT[1],
            onnx=_onnx(
                *_E5_LARGE_INSTRUCT,
                686499,
                "e3aeea5355352d826bd952a9a96fab206c6c72d1a429c8773c9da5ac16e44af5",
                path="onnx/model.onnx",
            ),
            onnx_data=RemoteFile(
                *_E5_LARGE_INSTRUCT,
                "onnx/model.onnx_data",
                2235367440,
                "4c13ca44e40a7ee86b461398cdee003d656e39f3fa87e1b3152fbada3e61b506",
            ),
            tokenizer=_tokenizer(
                *_E5_LARGE_INSTRUCT,
                17082756,
                "f59925fcb90c92b894cb93e51bb9b4a6105c5c249fe54ce1c704420ac39b81af",
            ),
            pooling="mean",
            prefix=f"Instruct: {INSTRUCTION}\nQuery: ",
            max_tokens=512,
            group_floor=0.26,
            raw_group_floor=0.90,
            chance_shares=ChanceShares(same_language=0.0184, cross_language=0.0100),
            raw_chance_shares=ChanceShares(same_language=0.0654, cross_language=0.0117),
            neighbour_floor=0.26,
        ),
        ModelSpec(
            name="arctic-l-v2",
            backend="onnx",
            dim=1024,
            description="Snowflake Arctic Embed L 2.0: 24 layers, 1024 dimensions, CLS pooling.",
            licence="Apache-2.0",
            upstream=_ARCTIC_L[0],
            upstream_revision=_ARCTIC_L[1],
            # The 8-bit exports reach a cosine of only 0.973 (signed) and 0.976
            # (unsigned) with the upstream model, so this one keeps 16-bit weights.
            onnx=_onnx(
                *_ARCTIC_L,
                1134153607,
                "0b6846bcf4c0d9e53fdfc70d6dc1bbe3bb40fd205ebb7f0365da5b07064ddccc",
                "onnx/model_fp16.onnx",
            ),
            tokenizer=_tokenizer(
                *_ARCTIC_L,
                17083074,
                "39feb9863a378165ab9c5c689047203d789422966c0c58721c5309fd039a8edc",
            ),
            pooling="cls",
            # The model card asks for a prefix on search queries only; a proposal
            # compared with another is not one, so neither text gets it. The model
            # accepts 8192 tokens; 512 keeps memory bounded, as for BGE M3.
            max_tokens=512,
            graph_optimization="basic",
            group_floor=0.23,
            raw_group_floor=0.54,
            neighbour_floor=0.23,
            chance_shares=ChanceShares(same_language=0.0223, cross_language=0.0097),
            raw_chance_shares=ChanceShares(same_language=0.0935, cross_language=0.0114),
        ),
        ModelSpec(
            name="qwen3-600m",
            backend="onnx",
            dim=1024,
            description=(
                "Qwen3 Embedding 0.6B: a 28 layer decoder, 1024 dimensions, last token "
                "pooling, with a task instruction."
            ),
            licence="Apache-2.0",
            upstream=_QWEN3_UPSTREAM[0],
            upstream_revision=_QWEN3_UPSTREAM[1],
            # The 8-bit export reaches a cosine of only 0.58 with the upstream
            # model, so this one keeps 16-bit weights, in a second file.
            onnx=_onnx(
                *_QWEN3,
                583522,
                "f376cf065d912675dd559270e19361367ebc28c938b9811dd61d5834c78d0834",
                "onnx/model_fp16.onnx",
            ),
            onnx_data=RemoteFile(
                *_QWEN3,
                "onnx/model_fp16.onnx_data",
                1199927296,
                "06fbfded30166e3a33fe5252d7002ed1c370a4ec1bf45aba778cdf6cf7d31439",
            ),
            tokenizer=_tokenizer(
                *_QWEN3,
                11423705,
                "def76fb086971c7867b829c23a26261e38d9d74e02139253b38aeb9df8b4b50a",
            ),
            pooling="last",
            prefix=f"Instruct: {INSTRUCTION}\nQuery:",
            # The model accepts 32768 tokens; 512 keeps memory bounded.
            max_tokens=512,
            graph_optimization="basic",
            group_floor=0.27,
            raw_group_floor=0.59,
            neighbour_floor=0.27,
            chance_shares=ChanceShares(same_language=0.0168, cross_language=0.0101),
            raw_chance_shares=ChanceShares(same_language=0.0397, cross_language=0.0111),
        ),
        ModelSpec(
            name="gte-base",
            backend="onnx",
            dim=768,
            description="GTE multilingual base: 12 layers, 768 dimensions, CLS pooling.",
            licence="Apache-2.0",
            upstream=_GTE_BASE_UPSTREAM[0],
            upstream_revision=_GTE_BASE_UPSTREAM[1],
            onnx=_onnx(
                *_GTE_BASE,
                340318797,
                "ab2bd164ebd8ca9003dc49a981b611e849b5d326f504c8873ba76e07fa6c0082",
            ),
            tokenizer=_tokenizer(
                *_GTE_BASE,
                17082734,
                "3a56def25aa40facc030ea8b0b87f3688e4b3c39eb8b45d5702b3a1300fe2a20",
            ),
            pooling="cls",
            # The card puts no prefix before queries or documents. The model
            # accepts 8192 tokens; 512 keeps memory bounded, as for BGE M3.
            max_tokens=512,
        ),
        ModelSpec(
            name="arctic-m-v2",
            backend="onnx",
            dim=768,
            description="Snowflake Arctic Embed M 2.0: 12 layers, 768 dimensions, CLS pooling.",
            licence="Apache-2.0",
            upstream=_ARCTIC_M[0],
            upstream_revision=_ARCTIC_M[1],
            onnx=_onnx(
                *_ARCTIC_M,
                310916060,
                "03d923bb1850ebdccb068e2f3abd8aa43fe81c50d07d037ef103fe3d0fb78e3b",
            ),
            tokenizer=_tokenizer(
                *_ARCTIC_M,
                17083009,
                "f1cc44ad7faaeec47241864835473fd5403f2da94673f3f764a77ebcb0a803ec",
            ),
            pooling="cls",
            # As for Arctic Embed L 2.0, the card asks for a prefix on search
            # queries only, so neither of two proposals gets it. The model
            # accepts 8192 tokens; 512 keeps memory bounded.
            max_tokens=512,
        ),
        ModelSpec(
            name="granite-97m",
            backend="onnx",
            dim=384,
            description=(
                "Granite Embedding 97M multilingual R2: 12 layers, 384 dimensions, CLS pooling."
            ),
            licence="Apache-2.0",
            upstream=_GRANITE_97M[0],
            upstream_revision=_GRANITE_97M[1],
            onnx=_onnx(
                *_GRANITE_97M,
                98247878,
                "a6022dd8220ea6f6595562a1328ee216f4a94faa55362f2f4747c80f1e78772e",
                "onnx/model_quint8_avx2.onnx",
            ),
            tokenizer=_tokenizer(
                *_GRANITE_97M,
                25301672,
                "4f2842d568e2724370aec203652a42ac783c7937f8347a1a2cc7506d71f1582f",
            ),
            pooling="cls",
            # The card's prompts for queries and documents are empty. The model
            # accepts 32768 tokens; 512 keeps memory bounded.
            max_tokens=512,
        ),
        ModelSpec(
            name="mpnet-base",
            backend="onnx",
            dim=768,
            description=(
                "Paraphrase multilingual MPNet base v2: 12 layers, 768 dimensions, mean pooling."
            ),
            licence="Apache-2.0",
            upstream=_MPNET[0],
            upstream_revision=_MPNET[1],
            onnx=_onnx(
                *_MPNET,
                278719559,
                "88784a4b95fd6a28e3b3b307578e2c4d12d8d550bf55d68257c8e2283f1ee901",
                "onnx/model_qint8_avx512_vnni.onnx",
            ),
            tokenizer=_tokenizer(
                *_MPNET,
                9081518,
                "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8",
            ),
            pooling="mean",
            # As its sentence-transformers configuration sets.
            max_tokens=128,
        ),
        ModelSpec(
            name="embeddinggemma-2",
            backend="onnx",
            dim=768,
            description=(
                "EmbeddingGemma 2, text model: 24 layers, 768 dimensions, mean pooling, "
                "with a task prefix."
            ),
            licence="Apache-2.0",
            upstream=_EMBEDDINGGEMMA_2_UPSTREAM[0],
            upstream_revision=_EMBEDDINGGEMMA_2_UPSTREAM[1],
            onnx=_onnx(
                *_EMBEDDINGGEMMA_2,
                495165,
                "d06edd601f851c633a2519304cbeb8dc6170d7ceb61b436625c17fb9b6e74953",
            ),
            onnx_data=RemoteFile(
                *_EMBEDDINGGEMMA_2,
                "onnx/model_quantized.onnx_data",
                313724928,
                "278a7ff1248c3618e4bd11a607fc54f7bdc7778854230f3956d3f86bd9db4f3b",
            ),
            tokenizer=_tokenizer(
                *_EMBEDDINGGEMMA_2,
                32170510,
                "4d777ef5bdc1aa36227abdfb77c3e49e7b9c892d16e1b6bda41c393504828be4",
            ),
            pooling="mean",
            prefix=CLUSTERING_PREFIX,
            # The model accepts 8192 tokens; 512 keeps memory bounded.
            max_tokens=512,
        ),
        # Parity probes for issue #302, removed once each model's file is chosen.
        ModelSpec(
            name="gte-base-fp16",
            backend="onnx",
            dim=768,
            description="Probe.",
            licence="Apache-2.0",
            upstream=_GTE_BASE_UPSTREAM[0],
            upstream_revision=_GTE_BASE_UPSTREAM[1],
            onnx=_onnx(
                *_GTE_BASE,
                627988827,
                "f1d0f4ec988a6c17387d3b256e631deea506a891aed3a6ded4f9bf09386cc38e",
                "onnx/model_fp16.onnx",
            ),
            tokenizer=_tokenizer(
                *_GTE_BASE,
                17082734,
                "3a56def25aa40facc030ea8b0b87f3688e4b3c39eb8b45d5702b3a1300fe2a20",
            ),
            pooling="cls",
            max_tokens=512,
            graph_optimization="basic",
        ),
        ModelSpec(
            name="arctic-m-v2-fp16",
            backend="onnx",
            dim=768,
            description="Probe.",
            licence="Apache-2.0",
            upstream=_ARCTIC_M[0],
            upstream_revision=_ARCTIC_M[1],
            onnx=_onnx(
                *_ARCTIC_M,
                613266244,
                "f27ab40ab6e230265ba49a202a37f1ad031556256cbbc105d0ca9c0bdc7ec42e",
                "onnx/model_fp16.onnx",
            ),
            tokenizer=_tokenizer(
                *_ARCTIC_M,
                17083009,
                "f1cc44ad7faaeec47241864835473fd5403f2da94673f3f764a77ebcb0a803ec",
            ),
            pooling="cls",
            max_tokens=512,
            graph_optimization="basic",
        ),
        ModelSpec(
            name="granite-97m-fp16",
            backend="onnx",
            dim=384,
            description="Probe.",
            licence="Apache-2.0",
            upstream=_GRANITE_97M[0],
            upstream_revision=_GRANITE_97M[1],
            onnx=_onnx(
                *_GRANITE_97M_ONNX,
                195200670,
                "15a914a2ff40bd45bb3348f35e51359f83b00a3e39d4e20c4bdeabab567dd7dc",
                "onnx/model_fp16.onnx",
            ),
            tokenizer=_tokenizer(
                *_GRANITE_97M_ONNX,
                25301671,
                "51947676cae1f991fa51c6b9a24e14ee5460e5f0b9f692f13bb3159829d1592a",
            ),
            pooling="cls",
            max_tokens=512,
            graph_optimization="basic",
        ),
        ModelSpec(
            name="granite-97m-fp32",
            backend="onnx",
            dim=384,
            description="Probe.",
            licence="Apache-2.0",
            upstream=_GRANITE_97M[0],
            upstream_revision=_GRANITE_97M[1],
            onnx=_onnx(
                *_GRANITE_97M,
                390004608,
                "68e592b160673d30250824c1116bc6ab33f70efb22b97c9e1d7ce1e69c1c9d70",
                "onnx/model.onnx",
            ),
            tokenizer=_tokenizer(
                *_GRANITE_97M,
                25301672,
                "4f2842d568e2724370aec203652a42ac783c7937f8347a1a2cc7506d71f1582f",
            ),
            pooling="cls",
            max_tokens=512,
        ),
        ModelSpec(
            name="embeddinggemma-2-fp16",
            backend="onnx",
            dim=768,
            description="Probe.",
            licence="Apache-2.0",
            upstream=_EMBEDDINGGEMMA_2_UPSTREAM[0],
            upstream_revision=_EMBEDDINGGEMMA_2_UPSTREAM[1],
            onnx=_onnx(
                *_EMBEDDINGGEMMA_2,
                425780,
                "a49e227d7e0e5f4ee606d79879d084264366367bc6318f344ab179e35d4fd6a4",
                "onnx/model_fp16.onnx",
            ),
            onnx_data=RemoteFile(
                *_EMBEDDINGGEMMA_2,
                "onnx/model_fp16.onnx_data",
                542085120,
                "b9dbe09415d77c8686ba6e216a244086f4ada1608238c13f2bfaa587ba627207",
            ),
            tokenizer=_tokenizer(
                *_EMBEDDINGGEMMA_2,
                32170510,
                "4d777ef5bdc1aa36227abdfb77c3e49e7b9c892d16e1b6bda41c393504828be4",
            ),
            pooling="mean",
            prefix=CLUSTERING_PREFIX,
            max_tokens=512,
            graph_optimization="basic",
        ),
        ModelSpec(
            name="embeddinggemma-2-fp32",
            backend="onnx",
            dim=768,
            description="Probe.",
            licence="Apache-2.0",
            upstream=_EMBEDDINGGEMMA_2_UPSTREAM[0],
            upstream_revision=_EMBEDDINGGEMMA_2_UPSTREAM[1],
            onnx=_onnx(
                *_EMBEDDINGGEMMA_2,
                421421,
                "bc47de15f81208a5c99e5ab10f746d5e33b51ea228b7dc0bef9c133a94f1c1c3",
                "onnx/model.onnx",
            ),
            onnx_data=RemoteFile(
                *_EMBEDDINGGEMMA_2,
                "onnx/model.onnx_data",
                1084170240,
                "9fd452bfc6916e5a92f080f8dada35598ca4512b21c65897d4c5974d5f9630a2",
            ),
            tokenizer=_tokenizer(
                *_EMBEDDINGGEMMA_2,
                32170510,
                "4d777ef5bdc1aa36227abdfb77c3e49e7b9c892d16e1b6bda41c393504828be4",
            ),
            pooling="mean",
            prefix=CLUSTERING_PREFIX,
            max_tokens=512,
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
