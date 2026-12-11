# LoraxBench data used by the evaluation

This folder holds an unchanged copy of the translation task of **LoraxBench**, a benchmark for Indonesian and 19 local languages of Indonesia. Native speakers translated the same 251 Indonesian sentences into each language, and a second native speaker checked every translation.

> Alham Fikri Aji and Trevor Cohn. 2025. [LoraxBench: A Multitask, Multilingual Benchmark Suite for 20 Indonesian Languages](https://aclanthology.org/2025.emnlp-main.881/). In *Proceedings of the 2025 Conference on Empirical Methods in Natural Language Processing*, pages 17421 to 17446, Suzhou, China. Association for Computational Linguistics.

The Indonesian sentences are premises of IndoNLI:

> Rahmad Mahendra, Alham Fikri Aji, Samuel Louvan, Fahrurrozi Rahman and Clara Vania. 2021. [IndoNLI: A Natural Language Inference Dataset for Indonesian](https://aclanthology.org/2021.emnlp-main.821/). In *Proceedings of the 2021 Conference on Empirical Methods in Natural Language Processing*, pages 10511 to 10527. Association for Computational Linguistics.

## Source

- Dataset: <https://huggingface.co/datasets/google/LoraxBench>
- Revision: `1ebe2dac146872e4fbad982f9d0102f140b7e3ff` (3 August 2025, the latest revision when this copy was made on 11 December 2026)
- Files are byte for byte copies. Nothing was edited, filtered or reordered. [`SHA256SUMS`](SHA256SUMS) lists their checksums, and the evaluation checks them every time it loads a file. The checksum of `translation.parquet` is also the one the Hugging Face Hub records for that file (its LFS object id), so the copy can be checked against the Hub.

| File here | Upstream path | Content |
|---|---|---|
| `translation.parquet` | `Translation/test-00000-of-00001.parquet` | The translation task: 5,522 rows, the same 251 sentences in 22 language varieties, each row with its Indonesian sentence |
| `dataset-card.md` | `README.md` | The dataset card, which states the licence |
| `LICENSE` | <https://creativecommons.org/licenses/by/4.0/legalcode.txt> | The legal code of the licence the card names, from Creative Commons |

The other five tasks of LoraxBench (reading comprehension, open domain questions, inference, causal reasoning and cultural questions) are not copied because the evaluation does not use them.

## Licence

The dataset card says: "This project is licensed under the Creative Commons Attribution 4.0 International License (CC BY 4.0)." CC BY 4.0 allows copying and redistribution with attribution.

The Indonesian sentences come from IndoNLI, which is shared under CC BY-SA 4.0 on Hugging Face (`afaji/indonli`). The IndoNLI repository says its premises were taken from Indonesian Wikipedia (CC BY-SA 3.0 and GFDL), news text from the Indonesian PUD and GSD treebanks of Universal Dependencies 2.5 (CC BY-SA 3.0 and 4.0) and from IndoSum (Apache License 2.0), and web articles. So:

- the files in this folder stay under CC BY 4.0, with the attribution above, and the Indonesian sentences in them keep the share-alike terms of IndoNLI;
- results in `eval/results/` derived from them (`loraxbench.json`, and the LoraxBench part of `summary.json`) are shared under CC BY-SA 4.0, which meets both, with attribution to LoraxBench and IndoNLI.

## How the evaluation uses it

The `loraxbench` step reads the Indonesian sentences and seven varieties:

| LoraxBench `source_lang` | Key here | Language |
|---|---|---|
| `mak` | `mak` | Makassarese, by its label (see [what we checked](#what-we-checked)) |
| `sas` | `sas` | Sasak |
| `ban` | `ban` | Balinese |
| `bug` | `bug` | Buginese |
| `bjn` | `bjn` | Banjar |
| `jv_FORMAL` | `jv-x-krama` | Javanese, Krama (the formal register) |
| `jv_INFORMAL` | `jv-x-ngoko` | Javanese, Ngoko (the everyday register) |

Each row has a `Premise ID` (the sentence, the same in every variety), `source_lang`, `target_lang` (always `id`), `source` (the local sentence) and `target` (its Indonesian sentence). The evaluation checks that every premise has one Indonesian sentence in all 22 varieties, and that every variety it reads has every premise once.

Premises 3409 and 3410 have the same Indonesian sentence, so a model could never rank one of them above the other. Premise 3410 is left out, and every variety is measured on the same 250 sentences. Surrounding whitespace is removed from each sentence; nothing else is changed.

The two Javanese registers are measured as two languages, each centred by language on its own, as if every Javanese text were written in that register. The dataset card names the registers; the step's tests check that the formal rows use Krama words (such as *punika*, *sampun*, *wonten*) and the informal rows Ngoko words (such as *iki*, *wis*, *ana*).

## What the sentences are

Formal written Indonesian from Wikipedia, news and web articles. Of the 250 sentences, 103 contain a number and 215 a capitalised word after the first, mostly names of people, places and organisations; the median sentence has 20 words. According to the paper, the translations were made from Indonesian by native speakers of each language, hired through a professional vendor, and each was checked by another native speaker.

So the sentences are not civic writing, and translations keep names, numbers and many loanwords, which a model can match on spelling alone.

## What we checked

Without a speaker, the step checks what it can and writes the counts into `loraxbench.json`:

- **The sentences labelled Makassarese are mostly Buginese.** Makassarese and Buginese are related languages of South Sulawesi with different function words. The step counts sentences with at least one of the function words the Wiktionary Swadesh lists give for each language (for "and" or "with", "in", "one", "not", "all", "many", "if", "this" and "that"). Of the 250 sentences labelled Makassarese, 119 contain a Buginese one (most often *sibawa*, "and, with") and none a Makassarese one. Of the Buginese sentences, 125 contain a Buginese one and 1 a Makassarese one, and no other variety contains either. 11 sentences labelled Makassarese are the same as the Buginese ones. The scores reported for `mak` therefore measure Buginese a second time, not Makassarese. A speaker of either language should confirm this.
- **Sentences written exactly as in Indonesian:** 1 labelled Makassarese and 2 in Banjar.
- **One repeated translation:** the sentences labelled Makassarese for premises 3611 and 3614 are the same, though their Indonesian sentences differ.

## Citation

```bibtex
@inproceedings{aji-cohn-2025-loraxbench,
    title = "{LORAXBENCH}: A Multitask, Multilingual Benchmark Suite for 20 {I}ndonesian Languages",
    author = "Aji, Alham Fikri  and
      Cohn, Trevor",
    booktitle = "Proceedings of the 2025 Conference on Empirical Methods in Natural Language Processing",
    month = nov,
    year = "2025",
    address = "Suzhou, China",
    publisher = "Association for Computational Linguistics",
    url = "https://aclanthology.org/2025.emnlp-main.881/",
    doi = "10.18653/v1/2025.emnlp-main.881",
    pages = "17421--17446"
}

@inproceedings{mahendra-etal-2021-indonli,
    title = "{I}ndo{NLI}: A Natural Language Inference Dataset for {I}ndonesian",
    author = "Mahendra, Rahmad  and
      Aji, Alham Fikri  and
      Louvan, Samuel  and
      Rahman, Fahrurrozi  and
      Vania, Clara",
    booktitle = "Proceedings of the 2021 Conference on Empirical Methods in Natural Language Processing",
    month = nov,
    year = "2021",
    publisher = "Association for Computational Linguistics",
    url = "https://aclanthology.org/2021.emnlp-main.821/",
    doi = "10.18653/v1/2021.emnlp-main.821",
    pages = "10511--10527"
}
```

This README is licensed under [CC BY-SA 4.0](../../../LICENSES/CC-BY-SA-4.0.txt).
