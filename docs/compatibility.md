# Checklist for a host wiki

[Bahasa Indonesia](compatibility.id.md)

Benang Merah is meant to run inside the wiki a community already uses, but whether it can depends on that wiki: its MediaWiki release, its extensions, who can work on its server, and where a small Python program can run. This page is to fill in with a host in one sitting. The table is the checklist. The notes under it say, for each line, why it matters, what happens without it, and the workaround if there is one. Every fact here comes from the project's own documents, mostly the [extension's README](../mediawiki/README.md) and the [engine's README](../engine/README.md), linked where it is used.

## The checklist

| | Ask the host | Fits as it stands | Answer |
|---|---|---|---|
| 1 | Which MediaWiki release and PHP version does the wiki run, and does that release still get security fixes? | MediaWiki 1.43, PHP 8.1 or newer | |
| 2 | Are the fields of a proposal stored with Semantic MediaWiki, with Cargo, or neither? | Semantic MediaWiki | |
| 3 | How do young people write their proposals: with Page Forms, another form, or the editor? | Any way that gives each proposal its own page | |
| 4 | Are edits reviewed before readers see them, with FlaggedRevs or Approved Revs? | Either: no review, or one of the two | |
| 5 | Who can install an extension and run maintenance scripts on the wiki server? | A named person, at each Wikithon | |
| 6 | Where can the engine run: on the wiki server, or on another machine the host controls? | A machine the host controls, with uv, and Python 3.13, which uv downloads when the machine has none | |
| 7 | How much memory and disk are free there? | 1 GB of memory while the engine runs, and 0.6 GB of disk (`e5-small-fp32`: more than 1 GB of memory, and 0.9 GB of disk) | |
| 8 | Can that machine reach the internet once, or will a copy of the model be brought in? | Either | |
| 9 | Which consent mode fits the Wikithon, and who writes the consent texts? | Opt-in, with texts by the host and the youth panel | |
| 10 | How many proposals does a Wikithon get? | Up to 1,000 for the engine and 3,000 for the wiki, as measured | |
| 11 | Does every writer write with an account of their own, logged in? | Yes | |

## Notes

### 1. MediaWiki release and support

- **Why it matters.** The extension needs MediaWiki 1.43 or newer and PHP 8.1 or newer (8.3 on MediaWiki 1.47, which needs it). CI tests both long-term support releases: 1.43, which has security support until December 2027, and 1.47, released on 30 November 2026 ([tested versions](../mediawiki/README.md#tested-versions)). A release without security fixes is a risk of its own on a wiki where young people write.
- **Without it.** MediaWiki will not load the extension on a release older than 1.43. The releases between 1.43 and 1.47 are not tested. On 1.47 everything runs except the export, and `Special:BenangMerah` links to proposals instead of quoting them, because Semantic MediaWiki does not support 1.47 yet (note 2). So a wiki that wants the engine's groups stays on 1.43 for now.
- **Workaround.** An upgrade to 1.43, planned with the wiki's team and tried on a staging copy first, as the [roadmap](roadmap.md#risks) plans. It also brings the wiki back under security support.

### 2. Semantic MediaWiki or Cargo

- **Why it matters.** `exportResponses.php` finds the proposals of a Wikithon with a Semantic MediaWiki query and reads each field from a property ([mapping](../mediawiki/README.md#mapping-onto-a-semantic-mediawiki-and-page-forms-wiki)). `Special:BenangMerah` reads the words it quotes the same way, on every view. Both are tested with Semantic MediaWiki 7.4.1 on MediaWiki 1.43.
- **Without it.** The export stops with a message that it needs Semantic MediaWiki and writes nothing, so the engine has nothing to group. `Special:BenangMerah` links to each proposal instead of quoting it. Importing a result, curating it, consent and `{{#benangmerah:}}` still work. No age band can be read, so by default every proposal needs a curator's record that a parent or guardian agreed ([guardian's record](runbook.md#the-guardians-record)). Benang Merah does not read Cargo tables, so a wiki with Cargo alone is in the same place as a wiki with neither.
- **Workaround.** Add Semantic MediaWiki on 1.43 and store each field of a proposal as a property, as the mapping describes: an existing template keeps its fields and gains a `#set` call, as the development wiki's template does. There is no export without Semantic MediaWiki yet. A file written some other way would have to follow the [data format](data-format.md) and leave out, on its own, every proposal whose consent does not count (note 9), which `exportResponses.php` does today.

### 3. Page Forms

- **Why it matters.** A form is the easiest way for young people to fill in each field of a proposal, the answer to the consent question among them (note 9). The development wiki writes its proposals with Page Forms 6.0.11.
- **Without it.** Nothing in Benang Merah needs Page Forms. The export reads the properties of a proposal page, however they were saved. A proposal page is a page in the namespaces that `$wgBenangMerahProposalNamespaces` names, the main namespace by default; a proposal saved anywhere else, such as on a user page, is not read ([configuration](../mediawiki/README.md#wgbenangmerahproposalnamespaces)).
- **Workaround.** Writers fill in the fields of the proposal template in the editor, the consent answer among them.

### 4. FlaggedRevs or Approved Revs

- **Why it matters.** A wiki where people under 18 write may review edits before readers see them. Then the words Benang Merah groups and quotes should be the reviewed ones.
- **Without it.** Nothing changes: Benang Merah needs neither. With one of them, a proposal on a page it reviews is read from the revision a reviewer accepted, its words and its consent. While an edit waits for review, the proposal is still exported and quoted with the accepted words, and the export report counts how many were; once a reviewer accepts the edit, the export uses the new words at once, and the views quote them once the next round has screened them, linking to the proposal until then. A proposal that no reviewer has accepted yet is left out of the export and counted, and reads as withdrawn on `Special:BenangMerah`; an edit that says no counts at once, without a reviewer ([privacy](../mediawiki/README.md#privacy)). CI checks this with Approved Revs 2.4.2; FlaggedRevs is checked [by hand](../mediawiki/README.md#reviewed-revisions-with-flaggedrevs).
- **Workaround.** None is needed. Benang Merah reads the accepted revision itself, so nothing has to be rebuilt after an approval.

### 5. Installing and running maintenance scripts

- **Why it matters.** Installing the extension means adding its folder to `extensions/` and one line to `LocalSettings.php`, then running `update.php`, which makes its three tables, and `recordConsentAnswers.php` once ([install](../mediawiki/README.md#install)). Each Wikithon then needs two maintenance scripts run on the wiki server: `exportResponses.php` before grouping and `importClusters.php` after it ([using it](../mediawiki/README.md#using-it)). One command, `round.sh`, runs both with the engine in between, by hand or every night, and the [runbook](runbook.md) takes the wiki's team through it. If proposals live in a namespace of their own, Semantic MediaWiki's `rebuildData` runs once as well. Results use the namespace numbers 2440 and 2441, and a wiki that already uses them picks others ([namespace](../mediawiki/README.md#namespace)).
- **Without it.** The extension cannot be installed, and no proposal can be exported. Curators never need the server: their work happens on `Special:BenangMerah`.
- **Workaround.** None in Benang Merah. A wiki whose hosting does not let the community add extensions or run scripts has to ask whoever runs that hosting.

### 6. Where the engine runs

- **Why it matters.** The engine is a Python program, installed with uv, that runs only when a Wikithon is grouped: it reads `responses.jsonl`, writes `clusters.json` and stops ([install](../engine/README.md#install)). The export holds the words of every proposal in it, and the [principles](principles.md#4-it-stays-at-home) keep processing on the organisation's own server, with no third-party AI service. With the default model each machine repeats its own result byte for byte, but another kind of CPU can place proposals near the threshold differently: 7 of the 67 synthetic proposals, and up to 483 of 992 in a crowded test set ([results on other CPUs](../engine/README.md#results-on-other-cpus)). So it helps to keep to one machine.
- **Without it.** A hosting plan that runs PHP but not Python can hold the wiki, not the engine.
- **Workaround.** Run the engine on another machine the host controls. Only `responses.jsonl` and the question, `wikithon.json`, go there, and `clusters.json` comes back. Move the export the way the host moves other private files, and delete it after the run. `round.sh` needs the engine on the wiki server, so on this path the three steps run by hand. A host that cannot keep to one machine, or wants anyone to be able to check a result on their own computer, can choose the full precision file of the same model: `--model e5-small-fp32`, or `MODEL=e5-small-fp32` in the settings of `round.sh`. It gave the same groups on all four kinds of CPU measured, for a 487 MB download instead of 135 MB, peaks of 956 to 983 MB instead of 534 to 617 MB on Linux, and about twice the time ([the same groups on any CPU](../engine/README.md#the-same-groups-on-any-cpu)). Choose it before the first round: switching files changes the groups once.

### 7. Free memory and disk

- **Why it matters.** With the default model a whole run peaked at 534 to 826 MB of memory on every machine measured: at most 617 MB on Linux, and more on macOS, which counts memory differently. The evaluation's budget for a small server is less than 1 GB ([the smallest server](#the-smallest-server-for-the-engine)). The full precision file of note 6 peaked at 956 to 983 MB on Linux, too close to 1 GB to fit that budget. The memory is needed only while the engine runs, which takes seconds. On disk, the default model takes 135 MB, or 487 MB for `e5-small-fp32`. The Python environment that the runbook installs, without the engine's development tools, took 289 MB on Linux x86_64 and 281 MB on arm64, the Python that uv downloads when the server has no 3.13 another 105 MB or 88 MB, uv 39 MB or 33 MB, and the code 28 MB: about 0.6 GB in all with the default model ([the smallest server](#the-smallest-server-for-the-engine) says how it was measured). While it installs, uv's cache in the installing account's home holds the same packages. On the same disk as `/opt/benang-merah`, uv links them, which adds about 5 MB; on another disk it copies them, which adds about as much as the environment until `uv cache clean`.
- **Without it.** Nothing smaller has been measured.
- **Workaround.** Run the engine on another machine the host controls (note 6).

### 8. Network once, or an offline copy

- **Why it matters.** The first run downloads the default model, 135 MB (`e5-small-fp32`: 487 MB), from Hugging Face, pinned to one commit and checked against its SHA-256 ([model files](../engine/README.md#model-files)). `uv sync` downloads the engine's Python packages once as well. Apart from these downloads the engine uses no network and sends no telemetry, and it turns off ONNX Runtime's own. The extension loads nothing from outside the wiki.
- **Without it.** A run that cannot get the model stops with exit code 3 and one line that says what went wrong and what to do.
- **Workaround.** Fetch the model on another machine with `uv run benang-merah models --fetch e5-small` (or `e5-small-fp32`), copy the model folder over (the fetch writes it as `Xenova--multilingual-e5-small` inside its cache folder), point `BENANG_MERAH_CACHE` at the folder that holds it, and set `BENANG_MERAH_OFFLINE=1` so that the engine never tries the network. A copied file is checked against its SHA-256 the first time it is used. `HF_ENDPOINT` takes the download from a mirror instead. With `round.sh`, `--fetch-model` downloads the model ahead of time, and `OFFLINE=yes` keeps every round off the network ([runbook](runbook.md#6-download-the-model-once)). The repository has no offline install for the Python packages.

### 9. Consent mode and consent texts

- **Why it matters.** Benang Merah uses a proposal only with consent ([privacy](../mediawiki/README.md#privacy)). In opt-in mode, the default, that is the author's own yes, saved in an edit of their own, or given outside the wiki, such as on paper, and recorded by a curator on `Special:BenangMerahConsent`. By default a writer under 18, or one who gives no age band, also needs a curator's record that a parent or guardian agreed, in addition to their own yes, never instead of it ([the guardian's record](runbook.md#the-guardians-record)). A no always wins. Opt-out mode is only for a Wikithon where every writer is an adult and knew before writing that their words are grouped and quoted unless they say no ([consent mode](../mediawiki/README.md#wgbenangmerahconsentmode)). The host and the youth panel write the consent texts, in Indonesian and the local language ([principle 7](principles.md#7-consent-and-the-right-to-be-left-out)). The wording on the development wiki is a placeholder, marked as a draft.
- **Without it.** With no consent question, no author can say yes, so opt-in mode uses only the proposals whose consent a curator recorded. A consent or opt-out category without a page, or a mode the extension does not know, stops the export and keeps every proposal out of `Special:BenangMerah`, with an error that names the setting.
- **Workaround.** For proposals written before the question was asked, their authors add the yes in an edit of their own, or a curator records consent given outside the wiki. A page typed in by someone else, such as a teacher, needs a curator's record too, because the author is the account that created the page (note 11). Protect the template, so that only administrators can change which answer adds which category.

### 10. How many proposals

- **Why it matters.** A result is one wiki page, of about 460 to 840 bytes per proposal, and MediaWiki caps a page at `$wgMaxArticleSize`, 2 MiB by default: roughly 2,500 to 4,600 proposals ([import the result](../mediawiki/README.md#3-import-the-result)). The export reads at most `$smwgQMaxLimit` proposals in one run, 10,000 by default. The wiki's views were measured up to 3,000 proposals and show long lists 50 at a time, the flagged proposals and the table of groups on the result page included since [#137](https://github.com/raulilma/benang-merah/pull/137), and fewer results a page on the list of results when they are large since [#217](https://github.com/raulilma/benang-merah/pull/217) ([measured at scale](../mediawiki/README.md#measured-at-scale)). The engine was measured up to 1,000.
- **Without it.** A result over the limit is refused, even with `--force`, and nothing is saved; the script says how large it would be and what the limit is. With more proposals than `$smwgQMaxLimit`, the export says so.
- **Workaround.** Raise `$wgMaxArticleSize`, which raises it for every page of the wiki, or `$smwgQMaxLimit`.

### 11. Writers' own accounts

- **Why it matters.** In opt-in mode a writer's yes counts only when the account that created the proposal's page saved it ([privacy](../mediawiki/README.md#privacy)). A yes saved logged out does not count, since a school's shared IP address says nothing about who wrote it, and neither does one saved with a temporary account, which belongs to a browser that a whole class may share. A page that someone else typed in for a writer, such as a teacher, has that person as its author. So the answer to this line sets how much consent curators record by hand.
- **Without it.** A proposal whose yes does not count is used only once a curator records on `Special:BenangMerahConsent`, with a reason, that its writer gave consent outside the wiki, such as on paper. Until then it is left out of the export and of every view.
- **Workaround.** Collect each writer's yes the way the host's own process allows, such as on paper, and have a curator record them: the form takes up to 100 pages at once, one per line, as for a class whose forms came back together. This comes in addition to the record that a parent or guardian agreed, or that the writer is 18 or over, which by default every proposal needs too, on the same form ([the guardian's record](runbook.md#the-guardians-record)). Accounts are among the [decisions for the host and the youth panel](before-real-data.md#decisions-for-the-host-and-the-youth-panel) before real proposals.

## The smallest server for the engine

The engine has not run on a small dedicated server yet. These are the published measurements to size one from:

| | What it takes | Measured |
|---|---|---|
| Processor | 2 CPU threads, no GPU | Every run used 2 threads: on an Apple M3 Pro (arm64), on GitHub's x86_64 runners with AMD EPYC and Intel Xeon CPUs, and on its Apple M1 and Linux arm64 runners ([speed and memory](../engine/README.md#speed-and-memory), [on x86](../engine/README.md#on-x86), [the same groups on any CPU](../engine/README.md#the-same-groups-on-any-cpu)) |
| Memory | 1 GB free while it runs | With the default model, peaks of 534 to 617 MB on Linux and 626 to 826 MB on macOS for a whole run, with 72 or 1,000 proposals. The [evaluation](evaluation.md#choosing-the-default-model) sets less than 1 GB as the budget for a server with 2 vCPUs |
| Disk | About 0.6 GB: 135 MB for the default model, 281 to 289 MB for the Python environment, up to 105 MB for a Python of uv's own, up to 39 MB for uv and 28 MB for the code | The model's download ([embedding models](../engine/README.md#embedding-models)). The rest measured on 22 December 2026, on GitHub's ubuntu-24.04 (x86_64) and ubuntu-24.04-arm (arm64) runners, installed as the [runbook](runbook.md#3-install-the-engine) does, `uv sync --locked --no-dev --python 3.13`, with uv 0.14.0, Python 3.13.18 and the lock file of 0.2.0. Without `--no-dev` the environment holds the engine's development tools too, which add 95 to 109 MB ([engine-size.yml](../.github/workflows/engine-size.yml), which measures again whenever the lock file changes) |
| Software | uv, and Python 3.13, which uv downloads when the server has none | [Install](../engine/README.md#install), and the runbook's [install step 3](runbook.md#3-install-the-engine) |
| Time | Seconds | With the default model, 1,000 proposals in 4.0 to 12.5 s on the x86 runners, 12.6 to 12.8 s on the Arm runners and 7.6 to 13.0 s on Apple silicon; the 72 synthetic ones in 0.9 to 2.5 s |

So the measurements point to a server with 2 vCPUs and 1 GB of memory free for the engine, or more than that for `e5-small-fp32` (note 6), which peaked at up to 983 MB on Linux. What they do not cover:

- **A small dedicated server.** The Mac was shared with other work, and a shared cloud runner is not a small server, so read the times as an order of magnitude.
- **More than 1,000 proposals.** No larger input was measured, and the 1,000 are sentences of the synthetic proposals recombined.
- **Long proposals.** Memory grows with the length of a text. The evaluation measured that for the model alone: 100 paragraphs of about 360 tokens, one at a time, peaked at 681 MB ([cost](evaluation.md#cost)).

The first run on the host's own machine is the real test, and `generator.settings.machine` in its result records the CPU it ran on. On the wiki server, the extension adds no service of its own, and three small database tables: `benangmerah_answer` records what each revision of a proposal page answered when it was saved, `benangmerah_screening` keeps the reasons of the engine's flags for curators, and `benangmerah_reading` tells the reading box which results name a proposal, and the views which results to count again when a proposal's page changes. Removing the extension drops all three, with the rest of what it keeps ([removing everything](runbook.md#removing-everything)).

## Reading the answers

- Lines 1, 2 and 5 decide whether the wiki can run the extension, and lines 6, 7 and 8 whether the host can run the engine on a machine of its own.
- Lines 9 and 11 are settled before any real proposal is exported, since line 11 says how much consent curators record by hand. The first pilot on a real Wikithon waits until the host has agreed to it and the youth panel has reviewed the consent and opt-out text ([governance](../GOVERNANCE.md#what-holds-today-while-there-is-no-panel)).
- Once every line fits, [Before real proposals](before-real-data.md) is the checklist to go through before the first real round: the decisions for the host and the youth panel, the safe settings, what to protect and how to run rounds.
- A line that does not fit yet, and has no workaround the host can accept, is worth an issue in this repository.

## Licence

This document is licensed under [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt).
