# Benang Merah evaluation

Can a small multilingual model, running on CPU, put the same idea written in Balinese, Banjar, Buginese, Javanese, Madurese and Indonesian into the same group? How should the grouping threshold be set, and what does it cost on a CPU?

This folder answers those questions on the [NusaX](data/nusax/README.md) parallel corpus, and measures Sasak, which NusaX does not have, on the translation task of [LoraxBench](data/loraxbench/README.md), with Balinese, Buginese, Banjar and Javanese again on the same sentences. Vectors come from the engine's own `benang_merah.embed`, the model list from `benang_merah.models`, and centring by language and grouping from `benang_merah.grouping`, so the numbers describe the engine as it ships. The findings are written up in [docs/evaluation.md](../docs/evaluation.md).

## Run it

You need [uv](https://docs.astral.sh/uv/). Here it takes Python 3.12, as [`.python-version`](.python-version) says, the version the results were made with and the [eval workflow](../.github/workflows/eval.yml) runs on, and downloads it when the machine has none. From this folder:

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

Each step can also run on its own: `retrieval`, `threshold`, `grouping`, `ablation`, `stress`, `synthetic`, `methods`, `rules`, `neighbours`, `loraxbench`, `aksara`, `cost`, and `summary` (which rebuilds `summary.json` and `explorer.json` from the other results and the cached vectors). `grouping`, `ablation`, `stress`, `synthetic` and `methods` use the translation thresholds that `threshold` found, so run `threshold` first. `synthetic`, `methods`, `rules` and `neighbours` run the engine on the model itself, so the model must be in the cache or downloadable; `rules` runs only for a model with a floor. `loraxbench` reads only the LoraxBench sentences, so it needs neither NusaX vectors nor other results, and neither does `aksara`, which writes some of them in traditional scripts and reads them back.

The larger models take about 2 GB of downloads, the four of [#147](https://github.com/raulilma/benang-merah/issues/147) more than 5 GB, and the four smaller ones of [#302](https://github.com/raulilma/benang-merah/issues/302) about 2 GB. To run steps with them on GitHub's Linux runner instead, start the [eval workflow](../.github/workflows/eval.yml) by hand with the models and the steps (Actions, eval, Run workflow, or `gh workflow run eval.yml -f models=labse,bge-m3 -f steps=grouping,stress`). Each model runs in a job of its own, its files are cached between runs, and the run keeps every result file, with each model's new entries, as one artifact, `eval-results`. With `-f parity=true` each job then makes reference vectors with the upstream model through sentence-transformers, as `engine/scripts/make_reference.py` does, and checks the engine's vectors against them; the artifact holds the new reference vectors too. `report` prints the Markdown tables of [docs/evaluation.md](../docs/evaluation.md) from the results; a test checks that the document still contains them.

`e5-small-fp32` is the full precision file of `e5-small`, for wikis that need the same groups on any CPU ([the same groups on every CPU](../docs/evaluation.md#the-same-groups-on-every-cpu)). So far it has entries in `threshold.json`, which gives its floors, `grouping.json` and `synthetic.json`, each made with `--models e5-small-fp32`, and in `retrieval.json` and `rules.json`, made on GitHub's runner; there it grouped NusaX and the synthetic Wikithon exactly as on the Mac. `all` runs it through every step like any other registry model; the tables of docs/evaluation.md list a model once it has the six steps they compare (retrieval, threshold, grouping, ablation, stress and cost).

Vectors are cached in `eval/.work/` (ignored by git), keyed by the model files, the batch size and the exact texts, so a step can be repeated without the model on disk. Every text the steps can ask for is encoded once, one text at a time as the engine ships, with 4 threads: each test and validation sentence, and the dictionary rendering of each local language sentence. Vectors encoded in batches, as the evaluation did before [#28](https://github.com/raulilma/benang-merah/issues/28), have another key and are never reused. The cost step sets its own thread counts and starts a fresh process for every measurement, so one measurement cannot warm up the next.

Tests run offline with the engine's `hash` backend:

```sh
uv run pytest
uv run ruff check && uv run ruff format --check && uv run mypy
```

## Steps

Every step uses the fixed seed `20261203` and writes one JSON file in [`results/`](results/), with one entry per model. Each entry records the model card (files, revision, checksum), the machine, the software versions and the repository commit, and the result. Every result that depends on the vectors is given twice: for raw vectors, and for vectors centred by language as the engine ships them.

| Step | File | What it measures |
|---|---|---|
| a | `retrieval.json` | For each language and Indonesian, how often a sentence's translation is the nearest of the 400 test sentences (top 1) or among the nearest five (top 5), both ways, with the mean reciprocal rank. Each score by language has a 95% percentile bootstrap interval over the sentences, drawn as for `loraxbench.json` (10,000 resamples with the fixed seed, the same sentences for every language, direction, model and vector variant; the candidates stay fixed). `e5-small` and `hash` were measured on the Mac, the other models on GitHub's runner ([#91](https://github.com/raulilma/benang-merah/issues/91)). |
| b | `threshold.json` | On the validation split: cosine similarity of parallel and non-parallel pairs with the area under the ROC curve, and the engine's grouping at every threshold from 0.00 to 0.99 in steps of 0.01. The threshold with the best adjusted Rand index on the focus languages is the model's translation threshold: the similarity that best separates translations of one sentence from other sentences. Policy proposals that share an idea in different words are less alike than translations, so for the engine it is a ceiling, not a starting point, and the registry holds no threshold. |
| c | `grouping.json` | The engine's grouping of five disjoint samples of 80 test sentences, every text a proposal of its own, at the translation threshold (`fixed`) and with the engine's `auto` threshold as it ships: adjusted Rand index, NMI, cross-language pair recall and pair precision, for the focus languages, for all languages, and for each language with Indonesian. |
| d | `ablation.json` | Retrieval and grouping with the engine's dictionary signal off and on, with NusaX-Lexicon as the dictionary, and how much of each language the lexicon covers. |
| | `stress.json` | Grouping when each language mostly holds sentences that no other language has, picked at random or so that each language leans positive or negative: does centring by language still help when language and content go together? |
| | `synthetic.json` | The engine's whole pipeline on the synthetic Wikithon (72 invented proposals written for this repository, 63 of them with an intended idea), with its threshold search starting as it ships and from the translation threshold, scored against the intended ideas. A smoke check, not a benchmark. |
| | `neighbours.json` | How often the engine records a sentence's translation among its closest proposals in other languages (at most three, from the model's floor up, on centred vectors only, as the engine records them): each language with Indonesian, 400 test sentences each, both ways and each way, then the focus languages and all twelve at once, each also with the translation taken out of the candidates; the floor next to the 99th percentile of the validation split it comes from; and the neighbours of the synthetic Wikithon against the intended ideas. Run for `e5-small` only so far. |
| | `methods.json` | The engine's grouping next to HDBSCAN and k-means from scikit-learn, on the vectors the engine groups on (centred by language): the five test samples of `grouping.json` in the focus languages, against the sentence ids, and the synthetic Wikithon, against the intended ideas, with the vectors recorded as the engine's pipeline hands them to its grouping step. HDBSCAN runs on the engine's cosine distance, every point it labels noise a unique voice, with `min_cluster_size` from 2 to 10 crossed with `min_samples` from 1 to 10 and both `eom` and `leaf` selection; k-means takes the best of 10 starts for each k. Each method runs with its settings chosen without the answers (the engine as it ships, never below its floor, scikit-learn's defaults, the highest silhouette), on the validation split (the translation threshold, the best HDBSCAN setting there), and with the answers of the set itself, an upper bound. For each: ARI, groups, unique voices, and stability, the ARI between its grouping with a random tenth of the proposals left out and its grouping of the same proposals with nobody left out, over 100 seeded runs per set that also say how often it scores above the engine as shipped. Run for `e5-small` only so far; it takes about half an hour. |
| | `rules.json` | Rules for drawing the engine's groups, compared by the criteria of [#136](https://github.com/raulilma/benang-merah/issues/136), fixed in the issue and in `rules.py` before the first run: the floor as shipped, floors at other percentiles of the same NusaX pairs, the floor or no floor with a check for proposals that look no more alike than chance, a floor from each set's own words shuffled across its proposals, and HDBSCAN with the setting chosen on the validation split. Each runs on 40 invented proposals on unrelated topics (`data/synthetic/responses.unrelated.jsonl`), 20 shuffled versions of them and the first 10 and 19, through the engine's pipeline; on copies of one proposal; on the five test samples of `grouping.json`, focus languages, centred; and on the synthetic Wikithon, with pair precision, recall, F1 and ARI, each with a percentile bootstrap interval over its proposals (10,000 resamples), and every threshold from 0.00 to 0.99. Each rule's groups of the scored synthetic proposals are kept (`labels`, in the order of `scored`), so the rule as shipped with one model can be compared with the default model's on the same resamples, which the write-up does. The file ends with which rules meet the criteria and which one the engine should use with that model. Its calibration records how often pairs of different NusaX sentences reach each floor, in one language and in two, the shares the registry keeps next to the floor for the check against chance. Run for `e5-small` on the Mac, where it takes about three minutes once the NusaX vectors are cached, and for every other language model, each with its own floor, on GitHub's runner ([#118](https://github.com/raulilma/benang-merah/issues/118), [#147](https://github.com/raulilma/benang-merah/issues/147), [#302](https://github.com/raulilma/benang-merah/issues/302)). |
| e | `cost.json` | Time to encode 1,000 test sentences one at a time, as the engine ships, with 1 and 2 threads, peak memory, model file size, and 100 paragraphs of eight sentences, one at a time and in batches of 32. For every model but the default and the baseline, the step then measures the default model the same way on the same machine (`default_on_this_machine`), since times differ a lot between machines. |
| | `summary.json` | Headline numbers for the demo site, and the recommended model. |
| | `explorer.json` | 30 test sentences in every language, each with its three nearest texts in other languages. |
| | `loraxbench.json` | Retrieval as in `retrieval.json`, on the 250 sentences of the LoraxBench translation task: Sasak, Balinese, Buginese, Banjar, Javanese in Krama and in Ngoko, and the sentences LoraxBench labels Makassarese, each with Indonesian, both ways. Every score has a 95% percentile bootstrap interval over the sentences (10,000 resamples with the fixed seed; the candidates stay fixed). The header names the data and records what could be checked without a speaker: sentences written as in Indonesian, sentences identical across languages, and how many sentences use Makassarese and Buginese function words. |
| | `aksara.json` | The LoraxBench sentences in Balinese, Javanese (Krama and Ngoko) and Buginese, and those labelled Makassarese, written in Balinese, Javanese, Lontara and Makasar script by the engine's rules, read back as the engine reads proposals, and matched to Indonesian: centred top 1 from the local language to Indonesian, with a 95% interval, for the Latin sentence, the script read back, the script written without spaces and read back, and the script not read; and the share of words that come back as written. Converted text is not handwritten text. |

## Files for the demo site

All three files quote NusaX sentences or numbers derived from them, so they are shared under [CC BY-SA 4.0](data/nusax/LICENSE) and carry an `attribution` object (citation, source, commit, licence) that the site shows next to them. `summary.json` also holds numbers derived from LoraxBench, with an attribution of their own.

### `summary.json`

| Field | Meaning |
|---|---|
| `question` | The question the evaluation answers. |
| `recommended` | `model`, `translation_threshold` (that model's translation threshold for centred vectors: the similarity that best separates translations of one NusaX sentence from other sentences, not a threshold the engine uses), `reason` (how the rule in `summary.py` chose it), `rule` (the rule in words), `budget` (`threads`, `peak_memory_mb` and `encode_1000_seconds` for a server with 2 vCPUs), and `engine_default`, the registry's default model. |
| `headline` | The row of the recommended model, as in `models`. |
| `models` | One row per model, in registry order: `name`, `baseline` (true for `hash`), `description`, `licence`, `upstream`, `onnx_mb` and `download_mb`, `peak_memory_mb` (1,000 sentences, 2 threads), `encode_1000_seconds` by thread count, `paragraphs_by_batch_size` (100 paragraphs with 2 threads, by batch size: `1` as the engine ships, and `32`), `translation_threshold` (`centred` and `raw`), `grouping` on the focus languages by vectors (`raw`, `centred`) and threshold mode (`fixed` at the translation threshold, `auto` as the engine ships), `grouping_by_language` (ARI of each language grouped with Indonesian), `retrieval` top 1 and top 5 for the `focus`, `local` and `all` language groups, `retrieval_by_language` (`to_id`, `from_id` and their `mean`, each with `top1` and `top5`, and their 95% `top1_interval` and `top5_interval` where `retrieval.json` has them), `dictionary` (the ablation), `stress` (the stress test), `synthetic` (the smoke check by start, `data_driven` and `translation_threshold`: `threshold`, `groups`, `unique`, `ari`, `nmi`, `pair_recall`, `pair_precision`; `null` for a model it was not run on), `loraxbench` (for every LoraxBench language, centred `top1` with both directions averaged, and its 95% `interval`; `null` for a model it was not run on) and `checks` (for each language model other than the default: `fits_2_vcpus`, `retrieves_better_than_default` and `groups_synthetic_at_least_as_well`, `null` where not measured; `null` for the default and for `hash`). `hash` is a spelling-only baseline, not a language model. |
| `languages` | Code, Indonesian and English name, and whether the language is one of the five focus languages. |
| `bootstrap` | `resamples` and `confidence` of the NusaX retrieval intervals, as in the header of `retrieval.json`. |
| `limits` | Short limits in Indonesian (`id`) and English (`en`). |
| `machine`, `measured_at` | Where and when the cost was measured. |
| `loraxbench` | `null` without `loraxbench.json`, else `sentences`, `bootstrap` (`resamples`, `confidence`), `languages` (code, Indonesian and English name, `in_nusax`, the NusaX language it measures again or `null`, and `matches_label`, `false` where the data check contradicts the label and `null` where it does not apply), `checks` as in `loraxbench.json`, the `machine` and `measured_at` of the default model's run, and its own `attribution`. These numbers take no part in choosing the model. |
| `details` | Link to the full write-up. |

### `explorer.json`

| Field | Meaning |
|---|---|
| `entries` | 30 items, each with a sentence `id`, `neighbours` (for every language, the three nearest texts in other languages as `{id, lang, similarity}`; a neighbour with the same `id` is the true translation) and `to_id` (for every language but Indonesian, the `rank` and `similarity` of the true Indonesian translation among all 400 Indonesian sentences, and the `nearest` Indonesian sentence with its `nearest_similarity`). |
| `sentences` | Text by sentence id and language, for every entry, neighbour and nearest Indonesian sentence. |
| `languages`, `model` | As in `summary.json`. Similarities are those of vectors centred by language, as the engine compares texts. |
| `translation_threshold` | The model's translation threshold for centred vectors: the similarity that best separates translations of one NusaX sentence from other sentences. It is not a threshold the engine uses: proposals that share an idea in different words are less alike than translations. |
| `candidates_per_language` | 400: neighbours are searched among every test sentence. |
| `about` | What the numbers mean, in plain English, for the site to show or adapt. |

### `layout.json`

The language lens of the demo site shows points on a flat picture before and after the engine subtracts each language's mean vector. [`layout.py`](src/benang_merah_eval/layout.py) writes their positions straight to [`site/data/layout.json`](../site/data/layout.json), from the default model's vectors and the engine's own `response_vectors` and `centre_by_language`. From this folder, with the model downloaded (about 20 seconds on a laptop):

```sh
uv run python -m benang_merah_eval.layout
```

The positions come from t-SNE with the cosine distance, which keeps each point's nearest neighbours near, as the engine's grouping sees them. A linear projection (PCA) of the same vectors did not: it showed the synthetic proposals more clustered by language than their vectors are, and scattered the versions of each NusaX sentence. The picture after centring starts from the one before and is turned onto it, so in an animation between the two, points mostly move where their neighbours change. Distances, gaps and cloud sizes on a flat picture are only approximate, and the file says so. A rerun gives the same bytes: the seed is fixed, coordinates have 3 decimals, and the date is fixed unless `SOURCE_DATE_EPOCH` is set. A test checks that the file still names the synthetic proposals the engine embeds and the NusaX sentences the seed draws; after either changes, run the command again.

| Field | Meaning |
|---|---|
| `synthetic` | Every proposal of the synthetic Wikithon that the engine embeds (with text, not too short, not only filler), earliest first, as `points` with `id`, `lang` (the original language), and `before` and `after` positions as `[x, y]` between -1 and 1. The id is a response id in `synthetic.clusters.json`, which holds the groups and the text. |
| `nusax` | 24 test sentences in all twelve languages, drawn with the fixed seed from the sentences whose twelve versions together are no longer than the median, as `points` with the sentence `id`, `lang`, `text`, `before` and `after`. Each text is a proposal of its own, centred over exactly these 288 texts. Every language holds the same sentences, so no language mean carries a topic of its own: the easiest case for centring. |
| `neighbours` | For each set: `kept`, the share of each point's five nearest neighbours in the vectors (by cosine) that are also among its five nearest on the picture, before and after centring; and the share of the five nearest neighbours in the same language (and for NusaX, versions of the same sentence) in the `vectors`, on the `picture`, and by `chance`. |
| `method`, `model`, `generator` | The projection and its settings, the model card with its revision, and the versions of the engine and scikit-learn. |
| `caution` | One line for the site to show next to the picture. |
| `languages`, `about`, `generated_at` | Language names in Indonesian and English, what the file holds in plain English, and the date. |

## Licence

Code: [Apache License 2.0](../LICENSE). NusaX data and results that quote it: [CC BY-SA 4.0](data/nusax/LICENSE), with attribution to Winata et al. (2023). LoraxBench data: [CC BY 4.0](data/loraxbench/LICENSE), with attribution to Aji and Cohn (2025); its Indonesian sentences come from IndoNLI (Mahendra et al., 2021) under CC BY-SA 4.0, so results derived from it are shared under CC BY-SA 4.0. This README: [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt).
