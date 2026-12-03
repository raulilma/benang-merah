# NusaX data used by the evaluation

This folder holds an unchanged copy of part of **NusaX**, a parallel corpus of the same sentences in Indonesian, English and ten local languages of Indonesia, written and checked by native speakers.

> Genta Indra Winata, Alham Fikri Aji, Samuel Cahyawijaya, Rahmad Mahendra, Fajri Koto, Ade Romadhony, Kemal Kurniawan, David Moeljadi, Radityo Eko Prasojo, Pascale Fung, Timothy Baldwin, Jey Han Lau, Rico Sennrich and Sebastian Ruder. 2023. [NusaX: Multilingual Parallel Sentiment Dataset for 10 Indonesian Local Languages](https://aclanthology.org/2023.eacl-main.57/). In *Proceedings of the 17th Conference of the European Chapter of the Association for Computational Linguistics*, pages 815 to 834, Dubrovnik, Croatia. Association for Computational Linguistics.

## Source

- Repository: <https://github.com/IndoNLP/nusax>
- Commit: `75b0be5d982348332509f296e10d9bf9cb66d60f` (8 May 2023, the latest commit when this copy was made on 3 December 2026)
- Files are byte for byte copies. Nothing was edited, filtered or reordered. [`SHA256SUMS`](SHA256SUMS) lists their checksums, and the evaluation checks them every time it loads a file.

| File here | Upstream path | Content |
|---|---|---|
| `test.csv` | `datasets/mt/test.csv` | NusaX-MT test split: 400 sentences, each in 12 languages |
| `valid.csv` | `datasets/mt/valid.csv` | NusaX-MT validation split: 100 sentences, each in 12 languages |
| `lexicon/<language>.csv` | `datasets/lexicon/<language>.csv` | NusaX-Lexicon: Indonesian words with their translations into one local language |
| `sentiment/indonesian/test.csv` | `datasets/sentiment/indonesian/test.csv` | NusaX-Senti, Indonesian test split: the same 400 sentences, each with a sentiment label (positive, neutral or negative) |
| `LICENSE` | `datasets/LICENSE` | The licence of the NusaX data |

The training split, the sentiment files of the other languages and the English lexicon are not copied because the evaluation does not use them.

## Licence

The NusaX repository README says: "The dataset is licensed with CC-BY-SA, and the code is licensed with Apache-2.0." The repository's top level `LICENSE` file is the Apache License 2.0, which covers the NusaX code. The file `datasets/LICENSE`, copied here as [`LICENSE`](LICENSE), is the legal code of the **Creative Commons Attribution-ShareAlike 4.0 International** licence, which covers the data.

CC BY-SA 4.0 allows copying and redistribution with attribution, and asks that adapted material is shared under the same licence. So:

- the files in this folder stay under CC BY-SA 4.0, with the attribution above;
- results in `eval/results/` that quote NusaX sentences (for example `explorer.json`) are also shared under CC BY-SA 4.0 and carry the same attribution.

## How the evaluation uses it

| Split | Used for |
|---|---|
| `valid.csv` | Choosing the grouping threshold for each model, so that the threshold is never tuned on the sentences it is scored on. |
| `test.csv` | Every reported score: retrieval, grouping, the dictionary ablation, CPU cost and the sentence explorer for the demo site. |
| `lexicon/` | The dictionary ablation: Indonesian glosses for local language words, on and off. |
| `sentiment/indonesian/test.csv` | The stress test for centring: the label of each test sentence is used to give each language mostly positive or mostly negative sentences, so that language and content go together. |

The sentiment file's rows are in the same order as `test.csv`, and its `text` column equals the `indonesian` column there, row by row; the evaluation checks this before using a label. Its own `id` column numbers the sentences differently and is not used.

Sentences are identified by the first, unnamed CSV column (`0` to `399` in the test split). The same id in every language column is the same sentence, translated.

## Language codes

NusaX names its columns by language. Benang Merah keys text by BCP 47 primary subtags, so the columns are mapped like this:

| NusaX column | Key | NusaX column | Key |
|---|---|---|---|
| `indonesian` | `id` | `banjarese` | `bjn` |
| `english` | `en` | `buginese` | `bug` |
| `javanese` | `jv` | `madurese` | `mad` |
| `sundanese` | `su` | `minangkabau` | `min` |
| `acehnese` | `ace` | `ngaju` | `nij` |
| `balinese` | `ban` | `toba_batak` | `bbc` |

## What the sentences are

NusaX was made by translating 1,000 sentences of SmSA, an Indonesian sentiment dataset from the IndoNLU benchmark. SmSA holds comments and reviews collected from platforms such as Twitter, Zomato and TripAdvisor, filtered by hand to remove abusive language and personal information. Translators were native speakers of each local language. So the sentences are mostly product, food, place and service reviews, not civic writing, and the translations start from Indonesian.

The lexicon was made, according to section 3.5 of the paper, by selecting 400 words from an Indonesian sentiment lexicon and asking two annotators per language to translate each word into every lexeme they knew, then adding entries from PanLex. It is a word list, not a full dictionary, and it was not built from the test sentences.

## Citation

```bibtex
@inproceedings{winata-etal-2023-nusax,
    title = "NusaX: Multilingual Parallel Sentiment Dataset for 10 Indonesian Local Languages",
    author = "Winata, Genta Indra  and
      Aji, Alham Fikri  and
      Cahyawijaya, Samuel  and
      Mahendra, Rahmad  and
      Koto, Fajri  and
      Romadhony, Ade  and
      Kurniawan, Kemal  and
      Moeljadi, David  and
      Prasojo, Radityo Eko  and
      Fung, Pascale  and
      Baldwin, Timothy  and
      Lau, Jey Han  and
      Sennrich, Rico  and
      Ruder, Sebastian",
    booktitle = "Proceedings of the 17th Conference of the European Chapter of the Association for Computational Linguistics",
    month = may,
    year = "2023",
    address = "Dubrovnik, Croatia",
    publisher = "Association for Computational Linguistics",
    url = "https://aclanthology.org/2023.eacl-main.57",
    pages = "815--834"
}
```

This README is licensed under [CC BY-SA 4.0](LICENSE), like the data it describes.
