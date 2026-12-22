# Evaluation: does the same idea land in the same group?

Ringkasan dalam bahasa Indonesia: [evaluation.id.md](evaluation.id.md)

Benang Merah suggests groups among the policy proposals written for a Wikithon, so that the same idea written in Balinese, Banjar, Buginese, Javanese, Madurese and Indonesian can be read together. This document reports how well the engine does that on a CPU, how its grouping threshold is set, how its way of grouping compares with HDBSCAN and k-means, how its grouping rule was chosen, whether a second model that reads two proposals together groups them better, how often the closest proposals it records in other languages hold the same sentence, whether a community word list helps, and what it costs, and, on LoraxBench, how it handles Sasak and text written in traditional scripts. Every number comes from the code in [`eval/`](../eval/) and the JSON files in [`eval/results/`](../eval/results/), and one command reproduces them (see [Reproduce](#reproduce)).

## In short

- **When the same idea is written in different words, the engine links few of the proposals that share it, and its links are mostly right, so curators do most of the grouping.** On the synthetic Wikithon, the only set here whose proposals share ideas in their own words, most of the pairs the engine puts in one group do share an idea (pair precision 0.86), but it groups only a tenth of all such pairs (pair recall 0.10), and 34 proposals stay on their own. Even `e5-large-instruct`, the model that groups this set best, links fewer than a third of those pairs (pair recall 0.29). A second model that reads the closest pairs together gets about as far (0.27, at a pair precision of 0.94), but takes 1.1 GB of memory and 44 minutes for 1,000 proposals, so the engine does not use one ([a second look](#a-second-look-at-the-closest-proposals)). The set was written for this repository, so this is a smoke check; how well the engine groups real Wikithons is a question for proposals that speakers have labelled by idea ([choosing the grouping rule](#choosing-the-grouping-rule)).
- **Translations of one sentence do land in the same group, once the vectors are centred by language.** With `e5-small`, the engine's default, the right translation comes first for 89% of the sentences in the five focus languages (top 1, both directions averaged). Grouping the six focus languages together reaches an adjusted Rand index (ARI) of 0.87 as the engine ships, about as much as at its translation threshold (0.86). Buginese (top 1 0.73) and Madurese (0.84) lag behind Balinese, Banjar and Javanese (0.94 to 0.99) ([retrieval](#retrieval), [grouping](#grouping)).
- **For Balinese, translations are matched, though on NusaX no better than by spelling alone, and its registers are untested.** With `e5-small`, the right translation comes first for 0.939 of Balinese sentences on NusaX and 0.994 on LoraxBench. On NusaX the spelling baseline finds 0.944, and the two intervals overlap ([retrieval](#retrieval), [compared with NusaX](#compared-with-nusax)). Balinese has [registers](https://en.wikipedia.org/wiki/Balinese_language#Registers), but NusaX and LoraxBench hold one Balinese set each, so, unlike Javanese Krama and Ngoko, they are untested. Three larger models match Balinese better: on NusaX `labse`, `bge-m3` and `e5-large` find 0.975 to 0.979, their intervals wholly above `e5-small`'s, but each peaks above the 1 GB that the [smallest server](compatibility.md#the-smallest-server-for-the-engine) leaves for the engine (`e5-large` 1,015 MB, `bge-m3` 1,489 MB, `labse` 2,639 MB; [cost](#cost)).
- **Sasak lands next to its Indonesian translation, but so does spelling.** On 250 translated Wikipedia and news sentences from [LoraxBench](#loraxbench-sasak-and-four-languages-again), `e5-small` puts the right Indonesian sentence first for 0.988 of Sasak sentences (95% interval 0.974 to 0.998), and for 0.980 to 1.000 of Balinese, Buginese, Banjar and Javanese ones, in Krama and in Ngoko. The spelling baseline finds 0.960 to 1.000 in the same languages, so these long sentences full of names are easy to match, and say little about proposals in different words. The sentences LoraxBench labels Makassarese are mostly Buginese, so Makassarese is still not measured.
- **It runs on an ordinary CPU.** `e5-small` encodes 1,000 sentences in 7.3 s with 2 threads and a peak of 638 MB, on an Apple M3 Pro with native arm64 Python; the engine's own runs on x86 server CPUs are in the [engine README](../engine/README.md#on-x86). Encoding one text at a time keeps long proposals cheap: 100 paragraphs peak at 681 MB, against 1,613 MB in batches of 32 ([cost](#cost)).
- **Read it with its limits.** NusaX holds translated reviews, not civic proposals written in different words; Sasak is measured only on translated sentences that even spelling matches, and Makassarese not at all; the synthetic Wikithon was written for this repository and is only a smoke check; and cost was measured on a shared laptop, and for the eight models added in [#147](https://github.com/raulilma/benang-merah/issues/147) and [#302](https://github.com/raulilma/benang-merah/issues/302) on GitHub's runner, not on a server ([limits](#limits)).

The other findings, in the same short form, are under [More findings, in short](#more-findings-in-short).

## What was measured

### Data

The evaluation uses **NusaX** (Winata et al., 2023): 1,000 Indonesian sentences from SmSA, a sentiment dataset of comments and reviews from Twitter, Zomato, TripAdvisor and similar sites, each translated by native speakers into ten local languages and English. The same sentence id in every language is the same sentence, so a model that understands meaning should put the translations of one sentence together and keep different sentences apart.

| Part | Used for |
|---|---|
| Validation split, 100 sentences in 12 languages | Finding each model's translation threshold and floors, the share of pairs that reach the floor for the [chance check](#the-candidates), one HDBSCAN setting for the [grouping methods](#grouping-methods), and the file check and the scale of the [second look](#a-second-look-at-the-closest-proposals); nothing else |
| Test split, 400 sentences in 12 languages | Every reported score |
| NusaX-Lexicon, 10 local languages | The dictionary ablation |
| NusaX-Senti labels of the test sentences | The stress test for centring |

The files are copied unchanged, with their licence (CC BY-SA 4.0) and checksums, in [`eval/data/nusax/`](../eval/data/nusax/README.md); the evaluation refuses a file whose checksum does not match.

The **focus languages** are the ones the question names: Balinese (`ban`), Banjar (`bjn`), Buginese (`bug`), Javanese (`jv`) and Madurese (`mad`), each with Indonesian (`id`). The other NusaX languages (Acehnese, Toba Batak, Minangkabau, Ngaju, Sundanese and English) are reported too. Sasak and Makassarese, which matter for Wikithons in Lombok and South Sulawesi, are not in NusaX. Sasak is measured on [LoraxBench](#loraxbench-sasak-and-four-languages-again) instead; Makassarese is not measured yet, because the LoraxBench sentences labelled Makassarese are mostly Buginese.

### Models

Every model in the engine's registry is evaluated exactly as the engine loads it: the same ONNX file, revision, tokenizer, prefix, pooling and truncation, with each text encoded on its own, as the engine encodes it since [#28](https://github.com/raulilma/benang-merah/issues/28). The registry uses the smallest ONNX export whose output still matches the upstream model (cosine 0.98 or more on every test sentence of the engine): 8-bit weights for most models; 16-bit weights for `labse`, `arctic-l-v2`, `qwen3-600m`, `gte-base` and `arctic-m-v2`, whose 8-bit exports fall short; and 32-bit weights for `e5-large-instruct`, whose authors publish no smaller ONNX file, and for `granite-97m`, whose 8-bit exports fall short and whose 16-bit conversion does not load.

<!-- table: models -->
| Model | Weights | Licence | Download (MB) | Dimensions | Max tokens |
| --- | --- | --- | ---: | ---: | ---: |
| `e5-small` | `model_quantized.onnx` | MIT | 135 | 384 | 512 |
| `minilm-l12` | `model_uint8.onnx` | Apache-2.0 | 135 | 384 | 128 |
| `labse` | `model_fp16.onnx` | Apache-2.0 | 957 | 768 | 256 |
| `e5-base` | `model_quantized.onnx` | MIT | 296 | 768 | 512 |
| `bge-m3` | `model_quantized.onnx` | MIT | 587 | 1024 | 512 |
| `e5-large` | `model_qint8_avx512_vnni.onnx` | MIT | 579 | 1024 | 512 |
| `e5-large-instruct` | `model.onnx` and `model.onnx_data` | MIT | 2,253 | 1024 | 512 |
| `arctic-l-v2` | `model_fp16.onnx` | Apache-2.0 | 1,151 | 1024 | 512 |
| `qwen3-600m` | `model_fp16.onnx` and `model_fp16.onnx_data` | Apache-2.0 | 1,212 | 1024 | 512 |
| `gte-base` | `model_fp16.onnx` | Apache-2.0 | 645 | 768 | 512 |
| `arctic-m-v2` | `model_fp16.onnx` | Apache-2.0 | 630 | 768 | 512 |
| `granite-97m` | `model.onnx` | Apache-2.0 | 415 | 384 | 512 |
| `mpnet-base` | `model_qint8_avx512_vnni.onnx` | Apache-2.0 | 288 | 768 | 128 |
| `hash` (baseline) | none | Apache-2.0 | 0 | 512 | 512 |

`hash` is not a language model. It hashes words and character n-grams, so it sees spelling and not meaning. It is here as a baseline: NusaX translations share many names, numbers and loanwords with Indonesian, and `hash` shows how much of each score that surface overlap alone can earn. It is never recommended.

[#147](https://github.com/raulilma/benang-merah/issues/147) added four larger models: `e5-large` and `e5-large-instruct` (MIT), and `arctic-l-v2`, Snowflake's Arctic Embed L 2.0, and `qwen3-600m`, Qwen3 Embedding 0.6B (both Apache 2.0). Their ONNX files come from their authors, and Qwen3's from `onnx-community`, each pinned with its SHA-256 ([engine README](../engine/README.md#embedding-models)). `e5-large-instruct` and `qwen3-600m` read each text after one task instruction, fixed in the issue before the first run and never changed: *Given a proposal that a young person wrote for their region, find other proposals that put forward the same idea*. They were not downloaded on the laptop that measured the first models, so every step ran for them on GitHub's runner, in the [eval workflow](../.github/workflows/eval.yml), and each result records the CPU it ran on. Their floors come from those runs, by the same rule as for every other model.

[#302](https://github.com/raulilma/benang-merah/issues/302) added four smaller models, all under Apache 2.0: `gte-base`, Alibaba's GTE multilingual base; `arctic-m-v2`, Snowflake's Arctic Embed M 2.0; `granite-97m`, IBM's Granite Embedding 97M multilingual R2; and `mpnet-base`, the paraphrase multilingual MPNet base v2 of sentence-transformers. Their ONNX files come from their authors, and GTE's, whose authors publish none, from `onnx-community`. None of them reads a prefix or an instruction: their cards put none before the text, or, for Arctic Embed M as for L, only before search queries, and a proposal compared with another is not one. A fifth candidate, EmbeddingGemma 2, was left out, because each of its ONNX exports asks for audio, image and video inputs that the engine does not give. The candidates, their prefixes, the order in which their files were tried, the method and how the results would be read were fixed in the issue before the first run. Every step ran for them on GitHub's runner too, with floors from their own runs.

### Raw and centred vectors

Multilingual models place texts of one language near each other, whatever they say. Left alone, proposals then tend to group by language rather than by idea. The engine therefore centres its vectors by language before it groups them: it subtracts each language's mean vector, shrunk towards the mean of all texts as if five average texts were added to each language, and normalises again (Libovický, Rosa and Fraser, 2020). The means are taken over the texts being grouped, as the engine takes them over one Wikithon.

Every result below is given twice, for **raw** vectors and for **centred** ones, which is what the engine ships.

### a. Retrieval

For every test sentence in a language, the 400 Indonesian test sentences are ranked by cosine similarity. Top 1 is the share of sentences whose own translation comes first, top 5 the share where it is among the first five. The same is done from Indonesian to the language, and the two directions are averaged. "Focus" is the mean over the five focus languages, "all local" the mean over the ten local languages.

Each score by language has a **95% interval**, drawn as for [LoraxBench](#method): a percentile bootstrap over the 400 sentences, with 10,000 resamples drawn once with the fixed seed and shared by every language, direction and model, raw and centred; the candidates stay fixed. A sentence missed in one direction costs 0.0025 there, and 0.00125 in the mean of both. `e5-small` and the `hash` baseline were measured on the Mac, and every other model on GitHub's runner, in the [eval workflow](../.github/workflows/eval.yml), where their grouping and LoraxBench numbers come from too ([#91](https://github.com/raulilma/benang-merah/issues/91), [#147](https://github.com/raulilma/benang-merah/issues/147), [#302](https://github.com/raulilma/benang-merah/issues/302)). The 8-bit files of `minilm-l12`, `e5-base` and `bge-m3` round a little differently there, so their top 1 in a language is up to 0.016 away from what the Mac measured ([earlier results](https://github.com/raulilma/benang-merah/blob/89c77d75a9b0281a7d109088b449b8f276544ac5/eval/results/retrieval.json)); `labse`'s 16-bit file gave the same top 1 in every language. The four models of #147 and the four of #302 ran on the runner only.

### b. Translation threshold

The engine groups by average linkage: two groups merge while the mean similarity between their members is at least the threshold, so the threshold decides how alike two proposals must be to share a group.

On the validation split only, each of the 600 texts of the focus languages is made a response of its own, and the engine groups them at every threshold from 0.00 to 0.99 in steps of 0.01. Each grouping is scored by the adjusted Rand index (ARI) against the sentence ids. The threshold with the best ARI, and on a tie the stricter one, is the model's **translation threshold**: the similarity that best puts the translations of one sentence together and keeps other sentences apart. The validation split is never used for a reported score, so no threshold is tuned on the sentences it is judged on.

A translation keeps the content of its sentence. Proposals that share an idea usually say it in other words, and are less alike than translations, so for grouping by idea the translation threshold is a ceiling rather than a place to start. The engine's registry holds no threshold, and the engine starts its search from the data instead ([why](#why-the-engine-does-not-start-from-it)).

The same step records how the similarities of three kinds of pairs are spread: parallel pairs (one sentence in two languages), other pairs across languages, and other pairs within one language. The area under the ROC curve (AUC) for parallel pairs against other pairs within one language says how well a model's similarity separates the same idea in another language from a different idea in the same language, whatever the threshold.

### c. Grouping

The 400 test sentences are split into five disjoint samples of 80. In each sample every text is a response of its own, so the engine has to link languages on meaning alone, and it groups them with its own code (`response_vectors` and `group` from `benang_merah.grouping`), in two ways:

- **fixed**: at the translation threshold from b for that kind of vector, the best a fixed threshold can do here;
- **auto**: the engine as it ships. It tries the multiples of 0.01 within 0.05 of a prior and keeps the middle of the range of thresholds that give the same groups as the prior, unless another range has a higher silhouette, by more than 0.005 for a stricter range or 0.02 for a looser one ([the rule](../engine/README.md#groups-and-the-threshold)). With no threshold in the registry, the prior is the similarity that only 5% of the pairs in the sample reach. It never goes below the model's floor ([#109](https://github.com/raulilma/benang-merah/issues/109)), which every model in the registry has since [#118](https://github.com/raulilma/benang-merah/issues/118).

Scores are the ARI and the normalised mutual information (NMI) against the sentence ids, the **pair recall** (of the pairs that are one sentence in two languages, the share put in one group) and the **pair precision** (of the pairs put in one group, the share that are one sentence), averaged over the five samples. The same is done for each language alone with Indonesian.

Sentence id is a strict ground truth. Two different reviews can share an idea ("the food was good"), and a group that joins them counts as an error here, so the true quality of a grouping by idea is somewhat higher than these scores.

### d. Dictionary ablation

The engine can use a community word list as an extra signal: a local language proposal with no Indonesian version from its author also contributes its word by word rendering into Indonesian, as one more text of the proposal, centred as a language of its own. NusaX-Lexicon is loaded into the engine's own dictionary for this test. Retrieval and grouping (focus languages, fixed threshold) are compared with the signal off and on. Grouping with the signal on is scored at the translation threshold found without it (what happens when a curator switches it on), and at one found with it in the same way as in b. `e5-small`, `labse` and the baseline ran it on the Mac, and the other models on GitHub's runner, in the job that measured their retrieval.

### Stress test for centring

NusaX flatters centring. Every language holds the same sentences, so a language's mean vector carries language and nothing else. In a real Wikithon the people who write in one language may also write about different things, and then part of what centring removes is content.

Each of ten repeats draws two samples of the focus languages from the test split, with 48 texts per language: 12 sentences that every language has (4 positive, 4 neutral and 4 negative, by the NusaX sentiment labels), which are the only true groups across languages, and 36 sentences per language that no other language has.

- In the **control** sample each language's own 36 sentences are 18 positive and 18 negative ones.
- In the **confounded** sample three languages, chosen at random, get 36 positive sentences and the other three 36 negative ones, so each language's mean carries sentiment as well as language.

Both samples hold the same number of positive and negative sentences overall. Raw and centred vectors are grouped at their translation thresholds, and in auto mode as the engine ships, and scored as in c, and the AUC of parallel pairs against all other pairs is given as well, as it needs no threshold.

### Synthetic Wikithon smoke check

NusaX has translations, not proposals that share an idea in different words. The only such proposals in this repository are the synthetic Wikithon in [`data/synthetic/`](../data/synthetic/README.md): 72 proposals on one question, invented for this repository, of which 63 carry one of 14 intended ideas and 9 are deliberate noise (empty, placeholder, duplicate, too short, a field that does not match). The engine's whole pipeline groups them twice, with its default options: as it ships, with the threshold search starting from the data, and as it would if the registry held the model's translation threshold. Each grouping is scored against the intended ideas of the 63 proposals that are not noise, with a proposal left on its own counted as a group of one: ARI, pair recall (of the pairs with one idea, the share put in one group) and pair precision.

The check runs the engine on the model itself, as a wiki would. It was measured on the Mac described under cost for `e5-small` and the baseline, and on GitHub's Linux runner, with each model's floors, for the others ([#118](https://github.com/raulilma/benang-merah/issues/118), [#147](https://github.com/raulilma/benang-merah/issues/147), [#302](https://github.com/raulilma/benang-merah/issues/302)); on another CPU a few proposals near the threshold can land differently with an 8-bit file such as `e5-small`'s ([Results on other CPUs](../engine/README.md#results-on-other-cpus)), while its full precision file gave the same groups on every CPU measured ([the same groups on every CPU](#the-same-groups-on-every-cpu)). The set is small and was written for this repository, so this is a smoke check, not a benchmark.

### Closest proposals in other languages

For each proposal it compared, the engine records up to three proposals whose original language is another one, closest first, each at least as similar as the model's floor, on the centred vectors it groups on ([#61](https://github.com/raulilma/benang-merah/issues/61)). A juror who does not read a proposal's language can then read it next to proposals in a language they do read. Two things were checked: where the floor comes from, and how often the neighbours hold the same sentence.

**The floor.** Below it, two texts are no closer than different sentences often are, so the engine records nothing rather than a neighbour that misleads. One rule sets it for every model: the 99th percentile of the similarity of different sentences in different languages, on the validation split, focus languages, centred, as b measures it, rounded to 0.01. Only one pair in a hundred of different sentences reaches it. A lower percentile would leave fewer proposals without a neighbour, at the cost of more neighbours that say something else, which is the worse mistake for a reader who cannot check the original. A test checks each model's floor in the registry against [`threshold.json`](../eval/results/threshold.json). The floor is measured on centred vectors, so a result that is not centred records no neighbours.

**The measurement.** On the test split every text is a proposal of its own, the vectors are centred over the texts of each run, as the engine centres one Wikithon, and the engine's own function picks the neighbours (`closest_in_other_languages` in `benang_merah.neighbours`):

- each language with Indonesian, the 400 sentences in both: how often a sentence's translation is among its neighbours, how often it comes first, and how often no neighbour is recorded at all; then, with the translation taken out of the candidates, as for a proposal whose idea nobody wrote in the other language, how often nothing is recorded. Both directions together;
- the focus languages with Indonesian, then all twelve, at once: how often a translation is among the neighbours, and what share of the recorded neighbours are translations;
- the synthetic Wikithon, through the engine's whole pipeline, against the intended ideas of the 63 proposals that are not noise.

Only `e5-small` was measured. Sentence id is a strict truth here too: a neighbour that is another sentence can still say something alike.

### e. Cost

Cost was measured on an **Apple M3 Pro** (12 logical CPUs, 18 GiB of memory, macOS) with **native arm64 Python 3.12** and ONNX Runtime 1.32. It was not measured on a droplet or under emulation, and the machine was running other work at the same time (the load average before and after each measurement is in [`cost.json`](../eval/results/cost.json)), so the times are indicative of the relative cost of the models more than of a production server.

Each measurement runs in a fresh process, so one cannot warm up the next: load the model, encode 32 texts to warm up, then encode 1,000 test sentences sampled across all languages one at a time, as the engine ships, three times, with 1 and then 2 threads. The median time is reported. Peak memory is the larger of the peak resident set size and, on macOS, the peak physical footprint of the process, for the whole run including loading. The same is done once for 100 paragraphs of eight sentences, with 2 threads, one at a time and in batches of 32 (the engine's default before [#28](https://github.com/raulilma/benang-merah/issues/28)), because a long proposal costs far more memory than a short one, and a batch of long proposals more still.

The four models of [#147](https://github.com/raulilma/benang-merah/issues/147) and the four of [#302](https://github.com/raulilma/benang-merah/issues/302) were not downloaded on that laptop, so their cost was measured on GitHub's Linux runner (4 vCPUs, 16 GiB of memory), in the eval workflow. Each of those jobs measured `e5-small` again, on the same CPU, right after the model, so that each can be compared with the default on one machine. Their times are not comparable with the Mac's: there `e5-small` encoded 1,000 sentences with 2 threads in 2.7 to 5.7 s, against 7.3 s on the Mac. On Linux the peak memory is the peak resident set size.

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
| `e5-small` | 0.71 | 0.89 | 0.81 | 0.95 | 0.72 | 0.90 |
| `minilm-l12` | 0.46 | 0.55 | 0.60 | 0.69 | 0.46 | 0.55 |
| `labse` | 0.88 | 0.92 | 0.93 | 0.96 | 0.89 | 0.93 |
| `e5-base` | 0.61 | 0.88 | 0.75 | 0.94 | 0.62 | 0.88 |
| `bge-m3` | 0.89 | 0.92 | 0.94 | 0.96 | 0.90 | 0.92 |
| `e5-large` | 0.70 | 0.92 | 0.81 | 0.96 | 0.71 | 0.92 |
| `e5-large-instruct` | 0.88 | 0.92 | 0.93 | 0.96 | 0.89 | 0.92 |
| `arctic-l-v2` | 0.77 | 0.87 | 0.86 | 0.93 | 0.77 | 0.87 |
| `qwen3-600m` | 0.82 | 0.86 | 0.90 | 0.92 | 0.83 | 0.86 |
| `gte-base` | 0.87 | 0.88 | 0.93 | 0.94 | 0.88 | 0.89 |
| `arctic-m-v2` | 0.77 | 0.86 | 0.86 | 0.93 | 0.77 | 0.87 |
| `granite-97m` | 0.65 | 0.71 | 0.76 | 0.81 | 0.65 | 0.72 |
| `mpnet-base` | 0.48 | 0.60 | 0.62 | 0.72 | 0.48 | 0.60 |
| `hash` (baseline) | 0.84 | 0.87 | 0.91 | 0.92 | 0.84 | 0.87 |

Top 1 per language, both directions averaged, centred with raw in brackets. Focus languages are in bold.

<!-- table: retrieval_by_language -->
| Language | `e5-small` | `minilm-l12` | `labse` | `e5-base` | `bge-m3` | `e5-large` | `e5-large-instruct` | `arctic-l-v2` | `qwen3-600m` | `gte-base` | `arctic-m-v2` | `granite-97m` | `mpnet-base` | `hash` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Balinese** | 0.94 (0.79) | 0.62 (0.54) | 0.98 (0.96) | 0.93 (0.65) | 0.97 (0.96) | 0.97 (0.77) | 0.96 (0.96) | 0.93 (0.84) | 0.92 (0.91) | 0.95 (0.94) | 0.92 (0.88) | 0.78 (0.70) | 0.68 (0.57) | 0.94 (0.93) |
| **Banjar** | 0.96 (0.88) | 0.77 (0.69) | 0.99 (0.97) | 0.96 (0.74) | 0.99 (0.98) | 0.99 (0.85) | 0.98 (0.98) | 0.97 (0.92) | 0.96 (0.95) | 0.98 (0.97) | 0.95 (0.90) | 0.88 (0.82) | 0.80 (0.70) | 0.99 (0.97) |
| **Buginese** | 0.73 (0.41) | 0.31 (0.21) | 0.74 (0.63) | 0.73 (0.33) | 0.75 (0.69) | 0.81 (0.47) | 0.79 (0.69) | 0.66 (0.52) | 0.64 (0.58) | 0.70 (0.67) | 0.66 (0.50) | 0.45 (0.39) | 0.30 (0.18) | 0.59 (0.54) |
| **Javanese** | 0.99 (0.88) | 0.59 (0.48) | 1.00 (1.00) | 0.99 (0.79) | 0.99 (0.99) | 1.00 (0.86) | 0.99 (0.99) | 0.97 (0.94) | 0.96 (0.94) | 0.98 (0.98) | 0.93 (0.86) | 0.82 (0.78) | 0.75 (0.63) | 0.95 (0.93) |
| **Madurese** | 0.84 (0.59) | 0.47 (0.35) | 0.89 (0.82) | 0.78 (0.55) | 0.88 (0.82) | 0.84 (0.55) | 0.87 (0.78) | 0.81 (0.62) | 0.82 (0.74) | 0.81 (0.79) | 0.84 (0.70) | 0.61 (0.54) | 0.46 (0.33) | 0.86 (0.81) |
| Acehnese | 0.90 (0.63) | 0.43 (0.32) | 0.91 (0.85) | 0.90 (0.58) | 0.93 (0.91) | 0.94 (0.69) | 0.94 (0.93) | 0.84 (0.72) | 0.83 (0.80) | 0.90 (0.87) | 0.85 (0.74) | 0.65 (0.56) | 0.50 (0.33) | 0.85 (0.80) |
| Toba Batak | 0.78 (0.54) | 0.38 (0.30) | 0.82 (0.74) | 0.73 (0.46) | 0.81 (0.77) | 0.80 (0.54) | 0.79 (0.69) | 0.76 (0.62) | 0.73 (0.68) | 0.74 (0.70) | 0.73 (0.58) | 0.57 (0.48) | 0.41 (0.30) | 0.70 (0.65) |
| Minangkabau | 0.98 (0.91) | 0.74 (0.66) | 0.99 (0.98) | 0.93 (0.74) | 0.99 (0.99) | 0.97 (0.84) | 0.99 (0.99) | 0.97 (0.91) | 0.96 (0.96) | 0.99 (0.98) | 0.98 (0.95) | 0.88 (0.82) | 0.80 (0.72) | 0.99 (0.98) |
| Ngaju | 0.89 (0.71) | 0.64 (0.57) | 0.94 (0.90) | 0.86 (0.62) | 0.93 (0.90) | 0.91 (0.70) | 0.91 (0.89) | 0.88 (0.79) | 0.89 (0.87) | 0.91 (0.89) | 0.86 (0.77) | 0.75 (0.67) | 0.66 (0.54) | 0.88 (0.84) |
| Sundanese | 0.98 (0.83) | 0.53 (0.44) | 1.00 (1.00) | 0.97 (0.69) | 0.99 (0.98) | 0.99 (0.81) | 0.99 (0.99) | 0.93 (0.85) | 0.91 (0.90) | 0.97 (0.96) | 0.92 (0.86) | 0.78 (0.73) | 0.65 (0.53) | 0.94 (0.91) |
| English | 0.97 (0.95) | 0.94 (0.93) | 0.99 (0.99) | 0.98 (0.85) | 0.99 (0.99) | 0.98 (0.95) | 0.99 (0.96) | 0.99 (0.98) | 0.98 (0.98) | 0.98 (0.98) | 0.86 (0.74) | 0.89 (0.88) | 0.96 (0.95) | 0.36 (0.31) |

Centring lifts retrieval for every model in every language, even though every candidate is an Indonesian sentence. The only exceptions are languages where a model scores the same either way: Javanese and Sundanese (1.00) and English (0.99) for `labse`, English for `bge-m3` (0.99), and Banjar (0.98) and Javanese (0.99) for `e5-large-instruct`. It matters most for the E5 models without an instruction: with raw vectors `e5-small` puts the right translation first for 71% of the focus language sentences, `e5-base` for 61% and `e5-large` for 70%, all fewer than the spelling baseline (84%); centred, they reach 89%, 88% and 92%.

Buginese and Toba Batak are the hardest languages for every language model (centred top 1 at most 0.81 and 0.82), and among the focus languages Madurese comes next. Javanese and Sundanese are close to solved (0.96 or more for every language model but `minilm-l12`, `arctic-l-v2`, `qwen3-600m`, `arctic-m-v2`, `granite-97m` and `mpnet-base`). `e5-large`, `labse`, `e5-large-instruct` and `bge-m3` retrieve best (focus mean 0.92), and `e5-large` puts the most Buginese translations first (0.81, against 0.73 for `e5-small`). `e5-base`, though larger than `e5-small`, retrieves a little worse (0.88 against 0.89), and so do `arctic-l-v2` and `qwen3-600m` from [#147](https://github.com/raulilma/benang-merah/issues/147) (0.87 and 0.86); `qwen3-600m` even falls below the spelling baseline (0.87). Of the smaller models of [#302](https://github.com/raulilma/benang-merah/issues/302), `gte-base` comes closest to `e5-small` (0.88), and `arctic-m-v2` (0.86) falls below the spelling baseline too; `granite-97m` and `mpnet-base` retrieve far worse (0.71 and 0.60), and only `minilm-l12` worse still (0.55). The spelling baseline is strong wherever the spelling is close to Indonesian (Banjar and Minangkabau, 0.99) and weak on English (0.36), which shows how much of NusaX can be matched on shared words alone.

Centred top 1 per language, both directions averaged, with the 95% interval in brackets ([a. Retrieval](#a-retrieval)). Focus languages are in bold.

<!-- table: retrieval_intervals -->
| Language | `e5-small` | `minilm-l12` | `labse` | `e5-base` | `bge-m3` | `e5-large` | `e5-large-instruct` | `arctic-l-v2` | `qwen3-600m` | `gte-base` | `arctic-m-v2` | `granite-97m` | `mpnet-base` | `hash` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Balinese** | 0.939 (0.916 to 0.959) | 0.618 (0.573 to 0.661) | 0.979 (0.966 to 0.990) | 0.934 (0.912 to 0.954) | 0.975 (0.961 to 0.988) | 0.975 (0.961 to 0.986) | 0.964 (0.948 to 0.979) | 0.929 (0.906 to 0.950) | 0.917 (0.892 to 0.941) | 0.946 (0.925 to 0.965) | 0.919 (0.892 to 0.943) | 0.775 (0.736 to 0.812) | 0.680 (0.637 to 0.721) | 0.944 (0.922 to 0.964) |
| **Banjar** | 0.965 (0.949 to 0.980) | 0.769 (0.731 to 0.804) | 0.989 (0.978 to 0.998) | 0.958 (0.940 to 0.974) | 0.990 (0.981 to 0.998) | 0.989 (0.979 to 0.996) | 0.984 (0.973 to 0.994) | 0.966 (0.951 to 0.980) | 0.960 (0.943 to 0.975) | 0.978 (0.964 to 0.989) | 0.954 (0.935 to 0.971) | 0.879 (0.849 to 0.907) | 0.801 (0.766 to 0.834) | 0.988 (0.976 to 0.996) |
| **Buginese** | 0.734 (0.694 to 0.772) | 0.310 (0.268 to 0.354) | 0.745 (0.705 to 0.785) | 0.728 (0.686 to 0.767) | 0.754 (0.715 to 0.791) | 0.811 (0.776 to 0.846) | 0.790 (0.754 to 0.825) | 0.660 (0.616 to 0.703) | 0.637 (0.594 to 0.680) | 0.701 (0.660 to 0.743) | 0.657 (0.614 to 0.700) | 0.446 (0.401 to 0.492) | 0.304 (0.261 to 0.346) | 0.590 (0.544 to 0.636) |
| **Javanese** | 0.995 (0.990 to 0.999) | 0.595 (0.550 to 0.640) | 1.000 (1.000 to 1.000) | 0.993 (0.985 to 0.999) | 0.994 (0.985 to 1.000) | 0.996 (0.991 to 1.000) | 0.994 (0.986 to 0.999) | 0.970 (0.955 to 0.984) | 0.958 (0.939 to 0.974) | 0.979 (0.965 to 0.990) | 0.930 (0.906 to 0.951) | 0.820 (0.785 to 0.853) | 0.746 (0.708 to 0.784) | 0.948 (0.926 to 0.966) |
| **Madurese** | 0.840 (0.807 to 0.871) | 0.466 (0.420 to 0.511) | 0.894 (0.865 to 0.920) | 0.782 (0.746 to 0.818) | 0.879 (0.850 to 0.906) | 0.845 (0.814 to 0.876) | 0.870 (0.841 to 0.897) | 0.812 (0.777 to 0.848) | 0.818 (0.782 to 0.851) | 0.814 (0.777 to 0.849) | 0.845 (0.810 to 0.876) | 0.610 (0.565 to 0.655) | 0.459 (0.412 to 0.504) | 0.863 (0.830 to 0.894) |
| Acehnese | 0.897 (0.870 to 0.924) | 0.431 (0.388 to 0.476) | 0.906 (0.879 to 0.932) | 0.904 (0.877 to 0.929) | 0.925 (0.901 to 0.946) | 0.938 (0.915 to 0.958) | 0.938 (0.916 to 0.958) | 0.841 (0.809 to 0.873) | 0.831 (0.797 to 0.865) | 0.895 (0.866 to 0.922) | 0.855 (0.823 to 0.886) | 0.652 (0.609 to 0.696) | 0.500 (0.456 to 0.545) | 0.846 (0.812 to 0.879) |
| Toba Batak | 0.784 (0.746 to 0.820) | 0.380 (0.336 to 0.425) | 0.821 (0.785 to 0.856) | 0.734 (0.694 to 0.774) | 0.811 (0.774 to 0.846) | 0.799 (0.762 to 0.833) | 0.794 (0.757 to 0.829) | 0.764 (0.724 to 0.801) | 0.734 (0.694 to 0.771) | 0.738 (0.698 to 0.777) | 0.734 (0.693 to 0.774) | 0.566 (0.521 to 0.611) | 0.412 (0.369 to 0.458) | 0.699 (0.655 to 0.741) |
| Minangkabau | 0.984 (0.973 to 0.993) | 0.736 (0.696 to 0.776) | 0.994 (0.986 to 0.999) | 0.925 (0.904 to 0.945) | 0.990 (0.980 to 0.998) | 0.970 (0.955 to 0.984) | 0.988 (0.978 to 0.996) | 0.968 (0.953 to 0.980) | 0.963 (0.945 to 0.978) | 0.986 (0.975 to 0.996) | 0.980 (0.966 to 0.991) | 0.880 (0.850 to 0.909) | 0.800 (0.764 to 0.836) | 0.990 (0.980 to 0.998) |
| Ngaju | 0.892 (0.864 to 0.919) | 0.644 (0.600 to 0.686) | 0.943 (0.920 to 0.964) | 0.864 (0.833 to 0.894) | 0.929 (0.902 to 0.951) | 0.907 (0.880 to 0.932) | 0.912 (0.886 to 0.936) | 0.884 (0.855 to 0.911) | 0.891 (0.860 to 0.919) | 0.907 (0.880 to 0.932) | 0.865 (0.834 to 0.894) | 0.748 (0.706 to 0.786) | 0.664 (0.621 to 0.706) | 0.875 (0.844 to 0.904) |
| Sundanese | 0.976 (0.964 to 0.988) | 0.525 (0.479 to 0.570) | 1.000 (1.000 to 1.000) | 0.971 (0.956 to 0.984) | 0.986 (0.976 to 0.994) | 0.990 (0.980 to 0.998) | 0.990 (0.981 to 0.996) | 0.927 (0.905 to 0.948) | 0.911 (0.886 to 0.935) | 0.969 (0.953 to 0.983) | 0.915 (0.889 to 0.939) | 0.776 (0.739 to 0.815) | 0.646 (0.604 to 0.690) | 0.944 (0.922 to 0.963) |
| English | 0.970 (0.954 to 0.984) | 0.943 (0.921 to 0.963) | 0.990 (0.980 to 0.998) | 0.979 (0.965 to 0.990) | 0.988 (0.976 to 0.996) | 0.984 (0.971 to 0.994) | 0.990 (0.980 to 0.998) | 0.988 (0.976 to 0.996) | 0.983 (0.970 to 0.993) | 0.984 (0.971 to 0.994) | 0.860 (0.830 to 0.889) | 0.894 (0.866 to 0.920) | 0.960 (0.941 to 0.978) | 0.356 (0.311 to 0.403) |

On 400 sentences an interval is 0.009 wide where `e5-small` almost never misses (Javanese), and 0.08 to 0.09 wide in Buginese, where `e5-small` misses about a quarter of the sentences and the baseline two fifths. `labse` misses no Javanese or Sundanese sentence, so its interval there reads 1.000 to 1.000: no miss in these 400 sentences, not a model that never misses. In Buginese, Javanese, Toba Batak, Sundanese and English, the interval of `e5-small` lies wholly above the baseline's. In Balinese, Banjar, Madurese, Acehnese, Minangkabau and Ngaju the two intervals overlap, so they do not show which of the two is ahead; in Balinese, Banjar, Madurese and Minangkabau the baseline's score is the higher one.

Of the other language models, `labse` lies wholly above `e5-small` in Balinese and Javanese, `bge-m3` in Balinese and Banjar, and `e5-large` in Balinese and Buginese. `e5-large` is the only one above it in Buginese, the hardest focus language, and in Madurese no model is. `e5-large-instruct` overlaps with `e5-small` in every language. `e5-base` does so in every language but Minangkabau, `arctic-l-v2` in every language but Javanese and Sundanese, and `qwen3-600m` in every language but Buginese, Javanese, Acehnese and Sundanese, where each lies below it; `minilm-l12` lies wholly below `e5-small` in every language but English. Of the models of #302, `gte-base` overlaps with `e5-small` in every language, `arctic-m-v2` lies below it in Javanese, Sundanese and English, `granite-97m` in every language, and `mpnet-base` in every language but English. Among the larger models, `labse`, `bge-m3`, `e5-large` and `e5-large-instruct` overlap with each other in every focus language but Javanese, where `labse` lies above `e5-large-instruct`. `arctic-l-v2` and `qwen3-600m` overlap with each other in every language, and lie below each of those four in Buginese and Javanese. Overlap is a cautious test, though: every model is scored on the same sentences, and a gap can be real even where the intervals overlap.

### Translation thresholds

Found on the validation split, focus languages. ARI is the one the engine's grouping reaches there; AUC is for parallel pairs against other pairs within one language. None of these values is in the engine's registry.

<!-- table: threshold -->
| Model | Translation threshold, raw | ARI there | AUC, same language, raw | Translation threshold, centred | ARI there | AUC, same language, centred |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `e5-small` | 0.91 | 0.60 | 0.90 | 0.32 | 0.88 | 0.98 |
| `minilm-l12` | 0.71 | 0.23 | 0.79 | 0.45 | 0.46 | 0.90 |
| `labse` | 0.54 | 0.79 | 0.95 | 0.39 | 0.89 | 0.99 |
| `e5-base` | 0.90 | 0.53 | 0.87 | 0.27 | 0.87 | 0.99 |
| `bge-m3` | 0.70 | 0.73 | 0.97 | 0.33 | 0.89 | 0.99 |
| `e5-large` | 0.90 | 0.67 | 0.90 | 0.37 | 0.89 | 0.99 |
| `e5-large-instruct` | 0.91 | 0.75 | 0.96 | 0.35 | 0.86 | 0.99 |
| `arctic-l-v2` | 0.58 | 0.56 | 0.89 | 0.29 | 0.82 | 0.97 |
| `qwen3-600m` | 0.65 | 0.76 | 0.96 | 0.33 | 0.83 | 0.98 |
| `gte-base` | 0.70 | 0.85 | 0.98 | 0.40 | 0.86 | 0.99 |
| `arctic-m-v2` | 0.60 | 0.52 | 0.89 | 0.24 | 0.83 | 0.97 |
| `granite-97m` | 0.89 | 0.47 | 0.87 | 0.26 | 0.64 | 0.95 |
| `mpnet-base` | 0.78 | 0.20 | 0.76 | 0.50 | 0.50 | 0.90 |
| `hash` (baseline) | 0.31 | 0.55 | 0.84 | 0.18 | 0.77 | 0.95 |

Raw similarities crowd into a narrow band whose place depends on the model. For raw `e5-small` the median parallel pair scores 0.917 and the 99th percentile of pairs of different sentences in one language is 0.919: the same sentence in two languages is often no closer than two different sentences in one, and no threshold separates them well. Centred, the median parallel pair scores 0.52, while only 1% of other pairs within one language reach 0.32 (across languages, 0.28), and 0.32 is where the translation threshold sits.

The thresholds differ between models: centred from 0.24 (`arctic-m-v2`) to 0.50 (`mpnet-base`), raw from 0.54 (`labse`) to 0.91 (`e5-small` and `e5-large-instruct`). A threshold found for one model does not carry over to another. Nor is it fixed for one model: found on 100 sentences in steps of 0.01, it moves when the vectors change a little. Since the engine encodes each text on its own ([#28](https://github.com/raulilma/benang-merah/issues/28)), `e5-base`'s centred threshold is 0.27 instead of 0.32, and `minilm-l12`'s 0.45 instead of 0.47. At their own thresholds, centred `e5-small`, `labse`, `e5-base`, `bge-m3` and `e5-large` group the validation sentences about equally well (ARI 0.87 to 0.89), `e5-large-instruct` and `gte-base` a little less well (0.86), `qwen3-600m`, `arctic-m-v2` and `arctic-l-v2` less well still (0.83, 0.83 and 0.82), and `granite-97m` and `mpnet-base`, like `minilm-l12` (0.46), far less well (0.64 and 0.50).

The threshold is one number for every language, and it does not suit them equally. At `e5-small`'s translation threshold, 95 to 98% of the Balinese, Banjar and Javanese validation sentences are at least that similar to their Indonesian translation, but only 81% of the Madurese and 69% of the Buginese ones. The bigger models do little better here, if at all: at their own thresholds, 69% (`e5-base`), 62% (`labse`, `arctic-l-v2` and `qwen3-600m`), 63% (`bge-m3`), 59% (`e5-large`) and 71% (`e5-large-instruct`) of the Buginese sentences reach the threshold with their translation, and with the models of [#302](https://github.com/raulilma/benang-merah/issues/302) 66% (`gte-base`), 67% (`arctic-m-v2`), 56% (`granite-97m`) and 13% (`mpnet-base`).

### Why the engine does not start from it

The engine's auto mode only searches within 0.05 of where it starts, so its start matters. If the registry held the translation threshold, the search would start where translations are best separated, and proposals that share an idea in other words, which are less alike than translations, would more often be left on their own. The smoke check on the synthetic Wikithon shows this:

<!-- table: synthetic -->
| Model | Start | Prior | Threshold used | Groups | Unique voices | ARI | Pair recall | Pair precision |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `e5-small` | as shipped | 0.18 | 0.28 | 15 | 34 | 0.16 | 0.10 | 0.86 |
| `e5-small` | translation threshold | 0.32 | 0.33 | 11 | 44 | 0.14 | 0.08 | 1.00 |
| `minilm-l12` | as shipped | 0.26 | 0.41 | 13 | 40 | 0.09 | 0.06 | 0.59 |
| `minilm-l12` | translation threshold | 0.45 | 0.47 | 11 | 47 | 0.06 | 0.04 | 0.70 |
| `labse` | as shipped | 0.20 | 0.28 | 16 | 33 | 0.17 | 0.11 | 0.86 |
| `labse` | translation threshold | 0.39 | 0.40 | 9 | 49 | 0.11 | 0.06 | 1.00 |
| `e5-base` | as shipped | 0.20 | 0.26 | 15 | 27 | 0.15 | 0.11 | 0.44 |
| `e5-base` | translation threshold | 0.27 | 0.30 | 15 | 30 | 0.10 | 0.08 | 0.36 |
| `bge-m3` | as shipped | 0.18 | 0.24 | 17 | 24 | 0.27 | 0.18 | 0.80 |
| `bge-m3` | translation threshold | 0.33 | 0.33 | 11 | 43 | 0.14 | 0.08 | 0.88 |
| `e5-large` | as shipped | 0.20 | 0.26 | 13 | 30 | 0.24 | 0.16 | 0.71 |
| `e5-large` | translation threshold | 0.37 | 0.39 | 11 | 46 | 0.06 | 0.04 | 0.70 |
| `e5-large-instruct` | as shipped | 0.24 | 0.26 | 17 | 17 | 0.41 | 0.29 | 0.90 |
| `e5-large-instruct` | translation threshold | 0.35 | 0.36 | 13 | 35 | 0.23 | 0.14 | 0.93 |
| `arctic-l-v2` | as shipped | 0.21 | 0.26 | 18 | 24 | 0.24 | 0.16 | 0.78 |
| `arctic-l-v2` | translation threshold | 0.29 | 0.29 | 14 | 33 | 0.22 | 0.14 | 0.86 |
| `qwen3-600m` | as shipped | 0.24 | 0.28 | 20 | 18 | 0.21 | 0.15 | 0.59 |
| `qwen3-600m` | translation threshold | 0.33 | 0.28 | 20 | 18 | 0.21 | 0.15 | 0.59 |
| `gte-base` | as shipped | 0.22 | 0.29 | 17 | 28 | 0.22 | 0.14 | 0.86 |
| `gte-base` | translation threshold | 0.40 | 0.40 | 8 | 51 | 0.08 | 0.04 | 0.80 |
| `arctic-m-v2` | as shipped | 0.17 | 0.20 | 18 | 23 | 0.23 | 0.15 | 0.79 |
| `arctic-m-v2` | translation threshold | 0.24 | 0.24 | 16 | 31 | 0.19 | 0.12 | 0.81 |
| `granite-97m` | as shipped | 0.23 | 0.29 | 20 | 21 | 0.17 | 0.12 | 0.58 |
| `granite-97m` | translation threshold | 0.26 | 0.29 | 20 | 21 | 0.17 | 0.12 | 0.58 |
| `mpnet-base` | as shipped | 0.29 | 0.45 | 12 | 44 | 0.09 | 0.06 | 0.77 |
| `mpnet-base` | translation threshold | 0.50 | 0.45 | 12 | 44 | 0.09 | 0.06 | 0.77 |
| `hash` (baseline) | as shipped | 0.10 | 0.17 | 13 | 43 | 0.07 | 0.04 | 0.67 |
| `hash` (baseline) | translation threshold | 0.18 | 0.19 | 12 | 46 | 0.04 | 0.03 | 0.56 |

Started from the translation threshold, every model but `qwen3-600m`, `granite-97m` and `mpnet-base` leaves more proposals on their own (30 to 51 unique voices, against 17 to 43 when the search starts from the data) and links fewer of the pairs that share an idea (pair recall 0.03 to 0.14, against 0.04 to 0.29), so its ARI falls (`e5-small` 0.16 to 0.14). For each of them but `e5-base`, `e5-large`, `gte-base` and the baseline its pair precision rises, as a stricter threshold makes fewer but safer links. `qwen3-600m`'s search settles at 0.28 from either start, and those of `granite-97m` and `mpnet-base` at their floors (0.29 and 0.45), so their groups are the same.

Started from the data, `e5-large-instruct` groups best (ARI 0.41), ahead of `bge-m3` (0.27), `e5-large` and `arctic-l-v2` (0.24), `arctic-m-v2` (0.23), `gte-base` (0.22), `qwen3-600m` (0.21), `labse` and `granite-97m` (0.17), `e5-small` (0.16), `e5-base` (0.15), and `minilm-l12` and `mpnet-base` (0.09). Every model has a floor ([#109](https://github.com/raulilma/benang-merah/issues/109), [#118](https://github.com/raulilma/benang-merah/issues/118), [#147](https://github.com/raulilma/benang-merah/issues/147), [#302](https://github.com/raulilma/benang-merah/issues/302)), and for every language model the data put the start below it (0.17 to 0.29), so the search starts at the floor instead and settles at 0.20 to 0.45. `e5-small`'s search would settle at 0.18, and the floor keeps it at 0.28. There it links half as many of the pairs that share an idea as at 0.18 (pair recall 0.10 against 0.20), but more of its links are right (pair precision 0.86 against 0.73), so its ARI falls from 0.29 to 0.16. Without floors, on the Mac, `minilm-l12`, `labse`, `e5-base` and `bge-m3` reached 0.22 to 0.29 ([earlier results](https://github.com/raulilma/benang-merah/blob/e3e9d7080b084581358cad354c7a0cca9db05902/eval/results/synthetic.json)). With them `labse`, `e5-base` and `minilm-l12` score lower, while `bge-m3`, whose search had settled at 0.23, the value of its floor now, settles at 0.24 on the runner and scores higher (0.27 against 0.23). Even the best of them links fewer than a third of the pairs that share an idea (pair recall 0.29 for `e5-large-instruct`): proposals in different words are much harder than translations.

The check is also fragile. When the engine began to encode each text on its own ([#28](https://github.com/raulilma/benang-merah/issues/28)), `e5-small`'s threshold here moved from 0.16 to 0.21 and its ARI fell from 0.34 to 0.23, while `minilm-l12` rose from 0.15 to 0.22 and `e5-base` from 0.19 to 0.27; `bge-m3` stayed at 0.23, and `labse`, whose 16-bit model does not quantise its activations, at 0.29. On this set the silhouette is nearly flat across the range the search tries. Until [#24](https://github.com/raulilma/benang-merah/issues/24) the engine kept the single highest silhouette, so a small change in the similarities could move its choice from one end of that range to the other; it now stays in the stable range around its start unless another range is clearly better ([engine README](../engine/README.md#results-on-other-cpus)), which moved `e5-small` to 0.18 and `e5-base` from 0.16 to 0.20 (ARI 0.27 to 0.22). Differences of a few hundredths between models here say little.

So the registry holds no threshold, the engine starts from the data, and the translation thresholds stay in [`threshold.json`](../eval/results/threshold.json) as a ceiling. A better start needs proposals that speakers have labelled by idea, which is on the roadmap. These proposals were invented for this repository and measured on the Mac described under cost or on GitHub's runner, and a few proposals near the threshold can land differently on another CPU, so this is a smoke check, not a benchmark.

### Grouping

Mean over five test samples of 80 sentences in the six focus languages (480 texts each).

<!-- table: grouping -->
| Model | ARI raw, fixed | ARI raw, auto | ARI centred, fixed | ARI centred, auto (as shipped) | NMI | Pair recall | Pair precision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `e5-small` | 0.64 | 0.65 | 0.86 | **0.87** | 0.97 | 0.85 | 0.88 |
| `minilm-l12` | 0.25 | 0.25 | 0.48 | **0.49** | 0.86 | 0.44 | 0.56 |
| `labse` | 0.77 | 0.77 | 0.88 | **0.85** | 0.96 | 0.87 | 0.84 |
| `e5-base` | 0.49 | 0.48 | 0.82 | **0.84** | 0.96 | 0.83 | 0.85 |
| `bge-m3` | 0.77 | 0.79 | 0.88 | **0.86** | 0.97 | 0.87 | 0.85 |
| `e5-large` | 0.67 | 0.67 | 0.90 | **0.86** | 0.97 | 0.88 | 0.85 |
| `e5-large-instruct` | 0.80 | 0.79 | 0.85 | **0.83** | 0.96 | 0.86 | 0.81 |
| `arctic-l-v2` | 0.59 | 0.58 | 0.81 | **0.81** | 0.95 | 0.79 | 0.84 |
| `qwen3-600m` | 0.77 | 0.76 | 0.78 | **0.76** | 0.95 | 0.79 | 0.74 |
| `gte-base` | 0.83 | 0.82 | 0.86 | **0.84** | 0.96 | 0.86 | 0.83 |
| `arctic-m-v2` | 0.58 | 0.56 | 0.83 | **0.84** | 0.96 | 0.79 | 0.91 |
| `granite-97m` | 0.51 | 0.50 | 0.63 | **0.67** | 0.92 | 0.62 | 0.75 |
| `mpnet-base` | 0.25 | 0.25 | 0.54 | **0.53** | 0.88 | 0.48 | 0.62 |
| `hash` (baseline) | 0.54 | 0.49 | 0.79 | **0.78** | 0.94 | 0.74 | 0.83 |

ARI of each language grouped with Indonesian alone, centred with raw in brackets, fixed threshold.

<!-- table: grouping_by_language -->
| Language with Indonesian | `e5-small` | `minilm-l12` | `labse` | `e5-base` | `bge-m3` | `e5-large` | `e5-large-instruct` | `arctic-l-v2` | `qwen3-600m` | `gte-base` | `arctic-m-v2` | `granite-97m` | `mpnet-base` | `hash` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Balinese** | 0.82 (0.60) | 0.56 (0.38) | 0.91 (0.82) | 0.60 (0.16) | 0.89 (0.89) | 0.82 (0.34) | 0.80 (0.84) | 0.76 (0.43) | 0.72 (0.78) | 0.89 (0.87) | 0.77 (0.61) | 0.46 (0.57) | 0.61 (0.30) | 0.88 (0.68) |
| **Banjar** | 0.81 (0.69) | 0.68 (0.58) | 0.92 (0.80) | 0.59 (0.23) | 0.86 (0.89) | 0.87 (0.39) | 0.79 (0.85) | 0.73 (0.48) | 0.71 (0.79) | 0.93 (0.88) | 0.71 (0.66) | 0.47 (0.59) | 0.67 (0.53) | 0.87 (0.51) |
| **Buginese** | 0.61 (0.05) | 0.26 (0.01) | 0.64 (0.21) | 0.32 (0.01) | 0.67 (0.33) | 0.55 (0.04) | 0.69 (0.24) | 0.54 (0.06) | 0.54 (0.36) | 0.69 (0.61) | 0.52 (0.09) | 0.32 (0.12) | 0.19 (-0.00) | 0.45 (0.12) |
| **Javanese** | 0.80 (0.70) | 0.47 (0.28) | 0.93 (0.78) | 0.62 (0.21) | 0.82 (0.85) | 0.87 (0.37) | 0.77 (0.88) | 0.67 (0.44) | 0.69 (0.77) | 0.92 (0.86) | 0.70 (0.67) | 0.43 (0.62) | 0.59 (0.45) | 0.88 (0.56) |
| **Madurese** | 0.71 (0.20) | 0.41 (0.13) | 0.83 (0.56) | 0.38 (0.07) | 0.80 (0.53) | 0.62 (0.13) | 0.75 (0.45) | 0.63 (0.17) | 0.66 (0.59) | 0.78 (0.67) | 0.70 (0.34) | 0.39 (0.31) | 0.37 (0.07) | 0.74 (0.30) |
| Acehnese | 0.76 (0.31) | 0.36 (0.11) | 0.85 (0.65) | 0.46 (0.07) | 0.84 (0.72) | 0.72 (0.18) | 0.76 (0.76) | 0.65 (0.27) | 0.64 (0.61) | 0.87 (0.81) | 0.66 (0.38) | 0.41 (0.24) | 0.37 (0.07) | 0.78 (0.43) |
| Toba Batak | 0.66 (0.15) | 0.38 (0.12) | 0.77 (0.48) | 0.34 (0.04) | 0.69 (0.44) | 0.54 (0.09) | 0.67 (0.33) | 0.58 (0.13) | 0.60 (0.50) | 0.71 (0.60) | 0.62 (0.20) | 0.40 (0.25) | 0.32 (0.04) | 0.58 (0.16) |
| Minangkabau | 0.83 (0.75) | 0.64 (0.53) | 0.93 (0.83) | 0.57 (0.24) | 0.85 (0.92) | 0.86 (0.47) | 0.78 (0.86) | 0.74 (0.53) | 0.73 (0.82) | 0.92 (0.90) | 0.72 (0.74) | 0.49 (0.60) | 0.67 (0.51) | 0.84 (0.73) |
| Ngaju | 0.79 (0.50) | 0.62 (0.46) | 0.90 (0.73) | 0.50 (0.14) | 0.86 (0.76) | 0.74 (0.27) | 0.78 (0.74) | 0.70 (0.34) | 0.71 (0.74) | 0.87 (0.83) | 0.71 (0.60) | 0.45 (0.51) | 0.53 (0.32) | 0.81 (0.49) |
| Sundanese | 0.81 (0.60) | 0.44 (0.20) | 0.93 (0.77) | 0.60 (0.15) | 0.86 (0.89) | 0.86 (0.34) | 0.79 (0.87) | 0.69 (0.51) | 0.70 (0.75) | 0.88 (0.86) | 0.75 (0.57) | 0.44 (0.56) | 0.53 (0.26) | 0.86 (0.50) |
| English | 0.87 (0.58) | 0.79 (0.83) | 0.91 (0.78) | 0.67 (0.15) | 0.78 (0.86) | 0.88 (0.46) | 0.72 (0.77) | 0.59 (0.51) | 0.61 (0.78) | 0.91 (0.86) | 0.53 (0.47) | 0.44 (0.75) | 0.80 (0.86) | 0.28 (0.06) |

Centring lifts grouping for every model, at the translation threshold (`e5-small` 0.64 to 0.86) and as the engine ships (`e5-small` 0.65 to 0.87), though `qwen3-600m` only by 0.01 and 0.002. At the translation threshold `e5-large` groups best (0.90), and `e5-small`, `labse`, `bge-m3`, `e5-large-instruct` and `gte-base` are close (0.85 to 0.88); `arctic-m-v2`, `e5-base`, `arctic-l-v2` and `qwen3-600m` fall behind them (0.83, 0.82, 0.81 and 0.78), `e5-base` as its lower threshold links more different sentences (pair precision 0.80), and `granite-97m` and `mpnet-base` fall far behind (0.63 and 0.54). As shipped, the search starts from the data, but never below the model's floor ([#109](https://github.com/raulilma/benang-merah/issues/109)), 0.28 for centred `e5-small`. Without the floor it settled below that (0.27 on average): it linked more translations (pair recall 0.89 against 0.85 at the translation threshold) but also more different sentences (pair precision 0.72 against 0.87), and its ARI was 0.79. With the floor it settles at 0.31 on average and groups as well as at the translation threshold (ARI 0.87 against 0.86, pair precision 0.88). Started from the data, a search that suits proposals written in other words would settle too low for translations (see [the synthetic check](#why-the-engine-does-not-start-from-it)); the floor stops it at the similarity that unrelated sentences rarely reach. The other models have floors of their own since [#118](https://github.com/raulilma/benang-merah/issues/118), and as shipped they now group about as well as at their translation thresholds: `bge-m3` 0.86 (0.88 at its translation threshold), `labse` 0.85 (0.88) and `e5-base` 0.84 (0.82), with `minilm-l12` far behind (0.49). Without floors they landed at 0.73 to 0.79, and `minilm-l12` at 0.40. The models of [#147](https://github.com/raulilma/benang-merah/issues/147) group as shipped at 0.86 (`e5-large`, 0.90 at its translation threshold), 0.83 (`e5-large-instruct`, 0.85), 0.81 (`arctic-l-v2`, 0.81) and 0.76 (`qwen3-600m`, 0.78). Those of [#302](https://github.com/raulilma/benang-merah/issues/302) group as shipped at 0.84 (`gte-base`, 0.86 at its translation threshold, and `arctic-m-v2`, 0.83), 0.67 (`granite-97m`, 0.63) and 0.53 (`mpnet-base`, 0.54).

The spelling baseline reaches 0.78 as shipped: centred, shared spelling alone groups NusaX translations nearly as well as `e5-small` (0.87), and better than `qwen3-600m`, `granite-97m` and `mpnet-base` (0.76, 0.67 and 0.53), while on the synthetic Wikithon it falls far behind (ARI 0.07 against 0.16, both with their floors). That gap is a reminder of how much NusaX translations share.

Grouped with Indonesian alone, the focus languages range from 0.82 (Balinese) to 0.61 (Buginese) for `e5-small`. With raw vectors Buginese and Madurese hardly group at all (0.05 and 0.20): only 6% of the raw Buginese validation sentences reach the raw threshold with their Indonesian translation. `e5-large-instruct` and `gte-base` group Buginese with Indonesian best (0.69), ahead of `bge-m3` (0.67), `labse` (0.64) and `e5-small` (0.61), and `gte-base`, like `labse` and `bge-m3`, groups every focus language with Indonesian better than `e5-small` does. `e5-base` groups every focus language with Indonesian clearly worse than `e5-small` does (Buginese 0.32, Madurese 0.38), and so do `arctic-l-v2` (0.54 and 0.63), `qwen3-600m` (0.54 and 0.66), `granite-97m` (0.32 and 0.39) and `mpnet-base` (0.19 and 0.37); `arctic-m-v2` is lower in every focus language as well, in Madurese only just (0.70 against 0.71). With raw vectors, `bge-m3`, `e5-large-instruct`, `qwen3-600m` and `granite-97m` group Banjar and Javanese with Indonesian better than with centred ones, and the last three Balinese as well.

### Dictionary

<!-- table: dictionary -->
| Model | Vectors | Retrieval top 1, off | Retrieval top 1, on | Grouping ARI, off | Grouping ARI, on | Grouping ARI, on, recalibrated |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `e5-small` | raw | 0.71 | 0.71 | 0.64 | 0.55 | 0.64 at 0.92 |
| `e5-small` | centred | 0.89 | 0.92 | 0.86 | 0.85 | 0.87 at 0.33 |
| `minilm-l12` | raw | 0.46 | 0.51 | 0.25 | 0.30 | 0.31 at 0.73 |
| `minilm-l12` | centred | 0.55 | 0.61 | 0.48 | 0.53 | 0.53 at 0.44 |
| `labse` | raw | 0.88 | 0.91 | 0.77 | 0.80 | 0.81 at 0.56 |
| `labse` | centred | 0.92 | 0.95 | 0.88 | 0.90 | 0.89 at 0.37 |
| `e5-base` | raw | 0.61 | 0.60 | 0.49 | 0.46 | 0.56 at 0.92 |
| `e5-base` | centred | 0.88 | 0.90 | 0.82 | 0.79 | 0.86 at 0.33 |
| `bge-m3` | raw | 0.89 | 0.92 | 0.77 | 0.81 | 0.82 at 0.68 |
| `bge-m3` | centred | 0.92 | 0.94 | 0.88 | 0.88 | 0.89 at 0.34 |
| `e5-large` | raw | 0.70 | 0.70 | 0.67 | 0.53 | 0.67 at 0.92 |
| `e5-large` | centred | 0.92 | 0.94 | 0.90 | 0.90 | 0.89 at 0.40 |
| `e5-large-instruct` | raw | 0.88 | 0.90 | 0.80 | 0.76 | 0.81 at 0.92 |
| `e5-large-instruct` | centred | 0.92 | 0.93 | 0.85 | 0.85 | 0.85 at 0.36 |
| `arctic-l-v2` | raw | 0.77 | 0.81 | 0.59 | 0.61 | 0.65 at 0.61 |
| `arctic-l-v2` | centred | 0.87 | 0.89 | 0.81 | 0.81 | 0.82 at 0.32 |
| `qwen3-600m` | raw | 0.82 | 0.85 | 0.77 | 0.78 | 0.78 at 0.65 |
| `qwen3-600m` | centred | 0.86 | 0.88 | 0.78 | 0.78 | 0.79 at 0.37 |
| `gte-base` | raw | 0.87 | 0.90 | 0.83 | 0.84 | 0.84 at 0.71 |
| `gte-base` | centred | 0.88 | 0.91 | 0.86 | 0.85 | 0.85 at 0.37 |
| `arctic-m-v2` | raw | 0.77 | 0.80 | 0.58 | 0.64 | 0.66 at 0.59 |
| `arctic-m-v2` | centred | 0.86 | 0.88 | 0.83 | 0.82 | 0.82 at 0.24 |
| `granite-97m` | raw | 0.65 | 0.69 | 0.51 | 0.48 | 0.52 at 0.91 |
| `granite-97m` | centred | 0.71 | 0.75 | 0.63 | 0.60 | 0.69 at 0.36 |
| `mpnet-base` | raw | 0.48 | 0.53 | 0.24 | 0.30 | 0.30 at 0.79 |
| `mpnet-base` | centred | 0.60 | 0.66 | 0.54 | 0.58 | 0.58 at 0.51 |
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

With centred vectors the signal lifts retrieval a little for every model (focus top 1: `e5-small` 0.89 to 0.92, `labse` 0.92 to 0.95, `minilm-l12` 0.55 to 0.61, `arctic-l-v2` 0.87 to 0.89). Of the focus languages, Buginese, the hardest, gains the most with `e5-small` (+0.046), `labse` (+0.084), `bge-m3` (+0.068), `e5-large-instruct` (+0.023), `arctic-l-v2` (+0.065) and `qwen3-600m` (+0.038); with `e5-large`, which already retrieves Buginese best, Madurese gains a little more (+0.029, against +0.025). It lifts the four models of [#302](https://github.com/raulilma/benang-merah/issues/302) as well (`gte-base` 0.88 to 0.91, `arctic-m-v2` 0.86 to 0.88, `granite-97m` 0.71 to 0.75 and `mpnet-base` 0.60 to 0.66), and with each of them Buginese gains the most, from +0.02 (`arctic-m-v2`) to +0.09 (`mpnet-base`). Grouping barely moves: `e5-small` goes from 0.86 to 0.85 at its translation threshold, and to 0.87 with a translation threshold found with the signal on (0.33). The weakest model, `minilm-l12`, gains clearly (0.48 to 0.53), and `e5-base` loses a little at its own threshold (0.82 to 0.79) but gains with one found with the signal on (0.86 at 0.33). So does `granite-97m` (0.63 to 0.60, and 0.69 at 0.36), while `mpnet-base` gains clearly too (0.54 to 0.58).

With raw vectors the signal moves the similarities enough that the old threshold no longer fits: raw `e5-small` falls from 0.64 to 0.55, and gets back to 0.64 only with a new threshold. Raw `e5-base` and `e5-large` even retrieve a little worse with the signal (0.61 to 0.60, and 0.700 to 0.697).

### Stress test

Mean over ten repeats; the change is centred minus raw.

<!-- table: stress -->
| Model | Sample | ARI raw | ARI centred | Change | AUC raw | AUC centred | Change |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `e5-small` | control | 0.50 | 0.70 | +0.19 | 0.943 | 0.994 | +0.051 |
| `e5-small` | confounded | 0.43 | 0.71 | +0.28 | 0.937 | 0.988 | +0.051 |
| `minilm-l12` | control | 0.17 | 0.38 | +0.21 | 0.844 | 0.908 | +0.065 |
| `minilm-l12` | confounded | 0.16 | 0.38 | +0.22 | 0.840 | 0.899 | +0.059 |
| `labse` | control | 0.61 | 0.82 | +0.21 | 0.970 | 0.996 | +0.026 |
| `labse` | confounded | 0.57 | 0.81 | +0.24 | 0.957 | 0.993 | +0.036 |
| `e5-base` | control | 0.33 | 0.58 | +0.25 | 0.920 | 0.992 | +0.072 |
| `e5-base` | confounded | 0.27 | 0.59 | +0.32 | 0.919 | 0.991 | +0.071 |
| `bge-m3` | control | 0.69 | 0.81 | +0.11 | 0.973 | 0.994 | +0.021 |
| `bge-m3` | confounded | 0.65 | 0.80 | +0.15 | 0.970 | 0.993 | +0.024 |
| `e5-large` | control | 0.45 | 0.80 | +0.35 | 0.931 | 0.996 | +0.065 |
| `e5-large` | confounded | 0.39 | 0.79 | +0.40 | 0.927 | 0.994 | +0.067 |
| `e5-large-instruct` | control | 0.61 | 0.72 | +0.11 | 0.979 | 0.995 | +0.016 |
| `e5-large-instruct` | confounded | 0.54 | 0.75 | +0.21 | 0.974 | 0.991 | +0.017 |
| `arctic-l-v2` | control | 0.37 | 0.68 | +0.31 | 0.942 | 0.984 | +0.042 |
| `arctic-l-v2` | confounded | 0.30 | 0.72 | +0.43 | 0.937 | 0.980 | +0.042 |
| `qwen3-600m` | control | 0.64 | 0.63 | -0.01 | 0.972 | 0.984 | +0.012 |
| `qwen3-600m` | confounded | 0.60 | 0.65 | +0.05 | 0.974 | 0.983 | +0.009 |
| `gte-base` | control | 0.72 | 0.80 | +0.09 | 0.985 | 0.993 | +0.008 |
| `gte-base` | confounded | 0.67 | 0.80 | +0.13 | 0.977 | 0.986 | +0.009 |
| `arctic-m-v2` | control | 0.44 | 0.67 | +0.23 | 0.949 | 0.984 | +0.036 |
| `arctic-m-v2` | confounded | 0.41 | 0.69 | +0.29 | 0.949 | 0.982 | +0.032 |
| `granite-97m` | control | 0.39 | 0.42 | +0.03 | 0.917 | 0.953 | +0.035 |
| `granite-97m` | confounded | 0.34 | 0.44 | +0.11 | 0.896 | 0.935 | +0.039 |
| `mpnet-base` | control | 0.17 | 0.44 | +0.27 | 0.839 | 0.927 | +0.088 |
| `mpnet-base` | confounded | 0.16 | 0.45 | +0.29 | 0.834 | 0.917 | +0.083 |
| `hash` (baseline) | control | 0.34 | 0.71 | +0.37 | 0.916 | 0.965 | +0.050 |
| `hash` (baseline) | confounded | 0.28 | 0.70 | +0.42 | 0.908 | 0.964 | +0.056 |

Centring held up when language and content went together, for this kind of mismatch. In the confounded sample the centred ARI stays within 0.03 of the control for every model but `arctic-l-v2`, which scores 0.04 higher, while the raw ARI drops for every model, by up to 0.08, with more wrong pairs (raw `e5-small` pair precision 0.46 in the control, 0.38 confounded). So centring gains more in the confounded sample than in the control, for every model (`e5-small`: +0.28 against +0.19); for `qwen3-600m` it even lowers the ARI a little in the control (by 0.01) and lifts it by 0.05 when confounded.

The confound does cost something. From control to confounded the AUC falls by 0.001 to 0.021 for raw and centred vectors alike, except for raw `qwen3-600m` and `arctic-m-v2`, where it rises by 0.002 and 0.001: the task gets a little harder, and centring neither causes that nor removes it.

Every ARI here is lower than in c. Three quarters of each language's texts have no partner in another language and should stay alone, and a translation threshold found on fully parallel sentences is too loose for that: centred `e5-small` keeps a pair recall of 0.81 or more, but its pair precision falls from 0.87 in c to 0.59 to 0.64 here. As the engine ships, the search starts from the data and would settle lower still: before the floor of [#109](https://github.com/raulilma/benang-merah/issues/109), centred `e5-small` settled at 0.245 and 0.226, put 81 to 83% of the texts in groups when only a quarter have a partner, and reached a pair precision of 0.31 and an ARI of 0.44 to 0.45. Its floor now stops it at 0.28 (0.282 and 0.281 on average): 65 to 71% of the texts end up in groups, pair precision is 0.44 to 0.51 and the ARI 0.59 to 0.63. Centring still lifts every model in both samples. The centred scores of `minilm-l12`, `labse`, `e5-base`, `qwen3-600m`, `granite-97m` and the baseline again stay within 0.03 of the control, and the other models score higher in the confounded sample: `e5-small` 0.63 against 0.59, `bge-m3` 0.67 against 0.60, `e5-large`, `e5-large-instruct`, `arctic-l-v2`, `gte-base` and `mpnet-base` 0.04 to 0.07 higher, and `arctic-m-v2` 0.09 higher (all in [`stress.json`](../eval/results/stress.json)). A start that suits proposals in other words links too much when most texts stand alone, which is one more reason to learn the start from proposals labelled by idea.

### Closest proposals in other languages

Each model's floor, from the 99th percentile in [`threshold.json`](../eval/results/threshold.json):

<!-- table: neighbour_floor -->
| Model | 99th percentile, different sentences | Floor |
| --- | ---: | ---: |
| `e5-small` | 0.2804 | 0.28 |
| `minilm-l12` | 0.4094 | 0.41 |
| `labse` | 0.2799 | 0.28 |
| `e5-base` | 0.2517 | 0.25 |
| `bge-m3` | 0.2341 | 0.23 |
| `e5-large` | 0.2556 | 0.26 |
| `e5-large-instruct` | 0.2598 | 0.26 |
| `arctic-l-v2` | 0.2282 | 0.23 |
| `qwen3-600m` | 0.2708 | 0.27 |
| `gte-base` | 0.2875 | 0.29 |
| `arctic-m-v2` | 0.1997 | 0.20 |
| `granite-97m` | 0.2898 | 0.29 |
| `mpnet-base` | 0.4470 | 0.45 |
| `hash` (baseline) | 0.1274 | 0.13 |

For `e5-small` the floor is 0.28. On the validation split 1.0% of the pairs of different sentences in different languages reach it, and 10.5% of the translations fall below it.

With `e5-small`, each language with Indonesian, both directions together:

<!-- table: neighbours -->
| Language | Translation found | Translation first | No neighbour | No neighbour, translation taken out |
| --- | ---: | ---: | ---: | ---: |
| **Balinese** | 0.96 | 0.94 | 0.01 | 0.27 |
| **Banjar** | 0.98 | 0.96 | 0.00 | 0.25 |
| **Buginese** | 0.73 | 0.69 | 0.16 | 0.46 |
| **Javanese** | 1.00 | 0.99 | 0.00 | 0.20 |
| **Madurese** | 0.87 | 0.82 | 0.06 | 0.38 |
| Acehnese | 0.92 | 0.89 | 0.02 | 0.27 |
| Toba Batak | 0.77 | 0.74 | 0.13 | 0.49 |
| Minangkabau | 0.99 | 0.98 | 0.00 | 0.23 |
| Ngaju | 0.91 | 0.88 | 0.03 | 0.28 |
| Sundanese | 0.98 | 0.97 | 0.01 | 0.23 |
| English | 0.97 | 0.96 | 0.01 | 0.28 |
| **Focus languages, mean** | 0.91 | 0.88 | 0.05 | 0.31 |
| All local languages, mean | 0.91 | 0.89 | 0.04 | 0.31 |

When the translation is there, the engine records it for 0.91 of the sentences in the focus languages, first for 0.88, and for nearly every Javanese sentence. Buginese (0.73) and Madurese (0.87) lag behind, as in retrieval, and so does Toba Batak: their translations fall below the floor more often, and 0.16 of the Buginese sentences get no neighbour at all. With the translation taken out, as for a proposal whose idea nobody wrote in the other language, 0.31 of the sentences are left with no neighbour, and the rest are shown other sentences. NusaX holds many short reviews that say much the same, so some of those say something alike; still, a neighbour is something to read next to a proposal and check, not a sign that it says the same thing.

With several languages at once, every sentence has a translation in each of the other languages:

<!-- table: neighbours_together -->
| Languages | Texts | A translation found | Neighbours that are translations | Neighbours per text | No neighbour, translations taken out |
| --- | ---: | ---: | ---: | ---: | ---: |
| Focus languages and Indonesian | 2400 | 0.96 | 0.90 | 2.99 | 0.05 |
| All twelve | 4800 | 0.97 | 0.93 | 2.99 | 0.02 |

Then 0.90 to 0.93 of the neighbours are translations, and almost every sentence has three.

On the synthetic Wikithon, where proposals that share an idea say it in their own words, the floor keeps fewer:

<!-- table: neighbours_synthetic -->
| Floor | Proposals | With a neighbour | Neighbours | Same intended idea | Idea also in another language: one found | Idea nobody else wrote: given a neighbour |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.28 | 63 | 30 | 36 | 30 | 26 of 57 | 0 of 6 |

30 of the 63 proposals get a neighbour, and 30 of the 36 neighbours share the intended idea; two of the other six are noise entries. 26 of the 57 proposals whose idea someone wrote in another language get a neighbour with that idea, and none of the six proposals whose idea nobody else wrote gets any. Proposals that share an idea in other words are less alike than translations, so the floor leaves many of them without a neighbour rather than show one that says something else.

### Cost

<!-- table: cost -->
| Model | ONNX file (MB) | 1,000 sentences, 1 thread (s) | 2 threads (s) | Peak memory, 2 threads (MB) | 100 paragraphs, one at a time, peak (MB) | In batches of 32, peak (MB) | Measured on |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `e5-small` | 118 | 11.2 | 7.3 | 638 | 681 | 1,613 | Apple M3 Pro |
| `minilm-l12` | 118 | 10.4 | 6.9 | 634 | 642 | 921 | Apple M3 Pro |
| `labse` | 941 | 133.2 | 73.5 | 2,639 | 2,639 | 2,639 | Apple M3 Pro |
| `e5-base` | 279 | 35.0 | 18.3 | 860 | 858 | 1,974 | Apple M3 Pro |
| `bge-m3` | 570 | 100.4 | 56.7 | 1,489 | 1,492 | 2,476 | Apple M3 Pro |
| `e5-large` | 562 | 49.6 | 28.5 | 1,015 | 1,088 | 2,527 | AMD EPYC 9V45 |
| `e5-large-instruct` | 2,236 | 236.9 | 125.7 | 2,459 | 2,509 | 5,188 | AMD EPYC 9V45 |
| `arctic-l-v2` | 1,134 | 470.5 | 252.6 | 3,730 | 3,757 | 7,678 | Intel Xeon Platinum 8573C |
| `qwen3-600m` | 1,201 | 984.8 | 536.4 | 5,688 | 3,657 | 12,149 | AMD EPYC 9V74 |
| `gte-base` | 628 | 182.3 | 96.8 | 2,015 | 2,156 | 6,565 | Intel Xeon Platinum 8573C |
| `arctic-m-v2` | 613 | 203.0 | 108.8 | 1,997 | 2,142 | 6,549 | Intel Xeon Platinum 8573C |
| `granite-97m` | 390 | 16.8 | 10.8 | 791 | 790 | 3,269 | Intel Xeon Platinum 8573C |
| `mpnet-base` | 279 | 13.2 | 9.5 | 718 | 707 | 1,024 | Intel Xeon 6973P-C |
| `hash` (baseline) | n/a | 0.1 | 0.1 | 110 | 97 | 96 | Apple M3 Pro |

With 2 threads, `e5-small` encodes 1,000 sentences in 7.3 s with a peak of 638 MB. `minilm-l12` is about as fast (6.9 s, 634 MB), `e5-base` takes two and a half times as long (18.3 s) and peaks at 860 MB, and `labse` and `bge-m3` take about ten and eight times as long (73.5 s and 56.7 s), with peaks of 2,639 MB and 1,489 MB. A second thread saves 34 to 48% of the time, least for the two small models (about a third), probably because one short text at a time gives two threads little work to share. The machine was doing other work at the same time, so the times are rough; the order of the models, and which of them fit the budget, are what hold.

For some models, encoding one text at a time is slower on short sentences than the batches of 32 the engine used before [#28](https://github.com/raulilma/benang-merah/issues/28). With 2 threads, `e5-small` took 5.8 s then, `minilm-l12` 5.4 s and `labse` 44.8 s, while `e5-base` and `bge-m3` took about as long as now (18.1 s and 55.4 s; [earlier results](https://github.com/raulilma/benang-merah/blob/c5c0997c8a16852bf979dd5aaaedae3c34bd7dac/eval/results/cost.json)). It needs less memory, though: in batches of 32 `e5-small` peaked at 758 MB, `minilm-l12` at 928 MB and `e5-base` at 984 MB.

Long proposals cost far more memory, because memory grows with the number of tokens encoded at once. One at a time, 100 paragraphs of about 360 tokens take `e5-small` to a peak of 681 MB, against 1,613 MB in batches of 32, and one at a time is faster as well (6.3 s against 7.5 s). `minilm-l12` looks cheap here only because it reads at most 128 tokens of a text, and `labse` at most 256; `labse` reaches its peak as soon as it has loaded its 16-bit weights.

The models of [#147](https://github.com/raulilma/benang-merah/issues/147) and [#302](https://github.com/raulilma/benang-merah/issues/302) were measured on GitHub's runner, each next to `e5-small` on the same CPU ([e. Cost](#e-cost)):

<!-- table: cost_beside_default -->
| Model | Machine | 1,000 sentences, 2 threads (s) | `e5-small` there (s) | Times as long | Peak memory, 2 threads (MB) | `e5-small` there (MB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `e5-large` | AMD EPYC 9V45 | 28.5 | 3.0 | 9.4 | 1,015 | 558 |
| `e5-large-instruct` | AMD EPYC 9V45 | 125.7 | 2.7 | 46.4 | 2,459 | 557 |
| `arctic-l-v2` | Intel Xeon Platinum 8573C | 252.6 | 4.3 | 58.4 | 3,730 | 557 |
| `qwen3-600m` | AMD EPYC 9V74 | 536.4 | 5.7 | 94.2 | 5,688 | 557 |
| `gte-base` | Intel Xeon Platinum 8573C | 96.8 | 4.3 | 22.3 | 2,015 | 552 |
| `arctic-m-v2` | Intel Xeon Platinum 8573C | 108.8 | 5.5 | 19.7 | 1,997 | 550 |
| `granite-97m` | Intel Xeon Platinum 8573C | 10.8 | 4.2 | 2.5 | 791 | 551 |
| `mpnet-base` | Intel Xeon 6973P-C | 9.5 | 4.3 | 2.2 | 718 | 552 |

There `e5-small` takes 2.7 to 5.7 s for 1,000 sentences with 2 threads and peaks at 550 to 558 MB. `e5-large` takes 9.4 times as long and peaks at 1,015 MB, just over the 1 GB that the [smallest server](compatibility.md#the-smallest-server-for-the-engine) leaves for the engine. `e5-large-instruct`, whose authors publish only a 32-bit file, takes 46 times as long and peaks at 2,459 MB, `arctic-l-v2`, with 16-bit weights, 58 times as long, with a peak of 3,730 MB, and `qwen3-600m`, also with 16-bit weights, 94 times as long, with a peak of 5,688 MB. These two peak at 3.3 and 4.7 times the size of their file, where `labse`, also with 16-bit weights, peaks at 2.8 times on the Mac. One at a time, 100 paragraphs take the four models to 1,088 to 3,757 MB, and in batches of 32 to 2,527 to 12,149 MB (`qwen3-600m`).

Of the smaller models of #302, `mpnet-base` and `granite-97m` fit that budget: they take 2.2 and 2.5 times as long as `e5-small` on the same CPU, with peaks of 718 and 791 MB. `mpnet-base` reads at most 128 tokens of a text, as `minilm-l12` does, and `granite-97m` keeps 32-bit weights, but has only 97 million parameters. `gte-base` and `arctic-m-v2`, with 16-bit weights, take 22 and 20 times as long and peak at 2,015 and 1,997 MB, 3.2 and 3.3 times the size of their files. As on the Mac, a second thread saves least for the small models: 28% of the time for `mpnet-base` and 36% for `granite-97m`, against 46 to 47% for `gte-base` and `arctic-m-v2`. One at a time, 100 paragraphs take the four to 707 to 2,156 MB, and in batches of 32 to 1,024 to 6,565 MB (`gte-base`).

### Default model

The three conditions of [Choosing the default model](#choosing-the-default-model), for each language model against `e5-small`.

<!-- table: default -->
| Model | Peak memory (MB) | 1,000 sentences, 2 threads (s) | Focus top 1, centred | Synthetic ARI, as shipped | Fits 2 vCPUs | Retrieves better | Synthetic at least as well |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `e5-small` | 638 | 7.3 | 0.89 | 0.16 | default | default | default |
| `minilm-l12` | 634 | 6.9 | 0.55 | 0.09 | yes | no | no |
| `labse` | 2,639 | 73.5 | 0.92 | 0.17 | no | yes | yes |
| `e5-base` | 860 | 18.3 | 0.88 | 0.15 | yes | no | no |
| `bge-m3` | 1,489 | 56.7 | 0.92 | 0.27 | no | no | yes |
| `e5-large` | 1,015 | 28.5 | 0.92 | 0.24 | no | yes | yes |
| `e5-large-instruct` | 2,459 | 125.7 | 0.92 | 0.41 | no | no | yes |
| `arctic-l-v2` | 3,730 | 252.6 | 0.87 | 0.24 | no | no | yes |
| `qwen3-600m` | 5,688 | 536.4 | 0.86 | 0.21 | no | no | yes |
| `gte-base` | 2,015 | 96.8 | 0.88 | 0.22 | no | no | yes |
| `arctic-m-v2` | 1,997 | 108.8 | 0.86 | 0.23 | no | no | yes |
| `granite-97m` | 791 | 10.8 | 0.71 | 0.17 | yes | no | yes |
| `mpnet-base` | 718 | 9.5 | 0.60 | 0.09 | yes | no | no |

No model meets all three conditions, so `e5-small` stays the default.

- `minilm-l12` and `e5-base` fit the budget, but retrieve worse (focus top 1 0.55 and 0.88, against 0.89; `e5-base` is lower in every focus language, though its intervals overlap with `e5-small`'s in each).
- `labse` retrieves better in every focus language (0.92), but needs 2,639 MB and 73.5 s.
- `bge-m3` retrieves better on average (0.92) but is lower in Javanese, by one lookup in 800 (0.9938 against 0.9950), and needs 1,489 MB and 56.7 s.
- `e5-large` meets the second and third conditions: it retrieves better in every focus language (0.92) and groups the synthetic Wikithon better (ARI 0.24). It fails the first by 15 MB: its peak is 1,015 MB, measured on Linux, where `e5-small` peaks lower than on the Mac (558 MB against 638 MB). Its 28.5 s fall within 30 s, but they were measured on GitHub's runner, where `e5-small` took 3.0 s; that is 9.4 times as long, and `e5-small` takes 7.3 s on the Mac.
- `e5-large-instruct` groups the synthetic Wikithon best (0.41) and retrieves better on average (0.92), but is lower in Javanese, by one lookup in 800 as `bge-m3` is (0.9938 against 0.9950), and needs 2,459 MB and 46 times as long as `e5-small`.
- `arctic-l-v2` groups the synthetic Wikithon better (0.24), but retrieves worse (0.87, lower in four focus languages) and needs 3,730 MB and 58 times as long as `e5-small`.
- `qwen3-600m` groups the synthetic Wikithon better (0.21), but retrieves worse (0.86, lower in every focus language and below the spelling baseline) and needs 5,688 MB and 94 times as long as `e5-small`.
- Of the models of [#302](https://github.com/raulilma/benang-merah/issues/302), `gte-base` groups the synthetic Wikithon better (0.22) and retrieves almost as well on average (0.88 against 0.89), better in Balinese and Banjar, but is lower in Buginese, Javanese and Madurese, and its 16-bit file needs 2,015 MB and 22 times as long as `e5-small` on the same CPU.
- `arctic-m-v2` groups the synthetic Wikithon better (0.23), but retrieves worse (0.86, lower in every focus language but Madurese and below the spelling baseline) and needs 1,997 MB and 20 times as long as `e5-small`.
- `granite-97m` is the only model that meets the first and third conditions: it fits the budget (791 MB and 10.8 s on the runner, where `e5-small` took 4.2 s) and groups the synthetic Wikithon at least as well (ARI 0.169 against 0.163). It fails the second by far: it retrieves worse in every focus language (0.71), below even the spelling baseline (0.87).
- `mpnet-base` fits the budget (718 MB and 9.5 s, where `e5-small` took 4.3 s), but retrieves worse in every focus language (0.60) and groups the synthetic Wikithon worse (0.09).
- With floors of their own ([#118](https://github.com/raulilma/benang-merah/issues/118)), `bge-m3` groups the synthetic Wikithon better than `e5-small` (ARI 0.27 against 0.16) and `labse` about as well (0.17), while `e5-base` (0.15) and `minilm-l12` (0.09) fall below it, so they fail the third condition too. By the criteria that chose the grouping rule, no model meets 1 to 3, though `bge-m3` and `e5-large-instruct` find more of the shared ideas than `e5-small`, outside the interval ([the other models](#the-other-models-each-with-its-own-floor)).

A bigger model would be worth another look on a server with more memory, if proposals labelled by idea showed it grouping better than `e5-small`.

## Grouping methods

The engine groups proposals by average linkage on cosine distance, cut at one similarity threshold that it finds in the data ([c. Grouping](#c-grouping)). A reader who knows the field will ask why it does not use HDBSCAN, the density clustering behind BERTopic, which also leaves what fits no group on its own, much as the engine keeps unique voices ([related work](related-work.md#methods-topic-modelling-and-density-clustering)). This section runs HDBSCAN, and k-means as a simple reference, on exactly the vectors the engine groups on, next to the engine as it ships.

### How they were compared

- **The same vectors.** `e5-small`, centred by language, as the engine ships. On NusaX: the five test samples of [c. Grouping](#c-grouping) in the six focus languages (480 texts each, every text a proposal of its own), scored against the sentence ids. On the synthetic Wikithon: the 67 proposals the engine groups, with their vectors recorded as its pipeline hands them to its grouping step, scored against the intended ideas of the 63 that are not noise. The 3 proposals it lists without grouping them (too short, or only filler) are unique voices for every method.
- **HDBSCAN** from scikit-learn (1.9.1), on the engine's cosine distance (1 minus the cosine similarity, as a precomputed matrix). A point it labels noise is a unique voice. Its two main settings are swept. `min_cluster_size` is the smallest group it keeps: 2, 3, 4, 5, 6, 8 and 10, where 2 is the engine's smallest group, 5 scikit-learn's default and 10 BERTopic's smallest topic. `min_samples` is how many neighbours, the point itself included, make a point dense: 1, 2, 3, 4, 5, 6, 8 and 10; with 1, HDBSCAN's tree is the single linkage tree of the distances, and higher values leave more points as noise. Each pair runs with both ways of picking groups from the tree: `eom`, the default and BERTopic's choice, which keeps the groups that hold together longest, and `leaf`, which keeps the smallest. A setting is written (`min_cluster_size`, `min_samples`, selection). BERTopic's default UMAP step is out of scope: it changes the vectors, and the question here is how to group the same ones.
- **k-means** from scikit-learn, on the unit vectors, the best of 10 starts for each k, with k from 2 to one less than the number of proposals.
- **How the settings are chosen.** *Without the answers*: the engine as it ships, which never goes below its floor of 0.28 ([#109](https://github.com/raulilma/benang-merah/issues/109)); HDBSCAN with scikit-learn's defaults; and HDBSCAN with the setting of the sweep, or k-means with the k, whose grouping has the highest silhouette, chosen again on each set. The silhouette is the engine's own (the mean silhouette on cosine distance, unique voices counting 0), the score it uses to choose between ranges of thresholds. *On the NusaX validation split*: the engine at its translation threshold, and HDBSCAN with the setting that has the best ARI there, (3, 1, eom), chosen as the translation threshold is. *With the answers of the set itself*: the engine's best threshold from 0.00 to 0.99, HDBSCAN's best setting and k-means's best k. These are scored against what they were chosen with, so they show how far each method can go, not a way to run it.
- **Measures.** The ARI as in [c](#c-grouping) (on NusaX the mean of the five samples, with the lowest and highest), the number of groups, and the unique voices: proposals in no group. **Stability**: a random tenth of the proposals is left out, the method runs again on the rest, choosing its settings again where it chooses them on the set, and its stability is the ARI between that grouping and its grouping of the same proposals with nobody left out (1 means nothing moved). There are 100 seeded runs on each set (20 per NusaX sample), the same for every method. The vectors stay as they are, so only the grouping can move. The same runs give each method's ARI against the answers with a tenth left out, and how often it scores above the engine as shipped on the same proposals.

Only `e5-small` ran, once, on the M3 Pro, at the commit recorded in [`eval/results/methods.json`](../eval/results/methods.json). The run takes about half an hour.

### Results on NusaX

Five test samples of 80 sentences in the six focus languages, 480 texts each. Groups and unique voices are means over the samples. Every text has five versions in other languages in its sample, so none is truly alone. Runs above the engine are out of 100.

<!-- table: methods_nusax -->
| Method | Settings chosen | Settings | ARI (lowest to highest sample) | Groups | Unique voices | Stability | Runs above the engine |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Engine** | as it ships: `auto`, from the data | threshold 0.28 to 0.33 | 0.87 (0.83 to 0.90) | 82 | 21.8 | 0.97 | n/a |
| Engine | translation threshold, NusaX validation | threshold 0.32 | 0.86 (0.83 to 0.90) | 81.2 | 23.4 | 0.97 | 24 |
| Engine | best on this set, with the answers | threshold 0.35 | 0.88 (0.86 to 0.90) | 85.4 | 30 | 0.99 | 69 |
| HDBSCAN | scikit-learn's defaults | (5, 5, eom) | 0.60 (0.43 to 0.71) | 49.2 | 147.8 | 0.81 | 0 |
| HDBSCAN | highest silhouette | (2, 1, eom) in 3 of 5, (3, 1, eom) in 2 of 5 | 0.87 (0.86 to 0.89) | 85.8 | 39.4 | 0.97 | 58 |
| HDBSCAN | best on NusaX validation | (3, 1, eom) | 0.88 (0.87 to 0.89) | 78.4 | 37.6 | 0.98 | 74 |
| HDBSCAN | best on this set, with the answers | (3, 1, eom) | 0.88 (0.87 to 0.89) | 78.4 | 37.6 | 0.98 | 74 |
| k-means | highest silhouette | k = 85 to 97 | 0.86 (0.85 to 0.87) | 85.6 | 3.4 | 0.84 | 51 |
| k-means | best on this set, with the answers | k = 93 | 0.87 (0.86 to 0.88) | 87.4 | 5.6 | 0.83 | 32 |

**Here HDBSCAN and the engine as it ships group about as well.** With the setting of the highest silhouette, chosen without the answers, HDBSCAN reaches an ARI of 0.87, as the engine does since its floor of [#109](https://github.com/raulilma/benang-merah/issues/109) (0.874 against 0.866). It scores higher in four of the five samples, but above the engine in only 58 of the 100 runs with a tenth left out, and both keep their groups about as well when texts are left out (stability 0.97). With the setting from the validation split, (3, 1, eom), which is also its best on these samples, it reaches 0.88. k-means with the k of the highest silhouette does about as well (0.86), but moves more (0.84). The engine reaches 0.86 at the translation threshold, and 0.88 at its best threshold, 0.35. As it ships, its search settles at 0.28 to 0.33. Before the floor it settled at 0.25 to 0.29, linked different sentences, as [Grouping](#grouping) shows, and scored 0.79. HDBSCAN leaves more texts alone: 39 of 480 on average, against 22 for the engine as it ships. With scikit-learn's defaults, (5, 5, eom), it leaves 148 texts alone and falls to 0.60.

### Results on the synthetic Wikithon

The 67 proposals the engine groups, scored against the intended ideas of the 63 that are not noise. Unique voices include the 3 proposals the engine lists without grouping them. The middle 95% of the ARI comes from the 100 runs with a tenth left out.

<!-- table: methods_synthetic -->
| Method | Settings chosen | Settings | ARI | ARI with a tenth left out (middle 95%) | Groups | Unique voices | Stability | Runs above the engine |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Engine** | as it ships: `auto`, from the data | threshold 0.28 | 0.16 | 0.13 to 0.19 | 15 | 34 | 0.98 | n/a |
| Engine | translation threshold, NusaX validation | threshold 0.32 | 0.14 | 0.10 to 0.17 | 11 | 44 | 0.99 | 1 |
| Engine | best on this set, with the answers | threshold 0.09 | 0.42 | 0.35 to 0.49 | 14 | 4 | 0.88 | 100 |
| HDBSCAN | scikit-learn's defaults | (5, 5, eom) | 0.15 | 0.00 to 0.25 | 2 | 44 | 0.22 | 24 |
| HDBSCAN | highest silhouette | (2, 1, eom) | 0.25 | 0.20 to 0.31 | 16 | 22 | 0.92 | 100 |
| HDBSCAN | best on NusaX validation | (3, 1, eom) | 0.26 | 0.19 to 0.36 | 7 | 26 | 0.83 | 99 |
| HDBSCAN | best on this set, with the answers | (5, 1, eom) | 0.27 | 0.00 to 0.36 | 4 | 24 | 0.73 | 88 |
| k-means | highest silhouette | k = 33 | 0.17 | 0.15 to 0.34 | 25 | 11 | 0.63 | 95 |
| k-means | best on this set, with the answers | k = 17 | 0.34 | 0.22 to 0.38 | 17 | 3 | 0.46 | 100 |

**Here HDBSCAN groups better than the engine as it ships.** HDBSCAN with the setting of the highest silhouette, (2, 1, eom), scores 0.25 against 0.16, and above the engine in all 100 runs. With the setting from the NusaX validation split, (3, 1, eom), it scores 0.26, above the engine in 99 of the runs, with 7 groups and 26 unique voices. Even k-means with the k of the highest silhouette scores about as well as the engine on the whole set (0.17), and above it in 95 of the runs. The engine's floor keeps it from linking proposals that are no closer than unrelated sentences, and here that leaves 34 proposals on their own, against 22 for HDBSCAN by silhouette, though its groups barely move when proposals are left out (stability 0.98). Before the floor it chose 0.18 and scored 0.29, more than any of the 112 HDBSCAN settings in the sweep: the best, (5, 1, eom), found with the answers, reaches 0.27 with 4 groups, and moves a lot when proposals are left out (stability 0.73). The engine itself reaches 0.42 at its best threshold, 0.09, far below its floor, but that threshold was found with the answers.

### HDBSCAN across its settings

ARI with `eom`, by the smallest group size, with `min_samples` 1 and with `min_samples` the same as `min_cluster_size`, which is what scikit-learn and BERTopic use when it is not set. Unique voices in brackets: means of the 480 NusaX texts, and of the 70 synthetic proposals with text.

<!-- table: methods_sweep -->
| `min_cluster_size` | NusaX, `min_samples` 1 | Synthetic, `min_samples` 1 | NusaX, `min_samples` the same | Synthetic, `min_samples` the same |
| --- | ---: | ---: | ---: | ---: |
| 2 | 0.86 (40) | 0.25 (22) | 0.86 (40) | 0.25 (22) |
| 3 | 0.88 (37.6) | 0.26 (26) | 0.85 (60.4) | 0.19 (38) |
| 4 | 0.87 (40.6) | 0.26 (26) | 0.77 (100.6) | 0.13 (43) |
| 5 | 0.81 (51.8) | 0.27 (24) | 0.60 (147.8) | 0.15 (44) |
| 6 | 0.71 (93.4) | 0.20 (23) | 0.38 (243.8) | 0.00 (70) |
| 8 | 0.13 (144.2) | 0.20 (23) | 0.05 (324) | 0.00 (70) |
| 10 | 0.12 (142.6) | 0.20 (23) | 0.05 (345.6) | 0.00 (70) |

HDBSCAN needs small settings here. Every setting chosen by silhouette or on the validation split has `min_samples` 1, where HDBSCAN works on the single linkage tree of the distances; what sets it apart from the engine then is how it picks groups from the tree, each branch where it holds together longest rather than one threshold for every group. Larger values of either setting leave more and more proposals as noise. With a smallest group of 10, BERTopic's smallest topic, and `min_samples` 10, it groups none of the synthetic proposals, and leaves 346 of 480 NusaX texts alone (ARI 0.05). `leaf` selection changes the best score of the sweep by less than 0.01 on either set.

### What the comparison means, and what it does not

- On NusaX translations, HDBSCAN without the answers and the engine as it ships now group about as well (0.87), and keep their groups about as well when proposals are left out. Before the floor of [#109](https://github.com/raulilma/benang-merah/issues/109), HDBSCAN led (0.87 against 0.79), so the gap lay in where the engine's search settled, not in the way it groups. The engine's own average linkage still does a little better at its best threshold (0.88).
- On proposals that share an idea in other words, HDBSCAN now groups better than the engine as it ships (0.25 against 0.16), and both are far from the engine's best threshold for that set (0.42). That threshold, 0.09, is far below the floor: many of the synthetic proposals that share an idea are no closer than unrelated sentences, and the floor gives up those links so as not to link proposals that share nothing ([Groups and the threshold](../engine/README.md#groups-and-the-threshold)). The best thresholds of the two sets point in opposite directions, 0.35 on NusaX (stricter than the engine's choice) and 0.09 on the synthetic Wikithon (looser), so no single change of start would fix both.
- HDBSCAN leaves more texts as unique voices on NusaX (39 of 480 against 22), each of them a translation it did not place, and the engine as it ships leaves more on the synthetic Wikithon (34 against 22). A unique voice is shown with the same care as a group, but a proposal left alone by mistake loses the company of those who said the same.
- This is one model on one machine, NusaX translations of reviews, and 63 invented proposals. Whether the engine should switch to HDBSCAN is a question for proposals that speakers have labelled by idea, and [#120](https://github.com/raulilma/benang-merah/issues/120) keeps it open.

## Choosing the grouping rule

The floor of [#109](https://github.com/raulilma/benang-merah/issues/109) stopped unrelated proposals from forming groups, and it made the engine much more careful on the synthetic Wikithon: pair precision rose from 0.73 to 0.86 and pair recall fell from 0.20 to 0.10, and HDBSCAN now scores above it there ([grouping methods](#grouping-methods)). [#136](https://github.com/raulilma/benang-merah/issues/136) set out how to choose the rule before anything ran: four criteria, written in the issue, read as the `rules` step of the evaluation says in [code](../eval/src/benang_merah_eval/rules.py) that was committed before its first run.

### The criteria, fixed before the run

1. **No invented groups.** On every input with no structure, no group larger than 2, and at most 10% of the proposals in pairs. The inputs are 40 invented proposals, each on a topic of its own ([`responses.unrelated.jsonl`](../data/synthetic/README.md#files)), 10 versions of them with their words shuffled across them (each keeps its number of words), and 10 with the proposals in a shuffled order, each run through the engine's whole pipeline. The first 10 and 19 of them, too few to centre, are reported but not judged.
2. **Copies stay together.** Every set of identical proposals forms one group: 2, 10 and 30 copies of one invented proposal, and the two near copies the engine flags in the synthetic Wikithon.
3. **Translations still group.** The NusaX grouping score, the mean ARI of the five test samples of [c. Grouping](#c-grouping) (focus languages, centred), does not fall below that of the rule as shipped, 0.866.
4. **Then, the synthetic Wikithon.** Among the rules that meet 1 to 3, the higher pair F1 wins: the harmonic mean of pair precision and pair recall, which are reported too. A difference inside the bootstrap interval is a tie, and a tie goes to the simpler rule and to the one already shipped. The interval is a percentile bootstrap over the 63 scored proposals, with 10,000 resamples drawn with the fixed seed and shared by every rule; each rule's groups stay as it drew them on the whole set, and a pair of two draws of one proposal does not count. A candidate beats the shipped rule only when the 95% interval of its pair F1 minus the shipped rule's, on the same resamples, lies wholly above zero.

The engine changes only for a candidate that meets 1 to 3 and beats the shipped rule in that way.

### The candidates

Every rule keeps copies together, as the engine does since #109, and every rule runs on the vectors the engine groups on (`e5-small`, centred from 20 proposals up). Simplest first:

- **The floor as shipped.** The search starts from the data and never goes below the 99th percentile of the similarity of different NusaX sentences in different languages (validation split, focus languages): 0.28 on centred vectors and 0.90 on raw ones.
- **Floors at other percentiles** of the same pairs: the 95th (0.20), 97.5th (0.24), 99.5th (0.31) and 99.9th (0.38), and on raw vectors the same percentiles (0.89 to 0.91).
- **The chance check** that [#119](https://github.com/raulilma/benang-merah/issues/119) asks for, with the floor as shipped and with no floor (the search as before #109). It counts the pairs of proposals, copies apart, that reach the model's floor, whichever search follows, and compares them with what different NusaX sentences would give: on the validation split, 1.98% of the pairs of different sentences in one language reach 0.28, and 1.01% of those in two languages (on raw vectors, below 20 proposals, 6.23% and 1.00% reach 0.90). When a Poisson count with that mean reaches as many with a probability of 5% or more, the proposals look no more alike than chance, and the rule forms no group at all, though copies still share one.
- **A floor from each set's own words**, as #119 suggests. The words of its proposals are shuffled across them, within each language, five times; the shuffled proposals are embedded and centred as the engine does, and the floor is the 99th percentile of their similarities, rounded to 0.01.
- **HDBSCAN** with the setting chosen on the NusaX validation split for the [grouping methods](#grouping-methods), (3, 1, eom), on the engine's distance with copies at distance 0. Noise is a unique voice.

The search with no floor at all, as before #109, runs as a reference.

### How each rule did

Criteria 1 to 3. A version passes criterion 1 when it has no group larger than 2 and at most 4 of its 40 proposals in pairs; the worst version is the one with the largest group, then the most pairs.

<!-- table: rules_criteria -->
| Rule | Floor, centred | 40 unrelated proposals | Words shuffled: versions that pass | Order shuffled: versions that pass | Copies together | NusaX ARI | Meets 1 to 3 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Floor as shipped** (99th percentile) | 0.28 | 4 pairs (8 of 40) | 4 of 10; worst: 1 pair (2 of 40), a group of 5 | 0 of 10; worst: 4 pairs (8 of 40) | yes | 0.866 | no |
| Floor at the 95th percentile | 0.20 | 6 pairs (12 of 40), 2 larger groups, the largest of 7 | 0 of 10; worst: 3 pairs (6 of 40), a group of 6 | 0 of 10; worst: 6 pairs (12 of 40), 2 larger groups, the largest of 7 | yes | 0.791 | no |
| Floor at the 97.5th percentile | 0.24 | 3 pairs (6 of 40), 2 larger groups, the largest of 4 | 1 of 10; worst: 2 pairs (4 of 40), 2 larger groups, the largest of 5 | 0 of 10; worst: 3 pairs (6 of 40), 2 larger groups, the largest of 4 | yes | 0.822 | no |
| Floor at the 99.5th percentile | 0.31 | 4 pairs (8 of 40) | 7 of 10; worst: 2 pairs (4 of 40), a group of 3 | 0 of 10; worst: 4 pairs (8 of 40) | yes | 0.874 | no |
| Floor at the 99.9th percentile | 0.38 | 2 pairs (4 of 40) | 9 of 10; worst: a group of 3 | 10 of 10; worst: 2 pairs (4 of 40) | yes | 0.868 | no |
| Floor as shipped, and the chance check | 0.28 | none | 10 of 10; worst: none | 10 of 10; worst: none | yes | 0.866 | yes |
| No floor, and the chance check | none | none | 10 of 10; worst: none | 10 of 10; worst: none | yes | 0.791 | no |
| Floor from each set's shuffled words | each set's own | 5 pairs (10 of 40) | 2 of 10; worst: 3 pairs (6 of 40), a group of 5 | 0 of 10; worst: 3 pairs (6 of 40), 2 larger groups, the largest of 4 | yes | 0.865 | no |
| HDBSCAN (3, 1, eom) | none | 4 larger groups, the largest of 15 | 0 of 10; worst: 2 larger groups, the largest of 20 | 0 of 10; worst: 4 larger groups, the largest of 15 | yes | 0.882 | no |
| No floor, as before #109 (reference) | none | 9 pairs (18 of 40), 4 larger groups, the largest of 9 | 0 of 10; worst: 7 pairs (14 of 40), 5 larger groups, the largest of 9 | 0 of 10; worst: 9 pairs (18 of 40), 4 larger groups, the largest of 9 | yes | 0.791 | reference |

The synthetic Wikithon: the 63 scored proposals, with 95% bootstrap intervals in brackets. Unique voices include the 3 proposals the engine lists without grouping them.

<!-- table: rules_synthetic -->
| Rule | Threshold | Groups | Unique voices | Pair precision | Pair recall | Pair F1 | F1 minus the shipped rule | ARI |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Floor as shipped** (99th percentile) | 0.28 | 15 | 34 | 0.86 (0.50 to 1.00) | 0.10 (0.04 to 0.18) | 0.18 (0.07 to 0.30) | n/a | 0.16 (0.06 to 0.28) |
| Floor at the 95th percentile | 0.20 | 19 | 19 | 0.73 (0.46 to 0.95) | 0.17 (0.09 to 0.28) | 0.27 (0.15 to 0.42) | +0.092 (+0.008 to +0.214) | 0.25 (0.12 to 0.39) |
| Floor at the 97.5th percentile | 0.25 | 17 | 29 | 0.85 (0.52 to 1.00) | 0.12 (0.05 to 0.22) | 0.21 (0.09 to 0.36) | +0.035 (-0.003 to +0.123) | 0.19 (0.08 to 0.33) |
| Floor at the 99.5th percentile | 0.31 | 12 | 42 | 1.00 (1.00 to 1.00) | 0.08 (0.03 to 0.16) | 0.15 (0.05 to 0.28) | -0.025 (-0.095 to +0.006) | 0.14 (0.05 to 0.26) |
| Floor at the 99.9th percentile | 0.39 | 8 | 52 | 1.00 (1.00 to 1.00) | 0.04 (0.01 to 0.10) | 0.09 (0.01 to 0.18) | -0.094 (-0.195 to -0.016) | 0.08 (0.01 to 0.17) |
| Floor as shipped, and the chance check | n/a | 2 | 66 | n/a | 0.00 (0.00 to 0.00) | 0.00 (0.00 to 0.00) | -0.179 (-0.305 to -0.071) | 0.00 (0.00 to 0.00) |
| No floor, and the chance check | n/a | 2 | 66 | n/a | 0.00 (0.00 to 0.00) | 0.00 (0.00 to 0.00) | -0.179 (-0.305 to -0.071) | 0.00 (0.00 to 0.00) |
| Floor from each set's shuffled words | 0.22 | 18 | 25 | 0.81 (0.50 to 1.00) | 0.14 (0.06 to 0.24) | 0.24 (0.11 to 0.38) | +0.058 (-0.004 to +0.172) | 0.22 (0.10 to 0.36) |
| HDBSCAN (3, 1, eom) | n/a | 7 | 26 | 0.38 (0.22 to 0.59) | 0.27 (0.13 to 0.44) | 0.31 (0.17 to 0.47) | +0.134 (+0.008 to +0.270) | 0.26 (0.11 to 0.42) |
| No floor, as before #109 (reference) | 0.18 | 19 | 16 | 0.73 (0.47 to 0.94) | 0.20 (0.10 to 0.33) | 0.31 (0.17 to 0.47) | +0.135 (+0.030 to +0.260) | 0.29 (0.15 to 0.45) |

The engine's groups of the synthetic Wikithon at fixed thresholds, and where each rule with a threshold lands. HDBSCAN draws no threshold, and the two rules with the chance check form no group here.

<!-- table: rules_thresholds -->
| Threshold | Rules that land here | Groups | Unique voices | ARI | Pair precision | Pair recall | Pair F1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.05 |  | 12 | 3 | 0.38 | 0.47 | 0.40 | 0.43 |
| 0.09 | best ARI, found with the answers | 14 | 4 | 0.42 | 0.56 | 0.40 | 0.47 |
| 0.10 |  | 15 | 5 | 0.42 | 0.58 | 0.38 | 0.46 |
| 0.15 |  | 21 | 10 | 0.31 | 0.73 | 0.22 | 0.34 |
| 0.18 | No floor, as before #109 (reference) | 19 | 16 | 0.29 | 0.73 | 0.20 | 0.31 |
| 0.20 | Floor at the 95th percentile | 19 | 19 | 0.25 | 0.73 | 0.17 | 0.27 |
| 0.22 | Floor from each set's shuffled words | 18 | 25 | 0.22 | 0.81 | 0.14 | 0.24 |
| 0.25 | Floor at the 97.5th percentile | 17 | 29 | 0.19 | 0.85 | 0.12 | 0.21 |
| 0.28 | **Floor as shipped** (99th percentile) | 15 | 34 | 0.16 | 0.86 | 0.10 | 0.18 |
| 0.30 |  | 13 | 39 | 0.15 | 0.94 | 0.09 | 0.16 |
| 0.31 | Floor at the 99.5th percentile | 12 | 42 | 0.14 | 1.00 | 0.08 | 0.15 |
| 0.35 |  | 9 | 49 | 0.11 | 1.00 | 0.06 | 0.12 |
| 0.39 | Floor at the 99.9th percentile | 8 | 52 | 0.08 | 1.00 | 0.04 | 0.09 |
| 0.40 |  | 8 | 52 | 0.08 | 1.00 | 0.04 | 0.09 |

### The decision

**No candidate meets the criteria and beats the rule as shipped, so the engine keeps the floor as shipped.**

- **Only the chance check keeps every input with no structure free of groups, and it finds no structure in the synthetic Wikithon either.** In the synthetic Wikithon, 33 of the 2,209 pairs of proposals reach the floor of 0.28, where different NusaX sentences would bring 31 (among the 40 unrelated proposals, 9 against 15). So both rules with the check leave every synthetic proposal on its own, and their pair F1 is 0. On NusaX translations the check finds structure easily (2,794 to 3,307 pairs at the floor in each sample, against 1,344 by chance), so the floor with the check groups NusaX exactly as shipped (0.866). It is the only rule that meets 1 to 3, and its pair F1 lies 0.18 below the shipped rule's, outside the interval.
- **The floor as shipped fails criterion 1 itself.** The 40 unrelated proposals form 4 pairs, 8 of the 40, where the criterion allows 4 proposals. In 6 of the 10 versions with shuffled words it forms a group larger than 2, up to 5, or too many pairs.
- **Every other rule fails criterion 1 too.** The floor at the 99.9th percentile comes closest: 2 pairs among the 40, in every order, but a group of 3 in one version with shuffled words. HDBSCAN puts 15 of the 40 unrelated proposals in one group.
- **Two candidates beat the shipped rule on pair F1, and both invent groups.** The floor at the 95th percentile (0.20) reaches 0.27 against 0.18, and HDBSCAN 0.31, both outside the interval. The lower floor also fails criterion 3 (NusaX 0.791); HDBSCAN groups NusaX best of all (0.882). The reference, with no floor, scores 0.31 as well, and fails criteria 1 and 3.
- **The others tie with the shipped rule or score below it.** The floor at the 97.5th percentile (0.035 higher, interval from 0.003 lower to 0.123 higher) and the floor from each set's own words (0.058 higher, from 0.004 lower to 0.172 higher) tie, and both fail criteria 1 and 3 (NusaX 0.822 and 0.865, the second just below 0.866). The floors at the 99.5th and 99.9th percentiles group NusaX a little better (0.874 and 0.868) and the synthetic set worse (pair F1 0.15, a tie, and 0.09).
- **How "shuffled versions" is read does not change this.** With the 40 unrelated proposals alone, criterion 1 holds for the floor at the 99.9th percentile as well, but its pair F1 is 0.09, below the shipped rule's outside the interval.

### The other models, each with its own floor

The candidates above were drawn on `e5-small`'s vectors. [#118](https://github.com/raulilma/benang-merah/issues/118) gave every other language model in the registry a floor of its own by the same rule, the 99th percentile of the similarity of different NusaX sentences in different languages (validation split, focus languages, from [`threshold.json`](../eval/results/threshold.json)), and applied the same criteria to each model as it ships, with that floor. Criterion 3 keeps `e5-small`'s bar of 0.866, and each model's pair F1 is compared with `e5-small`'s on the same resamples. The four models of #118 ran on GitHub's Linux runner through the [eval workflow](../.github/workflows/eval.yml), each in a job of its own, and `e5-small` on the Mac described under cost; every result records its CPU. Their floors were measured on the Mac, and the percentiles measured on each runner round to the same floors, which the step checks before it draws a group. The four larger models of [#147](https://github.com/raulilma/benang-merah/issues/147) ran the same way, with floors from their own runs on the runner, and `e5-large-instruct` and `qwen3-600m` with their task instruction, and so did the four smaller models of [#302](https://github.com/raulilma/benang-merah/issues/302), with no prefix. `e5-small-fp32`, the full precision file of `e5-small`, has `e5-small`'s floors ([the same groups on every CPU](#the-same-groups-on-every-cpu)); it ran on the runner too, and grouped NusaX and the synthetic Wikithon there exactly as on the Mac.

<!-- table: rules_models_criteria -->
| Model | Floor, centred | Floor, raw | 40 unrelated proposals | Words shuffled: versions that pass | Order shuffled: versions that pass | Copies together | NusaX ARI | Meets 1 to 3 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `e5-small` (default) | 0.28 | 0.90 | 4 pairs (8 of 40) | 4 of 10; worst: 1 pair (2 of 40), a group of 5 | 0 of 10; worst: 4 pairs (8 of 40) | yes | 0.866 | no |
| `e5-small-fp32` | 0.28 | 0.90 | 4 pairs (8 of 40) | 5 of 10; worst: a group of 4 | 0 of 10; worst: 4 pairs (8 of 40) | yes | 0.871 | no |
| `minilm-l12` | 0.41 | 0.69 | 2 pairs (4 of 40) | 9 of 10; worst: 3 pairs (6 of 40) | 10 of 10; worst: 2 pairs (4 of 40) | yes | 0.487 | no |
| `labse` | 0.28 | 0.48 | 4 pairs (8 of 40) | 10 of 10; worst: 2 pairs (4 of 40) | 0 of 10; worst: 4 pairs (8 of 40) | yes | 0.852 | no |
| `e5-base` | 0.25 | 0.89 | 2 pairs (4 of 40), 2 larger groups, the largest of 6 | 2 of 10; worst: 1 pair (2 of 40), 2 larger groups, the largest of 6 | 0 of 10; worst: 2 pairs (4 of 40), 2 larger groups, the largest of 6 | yes | 0.839 | no |
| `bge-m3` | 0.23 | 0.64 | 6 pairs (12 of 40) | 9 of 10; worst: 3 pairs (6 of 40) | 0 of 10; worst: 6 pairs (12 of 40) | yes | 0.857 | no |
| `e5-large` | 0.26 | 0.90 | 3 pairs (6 of 40), 2 larger groups, the largest of 6 | 7 of 10; worst: 1 pair (2 of 40), a group of 4 | 0 of 10; worst: 3 pairs (6 of 40), 2 larger groups, the largest of 6 | yes | 0.863 | no |
| `e5-large-instruct` | 0.26 | 0.90 | 5 pairs (10 of 40) | 10 of 10; worst: 2 pairs (4 of 40) | 0 of 10; worst: 5 pairs (10 of 40) | yes | 0.834 | no |
| `arctic-l-v2` | 0.23 | 0.54 | 8 pairs (16 of 40) | 10 of 10; worst: 1 pair (2 of 40) | 0 of 10; worst: 8 pairs (16 of 40) | yes | 0.811 | no |
| `qwen3-600m` | 0.27 | 0.59 | 5 pairs (10 of 40) | 10 of 10; worst: 2 pairs (4 of 40) | 0 of 10; worst: 5 pairs (10 of 40) | yes | 0.760 | no |
| `gte-base` | 0.29 | 0.66 | 4 pairs (8 of 40) | 10 of 10; worst: 1 pair (2 of 40) | 0 of 10; worst: 4 pairs (8 of 40) | yes | 0.840 | no |
| `arctic-m-v2` | 0.20 | 0.55 | 5 pairs (10 of 40), a group of 3 | 5 of 10; worst: 5 pairs (10 of 40) | 0 of 10; worst: 5 pairs (10 of 40), a group of 3 | yes | 0.841 | no |
| `granite-97m` | 0.29 | 0.88 | 6 pairs (12 of 40), a group of 3 | 9 of 10; worst: 3 pairs (6 of 40) | 0 of 10; worst: 6 pairs (12 of 40), a group of 3 | yes | 0.674 | no |
| `mpnet-base` | 0.45 | 0.76 | 2 pairs (4 of 40) | 10 of 10; worst: 2 pairs (4 of 40) | 10 of 10; worst: 2 pairs (4 of 40) | yes | 0.531 | no |

No other model meets criteria 1 to 3 either:

- **Every model but `mpnet-base` invents more groups among unrelated proposals than criterion 1 allows.** `mpnet-base`, from [#302](https://github.com/raulilma/benang-merah/issues/302), is the only model that meets criterion 1: it pairs up 4 of the 40 unrelated proposals, as many as the criterion allows, and every shuffled version passes, with at most 2 pairs. `e5-small-fp32` pairs up 8 of the 40, as `e5-small` does. Of the others, `minilm-l12` comes closest to the criterion: 2 pairs among the 40 unrelated proposals, every shuffled order passes, and one version with shuffled words has 3 pairs. `labse` and `bge-m3` pair up 8 and 12 of the 40, and `e5-base` forms 2 pairs and 2 larger groups, the largest of 6. Of the models of [#147](https://github.com/raulilma/benang-merah/issues/147), `e5-large` forms 3 pairs and 2 larger groups, the largest of 6, `e5-large-instruct` and `qwen3-600m` pair up 10 of the 40 each, and `arctic-l-v2` 16, more than any other model. Of the other models of #302, `gte-base` pairs up 8 of the 40, as `e5-small` does, `arctic-m-v2` forms 5 pairs and a group of 3, and `granite-97m` 6 pairs and a group of 3.
- **Every model keeps copies together.**
- **Only `e5-small-fp32` groups NusaX translations as well as `e5-small`** (0.871), as the same model should. Of the others `e5-large` comes closest (0.863), then `bge-m3` (0.857), `labse` (0.852), `arctic-m-v2` (0.841), `gte-base` (0.840), `e5-base` (0.839), `e5-large-instruct` (0.834), `arctic-l-v2` (0.811) and `qwen3-600m` (0.760); `granite-97m`, `mpnet-base` and `minilm-l12` fall far behind (0.674, 0.531 and 0.487).

<!-- table: rules_models_synthetic -->
| Model | Threshold | Groups | Unique voices | Pair precision | Pair recall | Pair F1 | F1 minus `e5-small` | ARI |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `e5-small` (default) | 0.28 | 15 | 34 | 0.86 (0.50 to 1.00) | 0.10 (0.04 to 0.18) | 0.18 (0.07 to 0.30) | n/a | 0.16 (0.06 to 0.28) |
| `e5-small-fp32` | 0.28 | 15 | 33 | 0.74 (0.36 to 1.00) | 0.09 (0.03 to 0.18) | 0.17 (0.06 to 0.30) | -0.012 (-0.074 to +0.041) | 0.15 (0.05 to 0.27) |
| `minilm-l12` | 0.41 | 13 | 40 | 0.59 (0.17 to 1.00) | 0.06 (0.01 to 0.12) | 0.10 (0.02 to 0.21) | -0.078 (-0.194 to +0.019) | 0.09 (0.01 to 0.20) |
| `labse` | 0.28 | 16 | 33 | 0.86 (0.53 to 1.00) | 0.11 (0.04 to 0.20) | 0.19 (0.07 to 0.33) | +0.009 (-0.105 to +0.129) | 0.17 (0.06 to 0.31) |
| `e5-base` | 0.26 | 15 | 27 | 0.44 (0.17 to 0.83) | 0.11 (0.04 to 0.20) | 0.18 (0.07 to 0.31) | -0.001 (-0.096 to +0.117) | 0.15 (0.04 to 0.28) |
| `bge-m3` | 0.24 | 17 | 24 | 0.80 (0.52 to 1.00) | 0.18 (0.09 to 0.31) | 0.30 (0.15 to 0.46) | +0.119 (+0.002 to +0.243) | 0.27 (0.13 to 0.43) |
| `e5-large` | 0.26 | 13 | 30 | 0.71 (0.37 to 0.96) | 0.16 (0.06 to 0.30) | 0.26 (0.11 to 0.44) | +0.083 (-0.038 to +0.224) | 0.24 (0.09 to 0.41) |
| `e5-large-instruct` | 0.26 | 17 | 17 | 0.90 (0.70 to 1.00) | 0.29 (0.18 to 0.42) | 0.44 (0.29 to 0.58) | +0.258 (+0.114 to +0.405) | 0.41 (0.27 to 0.56) |
| `arctic-l-v2` | 0.26 | 18 | 24 | 0.78 (0.48 to 1.00) | 0.16 (0.07 to 0.27) | 0.26 (0.13 to 0.41) | +0.080 (-0.062 to +0.226) | 0.24 (0.11 to 0.38) |
| `qwen3-600m` | 0.28 | 20 | 18 | 0.59 (0.35 to 0.85) | 0.15 (0.07 to 0.26) | 0.24 (0.12 to 0.38) | +0.060 (-0.071 to +0.205) | 0.21 (0.09 to 0.35) |
| `gte-base` | 0.29 | 17 | 28 | 0.86 (0.58 to 1.00) | 0.14 (0.06 to 0.24) | 0.24 (0.11 to 0.39) | +0.060 (-0.056 to +0.203) | 0.22 (0.10 to 0.36) |
| `arctic-m-v2` | 0.20 | 18 | 23 | 0.79 (0.48 to 1.00) | 0.15 (0.07 to 0.26) | 0.25 (0.12 to 0.40) | +0.073 (-0.032 to +0.195) | 0.23 (0.10 to 0.38) |
| `granite-97m` | 0.29 | 20 | 21 | 0.58 (0.23 to 0.88) | 0.12 (0.04 to 0.24) | 0.19 (0.07 to 0.37) | +0.015 (-0.129 to +0.184) | 0.17 (0.04 to 0.34) |
| `mpnet-base` | 0.45 | 12 | 44 | 0.77 (0.27 to 1.00) | 0.06 (0.01 to 0.12) | 0.10 (0.02 to 0.22) | -0.076 (-0.192 to +0.008) | 0.09 (0.01 to 0.20) |

**`e5-large-instruct` and `bge-m3` find more of the shared ideas than `e5-small`, outside the interval, but both fail criteria 1 and 3.** `e5-large-instruct` links almost three times as many of the pairs that share an idea (pair recall 0.29 against 0.10), at a higher pair precision (0.90 against 0.86), and its pair F1 lies 0.258 above `e5-small`'s, with an interval from 0.114 to 0.405 above. `bge-m3`, at about the same pair precision (0.80), links almost twice as many (pair recall 0.18), and its pair F1 lies 0.119 above, with an interval from 0.002 to 0.243 above. Both cost more. `bge-m3` takes 587 MB to download, a peak of 1,489 MB and 56.7 s for 1,000 sentences with 2 threads, against 135 MB, 638 MB and 7.3 s for `e5-small` on the Mac ([cost](#cost)); `e5-large-instruct` takes 2,253 MB to download, a peak of 2,459 MB and 46 times as long as `e5-small` on the same runner. `e5-large`, `arctic-l-v2`, `arctic-m-v2`, `qwen3-600m`, `gte-base` and `granite-97m` score higher too (0.083, 0.080, 0.073, 0.060, 0.060 and 0.015 above), but within the interval, so they tie with `e5-small`, as `e5-small-fp32`, `labse` and `e5-base` do, and so do `minilm-l12` and `mpnet-base`, whose lower pair F1 lies within the interval. So by the criteria of #136 no model replaces `e5-small`'s groups, and this comparison does not change the default model, which has conditions of its own ([default model](#default-model)). The synthetic Wikithon was written for this repository, so a lead on it is weak evidence, and a model that needs a bigger server is a hosting decision that this set cannot make.

**With every model, the chance check of [#119](https://github.com/raulilma/benang-merah/issues/119) finds no structure among the 40 unrelated proposals or their shuffled versions.** For each model, the evaluation counts how often pairs of different NusaX sentences reach its floor, in one language and in two (validation split, focus languages, centred, as for `e5-small` in [the candidates](#the-candidates)), and the registry keeps both shares next to the floor. The check counts the pairs of proposals at or above the floor against what those shares would bring by chance:

<!-- table: rules_models_chance -->
| Model | Different sentences at the floor, one language | In two languages | 40 unrelated proposals: pairs at the floor | Shuffled versions with structure | First 10 and 19, not centred, with structure | Synthetic Wikithon: pairs at the floor |
| --- | --- | --- | --- | --- | --- | --- |
| `e5-small` (default) | 1.98% | 1.01% | 9 against 15.5: no more than chance | 0 of 20 | neither | 33 against 31.0: no more than chance |
| `e5-small-fp32` | 1.94% | 0.93% | 8 against 15.2: no more than chance | 0 of 20 | neither | 35 against 29.6: no more than chance |
| `minilm-l12` | 1.77% | 0.96% | 2 against 13.8: no more than chance | 0 of 20 | neither | 19 against 28.5: no more than chance |
| `labse` | 1.77% | 1.00% | 5 against 13.8: no more than chance | 0 of 20 | neither | 42 against 29.0: structure |
| `e5-base` | 2.83% | 1.01% | 23 against 22.1: no more than chance | 0 of 20 | both | 77 against 38.7: structure |
| `bge-m3` | 2.03% | 1.09% | 6 against 15.8: no more than chance | 0 of 20 | neither | 70 against 32.4: structure |
| `e5-large` | 2.27% | 0.91% | 24 against 17.7: no more than chance | 0 of 20 | the 19 | 63 against 32.3: structure |
| `e5-large-instruct` | 1.84% | 1.00% | 6 against 14.4: no more than chance | 0 of 20 | neither | 90 against 29.6: structure |
| `arctic-l-v2` | 2.23% | 0.97% | 10 against 17.4: no more than chance | 0 of 20 | neither | 92 against 32.7: structure |
| `qwen3-600m` | 1.68% | 1.01% | 7 against 13.1: no more than chance | 0 of 20 | neither | 83 against 28.3: structure |
| `gte-base` | 1.31% | 0.96% | 4 against 10.2: no more than chance | 0 of 20 | neither | 50 against 24.4: structure |
| `arctic-m-v2` | 2.32% | 1.00% | 11 against 18.1: no more than chance | 0 of 20 | neither | 73 against 33.9: structure |
| `granite-97m` | 1.81% | 1.00% | 14 against 14.1: no more than chance | 0 of 20 | neither | 61 against 29.3: structure |
| `mpnet-base` | 1.71% | 0.94% | 2 against 13.4: no more than chance | 0 of 20 | neither | 18 against 27.7: no more than chance |

No model's check finds more pairs at the floor than chance among the 40 unrelated proposals, or in any of the 20 shuffled versions, so with the check no model would form a group there, and every model would meet criteria 1 and 2. Below 20 proposals the engine does not centre, so the first 10 and 19 are checked on raw vectors, against the raw shares, and there the check finds structure in both with `e5-base` and in the 19 with `e5-large`, whose raw vectors put sentences in one language close whatever they say. In the synthetic Wikithon the check of `e5-small`, `e5-small-fp32`, `minilm-l12` and `mpnet-base` finds no more pairs at the floor than chance would bring, so it would leave every proposal on its own, while that of `labse`, `e5-base`, `bge-m3`, `e5-large`, `e5-large-instruct`, `arctic-l-v2`, `qwen3-600m`, `gte-base`, `arctic-m-v2` and `granite-97m` finds more, so their groups would stand. With the check, criterion 3 still holds only for `e5-small` and `e5-small-fp32`, as without it, since on NusaX the check finds structure in every sample and the groups are those of the floor.

### What this choice means, and what it does not

- On these sets, no rule tried both keeps unrelated proposals apart and finds the shared ideas of the synthetic Wikithon. Its proposals that share an idea are mostly no closer than unrelated sentences, so at the floor it holds about as many close pairs as chance gives, and the rules here that stop the chance pairs among unrelated proposals stop most of its own as well. The threshold that suits it best, 0.09 (ARI 0.42, found with the answers), lies far below the floor.
- The synthetic Wikithon was written for this repository to show how the tool works; it holds no real proposals. A rule tuned on it is weak evidence, and so is this choice: the criteria keep the floor as shipped because nothing beat it in a way they accept, not because it suits proposals that share an idea in other words. Deciding that needs proposals that speakers have labelled by idea, in the focus languages ([#120](https://github.com/raulilma/benang-merah/issues/120)).
- As a gate, the chance check of #119 would hide every group of the synthetic Wikithon. As a note next to the groups, which is what #119 asks for, it would say of this set what is true of it: at the floor, about as many pairs are close as chance would make. The engine now makes this check exactly as measured here, on every result, as a note that changes no group ([Compared with chance](../engine/README.md#compared-with-chance)).
- Each model on one machine, `e5-small` on the Mac and the others on GitHub's runner, with 63 invented proposals, 40 invented unrelated ones and NusaX translations. The intervals show how much a score depends on which proposals happen to be in the set, not how a rule moves on another CPU ([Results on other CPUs](../engine/README.md#results-on-other-cpus)).

## A second look at the closest proposals

The engine keeps one vector for each proposal and compares vectors. That is cheap, but it misses most of the pairs that share an idea in different words. A model that reads two proposals together sees both texts at once, and needs a model call for every pair. [#367](https://github.com/raulilma/benang-merah/issues/367) asked whether a small one, reading only the pairs that `e5-small` finds closest, groups better within what a community's small CPU server can run. The candidates, the data, the measures and what counts as passing were fixed in the issue before any run, and the [code](../eval/src/benang_merah_eval/second_look.py) that measures them was committed before its first run.

### The four candidates, and the file each runs from

- `mmarco-minilm` is [cross-encoder/mmarco-mMiniLMv2-L12-H384-v1](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1) (Apache 2.0), a **reranker**: it scores how well a passage answers a search query, which it learned from English questions and passages and their machine translations into 13 languages, Indonesian among them.
- `gte-reranker` is [Alibaba-NLP/gte-multilingual-reranker-base](https://huggingface.co/Alibaba-NLP/gte-multilingual-reranker-base) (Apache 2.0), a reranker for more than 70 languages, Indonesian and Javanese among them.
- `bge-reranker` is [BAAI/bge-reranker-v2-m3](https://huggingface.co/BAAI/bge-reranker-v2-m3) (Apache 2.0), a multilingual reranker built on `bge-m3`.
- `mdeberta-nli` is [MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7) (MIT), an **entailment model**: it says whether one text follows from another, contradicts it, or neither, which it learned in 27 languages, Indonesian among them.

None of them learned to say whether two proposals share an idea, and no card names Balinese, Banjar, Buginese or Madurese. Each card declares a licence that allows any use. Some of the data behind the models has narrower terms: [MS MARCO](https://microsoft.github.io/msmarco/), translated to train `mmarco-minilm`, is for non-commercial research (the card of `e5-small`, the default model, lists it too), and [XNLI](https://github.com/facebookresearch/XNLI/blob/main/LICENSE) and [ANLI](https://github.com/facebookresearch/anli/blob/main/LICENSE), behind `mdeberta-nli`, are CC BY-NC 4.0.

As in the engine's registry, each runs from the smallest ONNX file that still matches the model its authors published. A file matches when its scores for 400 pairs of NusaX validation sentences, half of them translations, correlate with the published model's at 0.98 or more (Pearson) on every CPU it was checked on, and an 8-bit file is checked on more than one kind. The 8-bit files of `gte-reranker` fall just short. Those of `mdeberta-nli` fall far short, and its 16-bit file does not load in ONNX Runtime.

<!-- table: second_look_files -->
| Candidate | File | Bits | Size (MB) | Lowest correlation | Runs that pass | Time for a pair, 4 threads (ms) | Used |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `mmarco-minilm` | `model_qint8_avx512_vnni.onnx` | 8 | 119 | 0.9969 | 5 of 5 | 6 to 23 | yes |
| `mmarco-minilm` | `model_quint8_avx2.onnx` | 8 | 119 | 0.9974 | 5 of 5 | 10 to 24 | no |
| `gte-reranker` | `model_quantized.onnx` | 8 | 341 | 0.9671 | 0 of 1 | 41 | no |
| `gte-reranker` | `model_uint8.onnx` | 8 | 341 | 0.9626 | 0 of 1 | 90 | no |
| `gte-reranker` | `model_fp16.onnx` | 16 | 629 | 1.0000 | 1 of 1 | 100 | yes |
| `bge-reranker` | `model_quantized.onnx` | 8 | 571 | 0.9982 | 5 of 5 | 52 to 197 | yes |
| `bge-reranker` | `model_uint8.onnx` | 8 | 571 | 0.9980 | 5 of 5 | 91 to 240 | no |
| `mdeberta-nli` | `model_quantized.onnx` | 8 | 339 | 0.4843 | 0 of 1 | 28 | no |
| `mdeberta-nli` | `model_uint8.onnx` | 8 | 338 | 0.5092 | 0 of 1 | 39 | no |
| `mdeberta-nli` | `model_fp16.onnx` | 16 | 559 | does not run | 0 of 1 | n/a | no |
| `mdeberta-nli` | `model.onnx` | 32 | 1,116 | 1.0000 | 1 of 1 | 59 | yes |

### How the engine would use one

1. `e5-small` embeds and centres the proposals as it does now, and the 10 nearest others of each proposal go to the second model. Copies share a group anyway, so they are not read against each other. The number was set by the cost: 1,000 proposals then give at most 10,000 pairs.
2. The second model reads each pair in both orders, and, where an author wrote in two languages, every text of one proposal with every text of the other. The score is the mean of its log-odds, for the entailment model those of entailment. No prompt or template is added.
3. One straight line puts these scores on the scale of `e5-small`'s similarity. It is drawn on 15,000 pairs of different NusaX sentences in different languages (validation split, focus languages): their median score lands on `e5-small`'s median for such pairs, and the 99th percentile on the engine's floor, 0.28, which is that percentile for `e5-small`. So the threshold is set the way the engine sets it, without the synthetic labels.
4. A pair that was read takes its score, and every other pair keeps `e5-small`'s similarity. The engine's own grouping does the rest: copies together, average linkage, and the automatic threshold, never below the floor.

A candidate **passes** when all of these hold:

1. Its pair F1 on the synthetic Wikithon lies above the shipped rule's, with the 95% interval of the difference wholly above zero.
2. Its pair precision is at least 0.80.
3. No guard is worse than with the shipped rule: the 40 unrelated proposals of [#136](https://github.com/raulilma/benang-merah/issues/136) and their shuffled versions, the copies, and the NusaX grouping, with Buginese and Madurese also on their own.
4. It peaks under 1 GB, with `e5-small` released before the second model loads.
5. It groups 1,000 proposals in under 10 minutes with 2 threads.

Every candidate ran on GitHub's runner, with the shipped rule measured again in the same job, because the 8-bit `e5-small` groups slightly differently on different CPUs. The intervals are percentile bootstraps over the 14 intended ideas, each drawn with all its proposals, since proposals that share an idea do not vary on their own (10,000 resamples, the same ones for everything compared). Eight of the ideas have five to nine proposals each and make up all 180 pairs with the same idea; the other six have one proposal each.

The synthetic proposals were written for this repository, so an outside set of Indonesian sentence pairs that people rated for relatedness would have been a better judge. None could be used. The Indonesian part of SemRel2024 is such a set, but [its terms](https://semantic-textual-relatedness.github.io/Terms/) allow only scientific or research use and forbid sharing the data; `id_sts` is a machine translation without a stated licence; and IndoNLI has entailment labels instead of ratings.

### How each did

**Without a threshold, no candidate ranks the pairs clearly better than `e5-small`.** For this table each candidate read all 1,953 pairs of the 63 scored proposals. Average precision says how near the top of a model's list the 180 pairs with the same idea come: 1 when they all come first, about 0.09 in a random order. `bge-reranker` reaches 0.48 against `e5-small`'s 0.43, a tie, since the interval of the difference spans zero. The other three rank the pairs worse, `mdeberta-nli` hardly better than a random order. `e5-large-instruct`, which compares vectors as `e5-small` does, ranks them best (0.65). The last two columns put every score on the engine's scale and count the pairs at the floor or above.

<!-- table: second_look_ranking -->
| Model | All pairs | Pairs in one language | Pairs in two languages | All pairs, minus `e5-small` | Same idea, at the floor or above | Different ideas, at the floor or above |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `e5-small` (the engine's) | 0.43 (0.35 to 0.61) | 0.31 (0.23 to 0.51) | 0.52 (0.43 to 0.70) | n/a | 20 of 180 | 5 of 1,773 |
| `e5-large-instruct` | 0.65 (0.55 to 0.82) | 0.51 (0.35 to 0.76) | 0.72 (0.64 to 0.86) | n/a | 69 of 180 | 15 of 1,773 |
| `mmarco-minilm` | 0.23 (0.18 to 0.43) | 0.14 (0.10 to 0.33) | 0.33 (0.28 to 0.54) | -0.20 (-0.34 to -0.02) | 6 of 180 | 7 of 1,773 |
| `gte-reranker` | 0.20 (0.16 to 0.37) | 0.14 (0.11 to 0.30) | 0.32 (0.26 to 0.54) | -0.23 (-0.34 to -0.09) | 7 of 180 | 13 of 1,773 |
| `bge-reranker` | 0.48 (0.41 to 0.66) | 0.37 (0.29 to 0.62) | 0.54 (0.47 to 0.71) | +0.05 (-0.04 to +0.16) | 113 of 180 | 241 of 1,773 |
| `mdeberta-nli` | 0.14 (0.11 to 0.23) | 0.12 (0.09 to 0.22) | 0.15 (0.12 to 0.26) | -0.29 (-0.45 to -0.18) | 7 of 180 | 21 of 1,773 |

The intervals reach further up than down because a resample holds only about nine of the 14 ideas, so a slightly larger share of its pairs have the same idea and average precision comes out a little higher. The difference compares two models on the same resamples.

**As the engine would use them, `bge-reranker` links more than twice as many of the pairs that share an idea, and the other three link fewer.** With `bge-reranker`, pair recall rises from 0.11 to 0.27, with more links in every one of the eight shared ideas, and 49 of its 52 links are right (pair precision 0.94). Pair F1 rises from 0.19 to 0.42, outside the interval over ideas and over proposals. The last two columns above show where this comes from: `bge-reranker` puts 113 of the 180 pairs with the same idea at the floor or above, and `e5-small` 20. It also puts 241 of the 1,773 pairs with different ideas there. Most of those stay out of the groups, because only the pairs on `e5-small`'s list are read, groups merge on the mean over all their members, and the automatic threshold settled above the floor, at 0.36. The shipped rule has two rows because the 8-bit `e5-small` grouped slightly differently on the two kinds of CPU that the jobs ran on.

<!-- table: second_look_grouping -->
| Grouping | Threshold | Groups | Unique voices | Pair precision | Pair recall | Pair F1 | F1 minus the shipped rule | The same interval over proposals | Shared ideas with more links | ARI |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Shipped rule, beside `mmarco-minilm` and `mdeberta-nli` | 0.28 | 15 | 34 | 0.86 (0.56 to 1.00) | 0.10 (0.05 to 0.14) | 0.18 (0.10 to 0.24) | n/a | n/a | n/a | 0.16 (0.08 to 0.22) |
| Shipped rule, beside `gte-reranker` and `bge-reranker` | 0.28 | 15 | 34 | 0.90 (0.62 to 1.00) | 0.11 (0.06 to 0.15) | 0.19 (0.11 to 0.25) | n/a | n/a | n/a | 0.17 (0.09 to 0.23) |
| With `mmarco-minilm` | 0.29 | 8 | 53 | 0.71 (0.40 to 1.00) | 0.03 (0.01 to 0.05) | 0.05 (0.01 to 0.09) | -0.13 (-0.19 to -0.05) | -0.26 to -0.01 | 1 of 8 | 0.05 (0.01 to 0.07) |
| With `gte-reranker` | 0.28 | 9 | 51 | 0.88 (0.60 to 1.00) | 0.04 (0.02 to 0.06) | 0.07 (0.05 to 0.11) | -0.11 (-0.19 to -0.02) | -0.24 to +0.00 | 1 of 8 | 0.07 (0.04 to 0.10) |
| With `bge-reranker` | 0.36 | 15 | 22 | 0.94 (0.84 to 1.00) | 0.27 (0.20 to 0.37) | 0.42 (0.33 to 0.53) | +0.23 (+0.15 to +0.34) | +0.10 to +0.38 | 8 of 8 | 0.40 (0.30 to 0.50) |
| With `mdeberta-nli` | 0.31 | 5 | 59 | 0.75 (0.14 to 1.00) | 0.02 (0.00 to 0.03) | 0.03 (0.00 to 0.06) | -0.15 (-0.23 to -0.05) | -0.28 to -0.03 | 1 of 8 | 0.03 (0.00 to 0.05) |

**A looser threshold for `e5-small` alone would not do the same.** At 0.14, where it links as many of these pairs (pair recall 0.27 in the runs of [#136](https://github.com/raulilma/benang-merah/issues/136)), 0.73 of its links are right, against 0.94. The next table gives the best pair F1 of each grouping at any threshold, which only the answers can find. `bge-reranker` leads there too (0.57 against 0.47), and the other three stay below the shipped rule. `e5-small`'s list holds 102 of the 180 pairs with the same idea, so the second model never reads the other 78.

<!-- table: second_look_thresholds -->
| Grouping | Pairs with the same idea that were read | Best pair F1 at any threshold | At | Pair precision there | Pair recall there |
| --- | ---: | ---: | ---: | ---: | ---: |
| Shipped rule | n/a | 0.47 | 0.09 | 0.56 | 0.40 |
| With `mmarco-minilm` | 102 of 180 | 0.42 | 0.02 | 0.47 | 0.38 |
| With `gte-reranker` | 102 of 180 | 0.34 | 0.06 | 0.45 | 0.27 |
| With `bge-reranker` | 102 of 180 | 0.57 | 0.14 | 0.65 | 0.51 |
| With `mdeberta-nli` | 102 of 180 | 0.16 | 0.00 | 0.22 | 0.12 |

**With `bge-reranker` and `gte-reranker` no guard gets worse, and fewer unrelated proposals end up in groups.** The shipped rule pairs up 10 of the 40 unrelated proposals on the runner (8 on the Mac, in #136). With any of the four candidates, none of them is in a group. With their words shuffled, `bge-reranker` still pairs up 3 of the 40 on average, against 4.5. On average, these two also group NusaX translations at least as well as the shipped rule, and `gte-reranker` gains most where the engine is weakest: an ARI of 0.73 against 0.57 for Buginese and of 0.81 against 0.72 for Madurese, higher in each of the five samples. `mmarco-minilm` and `mdeberta-nli` group the translations far worse.

<!-- table: second_look_guards -->
| Grouping | 40 unrelated proposals in groups | Words shuffled, mean of 10 | Order shuffled, mean of 10 | Copies together | NusaX ARI, focus languages | Buginese | Madurese | Guards worse than shipped |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Shipped rule, beside `mmarco-minilm` and `mdeberta-nli` | 10 of 40; largest group 2 | 4.5 of 40; largest group 4 | 10 of 40; largest group 2 | yes | 0.864 | 0.583 | 0.716 | n/a |
| Shipped rule, beside `gte-reranker` and `bge-reranker` | 10 of 40; largest group 2 | 4.5 of 40; largest group 4 | 10 of 40; largest group 2 | yes | 0.864 | 0.568 | 0.718 | n/a |
| With `mmarco-minilm` | none | none | none | yes | 0.554 | 0.274 | 0.397 | 3 of 7 |
| With `gte-reranker` | none | none | none | yes | 0.877 | 0.728 | 0.814 | 0 of 7 |
| With `bge-reranker` | none | 3 of 40; largest group 2 | none | yes | 0.876 | 0.574 | 0.771 | 0 of 7 |
| With `mdeberta-nli` | none | 1.4 of 40; largest group 2 | none | yes | 0.529 | 0.277 | 0.543 | 3 of 7 |

**Only `mmarco-minilm` fits the budget.** `bge-reranker` took 2,621 s for 1,000 proposals with 2 threads, almost 44 minutes, where the shipped rule took 12 s on the same machine. Reading its 6,345 pairs took nearly all of that, about 0.41 s a pair. It peaked at 1,138 MB, and already at 1,086 MB while it was being loaded, so a smaller Wikithon would save time and still need more than 1 GB. Its machine, an EPYC 7763, was the slowest of the three kinds that the check of this file met. On the fastest, an EPYC 9V45, the same file read a pair in about a quarter of the time (52 ms against 197 ms, with 4 threads), and by that ratio 1,000 proposals would still take more than 10 minutes. `gte-reranker` and `bge-reranker` ran once, as the issue fixed for a first run of more than 20 minutes; the other two ran three times, and the table gives the median.

<!-- table: second_look_cost -->
| Second model | Download (MB) | Peak memory (MB) | 1,000 proposals (s) | Pairs read | Model calls | Runs | Shipped rule there: peak (MB) | Its time (s) | Measured on |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `mmarco-minilm` | 136 | 674 | 122 | 6,352 | 17,192 | 3 | 666 | 6 | AMD EPYC 9V45 |
| `gte-reranker` | 646 | 1,524 | 1,846 | 6,345 | 17,148 | 1 | 660 | 11 | AMD EPYC 7763 |
| `bge-reranker` | 588 | 1,138 | 2,621 | 6,345 | 17,148 | 1 | 661 | 12 | AMD EPYC 7763 |
| `mdeberta-nli` | 1,132 | 2,102 | 876 | 6,352 | 17,192 | 3 | 665 | 5 | AMD EPYC 9V45 |

### The decision

<!-- table: second_look_verdict -->
| Candidate | 1. F1 above the shipped rule's, outside the interval | 2. Pair precision at least 0.80 | 3. No guard worse | 4. Peak under 1 GB | 5. Under 10 minutes | Passes |
| --- | --- | --- | --- | --- | --- | --- |
| `mmarco-minilm` | no | no | no | yes | yes | no |
| `gte-reranker` | no | yes | yes | no | no | no |
| `bge-reranker` | yes | yes | yes | no | no | no |
| `mdeberta-nli` | no | no | no | no | no | no |

**No candidate passes, so the engine does not change.**

- **`bge-reranker` meets the three criteria about the groups and fails the two about cost.** It needs 14% more memory than the limit and more than four times the time.
- **`gte-reranker` keeps every guard**, but its pair F1 lies below the shipped rule's (0.07 against 0.19), and it takes 1,524 MB and 31 minutes.
- **`mmarco-minilm` is cheap enough**, but it groups worse than the engine alone and fails criteria 1 to 3.
- **`mdeberta-nli` fails all five.**

The counts of pairs at the floor, the ideas with more links, the comparison at one recall and the estimate for a faster CPU were added after the scores were seen. They come from the same runs and help to explain the result, and they have no say in the decision.

### What this result means, and what it does not

- **A second look can help, and what stands in the way is its cost.** `bge-reranker` is the first thing measured in this document that links more of the shared ideas than the shipped rule while putting fewer unrelated proposals in groups. It links about as many as `e5-large-instruct` does alone (pair recall 0.29, pair precision 0.90), which peaks at 2,459 MB and pairs up 10 of the 40 unrelated proposals.
- **This is one result on invented proposals.** They were written for this repository, in Indonesian, Javanese and English, and all the pairs with the same idea come from eight ideas. The criteria came first and nothing was tuned on the set, but four models were tried on it. Whether the gain holds on proposals that speakers have labelled by idea, or in Balinese, Banjar, Buginese or Madurese, is not known ([#120](https://github.com/raulilma/benang-merah/issues/120)).
- **The scale comes from reviews.** The line was drawn on NusaX sentences about many subjects, while the proposals of a Wikithon answer one question. `bge-reranker` puts 14% of the synthetic pairs with different ideas at the floor or above, where 1% of different NusaX sentences would be. On a larger Wikithon, where more proposals lie close together, its links could be less reliable than here.
- **The models ran as published.** They learned to match search queries with passages, or to tell whether one text follows from another. No prompt, no other way of choosing the pairs and no training on pairs of proposals was tried.

## LoraxBench: Sasak, and four languages again

NusaX has no Sasak and no Makassarese. **LoraxBench** (Aji and Cohn, 2025), a benchmark for 20 languages of Indonesia, has both in its translation task: 251 Indonesian sentences, each translated by native speakers into 19 other languages of Indonesia, three of them (Javanese, Madurese and Sundanese) in two registers. According to the paper, another native speaker checked every translation. The Indonesian sentences are premises of IndoNLI (Mahendra et al., 2021), taken from Indonesian Wikipedia, news and web articles. This section measures Sasak on it, the sentences labelled Makassarese, and Balinese, Buginese, Banjar and Javanese again, to see how much the NusaX numbers depend on the kind of sentence. The other 13 languages, Madurese and Sundanese among them, are not measured here yet.

### Data and licence

The translation file is copied unchanged from a pinned revision of the dataset, with its checksum, in [`eval/data/loraxbench/`](../eval/data/loraxbench/README.md); the evaluation refuses a file whose checksum does not match. The dataset card gives the licence as CC BY 4.0. The Indonesian sentences come from IndoNLI, which is shared under CC BY-SA 4.0, so the results derived from LoraxBench are shared under CC BY-SA 4.0, with attribution to both.

Two Indonesian sentences in the file are the same (premises 3409 and 3410), so 3410 is left out and 250 sentences remain in every language. The Javanese translations come in Krama, the formal register, and Ngoko, the everyday one; each is measured as a language of its own.

### Method

Retrieval as in [a. Retrieval](#a-retrieval), with the 250 Indonesian sentences as the candidates instead of 400: top 1 is the share of sentences whose own translation comes first, both directions averaged, with vectors centred by language over the 250 sentences of each language, as the engine ships. The same models run, with the same `hash` baseline, which sees only spelling.

Every score has a **95% interval**: a percentile bootstrap over the sentences, with 10,000 resamples drawn once with the fixed seed and shared by every score and model; the candidates stay fixed. A sentence missed in one direction costs 0.004 there, and 0.002 in the mean of both. An interval that reads 1.000 to 1.000 means that no sentence was missed, not that the model never misses: with no miss in 250 sentences, a true share as low as about 0.988 is still plausible (the rule of three, 1 minus 3/250).

The first six models ran once on GitHub's Linux runner (an AMD EPYC 7763), started by hand in the [eval workflow](../.github/workflows/eval.yml), at the commit recorded in [`eval/results/loraxbench.json`](../eval/results/loraxbench.json), and the four models of [#147](https://github.com/raulilma/benang-merah/issues/147) and the four of [#302](https://github.com/raulilma/benang-merah/issues/302) later, each in the job that measured its retrieval, on the CPU recorded with its result. On the M3 Pro that measured NusaX, `e5-small` gave the same centred top 1 in every language, and raw top 1 within 0.006; `hash` gave the same results.

### Results on LoraxBench

Centred top 1, both directions averaged, with the 95% interval in brackets:

<!-- table: loraxbench -->
| Language | `e5-small` | `minilm-l12` | `labse` | `e5-base` | `bge-m3` | `e5-large` | `e5-large-instruct` | `arctic-l-v2` | `qwen3-600m` | `gte-base` | `arctic-m-v2` | `granite-97m` | `mpnet-base` | `hash` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sasak | 0.988 (0.974 to 0.998) | 0.966 (0.944 to 0.984) | 0.998 (0.994 to 1.000) | 0.990 (0.976 to 1.000) | 1.000 (1.000 to 1.000) | 0.994 (0.984 to 1.000) | 0.994 (0.984 to 1.000) | 0.996 (0.990 to 1.000) | 1.000 (1.000 to 1.000) | 0.998 (0.994 to 1.000) | 0.994 (0.986 to 1.000) | 0.974 (0.954 to 0.990) | 0.978 (0.960 to 0.992) | 0.994 (0.984 to 1.000) |
| Balinese | 0.994 (0.984 to 1.000) | 0.914 (0.880 to 0.944) | 0.996 (0.988 to 1.000) | 0.996 (0.988 to 1.000) | 1.000 (1.000 to 1.000) | 1.000 (1.000 to 1.000) | 1.000 (1.000 to 1.000) | 0.992 (0.982 to 1.000) | 0.984 (0.968 to 0.996) | 0.992 (0.982 to 1.000) | 0.982 (0.966 to 0.996) | 0.956 (0.932 to 0.976) | 0.952 (0.926 to 0.974) | 0.970 (0.950 to 0.988) |
| Buginese | 0.980 (0.962 to 0.994) | 0.868 (0.828 to 0.906) | 0.980 (0.962 to 0.994) | 0.980 (0.962 to 0.994) | 0.984 (0.968 to 0.996) | 0.990 (0.976 to 1.000) | 0.988 (0.976 to 0.998) | 0.964 (0.942 to 0.982) | 0.966 (0.942 to 0.986) | 0.970 (0.950 to 0.986) | 0.960 (0.936 to 0.982) | 0.910 (0.876 to 0.942) | 0.886 (0.850 to 0.920) | 0.960 (0.934 to 0.982) |
| Banjar | 0.996 (0.990 to 1.000) | 0.986 (0.972 to 0.998) | 1.000 (1.000 to 1.000) | 0.990 (0.976 to 1.000) | 1.000 (1.000 to 1.000) | 1.000 (1.000 to 1.000) | 1.000 (1.000 to 1.000) | 0.998 (0.994 to 1.000) | 0.998 (0.994 to 1.000) | 0.998 (0.994 to 1.000) | 0.998 (0.994 to 1.000) | 0.992 (0.980 to 1.000) | 0.988 (0.978 to 0.996) | 1.000 (1.000 to 1.000) |
| Javanese, Krama | 1.000 (1.000 to 1.000) | 0.878 (0.840 to 0.914) | 1.000 (1.000 to 1.000) | 1.000 (1.000 to 1.000) | 1.000 (1.000 to 1.000) | 1.000 (1.000 to 1.000) | 1.000 (1.000 to 1.000) | 1.000 (1.000 to 1.000) | 0.996 (0.990 to 1.000) | 1.000 (1.000 to 1.000) | 0.994 (0.986 to 1.000) | 0.984 (0.970 to 0.994) | 0.968 (0.948 to 0.986) | 0.992 (0.980 to 1.000) |
| Javanese, Ngoko | 0.996 (0.988 to 1.000) | 0.920 (0.890 to 0.948) | 1.000 (1.000 to 1.000) | 1.000 (1.000 to 1.000) | 1.000 (1.000 to 1.000) | 1.000 (1.000 to 1.000) | 1.000 (1.000 to 1.000) | 1.000 (1.000 to 1.000) | 0.994 (0.984 to 1.000) | 1.000 (1.000 to 1.000) | 1.000 (1.000 to 1.000) | 0.992 (0.984 to 0.998) | 0.986 (0.972 to 0.996) | 0.998 (0.994 to 1.000) |
| Makassarese, as labelled (see below) | 0.982 (0.966 to 0.994) | 0.872 (0.832 to 0.908) | 0.980 (0.964 to 0.994) | 0.972 (0.954 to 0.988) | 0.978 (0.960 to 0.992) | 0.986 (0.972 to 0.998) | 0.982 (0.966 to 0.994) | 0.948 (0.922 to 0.970) | 0.968 (0.946 to 0.986) | 0.978 (0.962 to 0.992) | 0.958 (0.934 to 0.978) | 0.908 (0.876 to 0.938) | 0.900 (0.864 to 0.934) | 0.952 (0.926 to 0.974) |

- **Sasak lands next to its Indonesian translation.** `e5-small` puts the right sentence first for 0.988 of Sasak sentences (0.974 to 0.998), and every model except `minilm-l12`, `granite-97m` and `mpnet-base` reaches 0.988 or more.
- **So does spelling.** The `hash` baseline finds 0.952 to 1.000 in every set, and more than `e5-small` in Sasak, Banjar and Ngoko. These sentences are long (20 words for the median sentence); 103 of the 250 contain a number and 215 a capitalised word after the first, mostly names, and a careful translation keeps them all. Among 250 different sentences, that is enough to find the right one.
- **Most of the bigger models find a few more.** `labse`, `bge-m3`, `e5-large` and `e5-large-instruct` match every sentence in three, five, four and four sets, at most six lookups in 500 more than `e5-small` (Sasak with `bge-m3`). `arctic-l-v2` and `qwen3-600m` find fewer than `e5-small` in Buginese (8 and 7 lookups in 500) and in the sentences labelled Makassarese (17 and 7), as they find fewer Buginese translations on NusaX. Both also find fewer in Balinese (1 and 5), and `qwen3-600m` in both Javanese registers too (2 and 1), though it matches every Sasak sentence. Of the models of [#302](https://github.com/raulilma/benang-merah/issues/302), `gte-base` finds a few more than `e5-small` in Sasak (5 lookups in 500), Banjar and Ngoko, and a few fewer in Buginese (5), Balinese and the sentences labelled Makassarese; `arctic-m-v2` finds fewer in the sentences labelled Makassarese (12), Buginese (10), Balinese (6) and Krama (3), and a few more in Sasak, Banjar and Ngoko. `minilm-l12`, `granite-97m` and `mpnet-base` are below the spelling baseline in every set, as they are the three weakest models on NusaX. LoraxBench takes no part in [choosing the default model](#choosing-the-default-model).
- **Krama and Ngoko are matched alike.** `e5-small` finds 1.000 of the Krama sentences and 0.996 of the Ngoko ones; `minilm-l12` shows the largest gap (0.878 against 0.920) and `mpnet-base` a smaller one (0.968 against 0.986), and the intervals of each overlap.

### Compared with NusaX

Centred top 1 for the default model and the baseline, both directions averaged, with the 95% interval in brackets. The NusaX numbers come from 400 test sentences ([Retrieval](#retrieval)); NusaX has one Javanese set, so it stands next to both registers.

<!-- table: loraxbench_nusax -->
| Language | `e5-small`, NusaX | `e5-small`, LoraxBench | `hash`, NusaX | `hash`, LoraxBench |
| --- | ---: | ---: | ---: | ---: |
| Balinese | 0.939 (0.916 to 0.959) | 0.994 (0.984 to 1.000) | 0.944 (0.922 to 0.964) | 0.970 (0.950 to 0.988) |
| Buginese | 0.734 (0.694 to 0.772) | 0.980 (0.962 to 0.994) | 0.590 (0.544 to 0.636) | 0.960 (0.934 to 0.982) |
| Banjar | 0.965 (0.949 to 0.980) | 0.996 (0.990 to 1.000) | 0.988 (0.976 to 0.996) | 1.000 (1.000 to 1.000) |
| Javanese, Krama | 0.995 (0.990 to 0.999) | 1.000 (1.000 to 1.000) | 0.948 (0.926 to 0.966) | 0.992 (0.980 to 1.000) |
| Javanese, Ngoko | 0.995 (0.990 to 0.999) | 0.996 (0.988 to 1.000) | 0.948 (0.926 to 0.966) | 0.998 (0.994 to 1.000) |

The same languages score much higher on LoraxBench, for the model and for the baseline alike: Buginese goes from 0.734 on NusaX to 0.980 for `e5-small`, and from 0.590 to 0.960 for `hash`. The kind of sentence matters more than the language: NusaX reviews are short and informal, with few names, while LoraxBench sentences are long and full of names and numbers. Fewer candidates (250 against 400) make LoraxBench a little easier too. A high LoraxBench number therefore does not mean that a language is handled well in general, and NusaX stays the main measure for the five focus languages.

### What the Makassarese sentences hold

<!-- table: loraxbench_checks -->
| Language, as labelled | Written as in Indonesian | With a Makassarese function word | With a Buginese function word |
| --- | ---: | ---: | ---: |
| Makassarese | 1 | 0 | 119 |
| Sasak | 0 | 0 | 0 |
| Balinese | 0 | 0 | 0 |
| Buginese | 0 | 1 | 125 |
| Banjar | 2 | 0 | 0 |
| Javanese, Krama | 0 | 0 | 0 |
| Javanese, Ngoko | 0 | 0 | 0 |

The sentences labelled Makassarese (`mak`) do not look like Makassarese. Without a speaker, one thing can be counted: common function words from the Swadesh lists on Wiktionary (for Makassarese *siagang*, *lalang*, *se're*, *tena*, *teai*, *ngaseng*, *jai*, *punna*, *anne* and *anjo*; for Buginese *sibawa*, *nennia*, *laleng*, *seddi*, *tennia*, *maneng*, *maega* and *iaro*). Of the 250 sentences labelled Makassarese, 119 use a Buginese one and none a Makassarese one, close to the Buginese sentences themselves (125 and 1), and no other set uses either list. 11 sentences labelled Makassarese are the same as the Buginese ones, character for character, and two (premises 3611 and 3614) are the same as each other although their Indonesian sentences differ. So most of these sentences appear to be Buginese, and **Makassarese is still not measured**. Their row in the results is kept, as labelled, but it measures Buginese a second time. A speaker should confirm this.

One sentence labelled Makassarese and two Banjar sentences are written exactly as their Indonesian sentence, so every model finds them.

### What these numbers mean, and what they do not

- They show that a sentence in Sasak, Balinese, Buginese, Banjar or Javanese, in either register, nearly always lands closest to its own Indonesian translation, with every model except `minilm-l12`, `granite-97m` and `mpnet-base`, which miss about one Buginese sentence in ten (0.868 to 0.910).
- They do not show how well proposals written independently, in different words, are grouped by idea. These are 250 news and Wikipedia style sentences, translated with care, which even spelling matches.
- They say nothing about Makassarese.
- They are retrieval scores only. LoraxBench has no sentences that share an idea in different words, so there is no grouping score and no threshold from it.

## Traditional scripts, read by rule

The default model's tokenizer knows no letter of Balinese, Javanese, Buginese (Lontara) or Makasar script: every word written in one of them becomes a single unknown token, so two different proposals of the same length look alike to the model. Since [#82](https://github.com/raulilma/benang-merah/issues/82) the engine writes these scripts in Latin letters by rule before matching ([`aksara.py`](../engine/src/benang_merah/aksara.py), after the ALA-LC romanization tables), and flags a proposal written only in a script the model still cannot read, such as Sundanese script, as `unreadable_script`. People always see the author's own script. This section measures what reading by rule keeps.

### Method

No openly licensed set of sentences written in these scripts by people, with their Indonesian meaning, was at hand. So the sentences come from LoraxBench, converted: every Balinese, Javanese (Krama and Ngoko) and Buginese sentence is written in its script by the engine's own rules (the inverse of its reader), read back the way the engine reads a proposal, and matched to the 250 Indonesian sentences. **Converted text is not handwritten text.** People choose spellings, letters and spaces that these rules do not, and they make typing mistakes, so these scores show what the rules lose, not how well script that people wrote is read. The sentences LoraxBench labels Makassarese go into Makasar script although they are mostly Buginese ([above](#what-the-makassarese-sentences-hold)): the script drops the same consonants whatever the language. Lontara and Makasar have no digits of their own, so numbers stay as written.

Each sentence is compared in four forms: the Latin sentence as its translator wrote it; written in script with a space between words, then read back; written without spaces, as these scripts are often written by hand, then read back; and the script itself, not read, which is what the model saw before #82. Each form is centred as a language of its own, with the Indonesian sentences, and top 1 is the share of sentences whose own Indonesian sentence comes first (one direction, from the local language to Indonesian), with the same 95% bootstrap interval as above. Only `e5-small` ran, once, on the M3 Pro, at the commit recorded in [`eval/results/aksara.json`](../eval/results/aksara.json).

### Results

<!-- table: aksara -->
| Sentences | Latin, as translated | Script, read back | Script without spaces, read back | Script, not read |
| --- | ---: | ---: | ---: | ---: |
| Balinese, in Balinese script | 0.992 (0.980 to 1.000) | 0.988 (0.972 to 1.000) | 0.908 (0.868 to 0.944) | 0.016 (0.004 to 0.032) |
| Javanese, Krama, in Javanese script | 1.000 (1.000 to 1.000) | 1.000 (1.000 to 1.000) | 0.920 (0.884 to 0.952) | 0.016 (0.004 to 0.032) |
| Javanese, Ngoko, in Javanese script | 0.996 (0.988 to 1.000) | 1.000 (1.000 to 1.000) | 0.924 (0.892 to 0.956) | 0.020 (0.004 to 0.040) |
| Buginese, in Lontara script | 0.988 (0.972 to 1.000) | 0.780 (0.728 to 0.832) | 0.588 (0.524 to 0.648) | 0.336 (0.280 to 0.396) |
| Makassarese as labelled, its words Buginese, in Makasar script | 0.992 (0.980 to 1.000) | 0.780 (0.728 to 0.828) | 0.568 (0.508 to 0.628) | 0.344 (0.284 to 0.404) |

Share of the words of the Latin sentences that come back exactly, ignoring capitals, when read from the spaced script:

<!-- table: aksara_words -->
| Sentences | Words that come back as written |
| --- | ---: |
| Balinese, in Balinese script | 0.873 |
| Javanese, Krama, in Javanese script | 0.903 |
| Javanese, Ngoko, in Javanese script | 0.900 |
| Buginese, in Lontara script | 0.374 |
| Makassarese as labelled, its words Buginese, in Makasar script | 0.332 |

- **Balinese and Javanese script, read back, are matched as well as the Latin text.** Without reading, the model finds the right Indonesian sentence for 0.016 to 0.020 of the sentences, four or five in 250.
- **Most words come back as written, and the rest still match.** In Balinese and Javanese script the reading loses an h that the script writes as a plain vowel seat (Hadi comes back as adi) and adds glides that Latin spelling leaves out (Supian comes back as supiyan), as the ALA-LC tables do. A dictionary of roots could restore some of them; the engine has none.
- **Without spaces the words run together.** Read back from script written without spaces, top 1 falls by 0.07 to 0.08 in Balinese and Javanese, and by about 0.2 in Lontara and Makasar. The engine does not split such text into words yet.
- **Lontara and Makasar lose final and doubled consonants.** These scripts write open syllables only, so a third of the words come back whole (makkokkoe as makokoe, taung as tau), and top 1 falls from about 0.99 in Latin letters to 0.780. Unread, the model still finds about a third of the sentences, mostly by their numbers, which stay in Latin digits: 77 of the 84 Buginese sentences it finds have one. Reading them by rule more than doubles that, so the engine reads both scripts, while every reading is only a guess at the spelling.

### What these numbers mean, and what they do not

- They show that the engine's reading keeps what matching needs in Balinese and Javanese script, and that reading Lontara and Makasar helps even though it loses consonants.
- They do not show how well script that people typed or wrote by hand is read: the script here was written by the same rules that read it.
- They say nothing about other scripts. Sundanese script and Pegon, for example, are not read by rule; a proposal written only in a script the model cannot read is flagged and listed as a unique voice.

## The same groups on every CPU

The engine's default file, the 8-bit export of `e5-small`, rounds a little differently on different CPUs, so the same proposals can form different groups on another machine ([Results on other CPUs](../engine/README.md#results-on-other-cpus)). [#69](https://github.com/raulilma/benang-merah/issues/69) asked whether another file of the same model, or a setting of ONNX Runtime, gives the same groups on every CPU, and what that costs.

### How it was checked

The engine's [benchmark workflow](../.github/workflows/benchmark.yml) ran twice, each time on 12 GitHub runners at once, and the engine ran once more on the Mac described under cost. Between them they covered the four kinds of CPU that round differently: AVX-512 VNNI (13 runners: AMD EPYC 9V45 and 9V74, Intel Xeon Platinum 8573C, Xeon 6973P-C and Xeon 6975P-C), AVX2 without AVX-512 (7 runners: AMD EPYC 7763, and EPYC 9V74 runners that offered no AVX-512), Apple silicon (2 M1 runners and the M3 Pro) and 64-bit Arm under Linux (2 runners). On each, the engine saved the vectors it groups, for the synthetic Wikithon and for the 1,000 recombined proposals of the [engine benchmark](../engine/README.md#speed-and-memory), and timed whole runs of both with 2 threads. [`scripts/threshold_scan.py`](../engine/scripts/threshold_scan.py) then replayed the engine's grouping on each machine's vectors, with copies joined first as in the engine, and compared the machines on both inputs and on 400 random subsets of 44 to 67 synthetic proposals.

The candidates were the 8-bit file; the 16-bit and the full precision (32-bit) files of the same model, from the same commit; and, on the 8-bit file, two settings of ONNX Runtime: deterministic compute, and the graph optimisations turned off. A file other than the default needs floors of its own, measured as for `e5-small` ([#109](https://github.com/raulilma/benang-merah/issues/109)): the similarity that only one pair in a hundred of different NusaX sentences in different languages reaches, validation split, focus languages, centred and raw, rounded to 0.01. `uv run benang-merah-eval threshold --models e5-small-fp32` measures them, and `grouping` and `synthetic` with the same option score the full precision file as the engine ships it.

### What it showed

| | 8-bit (default) | 16-bit | Full precision |
|---|---:|---:|---:|
| Download | 135.4 MB | 252.4 MB | 487.4 MB |
| Largest difference in the similarity of two proposals between two kinds of CPU | 0.15 | 0.002 | 0.0000009 |
| Synthetic Wikithon: the same groups on all four kinds | no, up to 7 of 67 proposals placed differently | yes | yes |
| 400 random subsets of it: the same groups on all four kinds | 6% | 100% | 100% |
| 1,000 recombined: the same groups on all four kinds | no, up to 483 of 992 | no, up to 53 | yes |
| 1,000 recombined, 2 threads, Linux runners | 4.0 to 12.8 s | 14.5 to 43.2 s | 8.3 to 30.8 s |
| Peak memory of a whole run, Linux runners | 534 to 617 MB | 783 to 888 MB | 956 to 983 MB |

A proposal is placed differently when its group mates differ between two kinds of CPU. Within each kind, every file gave the same vectors on every runner, byte for byte. Deterministic compute gave the same vectors as ONNX Runtime's default settings on every CPU, so it changes nothing here. With the graph optimisations off, every CPU gave other vectors, which still differed between the kinds: up to 400 of the 992 recombined proposals were placed differently.

Only the full precision file gave the same groups everywhere. Its vectors differ between the kinds of CPU only in the seventh decimal, and on both inputs no merge of the clustering came closer than 0.00003 to a threshold the search tries, or to the steps either side where the borderline marks look. So every kind of CPU chose the same threshold, 0.28 on the synthetic Wikithon and 0.32 on the 1,000 recombined proposals, and formed the same groups. That was measured, not proved: a merge within a millionth of a threshold would still be decided by rounding. The 16-bit file closes most of the gap but not all of it, and took longer than the full precision file on every runner, so it was dropped.

The full precision file is the same model, and it groups as the 8-bit file does. Its floors round to the same values, so it needs no fixed steps of its own either:

| | 8-bit (default) | Full precision |
|---|---:|---:|
| 99th percentile of different sentences, centred, giving the floor | 0.2804, floor 0.28 | 0.2771, floor 0.28 |
| The same, raw | 0.9000, floor 0.90 | 0.8965, floor 0.90 |
| Translation threshold, centred | 0.32 | 0.33 |
| NusaX grouping as shipped, focus languages, centred: ARI | 0.866 | 0.871 |
| Pair precision | 0.882 | 0.885 |
| Synthetic Wikithon: threshold, groups, unique voices | 0.28, 15, 34 | 0.28, 15, 33 |
| Synthetic Wikithon: ARI | 0.163 to 0.173 | 0.150 |
| Pairs in one group that share the intended idea | 18 or 19 of 21 | 17 of 23 |

The synthetic scores of the 8-bit file depend on the CPU: they were replayed from each machine's vectors, and the EPYC 7763 scores higher than the other three kinds. The full precision file scores the same everywhere. On a set this small one pair more or less moves these scores, so they say the two files group alike, not that one is better.

So `e5-small` stays the default: the full precision file costs 3.6 times the download, about 365 MB more memory at its peak, and about twice the time. The registry offers it as `e5-small-fp32` for a wiki that needs the same result on any machine. Costs on every CPU measured are in the [engine README](../engine/README.md#the-same-groups-on-any-cpu).

## More findings, in short

- **Centring matters more than the choice of model.** Without it, `e5-small` puts the right translation first for only 71% of the focus language sentences, fewer than a baseline that sees nothing but spelling (84%). Centring held up in a stress test where language and content go together.
- **The NusaX translation threshold is a ceiling, not a start.** For `e5-small` it is 0.32, centred. Proposals that share an idea in different words are less alike than translations: on the synthetic Wikithon, starting the engine's search there lowers the ARI from 0.16 to 0.14 and leaves 44 proposals on their own instead of 34. So the registry holds no threshold, and the engine starts from the data.
- **No group below the floor.** Since [#109](https://github.com/raulilma/benang-merah/issues/109) the engine never puts two proposals in a group while they are no closer than unrelated sentences: its threshold stays at or above a floor, for centred `e5-small` 0.28, the similarity that only one pair in a hundred of different NusaX sentences in different languages reaches. On NusaX that lifts grouping as shipped (ARI 0.79 to 0.87). On the synthetic Wikithon it makes fewer but safer links (pair precision 0.73 to 0.86, pair recall 0.20 to 0.10), so the ARI falls from 0.29 to 0.16 and 34 proposals stay on their own instead of 16.
- **HDBSCAN groups NusaX translations about as well as the engine as it ships, and proposals in other words better.** On the same centred `e5-small` vectors, HDBSCAN with the setting of the highest silhouette, chosen without the answers, reaches an ARI of 0.87 on the focus languages, as the engine does since its floor (0.79 before), and both keep their groups about as well when a tenth of the texts is left out. On the synthetic Wikithon HDBSCAN scores 0.25 against 0.16; before the floor the engine scored 0.29, more than any of the 112 HDBSCAN settings tried. Whether to switch stays open ([grouping methods](#grouping-methods)).
- **The grouping rule stays as shipped, by criteria fixed before the run.** Of nine candidate rules ([#136](https://github.com/raulilma/benang-merah/issues/136)), none both keeps unrelated proposals out of groups and beats the floor as shipped on the synthetic Wikithon. The floor itself lets 4 pairs form among 40 proposals on unrelated topics, where the criterion allows 2. The only rules that never invent a group, the two with a check for proposals that look no more alike than chance, also find no structure in the synthetic Wikithon and leave it without groups. The other twelve language models, each with a floor of its own, fail criterion 3, and all but `mpnet-base` of [#302](https://github.com/raulilma/benang-merah/issues/302) fail criterion 1 too; `mpnet-base` pairs up no more of the unrelated proposals than the criterion allows, but groups NusaX translations far worse (ARI 0.531 against 0.866). `e5-small-fp32` fails criterion 1 as `e5-small` does. `e5-large-instruct` and `bge-m3` find more of the synthetic Wikithon's shared ideas than `e5-small` (pair F1 0.44 and 0.30 against 0.18, outside the interval), but pair up 10 and 12 of the 40 unrelated proposals. That set was written for this repository, so the choice needs proposals that speakers have labelled by idea ([choosing the grouping rule](#choosing-the-grouping-rule)).
- **A second model that reads the closest pairs together can link more of the shared ideas, but costs too much for a small server.** Of four tried by criteria fixed before the runs ([#367](https://github.com/raulilma/benang-merah/issues/367)), only `bge-reranker` groups the synthetic Wikithon better than the engine as it ships (pair F1 0.42 against 0.19 on the same machine, pair precision 0.94), and it puts none of the 40 unrelated proposals in a group. It takes 1,138 MB and 44 minutes for 1,000 proposals, where the limits were 1 GB and 10 minutes. `gte-reranker` groups Buginese and Madurese translations better (ARI 0.73 and 0.81 against 0.57 and 0.72) but links fewer of the shared ideas, and `mmarco-minilm` and `mdeberta-nli` group worse than the engine alone. None passes, so the engine does not change ([a second look](#a-second-look-at-the-closest-proposals)).
- **The community word list helps retrieval a little.** NusaX-Lexicon lifts centred retrieval for every model (`e5-small` 0.89 to 0.92, most in Buginese), but barely changes grouping.
- **`e5-small` stays the default.** `labse` and `bge-m3` retrieve a little better (0.92) but need 1.5 to 2.6 GB of memory and about eight to ten times as long; `minilm-l12` and `e5-base` fit a small server but retrieve worse. With floors of their own ([#118](https://github.com/raulilma/benang-merah/issues/118)), `bge-m3` groups the synthetic Wikithon better than `e5-small` (ARI 0.27 against 0.16) and `labse` about as well (0.17), while `e5-base` and `minilm-l12` fall below it (0.15 and 0.09). Of the four larger models of [#147](https://github.com/raulilma/benang-merah/issues/147), `e5-large` comes closest: it retrieves and groups better (0.92, ARI 0.24), but peaks at 1,015 MB, just over the budget. `e5-large-instruct` groups best (0.41) but needs 2.5 GB and 46 times as long as `e5-small` on the same CPU, and `arctic-l-v2` and `qwen3-600m` retrieve worse and need 3.7 and 5.7 GB. Of the four smaller models of [#302](https://github.com/raulilma/benang-merah/issues/302), `granite-97m` and `mpnet-base` fit a small server but retrieve far worse (0.71 and 0.60), though `granite-97m` groups the synthetic Wikithon at least as well (ARI 0.17); `gte-base` and `arctic-m-v2` group it better (0.22 and 0.23), but retrieve worse (0.88 and 0.86) and need about 2 GB and 20 times as long. No model meets all three conditions for replacing `e5-small`.
- **Encoding each text on its own changed NusaX little and the synthetic Wikithon more.** Since [#28](https://github.com/raulilma/benang-merah/issues/28) the engine encodes one text at a time, so no proposal's vector depends on the others, and every number here was measured again that way ([earlier results](https://github.com/raulilma/benang-merah/tree/c5c0997c8a16852bf979dd5aaaedae3c34bd7dac/eval/results), in batches of 32). On NusaX, focus top 1 moved by less than 0.01 and the grouping as shipped by 0.02 or less for every model; only `e5-base` grouped clearly worse at its translation threshold (0.85 to 0.82), because that threshold moved from 0.32 to 0.27. On the synthetic Wikithon `e5-small`'s threshold moved from 0.16 to 0.21, leaving 20 unique voices instead of 9, and its ARI fell from 0.34 to 0.23; the threshold rule of [#24](https://github.com/raulilma/benang-merah/issues/24) then brought it to 0.18, 16 unique voices and 0.29, and the floor of [#109](https://github.com/raulilma/benang-merah/issues/109) to 0.28, 34 unique voices and 0.16. With 2 threads, 1,000 sentences now take 7.3 s instead of 5.8 s, at a lower peak (638 MB instead of 758 MB).
- **Balinese and Javanese script, read by rule, match as well as Latin text.** LoraxBench sentences converted into script and read back by the engine's rules find their Indonesian sentence as often as the Latin originals (0.988 to 1.000, top 1), where the unread script found 0.016 to 0.020. Lontara and Makasar do not write final or doubled consonants, so their reading is a guess, but it lifts top 1 from about 0.34 to 0.780. [Converted text is not handwritten text](#traditional-scripts-read-by-rule).
- **The closest proposals in other languages mostly hold the translation, and can be wrong.** For each proposal the engine records up to three proposals in other languages, from the same floor up (0.28 for centred `e5-small`). With each local language and Indonesian, a sentence's translation is among them for 0.91 of the focus language sentences (Buginese 0.73, Javanese 1.00), and first for 0.88. With the translation taken out, only 0.31 are left with no neighbour; the others are shown different sentences. On the synthetic Wikithon, 30 of the 36 neighbours share the intended idea, 33 of the 63 proposals get none, and none of the six proposals whose idea nobody else wrote gets one. So a neighbour is something to read next to a proposal, not proof that it says the same ([results](#closest-proposals-in-other-languages-1)).
- **The same groups on any CPU cost a bigger file.** The default 8-bit file rounds a little differently on each kind of CPU, so a rerun elsewhere can place proposals near the threshold differently: up to 7 of the 67 synthetic proposals, and up to 483 of 992 in a crowded test set. The full precision file of the same model gave the same groups on all four kinds of CPU measured, for a 487 MB download instead of 135 MB, peaks of 956 to 983 MB instead of 534 to 617 MB on Linux, and about twice the time. It groups NusaX as well, so the registry offers it as `e5-small-fp32`, and the 8-bit file stays the default ([the same groups on every CPU](#the-same-groups-on-every-cpu)).

## What this means for Benang Merah

- **Keep centring on.** It lifts retrieval and grouping for every model, though `qwen3-600m`'s grouping only barely, and it held up when language and content went together.
- **Keep `e5-small` as the default.** It fits a small server, retrieves best of the models that do, and keeps up with models that take about eight to ten times as long. That `bge-m3` groups the synthetic Wikithon better says little on its own, since it also pairs up more unrelated proposals and needs a bigger server: that check moved more with [#28](https://github.com/raulilma/benang-merah/issues/28) and [#24](https://github.com/raulilma/benang-merah/issues/24) than the gap between the two. `e5-large-instruct`'s lead there is larger (ARI 0.41 against 0.16, pair F1 above `e5-small`'s outside the interval), but it too pairs up more unrelated proposals, groups NusaX translations less well, and needs 2.5 GB and 46 times as long. Whether a server that size is worth it is a hosting decision, best made on proposals labelled by idea.
- **Keep the registry without a threshold.** The NusaX translation thresholds are a ceiling for grouping by idea, and on the synthetic Wikithon the data-driven start groups proposals in other words better. A better start needs proposals that speakers have labelled by idea, in the focus languages: a test set that speakers write and check for the purpose, published under an open licence, as the [roadmap](roadmap.md) plans. That is the most useful data this project can build next.
- **Keep average linkage until labelled proposals can decide.** HDBSCAN did about as well as the engine as it ships on NusaX translations (ARI 0.87 each), and better on the synthetic proposals (0.25 against 0.16). At the best threshold for each set, found with the answers, the engine matched HDBSCAN's best on NusaX (0.88) and beat it on the synthetic set (0.42 against 0.27), so the gap lies more in where the threshold search settles than in the way of grouping. [#120](https://github.com/raulilma/benang-merah/issues/120) weighs switching to HDBSCAN against a better search, on proposals that speakers have labelled by idea.
- **Keep the floor as shipped until labelled proposals can decide.** By the criteria fixed in [#136](https://github.com/raulilma/benang-merah/issues/136), no rule met them and beat it, and the floor does not meet them either: it still lets a few unrelated proposals pair up. No other model meets them with a floor of its own. Which rule suits proposals that share an idea in other words, HDBSCAN among them, is a question for proposals labelled by idea.
- **Keep one model for now.** `bge-reranker`, read as a second model on the closest pairs, links more of the synthetic Wikithon's shared ideas and pairs up fewer unrelated proposals, but it does not fit a small server. Proposals labelled by idea should show first whether the gain is real. Whether it is then worth a bigger server is a hosting decision too.
- **Offer full precision where the result must not depend on the machine.** The 8-bit default gives the same result every time on one machine, which is enough for a wiki that groups on its own server. A wiki that groups wherever a server is free, or wants anyone to be able to check a result on their own computer, can choose `e5-small-fp32`, at the cost above.
- **Look harder at Buginese and Madurese.** Their sentences are matched least often, so more of their proposals may show up as unique voices when they in fact share an idea with others. The community word list already helps Buginese retrieval most (+0.046 for `e5-small`), and a larger one is cheap to try.
- **Keep encoding one text at a time.** It is the engine's default since [#28](https://github.com/raulilma/benang-merah/issues/28): no proposal's vector depends on the others, so adding or removing a proposal, for example after an opt out, changes no other proposal's vector, and long proposals stay cheap (681 MB for 100 paragraphs with `e5-small`, against 1,613 MB in batches of 32). `--batch-size` can still encode several texts per call, which is faster for many short proposals, at the cost of that independence.
- **Keep the dictionary signal off by default.** It lifts retrieval a little but barely changes grouping.
- **Show the closest proposals in other languages as something to read, not as a match.** They hold the translation for most NusaX sentences, but a proposal whose idea nobody else wrote is still often shown other sentences, and on the synthetic Wikithon more than half the proposals get none. A view that shows them should give the similarity and let the reader judge, and the floor should be checked again on proposals labelled by idea.
- **Ask Sasak and Makassarese speakers for proposals.** LoraxBench shows that Sasak sentences land next to their Indonesian translations, but spelling does as well, so how Sasak proposals group is still unknown; and Makassarese needs a checked set before anything can be measured.

## Limits

- **NusaX is not civic writing.** The sentences are product, food, place and service reviews, short and informal. Wikithon proposals respond to public questions, are often longer, and use other words.
- **Translations are not paraphrases.** Here the same idea in another language is a careful translation of one Indonesian sentence, which keeps names, numbers and many loanwords. Young people who share an idea usually say it in different words, which is harder. The `hash` baseline shows how much the overlap helps.
- **Sentence id is a strict ground truth.** Different sentences that share an idea count as errors, so the grouping scores are a lower bound for grouping by idea.
- **Sasak is measured only on LoraxBench, and Makassarese not at all.** NusaX has neither. The 250 Sasak sentences of LoraxBench are careful translations of long Wikipedia and news sentences, which even the spelling baseline matches, so they show that Sasak lands near Indonesian, not how Sasak proposals group. The sentences LoraxBench labels Makassarese are mostly Buginese.
- **NusaX flatters centring.** Every language holds the same sentences. The stress test covers one kind of mismatch, sentiment, with 48 texts per language; a stronger one, such as each language writing about a different question, or a language with only a handful of proposals, could behave differently. The engine does not centre at all below 20 proposals.
- **Script scores come from converted text.** The Balinese, Javanese, Lontara and Makasar sentences were written in script by the same rules that read them back, from LoraxBench translations. Script that people type or write by hand will differ, and no such set was measured.
- **The validation split is small.** Thresholds come from 100 sentences in six languages; the grouping scores on the test samples show how well they carry over.
- **Cost was measured on one shared laptop**, and for the models of [#147](https://github.com/raulilma/benang-merah/issues/147) and [#302](https://github.com/raulilma/benang-merah/issues/302) on GitHub's runner, not on the small server the engine is meant for. Memory on Linux is measured differently from macOS, and an x86 server runs different ONNX Runtime kernels; the engine README reports the engine's own [runs on x86](../engine/README.md#on-x86). Times from the runner and from the laptop cannot be compared directly, so each model on the runner is set against `e5-small` on the same CPU.
- **The models of #147 and #302 ran on x86 runners only.** Their files were checked against the upstream models there. `e5-large`'s only 8-bit file and the 8-bit file of `mpnet-base` are made for CPUs with AVX-512 VNNI, and how they match on other CPUs was not checked.
- **The synthetic Wikithon is a smoke check.** Its 72 proposals were written for this repository. They show that the translation threshold is too strict a start for proposals in different words, but their scores say nothing about how well the engine groups real Wikithons, and with the 8-bit file a few of them can land differently on another CPU ([Results on other CPUs](../engine/README.md#results-on-other-cpus)).
- **The same groups on every CPU were measured, not proved.** Four kinds of CPU, two inputs and ONNX Runtime 1.32. Another kind of CPU, another version of ONNX Runtime, or a merge that falls within a millionth of a threshold could still give `e5-small-fp32` different groups on two machines.
- **The grouping methods were compared narrowly.** One model, HDBSCAN from scikit-learn without BERTopic's UMAP step, and two sets: NusaX translations and 63 invented proposals. Settings found with the answers are upper bounds, and stability was measured with the vectors held as they were, so it shows how a grouping moves, not how centring does.
- **The grouping rule was chosen on invented proposals.** The criteria of [#136](https://github.com/raulilma/benang-merah/issues/136) were fixed before the run, but the synthetic Wikithon they end on was written for this repository, and the inputs with no structure are 40 invented sentences and shuffled versions of them.
- **The second look rests on eight invented ideas.** The criteria of [#367](https://github.com/raulilma/benang-merah/issues/367) were fixed before any run, but the pairs that decide them come from eight ideas written for this repository, in Indonesian, Javanese and English. No outside set of rated pairs could be used, each candidate's groups were drawn once, and time and memory were measured on GitHub's runner.
- **There is no threshold calibrated for ideas.** The translation thresholds are a ceiling; the engine starts from the data until proposals labelled by idea exist.

## Reproduce

You need [uv](https://docs.astral.sh/uv/) and about 2.5 GB of free disk for the largest model. From the repository root:

```sh
cd eval
uv sync
uv run benang-merah-eval all
uv run benang-merah-eval report --write
```

This downloads each registry model in turn, writes every file in `eval/results/`, LoraxBench included, deletes every model except the engine's default after its run, and refreshes the tables in this document. The synthetic check runs the engine on each model itself, so rerunning `synthetic` alone downloads a model that is no longer in the cache. Times and memory will differ on another machine. Everything else is deterministic for a given model file on a given machine; on another machine, results near a threshold can shift ([Results on other CPUs](../engine/README.md#results-on-other-cpus)). `uv run benang-merah-eval methods --models e5-small` compares the grouping methods in about half an hour; like the synthetic check, it runs the engine on the model itself. `uv run benang-merah-eval rules --models e5-small` compares the grouping rules of [#136](https://github.com/raulilma/benang-merah/issues/136) in about three minutes once the NusaX vectors are cached. `uv run benang-merah-eval loraxbench` measures LoraxBench alone, and `uv run benang-merah-eval aksara --models e5-small` the scripts read back; the LoraxBench results here come from one run of the [eval workflow](../.github/workflows/eval.yml), started by hand, which runs that step for every model on GitHub's Linux runner. The three steps of [the second look](#a-second-look-at-the-closest-proposals), `second_look_parity`, `second_look` and `second_look_cost`, are not part of `all`, because their models are not part of the engine; their results come from that workflow too. [`eval/README.md`](../eval/README.md) describes the steps and the files.

## References

- Genta Indra Winata, Alham Fikri Aji, Samuel Cahyawijaya, Rahmad Mahendra, Fajri Koto, Ade Romadhony, Kemal Kurniawan, David Moeljadi, Radityo Eko Prasojo, Pascale Fung, Timothy Baldwin, Jey Han Lau, Rico Sennrich and Sebastian Ruder. 2023. [NusaX: Multilingual Parallel Sentiment Dataset for 10 Indonesian Local Languages](https://aclanthology.org/2023.eacl-main.57/). In *Proceedings of the 17th Conference of the European Chapter of the Association for Computational Linguistics*, pages 815 to 834.
- Alham Fikri Aji and Trevor Cohn. 2025. [LoraxBench: A Multitask, Multilingual Benchmark Suite for 20 Indonesian Languages](https://aclanthology.org/2025.emnlp-main.881/). In *Proceedings of the 2025 Conference on Empirical Methods in Natural Language Processing*, pages 17421 to 17446. [doi:10.18653/v1/2025.emnlp-main.881](https://doi.org/10.18653/v1/2025.emnlp-main.881).
- Rahmad Mahendra, Alham Fikri Aji, Samuel Louvan, Fahrurrozi Rahman and Clara Vania. 2021. [IndoNLI: A Natural Language Inference Dataset for Indonesian](https://aclanthology.org/2021.emnlp-main.821/). In *Proceedings of the 2021 Conference on Empirical Methods in Natural Language Processing*, pages 10511 to 10527. [doi:10.18653/v1/2021.emnlp-main.821](https://doi.org/10.18653/v1/2021.emnlp-main.821).
- Jindřich Libovický, Rudolf Rosa and Alexander Fraser. 2020. On the Language Neutrality of Pre-trained Multilingual Representations. In *Findings of the Association for Computational Linguistics: EMNLP 2020*, pages 1663 to 1674. [doi:10.18653/v1/2020.findings-emnlp.150](https://doi.org/10.18653/v1/2020.findings-emnlp.150).

## Licence

This document is licensed under [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt). It reports results on NusaX, which is shared under CC BY-SA 4.0 by Winata et al. (2023), as is every file in `eval/results/` that quotes or is derived from it. It also reports results on LoraxBench, shared under CC BY 4.0 by Aji and Cohn (2025), whose Indonesian sentences come from IndoNLI (Mahendra et al., 2021), shared under CC BY-SA 4.0; `eval/results/loraxbench.json`, `eval/results/aksara.json` and the numbers derived from them are shared under CC BY-SA 4.0 too.
