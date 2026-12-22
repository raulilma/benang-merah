# Benang Merah

**Helps find the common threads in what young people write, across Indonesia's local languages, inside the wiki they already use, if that wiki can run it.**

[![checks](https://github.com/raulilma/benang-merah/actions/workflows/checks.yml/badge.svg)](https://github.com/raulilma/benang-merah/actions/workflows/checks.yml)

[Bahasa Indonesia](README.id.md)

*Benang merah* is Indonesian for "red thread": the line that ties many things together.

> **Status: early prototype, started December 2026.** This is an independent open source project. It is not affiliated with or endorsed by any wiki, organisation or funder named here. The repository holds no real policy proposals from young people: tests and demos use a synthetic dataset written for this project, and the evaluation uses an openly licensed research corpus.

**Who it is for.** First, the young people who write policy proposals for a *Wikithon*: their ideas should count whatever language they write in. In a Wikithon, a community wiki posts a civic question or topic, and young people answer it in writing. Next, the staff, juries and fellow contributors who read those proposals, on a community wiki that runs MediaWiki. Among them are the curators: the staff and jurors the wiki trusts to review groups.

**Who can use it today.** The tool's views are built for curators. Anyone can read a result, but fellow contributors and juries have no view of their own yet, and in the tool a writer can only say yes or no to the use of their proposal. Views for contributors and juries are [sketches on the demo site](https://raulilma.github.io/benang-merah/en/#design-questions), not built; they wait for co-design with young people and may change completely or be dropped. The plan to build what co-design asks for is in [quarter 3 of the roadmap](docs/roadmap.md#quarter-3-december-2027-to-february-2028-contributors-and-juries).

**Consent and child safety.**

- By default, a proposal is used only with its writer's yes (opt-in), given on the wiki or recorded by a curator. A writer can take the yes back at any time, and a no always wins.
- By default, a proposal also waits for a curator's record: that a parent or guardian agreed, for a writer under 18, or that the writer is 18 or over.
- The tool never guesses anyone's mood and detects no crisis: a person still reads every proposal.
- What the host and the wiki's team decide and set before any real proposal is in [docs/before-real-data.md](docs/before-real-data.md).

**What works today.**

- On an ordinary CPU, the engine suggests a few groups and keeps every other proposal as a unique voice.
- On the synthetic Wikithon, 86% of the pairs the engine puts together share an idea, but it finds only 10% of such pairs, so curators do most of the grouping ([evaluation](docs/evaluation.md#choosing-the-grouping-rule)).
- How well the engine matches the same sentence across twelve languages, and in Sasak, and what that costs, is in [docs/evaluation.md](docs/evaluation.md).
- The [MediaWiki extension](mediawiki/) keeps the result in the wiki, where curators confirm, reject, rename, merge and split groups and move proposals, each as an ordinary edit.
- The extension is tested on the long-term support releases 1.43 and 1.47. It runs in full on 1.43 with Semantic MediaWiki. On 1.47, which Semantic MediaWiki does not support yet, curators can review and curate results, but three things wait for Semantic MediaWiki: exporting proposals, quoting them (`Special:BenangMerah` links to each one instead) and reading age bands from pages. Without the export the engine has nothing to group, so a new Wikithon can be grouped only on 1.43 until Semantic MediaWiki supports 1.47 ([tested versions](mediawiki/README.md#tested-versions)).

![The groups of the synthetic result as a curator sees them, in English: the note on chance with its numbers open, then the largest group with the curator controls open, to confirm, reject or mark it as a priority, fields for its label in English and Indonesian and for a note, and the links to merge it into another group and to move its proposals or make a new group of some of them](docs/img/mediawiki-curate-en.png)

*`Special:BenangMerah` on the development wiki, with the synthetic Wikithon, taken by CI on 12 December 2026 ([more screenshots](mediawiki/README.md#screenshots)).*

**What does not, yet.** It has not run on a real Wikithon, and no threshold is tuned on real proposals. Its flags are guesses for a person to check. A proposal joins at most one group, so one that asks for several things counts toward only one of them. It counts proposals, not people: someone who writes several proposals with one idea counts once for each. It never translates.

**Try it in five minutes.** The [demo site](https://raulilma.github.io/benang-merah/en/) weaves a synthetic Wikithon, 72 invented proposals in Indonesian, Javanese and English, into a loom: each proposal is a thread, the red thread ties the groups the engine suggests, and every other proposal stays visible as a unique voice. It also shows how often those groups are right and how many shared ideas they miss, and lets you read a proposal next to the closest ones in other languages.

Or run the engine on the synthetic Wikithon with [uv](https://docs.astral.sh/uv/); the first run downloads a 135 MB model:

```sh
git clone https://github.com/raulilma/benang-merah
cd benang-merah/engine && uv sync
uv run benang-merah group ../data/synthetic/responses.jsonl \
    --wikithon ../data/synthetic/wikithon.json \
    --dictionary ../data/synthetic/dictionary.tsv \
    -o synthetic.clusters.json
uv run benang-merah report synthetic.clusters.json --lang en > report.md
```

Whether a given wiki can run it, and what it would need, is a [checklist](docs/compatibility.md) to fill in with the host.

![The demo site: what Benang Merah does, the note that it is an early prototype on synthetic data, the sections of the page, the synthetic Wikithon's question, the engine's note that its proposals look no more alike than chance, and the loom, where each proposal is a thread dyed by its language, red knots tie the groups the engine suggests and unique voices stay single threads](docs/img/site-en.png)

## Why

Some community wikis in Indonesia run *Wikithons*: a civic question or topic is posted, and young people respond with written policy proposals, in a local language such as Balinese, Banjar, Buginese, Javanese or Sasak, often next to Indonesian and English. One Wikithon can draw hundreds of proposals.

Reading all of them by hand is slow, so the usual path is to choose a small set of strong proposals and turn their key points into a policy brief. That works, but two things get lost along the way:

1. **Shared concerns.** An idea that forty young people raised in different words, and in different languages, can look smaller than one well-written winning proposal.
2. **Local language voices.** A proposal written only in a local language reaches fewer readers than one written in Indonesian, so it is easier to overlook.

**Assumptions to test.** This description does not cite a public source yet, so read these parts of it as assumptions, not facts: which languages proposals are written in, that one Wikithon can draw hundreds of them, that the usual path is a shortlist turned into a policy brief, and that shared concerns and local language voices get lost on the way. Quarter 1 of the [roadmap](docs/roadmap.md#quarter-1-june-to-august-2027-understand-and-co-design) starts by mapping the real path with staff, facilitators and juries, and this section will change with what they say.

Benang Merah helps the people who read these proposals (fellow contributors, staff and juries) see the whole picture: which ideas come up again and again, how many proposals raised them, in which languages, and which voices stand alone.

## What it does

- **Suggests groups of proposals, across languages.** A small multilingual model, running on an ordinary CPU server, places a proposal and its translation close together, even in different languages. Proposals that share an idea in different words are harder: on the synthetic Wikithon the engine links few pairs, and most of the pairs it links share an idea (pair precision 0.86, pair recall 0.10), so curators do most of the grouping ([evaluation](docs/evaluation.md#choosing-the-grouping-rule)). Proposals in Balinese, Javanese, Lontara or Makasar script are read in Latin letters by fixed rules, for matching and screening only.
- **Keeps every voice.** Proposals that join no group are listed as unique voices. Nothing is dropped.
- **Shows original words first.** Any reading aid, either the author's own text in another language or a word-level gloss from a community dictionary, is labelled as such and never presented as the author's words. In the wiki today, `Special:BenangMerah` shows only the author's own Indonesian version, when there is one; dictionary glosses are only in the engine's report and on the demo site. The demo also shows a proposal next to the closest ones in other languages; in the wiki they appear only in the reading box on proposal pages, which is off by default until the youth panel decides whether contributors want it ([reading box](mediawiki/README.md#wgbenangmerahreadingbox)).
- **Flags entries for a human look.** Empty proposals, very short ones, placeholder titles, near duplicates and text typed into the wrong language field are flagged, never deleted. So are proposals with what looks like personal data, a link, or a word from the community's needs_care list; those words are hidden in quotes until a person has read the proposal. A proposal in a script the engine cannot check word by word is flagged too, and grouped but not quoted; one in a script the model cannot read is flagged and listed as a unique voice. A proposal longer than 20,000 characters is read only that far, flagged, grouped on what was read and not quoted.
- **Keeps decisions with people, in the wiki.** Curators confirm or reject groups, rename them, merge or split them, move proposals between groups and the unique voices, mark priorities and add notes. Each action is an ordinary wiki edit, so it has history and can be reverted, and the next import keeps it.

## How it works

```mermaid
flowchart LR
    A["Wikithon proposals<br/>(Semantic MediaWiki)"] -->|exportResponses.php| B["responses.jsonl"]
    B --> C["Engine<br/>(Python, ONNX on CPU)"]
    C --> D["clusters.json"]
    D -->|importClusters.php| E["BenangMerah: page<br/>(JSON, with history)"]
    E --> F["Special:BenangMerah<br/>(curator view)"]
    E --> G["{{#benangmerah:}}<br/>(on an issue page)"]
```

1. A maintenance script reads the proposals for one Wikithon through Semantic MediaWiki and writes them as JSON Lines ([format](docs/data-format.md)). On the wiki, each response page holds one proposal.
2. The engine embeds every proposal with a quantized multilingual model, groups only the proposals that are clearly close in meaning and leaves the rest as unique voices, picks representative proposals for each group, suggests a label from the authors' own words, and flags entries that need a look.
3. The result is stored on the wiki as a JSON page, so every change to it has history.
4. Curators review the groups on `Special:BenangMerah`. Priority groups can be embedded on the page that tracks the issue.

How this compares with nearby tools, from Pol.is and Decidim to U-Report and Wikimedia's MinT, and with methods such as BERTopic, is in [docs/related-work.md](docs/related-work.md).

## Principles

- **Local and private.** Processing runs on the organisation's own server. No third-party AI service sees the proposals.
- **Original words first.** Translations and glosses are reading aids, always labelled.
- **People decide.** The tool suggests; curators decide. Every action can be undone.
- **Ideas, not people.** The tool groups ideas. It does not score, rank or profile anyone. Age band and school never reach the results. Keywords and labels use only words found in at least two proposals of a group, and leave out words written like names.
- **Small and cheap.** No GPU. Grouping 1,000 short proposals took 4.0 to 12.5 seconds, with a peak memory of about 600 MB ([measurements](engine/README.md#on-x86)). That was on a shared GitHub cloud computer with an x86 processor, the common kind in servers, and the time depends on which CPU it got. The engine used two threads, that is, it worked on two things at once.

The full text is in [docs/principles.md](docs/principles.md). Only its short safety floor is fixed; the rest is a draft until the host wiki and a youth panel ratify it.

## Repository

| Path | What |
|---|---|
| [`engine/`](engine/) | Grouping engine and command line tool (Python, ONNX Runtime on CPU) |
| [`eval/`](eval/) | Cross-language evaluation on NusaX and LoraxBench, and CPU timings ([findings](docs/evaluation.md)) |
| [`mediawiki/`](mediawiki/) | MediaWiki extension and a development wiki |
| [`site/`](site/) | Public demo site |
| [`data/synthetic/`](data/synthetic/) | Synthetic Wikithon for tests and the demo |
| [`schema/`](schema/) | JSON Schemas for the input and the result |
| [`docs/`](docs/) | [Data format](docs/data-format.md), [principles](docs/principles.md), [roadmap](docs/roadmap.md), [decision records](docs/decisions/README.md), [evaluation](docs/evaluation.md), [related work](docs/related-work.md), [checklist for a host wiki](docs/compatibility.md), [runbook for the wiki's team](docs/runbook.md) |
| [`tools/`](tools/) | Repository checks, the [site check](tools/site-check/) and the script that takes the demo picture above |

## Data

- **No real proposals here.** Young people's writing is not republished in this repository, in tests or in the demo.
- **Synthetic Wikithon.** Tests and the demo use invented proposals, marked as synthetic in every file.
- **NusaX** ([Winata et al., 2023](https://aclanthology.org/2023.eacl-main.57/)) provides the same sentences in Indonesian, English and ten local languages. It is used to measure whether the same sentence, written in different languages, lands close together, and how often translations of one sentence end up in one group ([findings](docs/evaluation.md)).
- **LoraxBench** ([Aji and Cohn, 2025](https://aclanthology.org/2025.emnlp-main.881/)) provides 251 Indonesian sentences from Wikipedia, news and web articles, from IndoNLI ([Mahendra et al., 2021](https://aclanthology.org/2021.emnlp-main.821/)), translated by native speakers into 19 languages of Indonesia. It is used to measure Sasak, which NusaX does not have, and four NusaX languages again: Sasak sentences land next to their Indonesian translation (`e5-small` top 1 0.988, 95% interval 0.974 to 0.998), but a baseline that sees only spelling does as well. Its sentences labelled Makassarese are mostly Buginese, so Makassarese is not measured yet ([findings](docs/evaluation.md#loraxbench-sasak-and-four-languages-again)).

## What comes next

The plan for the next twelve months is in [docs/roadmap.md](docs/roadmap.md). Its first step is to put the prototype in front of young contributors, staff and juries and let them reshape it. Who decides what, how a youth panel can block a change, and how decisions are written down is in [GOVERNANCE.md](GOVERNANCE.md).

## Licence

- Code: [Apache License 2.0](LICENSE).
- MediaWiki extension in `mediawiki/`: [GPL 2.0 or later](LICENSES/GPL-2.0-or-later.txt), like MediaWiki itself.
- Documentation and the synthetic dataset: [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt).
- Data derived from NusaX keeps the licence of NusaX, with attribution.
- If you reuse or adapt the code, keep the [`NOTICE`](NOTICE) file, as the Apache License asks, and cite the project with [`CITATION.cff`](CITATION.cff) (GitHub shows it as "Cite this repository").
- The LoraxBench file in `eval/data/loraxbench/` keeps its licence, CC BY 4.0; results derived from it, and from the IndoNLI sentences in it, are shared under CC BY-SA 4.0, with attribution.

## Acknowledgements

Benang Merah builds on [MediaWiki](https://www.mediawiki.org/), [Semantic MediaWiki](https://www.semantic-mediawiki.org/), [Page Forms](https://www.mediawiki.org/wiki/Extension:Page_Forms), [ONNX Runtime](https://onnxruntime.ai/), the NusaX corpus by Genta Indra Winata, Alham Fikri Aji, Samuel Cahyawijaya and colleagues, and LoraxBench by Alham Fikri Aji and Trevor Cohn, built on IndoNLI by Rahmad Mahendra and colleagues.

Maintained by Raul Ilma Rajasa ([@raulilma](https://github.com/raulilma)).
