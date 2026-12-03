# Benang Merah evaluation

Can a small multilingual model, running on CPU, put the same idea written in Balinese, Banjar, Buginese, Javanese, Madurese and Indonesian into the same group? How should the grouping threshold be set, and what does it cost on a small server?

This folder answers those questions on the [NusaX](data/nusax/README.md) parallel corpus. Vectors come from the engine's own `benang_merah.embed` and the model list from `benang_merah.models`, so the numbers describe the models exactly as the engine ships them. The findings are written up in [docs/evaluation.md](../docs/evaluation.md).

## Run it

You need [uv](https://docs.astral.sh/uv/). From this folder:

```sh
uv sync
uv run benang-merah-eval all
```

That runs every step for every model in the engine's registry, downloads each model once into the engine's cache, and deletes every model except the engine's default when its run is over. `python -m benang_merah_eval all` does the same inside the environment.

| Option | Meaning |
|---|---|
| `--models e5-small,labse` | Only these registry models. |
| `--cache-dir DIR` | Model cache folder. The default is the engine's (`BENANG_MERAH_CACHE`, else the platform cache folder). |
| `--keep-models` | Keep every model in the cache after its run. |
| `--no-summary` | With `all`: skip `summary.json` and `explorer.json`, for runs that take one model at a time. |

Each step can also run on its own: `retrieval`, `threshold`, `ablation`, `cost`, and `summary` (which rebuilds `summary.json` and `explorer.json` from the other results and the cached vectors).

Vectors are cached in `eval/.work/` (ignored by git), keyed by the model files and the exact texts, so a step can be repeated without encoding again. They are encoded with 4 threads; the cost step sets its own thread counts and starts a fresh process for every measurement, so one measurement cannot warm up the next.

Tests run offline with the engine's `hash` backend:

```sh
uv run pytest
uv run ruff check && uv run ruff format --check && uv run mypy
```

## Steps

Every step uses the fixed seed `20261203` and writes one JSON file in [`results/`](results/), with one entry per model. Each entry records the model card (files, revision, checksum), the machine and software versions, and the result.

| Step | File | What it measures |
|---|---|---|
| a | `retrieval.json` | For each language and Indonesian, how often a sentence's translation is the nearest of the 400 test sentences (top 1) or among the nearest five (top 5), both ways, with the mean reciprocal rank. |
| b | `threshold.json` | On the validation split: cosine similarity of parallel and non-parallel pairs, the area under the ROC curve, and a sweep of thresholds from 0 to 1 in steps of 0.005. The threshold with the best F1 for linking parallel pairs on the focus languages is recommended. |
| d | `ablation.json` | Retrieval against Indonesian with and without Indonesian glosses from NusaX-Lexicon, and how much of each language's text the lexicon covers. |
| e | `cost.json` | Time to encode 1,000 test sentences with 1 and 2 threads, peak memory, model file size, and 100 paragraphs of eight sentences in batches of 32 and 8. |
| | `summary.json` | Headline numbers for the demo site, and the recommended model and threshold. |
| | `explorer.json` | 30 test sentences in every language, each with its three nearest texts in other languages. |

Step c, grouping with the engine's own grouping function, is added when the engine can group (issue #1). Until then the threshold is calibrated on pairs, which is what the grouping links.

## Files for the demo site

Both files quote NusaX sentences or numbers derived from them, so they are shared under [CC BY-SA 4.0](data/nusax/LICENSE) and carry an `attribution` object (citation, source, commit, licence) that the site shows next to them.

### `summary.json`

| Field | Meaning |
|---|---|
| `question` | The question the evaluation answers. |
| `recommended` | `model`, `threshold`, `reason` (how the rule in `summary.py` chose it), `score` (what was compared), `memory_budget_mb`, and `engine_default`, the registry's default model. |
| `headline` | The row of the recommended model, as in `models`. |
| `models` | One row per model: `onnx_mb` and `download_mb`, `peak_memory_mb` (1,000 sentences, 2 threads), `encode_1000_seconds` by thread count, `paragraphs_by_batch_size`, `retrieval` top 1 and top 5 for the `focus`, `local` and `all` language groups, `retrieval_by_language` both ways, `threshold` with its pair scores in `threshold_pairs`, and the dictionary ablation in `dictionary`. `hash` is a spelling-only baseline, not a language model. |
| `languages` | Code, Indonesian and English name, and whether the language is one of the five focus languages. |
| `limits` | Short limits in Indonesian (`id`) and English (`en`). |
| `machine`, `measured_at` | Where and when the cost was measured. |
| `details` | Link to the full write-up. |

### `explorer.json`

| Field | Meaning |
|---|---|
| `entries` | 30 items, each with a sentence `id`, `neighbours` (for every language, the three nearest texts in other languages as `{id, lang, similarity}`; a neighbour with the same `id` is the true translation) and `to_id` (for every language but Indonesian, the `rank` and `similarity` of the true Indonesian translation among all 400 Indonesian sentences, and the `nearest` Indonesian sentence with its `nearest_similarity`). |
| `sentences` | Text by sentence id and language, for every entry, neighbour and nearest Indonesian sentence. |
| `languages`, `model`, `threshold` | As in `summary.json`. A similarity at or above `threshold` is what the engine would link. |
| `candidates_per_language` | 400: neighbours are searched among every test sentence. |

## Licence

Code: [Apache License 2.0](../LICENSE). NusaX data and results that quote it: [CC BY-SA 4.0](data/nusax/LICENSE), with attribution to Winata et al. (2023). This README: [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt).
