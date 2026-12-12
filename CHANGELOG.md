# Changelog

What changed in each release of Benang Merah. Each version's notes are those of its [release on GitHub](https://github.com/raulilma/benang-merah/releases), which carries the engine as a wheel, the MediaWiki extension as a tarball, and their checksums.

From 0.2.0 on, the release workflow ([`release.yml`](.github/workflows/release.yml)) builds these files from the tag on GitHub's runner, and each has a signed build provenance attestation. To check a file you downloaded:

```sh
sha256sum --check --ignore-missing SHA256SUMS
gh attestation verify BenangMerah-0.2.0.tar.gz --repo raulilma/benang-merah
```

The notes of 0.1.0 are kept as they were published, in the words of the time: the project said "answers" then, and "proposals" since [#65](https://github.com/raulilma/benang-merah/pull/65).

## 0.1.0 (2026-12-03)

The first public prototype of Benang Merah. It runs end to end on synthetic data: the answers to a Wikithon question leave a Semantic MediaWiki wiki, the engine groups them by idea across languages on an ordinary CPU, the result goes back into the wiki as a page with history, and curators review it on `Special:BenangMerah`. No real answers from young people are in this release.

**Demo:** https://raulilma.github.io/benang-merah/ (Indonesian) and https://raulilma.github.io/benang-merah/en/ (English)

## What is in it

- **Engine** ([`engine/`](https://github.com/raulilma/benang-merah/tree/v0.1.0/engine)). The command line tool `benang-merah` embeds every answer with `multilingual-e5-small` (8-bit ONNX, a 135 MB download) on CPU, one text at a time, so that no answer's vector depends on the others. It centres the vectors per language, groups answers with a threshold chosen from the data, picks representative answers, suggests labels from the authors' own words and flags entries for a human look. Every model file is pinned by revision and checksum. Grouping 1,000 short answers took 7.6 s with a peak of 685 MB on an Apple M3 Pro, and 4.3 to 12.1 s with about 600 MB on two-thread x86 cloud runners.
- **Evaluation** ([`docs/evaluation.md`](https://github.com/raulilma/benang-merah/blob/v0.1.0/docs/evaluation.md)). Five embedding models and a spelling baseline on NusaX, twelve languages. With centring, `e5-small` ranks the right translation first for 89% of the sentences in Balinese, Banjar, Buginese, Javanese and Madurese (71% without), and groups the six focus languages with an adjusted Rand index of 0.79. With 2 threads it encodes 1,000 sentences in 7.3 s with a peak of 638 MB.
- **MediaWiki extension** ([`mediawiki/`](https://github.com/raulilma/benang-merah/tree/v0.1.0/mediawiki)). Results live as pages in their own namespace. Curators confirm, reject, rename, merge and prioritise groups on `Special:BenangMerah`; every decision is an ordinary edit with an edit summary, a change tag and undo. `{{#benangmerah:}}` shows the priority groups on any page. Maintenance scripts export answers from Semantic MediaWiki and import results; a development wiki and a smoke test come with it. Needs MediaWiki 1.43 or newer. CI builds the development wiki on both long-term support releases, 1.43 and 1.47, and runs the smoke test on each, which also fails on any PHP warning or deprecation notice from the extension. Its pages fit a phone screen 320 px wide: long titles wrap, and the two tables with many columns scroll in their own box, which the keyboard can reach.
- **Demo site** ([`site/`](https://github.com/raulilma/benang-merah/tree/v0.1.0/site)). What a curator would see for the synthetic Wikithon, the evaluation results, and an explorer of NusaX sentences, in Indonesian and English. A check in CI opens both pages in light and dark, narrow and wide, and fails on any WCAG 2.2 AA violation that axe-core finds, on text below AA contrast, on console errors, on requests outside the site and on sideways scrolling.
- **Synthetic Wikithon** ([`data/synthetic/`](https://github.com/raulilma/benang-merah/tree/v0.1.0/data/synthetic)). 72 invented answers in Indonesian, Javanese and English: 63 carry one of 14 intended ideas and 9 are deliberate problem entries.
- **Docs.** [Data format](https://github.com/raulilma/benang-merah/blob/v0.1.0/docs/data-format.md), [principles](https://github.com/raulilma/benang-merah/blob/v0.1.0/docs/principles.md), [roadmap](https://github.com/raulilma/benang-merah/blob/v0.1.0/docs/roadmap.md) and [related work](https://github.com/raulilma/benang-merah/blob/v0.1.0/docs/related-work.md).

## Files attached

- `BenangMerah-0.1.0.tar.gz`: the MediaWiki extension alone, ready to unpack into a wiki's `extensions/` folder.
- `benang_merah-0.1.0-py3-none-any.whl`: the engine as a Python wheel (Python 3.11 or newer).
- `SHA256SUMS`: checksums of both.

## Known limits

- **Different words are much harder than translations.** On the synthetic Wikithon the engine puts about a sixth of the pairs of answers that share an idea into one group (pair recall 0.16, pair precision 0.72). A test set of answers labelled by speakers is the first step on the roadmap.
- **That check is fragile.** On this small set the silhouette is nearly flat, so a small change in the vectors moves the chosen threshold: when the engine began to encode one text at a time, `e5-small` went from 21 groups and 9 unique voices to 19 groups and 20 unique voices. Differences of a few hundredths between models on it say little.
- **Not every language that matters is measured.** Sasak and Makassarese are not in NusaX. Buginese is the weakest measured focus language (top 1 0.73).
- **Groups near the threshold can differ between machines** ([#24](https://github.com/raulilma/benang-merah/issues/24)). Each machine repeats its own result exactly. On x86 cloud runners the engine chose lower thresholds than on the Mac and kept every pair the Mac grouped.
- **On MediaWiki 1.47, the export waits for Semantic MediaWiki.** `exportResponses.php` reads the answers through Semantic MediaWiki, which does not support 1.47 yet; everything else runs there. A wiki that uses Semantic MediaWiki can stay on 1.43, which has security support until December 2027.
