# Evaluation: does the same idea land in the same group?

Benang Merah groups Wikithon answers by meaning, so that the same idea written in Balinese, Banjar, Buginese, Javanese, Madurese and Indonesian can be read together. This document reports how well the engine does that on a CPU, how its grouping threshold is set, whether a community word list helps, and what it costs. Every number comes from the code in [`eval/`](../eval/) and the JSON files in [`eval/results/`](../eval/results/), and one command reproduces them (see [Reproduce](#reproduce)).

## In short

- **Yes, once the vectors are centred by language.** With `e5-small`, the engine's default, the right translation comes first for 90% of the sentences in the five focus languages (top 1, both directions averaged). Grouping the six focus languages together reaches an adjusted Rand index (ARI) of 0.79 as the engine ships, and 0.86 at its translation threshold. Buginese (top 1 0.73) and Madurese (0.85) lag behind Balinese, Banjar and Javanese (0.95 to 0.99).
- **Centring matters more than the choice of model.** Without it, `e5-small` puts the right translation first for only 71% of the focus language sentences, fewer than a baseline that sees nothing but spelling (84%). Centring held up in a stress test where language and content go together.
- **The NusaX translation threshold is a ceiling, not a start.** For `e5-small` it is 0.32, centred. Answers that share an idea in different words are less alike than translations: on the synthetic Wikithon, starting the engine's search there halves the ARI (0.34 to 0.17) and leaves 30 answers on their own instead of 9. So the registry holds no threshold, and the engine starts from the data.
- **The community word list helps retrieval a little.** NusaX-Lexicon lifts centred retrieval for every model (`e5-small` 0.90 to 0.92, most in Buginese), but barely changes grouping.
- **It runs on an ordinary CPU.** `e5-small` encodes 1,000 sentences in 5.8 s with 2 threads and a peak of 758 MB, on an Apple M3 Pro with native arm64 Python; the engine's own runs on x86 server CPUs are in the [engine README](../engine/README.md#on-x86). Long answers need smaller batches: 100 paragraphs peak at 1,594 MB in batches of 32 and at 859 MB in batches of 8.
- **`e5-small` stays the default.** `labse` and `bge-m3` retrieve a little better (0.92) but need 1.5 to 2.6 GB of memory and about eight to ten times as long; `minilm-l12` and `e5-base` fit a small server but retrieve worse; and no model groups the synthetic Wikithon better.
- **Read it with its limits.** NusaX holds translated reviews, not civic answers written in different words; Sasak and Makassarese are not in it; the synthetic Wikithon was written for this repository and is only a smoke check; and cost was measured on a shared laptop, not a server.

## What was measured

### Data

The evaluation uses **NusaX** (Winata et al., 2023): 1,000 Indonesian sentences from SmSA, a sentiment dataset of comments and reviews from Twitter, Zomato, TripAdvisor and similar sites, each translated by native speakers into ten local languages and English. The same sentence id in every language is the same sentence, so a model that understands meaning should put the translations of one sentence together and keep different sentences apart.

| Part | Used for |
|---|---|
| Validation split, 100 sentences in 12 languages | Finding each model's translation threshold, and nothing else |
| Test split, 400 sentences in 12 languages | Every reported score |
| NusaX-Lexicon, 10 local languages | The dictionary ablation |
| NusaX-Senti labels of the test sentences | The stress test for centring |

The files are copied unchanged, with their licence (CC BY-SA 4.0) and checksums, in [`eval/data/nusax/`](../eval/data/nusax/README.md); the evaluation refuses a file whose checksum does not match.

The **focus languages** are the ones the question names: Balinese (`ban`), Banjar (`bjn`), Buginese (`bug`), Javanese (`jv`) and Madurese (`mad`), each with Indonesian (`id`). The other NusaX languages (Acehnese, Toba Batak, Minangkabau, Ngaju, Sundanese and English) are reported too. Sasak and Makassarese, which matter for Wikithons in Lombok and South Sulawesi, are not in NusaX, so nothing here says how the engine handles them.

### Models

Every model in the engine's registry is evaluated exactly as the engine loads it: the same ONNX file, revision, tokenizer, prefix, pooling and truncation. The registry uses the smallest ONNX export whose output still matches the upstream model (cosine 0.98 or more on every test sentence of the engine): 8-bit weights for every model except `labse`, whose 8-bit exports fall far short, so it runs with 16-bit weights.

<!-- table: models -->
| Model | Weights | Licence | Download (MB) | Dimensions | Max tokens |
| --- | --- | --- | ---: | ---: | ---: |
| `e5-small` | `model_quantized.onnx` | MIT | 135 | 384 | 512 |
| `minilm-l12` | `model_uint8.onnx` | Apache-2.0 | 135 | 384 | 128 |
| `labse` | `model_fp16.onnx` | Apache-2.0 | 957 | 768 | 256 |
| `e5-base` | `model_quantized.onnx` | MIT | 296 | 768 | 512 |
| `bge-m3` | `model_quantized.onnx` | MIT | 587 | 1024 | 512 |
| `hash` (baseline) | none | Apache-2.0 | 0 | 512 | 512 |

`hash` is not a language model. It hashes words and character n-grams, so it sees spelling and not meaning. It is here as a baseline: NusaX translations share many names, numbers and loanwords with Indonesian, and `hash` shows how much of each score that surface overlap alone can earn. It is never recommended.

### Raw and centred vectors

Multilingual models place texts of one language near each other, whatever they say. Left alone, answers then tend to group by language rather than by idea. The engine therefore centres its vectors by language before it groups them: it subtracts each language's mean vector, shrunk towards the mean of all texts as if five average texts were added to each language, and normalises again (Libovický, Rosa and Fraser, 2020). The means are taken over the texts being grouped, as the engine takes them over one Wikithon.

Every result below is given twice, for **raw** vectors and for **centred** ones, which is what the engine ships.

### a. Retrieval

For every test sentence in a language, the 400 Indonesian test sentences are ranked by cosine similarity. Top 1 is the share of sentences whose own translation comes first, top 5 the share where it is among the first five. The same is done from Indonesian to the language, and the two directions are averaged. "Focus" is the mean over the five focus languages, "all local" the mean over the ten local languages.

### b. Translation threshold

The engine groups by average linkage: two groups merge while the mean similarity between their members is at least the threshold, so the threshold decides how alike two answers must be to share a group.

On the validation split only, each of the 600 texts of the focus languages is made a response of its own, and the engine groups them at every threshold from 0.00 to 0.99 in steps of 0.01. Each grouping is scored by the adjusted Rand index (ARI) against the sentence ids. The threshold with the best ARI, and on a tie the stricter one, is the model's **translation threshold**: the similarity that best puts the translations of one sentence together and keeps other sentences apart. The validation split is never used for a reported score, so no threshold is tuned on the sentences it is judged on.

A translation keeps the content of its sentence. Answers that share an idea usually say it in other words, and are less alike than translations, so for grouping by idea the translation threshold is a ceiling rather than a place to start. The engine's registry holds no threshold, and the engine starts its search from the data instead ([why](#why-the-engine-does-not-start-from-it)).

The same step records how the similarities of three kinds of pairs are spread: parallel pairs (one sentence in two languages), other pairs across languages, and other pairs within one language. The area under the ROC curve (AUC) for parallel pairs against other pairs within one language says how well a model's similarity separates the same idea in another language from a different idea in the same language, whatever the threshold.

### c. Grouping

The 400 test sentences are split into five disjoint samples of 80. In each sample every text is a response of its own, so the engine has to link languages on meaning alone, and it groups them with its own code (`response_vectors` and `group` from `benang_merah.grouping`), in two ways:

- **fixed**: at the translation threshold from b for that kind of vector, the best a fixed threshold can do here;
- **auto**: the engine as it ships. It tries every threshold within 0.05 of a prior, in steps of 0.01, and keeps the one whose grouping has the best silhouette. With no threshold in the registry, the prior is the similarity that only 5% of the pairs in the sample reach.

Scores are the ARI and the normalised mutual information (NMI) against the sentence ids, the **pair recall** (of the pairs that are one sentence in two languages, the share put in one group) and the **pair precision** (of the pairs put in one group, the share that are one sentence), averaged over the five samples. The same is done for each language alone with Indonesian.

Sentence id is a strict ground truth. Two different reviews can share an idea ("the food was good"), and a group that joins them counts as an error here, so the true quality of a grouping by idea is somewhat higher than these scores.

### d. Dictionary ablation

The engine can use a community word list as an extra signal: a local language answer with no Indonesian version from its author also contributes its word by word rendering into Indonesian, as one more text of the response, centred as a language of its own. NusaX-Lexicon is loaded into the engine's own dictionary for this test. Retrieval and grouping (focus languages, fixed threshold) are compared with the signal off and on. Grouping with the signal on is scored at the translation threshold found without it (what happens when a curator switches it on), and at one found with it in the same way as in b.

### Stress test for centring

NusaX flatters centring. Every language holds the same sentences, so a language's mean vector carries language and nothing else. In a real Wikithon the people who write in one language may also write about different things, and then part of what centring removes is content.

Each of ten repeats draws two samples of the focus languages from the test split, with 48 texts per language: 12 sentences that every language has (4 positive, 4 neutral and 4 negative, by the NusaX sentiment labels), which are the only true groups across languages, and 36 sentences per language that no other language has.

- In the **control** sample each language's own 36 sentences are 18 positive and 18 negative ones.
- In the **confounded** sample three languages, chosen at random, get 36 positive sentences and the other three 36 negative ones, so each language's mean carries sentiment as well as language.

Both samples hold the same number of positive and negative sentences overall. Raw and centred vectors are grouped at their translation thresholds, and in auto mode as the engine ships, and scored as in c, and the AUC of parallel pairs against all other pairs is given as well, as it needs no threshold.

### Synthetic Wikithon smoke check

NusaX has translations, not answers that share an idea in different words. The only such answers in this repository are the synthetic Wikithon in [`data/synthetic/`](../data/synthetic/README.md): 72 answers to one question, invented for this repository, of which 63 carry one of 14 intended ideas and 9 are deliberate noise (empty, placeholder, duplicate, too short, a field that does not match). The engine's whole pipeline groups them twice, with its default options: as it ships, with the threshold search starting from the data, and as it would if the registry held the model's translation threshold. Each grouping is scored against the intended ideas of the 63 answers that are not noise, with an answer left on its own counted as a group of one: ARI, pair recall (of the pairs with one idea, the share put in one group) and pair precision.

The check runs on the model itself rather than on cached vectors, because the 8-bit models quantise activations per batch, so a text's vector depends slightly on the texts encoded with it ([#28](https://github.com/raulilma/benang-merah/issues/28)). It was measured on the Mac described under cost, and grouping near the threshold can shift on another CPU ([#24](https://github.com/raulilma/benang-merah/issues/24)). The set is small and was written for this repository, so this is a smoke check, not a benchmark.

### e. Cost

Cost was measured on an **Apple M3 Pro** (12 logical CPUs, 18 GiB of memory, macOS) with **native arm64 Python 3.12** and ONNX Runtime 1.32. It was not measured on a droplet or under emulation, and the machine was running other work at the same time (the load average before and after each measurement is in [`cost.json`](../eval/results/cost.json)), so the times are indicative of the relative cost of the models more than of a production server.

Each measurement runs in a fresh process, so one cannot warm up the next: load the model, encode 32 texts to warm up, then encode 1,000 test sentences sampled across all languages in batches of 32, three times, with 1 and then 2 threads. The median time is reported. Peak memory is the larger of the peak resident set size and, on macOS, the peak physical footprint of the process, for the whole run including loading. The same is done once for 100 paragraphs of eight sentences, with 2 threads in batches of 32 and of 8, because a long answer costs far more memory than a short one.

### Choosing the default model

The engine's default, `e5-small`, is kept unless another model meets all three conditions (see [`summary.py`](../eval/src/benang_merah_eval/summary.py)):

1. It fits a small server with 2 vCPUs: while encoding 1,000 sentences with 2 threads, a peak of less than 1 GB of memory and less than 30 seconds.
2. It retrieves better on NusaX: a higher mean top 1 over the five focus languages (centred vectors, both directions), and no focus language lower than with the default.
3. It groups the synthetic Wikithon at least as well: an ARI at least as high as the default's, with the engine as it ships. A model that was not run on it cannot replace the default.

## Results

### Retrieval

<!-- table: retrieval -->
| Model | Focus top 1, raw | Focus top 1, centred | Focus top 5, raw | Focus top 5, centred | All local top 1, raw | All local top 1, centred |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `e5-small` | 0.71 | 0.90 | 0.82 | 0.95 | 0.72 | 0.90 |
| `minilm-l12` | 0.46 | 0.55 | 0.61 | 0.69 | 0.46 | 0.55 |
| `labse` | 0.88 | 0.92 | 0.93 | 0.96 | 0.89 | 0.93 |
| `e5-base` | 0.61 | 0.88 | 0.76 | 0.94 | 0.61 | 0.88 |
| `bge-m3` | 0.89 | 0.92 | 0.94 | 0.96 | 0.90 | 0.92 |
| `hash` (baseline) | 0.84 | 0.87 | 0.91 | 0.92 | 0.84 | 0.87 |

Top 1 per language, both directions averaged, centred with raw in brackets. Focus languages are in bold.

<!-- table: retrieval_by_language -->
| Language | `e5-small` | `minilm-l12` | `labse` | `e5-base` | `bge-m3` | `hash` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Balinese** | 0.95 (0.79) | 0.62 (0.55) | 0.98 (0.96) | 0.94 (0.66) | 0.98 (0.97) | 0.94 (0.93) |
| **Banjar** | 0.96 (0.89) | 0.78 (0.69) | 0.99 (0.97) | 0.96 (0.74) | 0.99 (0.98) | 0.99 (0.97) |
| **Buginese** | 0.73 (0.42) | 0.31 (0.21) | 0.74 (0.63) | 0.74 (0.35) | 0.77 (0.70) | 0.59 (0.54) |
| **Javanese** | 0.99 (0.88) | 0.60 (0.50) | 1.00 (1.00) | 0.99 (0.77) | 0.99 (0.99) | 0.95 (0.93) |
| **Madurese** | 0.85 (0.59) | 0.46 (0.34) | 0.89 (0.82) | 0.79 (0.53) | 0.88 (0.81) | 0.86 (0.81) |
| Acehnese | 0.90 (0.65) | 0.43 (0.31) | 0.91 (0.85) | 0.88 (0.56) | 0.92 (0.90) | 0.85 (0.80) |
| Toba Batak | 0.79 (0.55) | 0.38 (0.31) | 0.82 (0.74) | 0.72 (0.47) | 0.80 (0.76) | 0.70 (0.65) |
| Minangkabau | 0.98 (0.90) | 0.73 (0.67) | 0.99 (0.98) | 0.93 (0.74) | 0.99 (0.98) | 0.99 (0.98) |
| Ngaju | 0.90 (0.72) | 0.65 (0.57) | 0.94 (0.90) | 0.86 (0.62) | 0.92 (0.89) | 0.88 (0.84) |
| Sundanese | 0.97 (0.84) | 0.52 (0.45) | 1.00 (1.00) | 0.98 (0.65) | 0.99 (0.98) | 0.94 (0.91) |
| English | 0.97 (0.96) | 0.94 (0.92) | 0.99 (0.99) | 0.98 (0.85) | 0.99 (0.99) | 0.36 (0.31) |

Centring lifts retrieval for every model in every language, even though every candidate is an Indonesian sentence. The only exceptions are three languages where `labse` scores the same either way (Javanese and Sundanese at 1.00, English at 0.99). It matters most for the two E5 models: with raw vectors `e5-small` puts the right translation first for 71% of the focus language sentences and `e5-base` for 61%, both fewer than the spelling baseline (84%); centred, they reach 90% and 88%.

Buginese and Toba Batak are the hardest languages for every language model (centred top 1 at most 0.77 and 0.82), and among the focus languages Madurese comes next. Javanese and Sundanese are close to solved (0.97 or more for `e5-small`, `e5-base`, `labse` and `bge-m3`). `labse` and `bge-m3` retrieve best, with the same focus mean (0.92); `e5-base`, though larger, retrieves a little worse than `e5-small` (0.88 against 0.90). The spelling baseline is strong wherever the spelling is close to Indonesian (Banjar and Minangkabau, 0.99) and weak on English (0.36), which shows how much of NusaX can be matched on shared words alone.

### Translation thresholds

Found on the validation split, focus languages. ARI is the one the engine's grouping reaches there; AUC is for parallel pairs against other pairs within one language. None of these values is in the engine's registry.

<!-- table: threshold -->
| Model | Translation threshold, raw | ARI there | AUC, same language, raw | Translation threshold, centred | ARI there | AUC, same language, centred |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `e5-small` | 0.90 | 0.62 | 0.90 | 0.32 | 0.89 | 0.98 |
| `minilm-l12` | 0.70 | 0.24 | 0.79 | 0.47 | 0.49 | 0.90 |
| `labse` | 0.54 | 0.79 | 0.95 | 0.39 | 0.89 | 0.99 |
| `e5-base` | 0.91 | 0.52 | 0.88 | 0.32 | 0.85 | 0.99 |
| `bge-m3` | 0.70 | 0.73 | 0.96 | 0.33 | 0.88 | 0.99 |
| `hash` (baseline) | 0.31 | 0.55 | 0.84 | 0.18 | 0.77 | 0.95 |

Raw similarities crowd into a narrow band whose place depends on the model. For raw `e5-small` the median parallel pair scores 0.916 and the 99th percentile of pairs of different sentences in one language is 0.918: the same sentence in two languages is often no closer than two different sentences in one, and no threshold separates them well. Centred, the median parallel pair scores 0.52, while only 1% of other pairs within one language reach 0.32 (across languages, 0.28), and 0.32 is where the translation threshold sits.

The thresholds differ between models: centred from 0.32 (`e5-small`, `e5-base`) to 0.47 (`minilm-l12`), raw from 0.54 (`labse`) to 0.91 (`e5-base`). A threshold found for one model does not carry over to another. At their own thresholds, centred `e5-small`, `labse` and `bge-m3` group the validation sentences about equally well (ARI 0.88 to 0.89).

The threshold is one number for every language, and it does not suit them equally. At `e5-small`'s translation threshold, 95 to 98% of the Balinese, Banjar and Javanese validation sentences are at least that similar to their Indonesian translation, but only 81% of the Madurese and 68% of the Buginese ones. The bigger models do no better here: at their own thresholds, 58% (`e5-base`), 62% (`labse`) and 63% (`bge-m3`) of the Buginese sentences reach the threshold with their translation.

### Why the engine does not start from it

The engine's auto mode only searches within 0.05 of where it starts, so its start matters. If the registry held the translation threshold, the search would start where translations are best separated, and answers that share an idea in other words, which are less alike than translations, would more often be left on their own. The smoke check on the synthetic Wikithon shows this:

<!-- table: synthetic -->
| Model | Start | Prior | Threshold used | Groups | Unique voices | ARI | Pair recall | Pair precision |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `e5-small` | as shipped | 0.18 | 0.16 | 21 | 9 | 0.34 | 0.24 | 0.73 |
| `e5-small` | translation threshold | 0.32 | 0.27 | 17 | 30 | 0.17 | 0.11 | 0.83 |
| `minilm-l12` | as shipped | 0.25 | 0.30 | 21 | 18 | 0.15 | 0.11 | 0.51 |
| `minilm-l12` | translation threshold | 0.47 | 0.44 | 10 | 46 | 0.08 | 0.05 | 0.64 |
| `labse` | as shipped | 0.20 | 0.18 | 20 | 11 | 0.29 | 0.21 | 0.68 |
| `labse` | translation threshold | 0.39 | 0.36 | 12 | 43 | 0.12 | 0.07 | 0.93 |
| `e5-base` | as shipped | 0.20 | 0.19 | 18 | 15 | 0.19 | 0.16 | 0.43 |
| `e5-base` | translation threshold | 0.32 | 0.28 | 14 | 32 | 0.11 | 0.08 | 0.44 |
| `bge-m3` | as shipped | 0.18 | 0.23 | 19 | 21 | 0.23 | 0.16 | 0.70 |
| `bge-m3` | translation threshold | 0.33 | 0.33 | 13 | 39 | 0.14 | 0.08 | 0.79 |
| `hash` (baseline) | as shipped | 0.10 | 0.11 | 23 | 17 | 0.11 | 0.08 | 0.45 |
| `hash` (baseline) | translation threshold | 0.18 | 0.17 | 13 | 43 | 0.07 | 0.04 | 0.67 |

Started from the translation threshold, every model leaves far more answers on their own (30 to 46 unique voices, against 9 to 21 when the search starts from the data) and links far fewer of the pairs that share an idea (pair recall 0.04 to 0.11, against 0.08 to 0.24), so its ARI falls (`e5-small` 0.34 to 0.17). Its pair precision rises, as a stricter threshold makes fewer but safer links. Started from the data, `e5-small` groups best (ARI 0.34), ahead of `labse` (0.29) and `bge-m3` (0.23). Even so it links only a quarter of the pairs that share an idea (pair recall 0.24): answers in different words are much harder than translations.

So the registry holds no threshold, the engine starts from the data, and the translation thresholds stay in [`threshold.json`](../eval/results/threshold.json) as a ceiling. A better start needs answers that speakers have labelled by idea, which is on the roadmap. These answers were invented for this repository and measured on the Mac described under cost; grouping near the threshold can shift on another CPU ([#24](https://github.com/raulilma/benang-merah/issues/24)), so this is a smoke check, not a benchmark.

### Grouping

Mean over five test samples of 80 sentences in the six focus languages (480 texts each).

<!-- table: grouping -->
| Model | ARI raw, fixed | ARI raw, auto | ARI centred, fixed | ARI centred, auto (as shipped) | NMI | Pair recall | Pair precision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `e5-small` | 0.64 | 0.65 | 0.86 | **0.79** | 0.96 | 0.87 | 0.73 |
| `minilm-l12` | 0.24 | 0.18 | 0.50 | **0.41** | 0.83 | 0.50 | 0.37 |
| `labse` | 0.77 | 0.66 | 0.88 | **0.74** | 0.94 | 0.89 | 0.63 |
| `e5-base` | 0.48 | 0.47 | 0.85 | **0.78** | 0.95 | 0.85 | 0.73 |
| `bge-m3` | 0.76 | 0.78 | 0.88 | **0.79** | 0.96 | 0.91 | 0.70 |
| `hash` (baseline) | 0.54 | 0.52 | 0.79 | **0.78** | 0.94 | 0.74 | 0.84 |

ARI of each language grouped with Indonesian alone, centred with raw in brackets, fixed threshold.

<!-- table: grouping_by_language -->
| Language with Indonesian | `e5-small` | `minilm-l12` | `labse` | `e5-base` | `bge-m3` | `hash` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Balinese** | 0.84 (0.59) | 0.59 (0.39) | 0.91 (0.82) | 0.71 (0.16) | 0.90 (0.88) | 0.88 (0.68) |
| **Banjar** | 0.81 (0.59) | 0.71 (0.59) | 0.92 (0.80) | 0.72 (0.25) | 0.86 (0.89) | 0.87 (0.51) |
| **Buginese** | 0.61 (0.03) | 0.26 (0.01) | 0.64 (0.21) | 0.35 (0.01) | 0.69 (0.33) | 0.45 (0.12) |
| **Javanese** | 0.79 (0.71) | 0.52 (0.28) | 0.93 (0.78) | 0.73 (0.21) | 0.84 (0.84) | 0.88 (0.56) |
| **Madurese** | 0.73 (0.16) | 0.42 (0.13) | 0.83 (0.56) | 0.44 (0.06) | 0.81 (0.53) | 0.74 (0.30) |
| Acehnese | 0.78 (0.26) | 0.38 (0.09) | 0.85 (0.65) | 0.55 (0.07) | 0.83 (0.72) | 0.78 (0.43) |
| Toba Batak | 0.67 (0.14) | 0.39 (0.12) | 0.77 (0.48) | 0.39 (0.04) | 0.71 (0.42) | 0.58 (0.16) |
| Minangkabau | 0.83 (0.71) | 0.67 (0.54) | 0.93 (0.83) | 0.70 (0.29) | 0.84 (0.90) | 0.84 (0.73) |
| Ngaju | 0.80 (0.49) | 0.65 (0.48) | 0.90 (0.73) | 0.55 (0.12) | 0.86 (0.75) | 0.81 (0.49) |
| Sundanese | 0.82 (0.57) | 0.44 (0.19) | 0.93 (0.77) | 0.74 (0.15) | 0.87 (0.89) | 0.86 (0.50) |
| English | 0.87 (0.67) | 0.84 (0.82) | 0.91 (0.78) | 0.72 (0.09) | 0.80 (0.87) | 0.28 (0.06) |

Centring lifts grouping for every model, at the translation threshold (`e5-small` 0.64 to 0.86) and as the engine ships (0.65 to 0.79). At the translation threshold the four strongest models are close (0.85 to 0.88). As shipped, the search starts from the data and settles below the translation threshold (`e5-small` 0.27 against 0.32): it links more translations (pair recall 0.87 against 0.84) but also more different sentences (pair precision 0.73 against 0.88), so the ARI is 0.79 rather than 0.86. That is the price of a start that suits answers written in other words (see [the synthetic check](#why-the-engine-does-not-start-from-it)). As shipped, `e5-small`, `bge-m3`, `e5-base` and `labse` land within 0.06 of each other (0.74 to 0.79), with `minilm-l12` far behind (0.41).

The spelling baseline reaches 0.78 as shipped: centred, shared spelling alone groups NusaX translations almost as well, while on the synthetic Wikithon it falls far behind (ARI 0.11 against 0.34 for `e5-small`). That gap is a reminder of how much NusaX translations share.

Grouped with Indonesian alone, the focus languages range from 0.84 (Balinese) to 0.61 (Buginese) for `e5-small`. With raw vectors Buginese and Madurese hardly group at all (0.03 and 0.16): only 8% of the raw Buginese validation sentences reach the raw threshold with their Indonesian translation. `bge-m3` groups Buginese with Indonesian best (0.69, against 0.64 for `labse` and 0.61 for `e5-small`), and `e5-base` groups every focus language with Indonesian clearly worse than `e5-small` does (Buginese 0.35, Madurese 0.44).

### Dictionary

<!-- table: dictionary -->
| Model | Vectors | Retrieval top 1, off | Retrieval top 1, on | Grouping ARI, off | Grouping ARI, on | Grouping ARI, on, recalibrated |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `e5-small` | raw | 0.71 | 0.72 | 0.64 | 0.40 | 0.64 at 0.92 |
| `e5-small` | centred | 0.90 | 0.92 | 0.86 | 0.85 | 0.88 at 0.34 |
| `minilm-l12` | raw | 0.46 | 0.51 | 0.24 | 0.30 | 0.31 at 0.73 |
| `minilm-l12` | centred | 0.55 | 0.61 | 0.50 | 0.55 | 0.55 at 0.47 |
| `labse` | raw | 0.88 | 0.91 | 0.77 | 0.80 | 0.81 at 0.56 |
| `labse` | centred | 0.92 | 0.95 | 0.88 | 0.90 | 0.89 at 0.37 |
| `e5-base` | raw | 0.61 | 0.60 | 0.48 | 0.56 | 0.56 at 0.92 |
| `e5-base` | centred | 0.88 | 0.91 | 0.85 | 0.86 | 0.86 at 0.33 |
| `bge-m3` | raw | 0.89 | 0.92 | 0.76 | 0.81 | 0.82 at 0.68 |
| `bge-m3` | centred | 0.92 | 0.94 | 0.88 | 0.89 | 0.88 at 0.34 |
| `hash` (baseline) | raw | 0.84 | 0.87 | 0.54 | 0.64 | 0.64 at 0.31 |
| `hash` (baseline) | centred | 0.87 | 0.89 | 0.79 | 0.78 | 0.78 at 0.19 |

How much of each language NusaX-Lexicon covers: the share of word tokens that are lexicon headwords, the share that are headwords spelled differently from their Indonesian gloss, and the share of texts with at least one known word (the texts that get a rendering).

<!-- table: coverage -->
| Language | Headwords | Words known | Words known and not Indonesian | Texts rendered |
| --- | ---: | ---: | ---: | ---: |
| **Balinese** | 830 | 0.14 | 0.12 | 0.89 |
| **Banjar** | 708 | 0.21 | 0.17 | 0.94 |
| **Buginese** | 789 | 0.23 | 0.22 | 0.95 |
| **Javanese** | 841 | 0.19 | 0.15 | 0.95 |
| **Madurese** | 1,134 | 0.16 | 0.14 | 0.89 |
| Acehnese | 833 | 0.24 | 0.22 | 0.97 |
| Toba Batak | 1,436 | 0.29 | 0.28 | 0.97 |
| Minangkabau | 622 | 0.17 | 0.15 | 0.92 |
| Ngaju | 727 | 0.21 | 0.17 | 0.97 |
| Sundanese | 883 | 0.20 | 0.19 | 0.94 |

NusaX-Lexicon is small: 708 to 1,134 headwords for each focus language, which cover 14 to 23% of the words in its sentences. Most sentences still get a rendering, as one known word is enough.

With centred vectors the signal lifts retrieval a little for every model (focus top 1: `e5-small` 0.90 to 0.92, `labse` 0.92 to 0.95, `minilm-l12` 0.55 to 0.61). Buginese, the hardest language, gains the most with `e5-small` (+0.036), `labse` (+0.084) and `bge-m3` (+0.054). Grouping barely moves: `e5-small` goes from 0.86 to 0.85 at its translation threshold, and to 0.88 with a translation threshold found with the signal on (0.34). Only the weakest model, `minilm-l12`, gains clearly (0.50 to 0.55).

With raw vectors the signal moves the similarities enough that the old threshold no longer fits: raw `e5-small` falls from 0.64 to 0.40, and gets back to 0.64 only with a new threshold. Raw `e5-base` even retrieves a little worse with the signal (0.61 to 0.60).

### Stress test

Mean over ten repeats; the change is centred minus raw.

<!-- table: stress -->
| Model | Sample | ARI raw | ARI centred | Change | AUC raw | AUC centred | Change |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `e5-small` | control | 0.40 | 0.70 | +0.30 | 0.945 | 0.993 | +0.049 |
| `e5-small` | confounded | 0.33 | 0.72 | +0.39 | 0.939 | 0.988 | +0.049 |
| `minilm-l12` | control | 0.15 | 0.39 | +0.24 | 0.843 | 0.907 | +0.064 |
| `minilm-l12` | confounded | 0.15 | 0.40 | +0.25 | 0.840 | 0.898 | +0.058 |
| `labse` | control | 0.61 | 0.82 | +0.21 | 0.970 | 0.996 | +0.026 |
| `labse` | confounded | 0.57 | 0.81 | +0.24 | 0.957 | 0.993 | +0.036 |
| `e5-base` | control | 0.40 | 0.69 | +0.28 | 0.921 | 0.992 | +0.071 |
| `e5-base` | confounded | 0.37 | 0.70 | +0.32 | 0.927 | 0.990 | +0.064 |
| `bge-m3` | control | 0.67 | 0.80 | +0.13 | 0.974 | 0.995 | +0.021 |
| `bge-m3` | confounded | 0.65 | 0.80 | +0.16 | 0.969 | 0.993 | +0.024 |
| `hash` (baseline) | control | 0.34 | 0.71 | +0.37 | 0.916 | 0.965 | +0.050 |
| `hash` (baseline) | confounded | 0.28 | 0.70 | +0.42 | 0.908 | 0.964 | +0.056 |

Centring held up when language and content went together, for this kind of mismatch. In the confounded sample the centred ARI stays within 0.03 of the control for every model, while the raw ARI drops for every model, by up to 0.08, with more wrong pairs (raw `e5-small` pair precision 0.30 in the control, 0.23 confounded). So centring gains more in the confounded sample than in the control, for every model (`e5-small`: +0.39 against +0.30).

The confound does cost something. From control to confounded the AUC falls by 0.002 to 0.013 for raw and centred vectors alike, with one exception (raw `e5-base`, up by 0.006): the task gets a little harder, and centring neither causes that nor removes it.

Every ARI here is lower than in c. Three quarters of each language's texts have no partner in another language and should stay alone, and a translation threshold found on fully parallel sentences is too loose for that: centred `e5-small` keeps a pair recall of 0.80 or more, but its pair precision falls from 0.88 in c to 0.60 to 0.66 here. As the engine ships, the search starts from the data and settles lower still (centred `e5-small` 0.24 and 0.23): about 81% of the texts end up in groups when only a quarter have a partner, pair precision falls to 0.32 to 0.34 and the ARI to 0.47 to 0.48. Centring still lifts every model in both samples, and the centred scores again stay within 0.03 of the control (all in [`stress.json`](../eval/results/stress.json)). A start that suits answers in other words links too much when most answers stand alone, which is one more reason to learn the start from answers labelled by idea.

### Cost

<!-- table: cost -->
| Model | ONNX file (MB) | 1,000 sentences, 1 thread (s) | 2 threads (s) | Peak memory, 2 threads (MB) | 100 paragraphs, batch 32, peak (MB) | Batch 8, peak (MB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `e5-small` | 118 | 11.0 | 5.8 | 758 | 1,594 | 859 |
| `minilm-l12` | 118 | 10.0 | 5.4 | 928 | 904 | 664 |
| `labse` | 941 | 99.1 | 44.8 | 2,644 | 2,652 | 2,638 |
| `e5-base` | 279 | 32.8 | 18.1 | 984 | 1,955 | 1,045 |
| `bge-m3` | 570 | 108.5 | 55.4 | 1,522 | 2,475 | 1,524 |
| `hash` (baseline) | n/a | 0.1 | 0.1 | 86 | 74 | 74 |

With 2 threads, `e5-small` encodes 1,000 sentences in 5.8 s with a peak of 758 MB. `minilm-l12` is as fast (5.4 s, 928 MB), `e5-base` takes three times as long (18.1 s) and peaks just under 1 GB (984 MB), and `labse` and `bge-m3` take about eight and ten times as long (44.8 s and 55.4 s), with peaks of 2,644 MB and 1,522 MB. A second thread roughly halves the time of every language model (45 to 55% less). The machine was doing other work at the same time, so the times are rough; the order of the models, and which of them fit the budget, are what hold.

Long answers cost far more memory, because memory grows with the number of tokens encoded at once. 100 paragraphs of about 360 tokens push `e5-small` to 1,594 MB in batches of 32, the engine's default, and to 859 MB in batches of 8, which are no slower (7.0 s and 6.1 s). `minilm-l12` looks cheap here only because it reads at most 128 tokens of a text, and `labse` at most 256; `labse` reaches its peak as soon as it has loaded its 16-bit weights.

### Default model

The three conditions of [Choosing the default model](#choosing-the-default-model), for each language model against `e5-small`.

<!-- table: default -->
| Model | Peak memory (MB) | 1,000 sentences, 2 threads (s) | Focus top 1, centred | Synthetic ARI, as shipped | Fits 2 vCPUs | Retrieves better | Synthetic at least as well |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `e5-small` | 758 | 5.8 | 0.90 | 0.34 | default | default | default |
| `minilm-l12` | 928 | 5.4 | 0.55 | 0.15 | yes | no | no |
| `labse` | 2,644 | 44.8 | 0.92 | 0.29 | no | yes | no |
| `e5-base` | 984 | 18.1 | 0.88 | 0.19 | yes | no | no |
| `bge-m3` | 1,522 | 55.4 | 0.92 | 0.23 | no | no | no |

No model meets all three conditions, so `e5-small` stays the default.

- `minilm-l12` and `e5-base` fit the budget, but retrieve worse (focus top 1 0.55 and 0.88, against 0.90; `e5-base` is lower in four of the five focus languages) and group the synthetic Wikithon worse (ARI 0.15 and 0.19, against 0.34).
- `labse` retrieves better in every focus language (0.92), but needs 2,644 MB and 44.8 s, and groups the synthetic Wikithon worse (0.29).
- `bge-m3` has the same focus mean as `labse` (0.92) but is lower in Javanese by two lookups in 800 (0.9925 against 0.9950), needs 1,522 MB and 55.4 s, and groups the synthetic Wikithon worse (0.23).

A bigger model would be worth another look on a server with more memory, if answers labelled by idea showed it grouping better than `e5-small`.

## What this means for Benang Merah

- **Keep centring on.** It lifts retrieval and grouping for every model, and it held up when language and content went together.
- **Keep `e5-small` as the default.** It fits a small server, keeps up where it matters with models that take about eight to ten times as long, and groups the synthetic Wikithon best of all.
- **Keep the registry without a threshold.** The NusaX translation thresholds are a ceiling for grouping by idea, and on the synthetic Wikithon the data-driven start groups answers in other words better. A better start needs answers that speakers have labelled by idea, in the focus languages. With consent, that is the most useful data this project can collect next.
- **Look harder at Buginese and Madurese.** Their sentences are matched least often, so more of their answers may show up as unique voices when they in fact share an idea with others. The community word list already helps Buginese retrieval most (+0.036 for `e5-small`), and a larger one is cheap to try.
- **Encode long answers in smaller batches.** Memory grows with the length of the texts encoded together. For `e5-small`, `--batch-size 8` instead of the default 32 nearly halves the peak for paragraphs (859 MB against 1,594 MB) and is no slower. Encoding one text at a time would also make every vector independent of the texts encoded with it ([#28](https://github.com/raulilma/benang-merah/issues/28)).
- **Keep the dictionary signal off by default.** It lifts retrieval a little but barely changes grouping.

## Limits

- **NusaX is not civic writing.** The sentences are product, food, place and service reviews, short and informal. Wikithon answers are about public questions, often longer, and use other words.
- **Translations are not paraphrases.** Here the same idea in another language is a careful translation of one Indonesian sentence, which keeps names, numbers and many loanwords. Young people who share an idea usually say it in different words, which is harder. The `hash` baseline shows how much the overlap helps.
- **Sentence id is a strict ground truth.** Different sentences that share an idea count as errors, so the grouping scores are a lower bound for grouping by idea.
- **Sasak and Makassarese are not measured**, because NusaX does not have them.
- **NusaX flatters centring.** Every language holds the same sentences. The stress test covers one kind of mismatch, sentiment, with 48 texts per language; a stronger one, such as each language answering a different question, or a language with only a handful of answers, could behave differently. The engine does not centre at all below 20 responses.
- **The validation split is small.** Thresholds come from 100 sentences in six languages; the grouping scores on the test samples show how well they carry over.
- **Cost was measured on one shared laptop**, not on the small server the engine is meant for. Memory on Linux is measured differently from macOS, and an x86 server runs different ONNX Runtime kernels; the engine README reports the engine's own [runs on x86](../engine/README.md#on-x86).
- **The synthetic Wikithon is a smoke check.** Its 72 answers were written for this repository. They show that the translation threshold is too strict a start for answers in different words, but their scores say nothing about how well the engine groups real Wikithons, and they can shift on another CPU ([#24](https://github.com/raulilma/benang-merah/issues/24)).
- **There is no threshold calibrated for ideas.** The translation thresholds are a ceiling; the engine starts from the data until answers labelled by idea exist.

## Reproduce

You need [uv](https://docs.astral.sh/uv/) and about 1.5 GB of free disk for the largest model. From the repository root:

```sh
cd eval
uv sync
uv run benang-merah-eval all
uv run benang-merah-eval report --write
```

This downloads each registry model in turn, writes every file in `eval/results/`, deletes every model except the engine's default after its run, and refreshes the tables in this document. The synthetic check runs the engine on each model itself, so rerunning `synthetic` alone downloads a model that is no longer in the cache. Times and memory will differ on another machine. Everything else is deterministic for a given model file on a given CPU; on another CPU, results near a threshold can shift ([#24](https://github.com/raulilma/benang-merah/issues/24)). [`eval/README.md`](../eval/README.md) describes the steps and the files.

## References

- Genta Indra Winata, Alham Fikri Aji, Samuel Cahyawijaya, Rahmad Mahendra, Fajri Koto, Ade Romadhony, Kemal Kurniawan, David Moeljadi, Radityo Eko Prasojo, Pascale Fung, Timothy Baldwin, Jey Han Lau, Rico Sennrich and Sebastian Ruder. 2023. [NusaX: Multilingual Parallel Sentiment Dataset for 10 Indonesian Local Languages](https://aclanthology.org/2023.eacl-main.57/). In *Proceedings of the 17th Conference of the European Chapter of the Association for Computational Linguistics*, pages 815 to 834.
- Jindřich Libovický, Rudolf Rosa and Alexander Fraser. 2020. On the Language Neutrality of Pre-trained Multilingual Representations. In *Findings of the Association for Computational Linguistics: EMNLP 2020*, pages 1663 to 1674. [doi:10.18653/v1/2020.findings-emnlp.150](https://doi.org/10.18653/v1/2020.findings-emnlp.150).

## Licence

This document is licensed under [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt). It reports results on NusaX, which is shared under CC BY-SA 4.0 by Winata et al. (2023), as is every file in `eval/results/` that quotes or is derived from it.
