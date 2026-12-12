# Changelog

What changed in each release of Benang Merah. Each version's notes are those of its [release on GitHub](https://github.com/raulilma/benang-merah/releases), which carries the engine as a wheel, the MediaWiki extension as a tarball, and their checksums.

From 0.2.0 on, the release workflow ([`release.yml`](.github/workflows/release.yml)) builds these files from the tag on GitHub's runner, and each has a signed build provenance attestation. To check a file you downloaded:

```sh
sha256sum --check --ignore-missing SHA256SUMS
gh attestation verify BenangMerah-0.2.0.tar.gz --repo raulilma/benang-merah
```

The notes of 0.1.0 are kept as they were published, in the words of the time: the project said "answers" then, and "proposals" since [#65](https://github.com/raulilma/benang-merah/pull/65).

## 0.2.0 (2026-12-12)

The second prototype. Since 0.1.0 the engine says plainly how far its groups can be trusted. The extension uses a proposal only with its writer's yes, plus a curator's record of a guardian's agreement for writers under 18. Curators have the tools to do the grouping themselves, and the demo site has its new design. Everything still runs on synthetic data only: no real Wikithon proposal has touched this project.

**Demo:** https://raulilma.github.io/benang-merah/ (Indonesian) and https://raulilma.github.io/benang-merah/en/ (English)

### Highlights

- **Consent first.** A proposal is used only when its writer says yes, and by default only once a curator records that a parent or guardian agreed or that the writer is 18 or over.
- **It says how far to trust its groups.** The engine marks groups near its threshold, never groups proposals that are no closer than unrelated sentences, and says when a Wikithon's proposals look no more alike than chance.
- **Curators stay in charge.** They can move proposals, make and split groups, and act on the engine's suggestions, and their work carries over to the next import.
- **Checks before any words are quoted.** Personal data, links, words that need care and scripts the model cannot read are flagged for a person to check, and no proposal is dropped because of a flag.
- **A new demo, and files anyone can check.** The demo site has its new design in Indonesian and English, and the release files are built from the tag on GitHub, each with a signed record of how it was built.

### What changed since 0.1.0

#### Engine
- Proposals, not answers, in every message, comment and docstring ([#65](https://github.com/raulilma/benang-merah/pull/65), [#198](https://github.com/raulilma/benang-merah/pull/198), [#251](https://github.com/raulilma/benang-merah/pull/251)).
- The threshold comes from fixed steps, borderline groups are marked, and the result records the machine ([#70](https://github.com/raulilma/benang-merah/pull/70)).
- Proposals no closer than unrelated sentences are never grouped: the floors come from NusaX pairs of different sentences ([#126](https://github.com/raulilma/benang-merah/pull/126)). The grouping rule was kept after a written comparison of alternatives ([#143](https://github.com/raulilma/benang-merah/pull/143)).
- Screening before any words can be quoted: personal data, links, words that need care, script the model cannot read, and text over 20,000 characters. Balinese and Javanese script are read through their Latin reading ([#81](https://github.com/raulilma/benang-merah/pull/81), [#94](https://github.com/raulilma/benang-merah/pull/94), [#105](https://github.com/raulilma/benang-merah/pull/105), [#113](https://github.com/raulilma/benang-merah/pull/113), [#184](https://github.com/raulilma/benang-merah/pull/184)).
- Each proposal gets its closest proposals in other languages, and dictionary glosses that stay off the wiki ([#95](https://github.com/raulilma/benang-merah/pull/95), [#114](https://github.com/raulilma/benang-merah/pull/114)).
- A note when a Wikithon's proposals look no more alike than chance ([#185](https://github.com/raulilma/benang-merah/pull/185)).
- Screening runs in linear time. The round gets a lock, a time limit and private files ([#184](https://github.com/raulilma/benang-merah/pull/184)).
- The duplicate check compares only pairs that could be that alike, and stops at a limit, saying how many proposals it left unchecked; the chance check's p is computed in closed form. 5,000 long proposals take 9.7 s instead of about 14 hours, with the same flags ([#225](https://github.com/raulilma/benang-merah/pull/225)).
- `e5-small-fp32` gives the same groups on every CPU measured, at a cost in download, memory and time ([#157](https://github.com/raulilma/benang-merah/pull/157)).
- ONNX Runtime's telemetry is off before the runtime starts ([#89](https://github.com/raulilma/benang-merah/pull/89)).
- Four larger models in the registry, pinned by SHA-256: `e5-large`, `e5-large-instruct`, `arctic-l-v2` and `qwen3-600m`, with last token pooling, a weights file beside the graph, and the task instruction where a model needs one. Their vectors match the upstream models' (cosine 0.9957 or more) ([#248](https://github.com/raulilma/benang-merah/pull/248)).
- Result format 1.1: page and revision ids for each proposal, curators' moves, splits and turned-down suggestions, the chance note, and language codes with a script ([#163](https://github.com/raulilma/benang-merah/pull/163), [#172](https://github.com/raulilma/benang-merah/pull/172), [#185](https://github.com/raulilma/benang-merah/pull/185), [#197](https://github.com/raulilma/benang-merah/pull/197), [#205](https://github.com/raulilma/benang-merah/pull/205)).

#### Evaluation
- Bootstrap intervals on NusaX for every model ([#92](https://github.com/raulilma/benang-merah/pull/92), [#183](https://github.com/raulilma/benang-merah/pull/183)), and LoraxBench including Sasak, with its spelling caveat ([#72](https://github.com/raulilma/benang-merah/pull/72)).
- The engine's grouping compared with HDBSCAN and k-means ([#123](https://github.com/raulilma/benang-merah/pull/123)), and the rules for choosing a grouping rule ([#143](https://github.com/raulilma/benang-merah/pull/143)).
- Floors for every model ([#173](https://github.com/raulilma/benang-merah/pull/173)).
- The four larger models measured by the same criteria, with their cost set against `e5-small` on the same CPU. None meets the conditions for replacing `e5-small`. `e5-large-instruct` finds the most shared ideas on the synthetic Wikithon (pair F1 0.44 against 0.18), but pairs up 10 of 40 unrelated proposals and takes 46 times as long; `e5-large` comes closest, at a peak of 1,015 MB ([#248](https://github.com/raulilma/benang-merah/pull/248)).

#### MediaWiki extension
- **Consent.** Opt-in by default ([#104](https://github.com/raulilma/benang-merah/pull/104)). Each revision's answer is recorded as it is saved ([#186](https://github.com/raulilma/benang-merah/pull/186)). A curator records a guardian's agreement for writers under 18 ([#191](https://github.com/raulilma/benang-merah/pull/191)), or that a writer is 18 or over ([#216](https://github.com/raulilma/benang-merah/pull/216)). Each revision's age band is recorded as it is saved, only the writer's own band counts, and bands are off by default because they are public ([#216](https://github.com/raulilma/benang-merah/pull/216)). Reviewed revisions with FlaggedRevs ([#122](https://github.com/raulilma/benang-merah/pull/122), [#166](https://github.com/raulilma/benang-merah/pull/166)). Quotes are pinned to the page and revision that were screened ([#172](https://github.com/raulilma/benang-merah/pull/172)).
- **Curators.** A merge page ([#88](https://github.com/raulilma/benang-merah/pull/88)), moving proposals, making new groups and splitting ([#163](https://github.com/raulilma/benang-merah/pull/163)). Curators' work carries over to the next import ([#176](https://github.com/raulilma/benang-merah/pull/176)). They can act on the list of decisions and on suggestions ([#197](https://github.com/raulilma/benang-merah/pull/197)), and take back what they turned down ([#207](https://github.com/raulilma/benang-merah/pull/207)).
- **Privacy.** Only curators see flags and screening reasons ([#188](https://github.com/raulilma/benang-merah/pull/188)). Counts leave out what a reader may not see ([#207](https://github.com/raulilma/benang-merah/pull/207)). Result pages point to proposals instead of copying their words ([#73](https://github.com/raulilma/benang-merah/pull/73)).
- **Size and access.** Paging for large Wikithons ([#88](https://github.com/raulilma/benang-merah/pull/88), [#137](https://github.com/raulilma/benang-merah/pull/137)) and a reading box ([#141](https://github.com/raulilma/benang-merah/pull/141)). Accessibility checked with axe in Vector 2022 and MinervaNeue at 320 and 1280 px, on 1.43 and 1.47 ([#153](https://github.com/raulilma/benang-merah/pull/153)).
- **Faster on large Wikithons.** The views keep which proposals of a result may be used, by id, for an hour at most, and drop it as soon as anything it was decided from changes. They keep no words and nothing about any reader: whether a reader may read each page is still asked at every view. A privacy review of this change, which the maintainer ran and which was not an external audit, led to more: a purge the cache refuses is logged and made again by a job, nothing decided by a job runner or a maintenance script is kept, and a change to the settings that decide counts at once ([#255](https://github.com/raulilma/benang-merah/pull/255), [#259](https://github.com/raulilma/benang-merah/pull/259)). A view that comes in the same second as a change, a moment after another view kept, no longer counts with what was kept before the change ([#264](https://github.com/raulilma/benang-merah/pull/264)). At 3,000 proposals on MediaWiki 1.43 the reader view takes 0.31 s instead of 0.41 s, and a page of the list of results reads at most 2 MiB, so a list of 50 results of 1,000 proposals each now opens in 0.16 s instead of 2.10 s ([#217](https://github.com/raulilma/benang-merah/pull/217)).
- **Removing it.** `removeData.php` and `sql/drop-tables.sql` remove every page, revision and table it made ([#208](https://github.com/raulilma/benang-merah/pull/208)).
- **One command per round.** `round.sh` ([#138](https://github.com/raulilma/benang-merah/pull/138)).

#### Demo site
- The Tenun Suara design at the root, with the loom, the language lens, the proposal reader, how it works, the evidence and the explorer, plus link cards ([#156](https://github.com/raulilma/benang-merah/pull/156) and earlier).
- A group that the engine marked as borderline carries the extension's mark on the site too, on its line under the loom, its cards and its tag in the loom's picture ([#242](https://github.com/raulilma/benang-merah/pull/242), [#254](https://github.com/raulilma/benang-merah/pull/254)). Layout fixes at every width, from a visual check at 320 to 1680 px in light and dark, targets of at least 24 px, paragraphs that no longer end on one word, and distance rings in the explorer that meet 3:1 contrast ([#233](https://github.com/raulilma/benang-merah/pull/233), [#235](https://github.com/raulilma/benang-merah/pull/235), [#237](https://github.com/raulilma/benang-merah/pull/237), [#239](https://github.com/raulilma/benang-merah/pull/239), [#247](https://github.com/raulilma/benang-merah/pull/247), [#253](https://github.com/raulilma/benang-merah/pull/253)). No Indonesian sentence opens with a numeral ([#249](https://github.com/raulilma/benang-merah/pull/249)).
- Checks on every pull request: accessibility, the contrast of all text, a page weight budget, and names in the explorer's picture that never touch ([#202](https://github.com/raulilma/benang-merah/pull/202)).

#### Docs
- What a host settles before real proposals go through it ([#199](https://github.com/raulilma/benang-merah/pull/199)), whether it fits a wiki ([#124](https://github.com/raulilma/benang-merah/pull/124)), who decides ([#84](https://github.com/raulilma/benang-merah/pull/84)), runbooks in both languages, and related work ([#102](https://github.com/raulilma/benang-merah/pull/102)).
- Issue forms and a pull request template that open with the ground rules: no real proposals, no personal data, vulnerabilities reported privately ([#222](https://github.com/raulilma/benang-merah/pull/222)).
- An Indonesian summary of the evaluation, with a way in for language experts and speakers ([#243](https://github.com/raulilma/benang-merah/pull/243)).
- Before the release, the published figures and claims were checked against their sources and against each other, and the ones that disagreed were fixed ([#257](https://github.com/raulilma/benang-merah/pull/257), [#261](https://github.com/raulilma/benang-merah/pull/261)).

#### CI
- Every action pinned by its commit SHA, kept current by Dependabot ([#182](https://github.com/raulilma/benang-merah/pull/182)). The extension's development tools are locked ([#200](https://github.com/raulilma/benang-merah/pull/200)).
- The release files are built from the tag on GitHub's runner, the same bytes for the same commit, each with a signed build provenance attestation; a check keeps the four files that state the version in step ([#215](https://github.com/raulilma/benang-merah/pull/215)).
- Every lock file is checked against public advisories when it changes and every Monday ([#224](https://github.com/raulilma/benang-merah/pull/224)).
- Every pull request checks that each link inside the repository, about 2,600 of them, still reaches its file, heading or id ([#238](https://github.com/raulilma/benang-merah/pull/238)).
- The smoke test checks on MediaWiki 1.43 and 1.47 that the consent page refuses lookups over its rate limit and records nothing for them ([#246](https://github.com/raulilma/benang-merah/pull/246)).

### Known limits
- **Different words are still hard.** On the synthetic Wikithon: pair precision 0.86, pair recall 0.10, pair F1 0.18 (0.07 to 0.30). Curators do most of the grouping.
- **On the synthetic set, the proposals look no more alike than chance.** There are 33 close pairs where chance gives about 31 (p 0.39).
- **The floor still lets pairs through.** It forms 4 pairs among 40 unrelated proposals, and no model measured meets every criterion of [#136](https://github.com/raulilma/benang-merah/issues/136).
- **Groups near the threshold can differ between CPUs** with the 8-bit default. `e5-small-fp32` avoids this, at 487 MB instead of 135 MB and 1.5 to 2.4 times the time.
- **On MediaWiki 1.47 the export waits for Semantic MediaWiki**, so age bands cannot be read there and every proposal needs a curator's record.
- **A proposal joins at most one group**, so one that asks for several things counts toward only one of them ([#220](https://github.com/raulilma/benang-merah/pull/220)).
- **Counts are of proposals, not people.** The engine is never told who wrote what, so someone who writes several proposals with one idea counts once for each ([#234](https://github.com/raulilma/benang-merah/pull/234)). How to count such a writer waits for co-design ([#232](https://github.com/raulilma/benang-merah/issues/232)).
- **Makassarese is not measured.** Sasak is measured only with a caveat on spelling.

### Upgrading from 0.1.0
1. Check the tarball with `SHA256SUMS` and its attestation, and put its `BenangMerah` folder in place of the old one ([Install](https://github.com/raulilma/benang-merah/blob/v0.2.0/mediawiki/README.md#install), step 1).
2. Run `update.php`, which adds three tables. Right after it, before anyone changes the response template, run `php maintenance/run.php BenangMerah:recordConsentAnswers` once ([Install](https://github.com/raulilma/benang-merah/blob/v0.2.0/mediawiki/README.md#install), steps 3 and 4).
3. Run `php maintenance/run.php refreshLinks --namespace 2440` once, so that the reading box finds the results already saved and the views may keep what they decide for them ([Install](https://github.com/raulilma/benang-merah/blob/v0.2.0/mediawiki/README.md#install)).
4. Consent is now opt-in. A proposal is used only with its writer's yes and, by default, a curator's record that a parent or guardian agreed or that the writer is 18 or over. Read [`$wgBenangMerahConsentMode`](https://github.com/raulilma/benang-merah/blob/v0.2.0/mediawiki/README.md#wgbenangmerahconsentmode), [`$wgBenangMerahGuardianRecord`](https://github.com/raulilma/benang-merah/blob/v0.2.0/mediawiki/README.md#wgbenangmerahguardianrecord) and [Privacy](https://github.com/raulilma/benang-merah/blob/v0.2.0/mediawiki/README.md#privacy), and go through [Before real proposals](https://github.com/raulilma/benang-merah/blob/v0.2.0/docs/before-real-data.md) with the host, before the next round.
5. Result pages saved by 0.1.0 hold the words of the proposals they quote. [Results saved by earlier versions](https://github.com/raulilma/benang-merah/blob/v0.2.0/mediawiki/README.md#results-saved-by-earlier-versions) says how to hide them.
6. Run engine 0.2.0 for the next round. It writes result format 1.1; the extension reads 1.0 as well. A wiki with its own [`$wgBenangMerahFieldMap`](https://github.com/raulilma/benang-merah/blob/v0.2.0/mediawiki/README.md#wgbenangmerahfieldmap) can add `question`, so that the export also writes the Wikithon's question for the engine.
7. Every new setting has a safe default. `Special:BenangMerahConsent` is new, for curators, and each page recorded there counts towards `$wgRateLimits['benangmerah-consent']`, 1,000 an hour for each curator by default (administrators are not limited). To lower it, set its `user` key: MediaWiki takes a limit set for a group, such as the curators', only where it allows more ([Privacy](https://github.com/raulilma/benang-merah/blob/v0.2.0/mediawiki/README.md#privacy)).

### Files attached
- `BenangMerah-0.2.0.tar.gz`: the MediaWiki extension alone.
- `benang_merah-0.2.0-py3-none-any.whl`: the engine (Python 3.11 or newer).
- `SHA256SUMS`.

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
