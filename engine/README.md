# Benang Merah engine

The Python package behind Benang Merah. It runs on an ordinary CPU, with no GPU and no third-party AI service.

This part turns text into vectors: a registry of small multilingual embedding models, pinned to exact files, and one interface to run them. The evaluation ([#2](https://github.com/raulilma/benang-merah/issues/2)) and the grouping engine ([#1](https://github.com/raulilma/benang-merah/issues/1)) both use it, so the evaluation measures exactly what the engine ships.

## Install

You need [uv](https://docs.astral.sh/uv/) and Python 3.11 or newer.

```sh
cd engine
uv sync
```

## Embedding models

| Name | Upstream model | Size of vector | Pooling | ONNX file | Download | Licence |
|---|---|---|---|---|---|---|
| `e5-small` | [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) | 384 | mean, prefix `query: ` | 8-bit | 135.4 MB | MIT |
| `minilm-l12` | [sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) | 384 | mean | 8-bit (unsigned) | 135.1 MB | Apache-2.0 |
| `labse` | [sentence-transformers/LaBSE](https://huggingface.co/sentence-transformers/LaBSE) | 768 | first token, dense layer with tanh | 16-bit | 957.0 MB | Apache-2.0 |
| `e5-base` | [intfloat/multilingual-e5-base](https://huggingface.co/intfloat/multilingual-e5-base) | 768 | mean, prefix `query: ` | 8-bit | 295.7 MB | MIT |
| `bge-m3` | [BAAI/bge-m3](https://huggingface.co/BAAI/bge-m3) | 1024 | first token | 8-bit | 586.8 MB | MIT |
| `hash` | none | 512 | not a model | none | 0 | Apache-2.0 |

The ONNX files come from the `Xenova/...` conversions of these models. Every file is pinned to a commit and checked against its SHA-256 before use; the details are in [`src/benang_merah/models.py`](src/benang_merah/models.py). The licence is the one the upstream model card declares.

`e5-small` is the default for now. The evaluation in #2 will choose the default from measured numbers, and will also record a calibrated grouping threshold for each model in the registry.

### Which file for which model

Each model uses the smallest export whose output still matches the upstream model run through [sentence-transformers](https://www.sbert.net/): the cosine similarity between the two vectors must be at least 0.98 on every test sentence. For E5 and BGE M3 that is the default 8-bit file. For MiniLM, the default 8-bit file falls short and the unsigned 8-bit file passes. For LaBSE, all three 8-bit files fall far short, so the registry uses the 16-bit file, which is why LaBSE is the largest download here.

In our test on an x86 CPU, ONNX Runtime failed to load LaBSE's 16-bit file with its layer fusions turned on, so the engine runs LaBSE with basic graph optimisations only.

`bge-m3` accepts inputs of up to 8192 tokens. The engine truncates at 512 tokens to keep memory bounded on a small server; Wikithon answers are far shorter than that.

### The `hash` backend

`hash` is not a language model. It hashes words and character n-grams into a fixed-length vector, so it needs no download and gives the same result on every machine. The tests and CI use it. It only sees shared spelling: it cannot tell that answers in two languages mean the same thing, so never use it for real grouping.

## Use

```python
from benang_merah.embed import load_embedder

embedder = load_embedder("e5-small", threads=2)
vectors = embedder.encode(
    [
        "Sekolah perlu ruang konseling yang nyaman.",
        "Sekolah kudu nduwe ruang konseling sing kepenak.",
    ]
)
print(embedder.name, embedder.dim, vectors.shape)  # e5-small 384 (2, 384)
print(float(vectors[0] @ vectors[1]))  # cosine similarity: rows have length 1
```

`encode(texts, batch_size=32)` returns a float32 array with one row per text. Every row has length 1, so a dot product is a cosine similarity. `threads` sets the number of ONNX Runtime threads; leave it out to let ONNX Runtime decide.

## Model files

Model files are downloaded on first use, never at import time. A download is written to a `.part` file, resumed from where it stopped if the connection drops, checked against its SHA-256, and only then moved into place.

| Setting | Effect |
|---|---|
| `BENANG_MERAH_CACHE` | Folder for model files. Default: `~/Library/Caches/benang-merah/models` on macOS, `$XDG_CACHE_HOME/benang-merah/models` or `~/.cache/benang-merah/models` on Linux, `%LOCALAPPDATA%\benang-merah\models` on Windows. |
| `BENANG_MERAH_OFFLINE=1` or `HF_HUB_OFFLINE=1` | Never use the network. A missing file is an error. |
| `HF_ENDPOINT` | Download from a Hugging Face mirror. |

To fetch a model ahead of time, for example on a server that will later run offline, or to free the space again:

```python
from benang_merah.download import ensure_model, remove_model
from benang_merah.models import get_model

ensure_model(get_model("e5-small"))
remove_model(get_model("e5-small"))  # returns the bytes freed
```

## Tests

```sh
uv run pytest              # offline, with the hash backend
uv run ruff check && uv run ruff format --check && uv run mypy
```

The ONNX parity test is opt in. It downloads each model, embeds four test sentences and compares the vectors with reference vectors made by sentence-transformers from the upstream weights. `--remove-models` deletes each model again after its test.

```sh
uv run pytest -m onnx --remove-models
```

The reference vectors are in [`tests/fixtures/reference_vectors.json`](tests/fixtures/reference_vectors.json), with the library versions that made them. [`scripts/make_reference.py`](scripts/make_reference.py) makes them again; it needs torch, so run it in a throwaway environment as its docstring shows.

## Licence

The engine is licensed under the [Apache License 2.0](../LICENSE). Each model keeps its own licence, listed above.
