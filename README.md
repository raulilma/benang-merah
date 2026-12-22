# Benang Merah

**Helps find the common threads in what young people write, across Indonesia's local languages, inside the wiki they already use, if that wiki can run it.**

[![checks](https://github.com/raulilma/benang-merah/actions/workflows/checks.yml/badge.svg)](https://github.com/raulilma/benang-merah/actions/workflows/checks.yml)

[Bahasa Indonesia](README.id.md)

*Benang merah* is Indonesian for "red thread": the line that ties many things together.

> **Status: early prototype, started December 2026.** This is an independent open source project. It is not affiliated with or endorsed by any wiki, organisation or funder named here. The repository holds no real policy proposals from young people: tests and demos use a synthetic dataset written for this project, and the evaluation uses an openly licensed research corpus.

**Who it is for.** First, the young people who write policy proposals for a *Wikithon*: their ideas should count whatever language they write in. In a Wikithon, a community wiki posts a civic question or topic, and young people answer it in writing. Next, the staff, juries and fellow contributors who read those proposals on a wiki that runs MediaWiki, among them the curators who review the groups. The host wiki decides who curates and, separately, who keeps the consent records, which say something about the writers, so young volunteers can group proposals without seeing them ([rights](mediawiki/README.md#rights)).

**Who can use it today.** The tool's views are built for curators, and the [curator guide](docs/curator-guide.md) explains them in plain words. Anyone can read a result, but fellow contributors and juries have no view of their own yet, and in the tool a writer can only say yes or no to the use of their proposal. Views for contributors and juries are [sketches on the demo site](https://raulilma.github.io/benang-merah/en/#design-questions), not built; they wait for co-design with young people and may change completely or be dropped. The plan to build what co-design asks for is in [quarter 3 of the roadmap](docs/roadmap.md#quarter-3-december-2027-to-february-2028-contributors-and-juries).

**Consent and child safety.**

- By default, a proposal is used only with its writer's yes (opt-in), given on the wiki or recorded by a curator. A writer can take the yes back at any time, and a no always wins.
- By default, a proposal also waits for a curator's record: that a parent or guardian agreed, for a writer under 18, or that the writer is 18 or over. `Special:BenangMerahConsent` lists the proposals of a Wikithon that wait only for that record, so whoever keeps the consent records can record it for up to 100 at once, as for a class whose forms came back together.
- The tool never guesses anyone's mood and detects no crisis: a person still reads every proposal.
- What the host and the wiki's team decide and set before any real proposal is in [docs/before-real-data.md](docs/before-real-data.md).

**What works today.** In the wiki, curators get one page for each Wikithon that lists every proposal that may be used, quotes proposals in their writers' own words, shows which languages they were written in and keeps each proposal that joins no group as a unique voice. They group proposals by hand, as wiki edits with history that can be undone; when the engine runs again, their work stays and new matches come as suggestions; and nothing is used without the consent above.

- On the synthetic Wikithon, 86% of the pairs the engine puts together share an idea, but it finds only 10% of such pairs (pair precision 0.86, pair recall 0.10), so curators do most of the grouping ([evaluation](docs/evaluation.md#choosing-the-grouping-rule)).
- On that set the engine finds 33 close pairs where chance gives about 31, so the wiki and the demo say above its groups: "These proposals are not more alike than unrelated texts would be by chance; read the suggested groups as weak hints."
- How well the engine matches the same sentence across twelve languages, and what that costs, is in [docs/evaluation.md](docs/evaluation.md). Balinese translations are matched (top 1 0.939 on NusaX), though no better than by spelling alone (0.944); its registers are untested, and the larger models that match it better need more memory. Sasak sentences land next to their Indonesian translation (top 1 0.988), but so does a baseline that sees only spelling, and Makassarese is not measured yet ([findings](docs/evaluation.md#loraxbench-sasak-and-four-languages-again)).
- The [MediaWiki extension](mediawiki/) is tested on the long-term support releases 1.43 and 1.47. It runs in full on 1.43 with Semantic MediaWiki. On 1.47, which Semantic MediaWiki does not support yet, curators can review and curate results, but proposals cannot be exported, quoted (`Special:BenangMerah` links to each one instead) or have their age bands read, so a new Wikithon can be grouped only on 1.43 until Semantic MediaWiki supports 1.47 ([tested versions](mediawiki/README.md#tested-versions)).

![The synthetic result as a curator sees it, in English: the note on chance, then the largest group with the controls to confirm, reject or prioritise it, label it, add a note, merge it or move its proposals](docs/img/mediawiki-curate-en.png)

*`Special:BenangMerah` on the development wiki, with the synthetic Wikithon, taken by CI on 22 December 2026 ([more screenshots](mediawiki/README.md#screenshots)).*

**What does not, yet.** It has not run on a real Wikithon, and no threshold is tuned on real proposals. Its flags are guesses for a person to check. A proposal joins at most one group, so one that asks for several things counts toward only one of them. It counts proposals, not people: someone who writes several proposals with one idea counts once for each. It never translates.

**Try it in five minutes.** The [demo site](https://raulilma.github.io/benang-merah/en/) weaves a synthetic Wikithon, 72 invented proposals in Indonesian, Javanese and English, into a loom where the red thread ties the groups the engine suggests and every other proposal stays visible as a unique voice. Or run the engine on it with [uv](https://docs.astral.sh/uv/); the first run downloads a 135 MB model:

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

![The demo site: what Benang Merah does, what curators can do in the wiki today, that it is an early prototype on synthetic data, the question, the note on chance, and the loom of proposals as threads, with red knots for the groups](docs/img/site-en.png)

## Why

Wikithon proposals come in a local language such as Balinese, Banjar, Buginese, Javanese or Sasak, often next to Indonesian and English, and one Wikithon can draw hundreds. Reading them all by hand is slow, so the usual path is a shortlist of strong proposals turned into a policy brief. On the way, an idea that forty young people raised in different words and languages can look smaller than one well-written winning proposal, and a proposal written only in a local language reaches fewer readers, so it is easier to overlook. Benang Merah helps readers see which ideas come up again and again, how many proposals raised them, in which languages, and which voices stand alone.

**Assumptions to test.** This description cites no public source yet, so read the languages, the hundreds of proposals, the shortlist and what gets lost as assumptions, not facts. Quarter 1 of the [roadmap](docs/roadmap.md#quarter-1-june-to-august-2027-understand-and-co-design) starts by mapping the real path with staff, facilitators and juries, and this section will change with what they say.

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

The engine runs on the organisation's own server, with no GPU, and no third-party AI service sees the proposals. A small multilingual model places a proposal close to its translation, even in another language; the engine groups only proposals clearly close in meaning, suggests labels from the writers' own words and flags entries for a person to check, such as what looks like personal data or a text longer than the 20,000 characters it reads. Nothing is dropped, and flagged words are hidden in quotes until a person has read the proposal ([flags](docs/data-format.md#flags)). Balinese, Javanese, Lontara and Makasar script are read in Latin letters by fixed rules, for matching and screening only. Grouping 1,000 short proposals took 4.0 to 12.5 seconds, depending on the CPU, with two threads and a peak memory of about 600 MB, on a shared GitHub cloud computer with an x86 processor ([measurements](engine/README.md#on-x86)).

Reading aids come after the original words and are always labelled. On `Special:BenangMerah`, every reader gets the author's own Indonesian version, when there is one. Curators also see, under each proposal on the page of a group's proposals and on that of the unique voices, up to three proposals in other languages that the engine found closest to it, each linked, to read next to it ([how](mediawiki/README.md#4-review-the-groups)). The reading box on proposal pages shows those to every reader, but it is off by default until the youth panel decides whether contributors want it ([reading box](mediawiki/README.md#wgbenangmerahreadingbox)). Dictionary glosses appear only in the engine's report and on the demo site.

Nobody is scored, ranked or profiled: age band and school never reach the results, and labels use only words found in at least two proposals of a group. Of the [principles](docs/principles.md), only a short safety floor is fixed; the rest is a draft until the host wiki and a youth panel ratify it. Nearby tools, from Pol.is and Decidim to U-Report and Wikimedia's MinT, and methods such as BERTopic are compared in [docs/related-work.md](docs/related-work.md).

## What comes next

The plan for the next twelve months, starting with young contributors, staff and juries reshaping the prototype, is in [docs/roadmap.md](docs/roadmap.md). Who decides what, how a youth panel can block a change, and how decisions are written down is in [GOVERNANCE.md](GOVERNANCE.md). How to help, with or without GitHub, and what each folder holds is in [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

Code: [Apache License 2.0](LICENSE). The MediaWiki extension: [GPL 2.0 or later](LICENSES/GPL-2.0-or-later.txt). Documentation and the synthetic dataset: [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt). Data from NusaX and LoraxBench, and results derived from them, carry the licences that [`NOTICE`](NOTICE) sets out. Keep that file when you reuse the code, as the Apache License asks, and cite the project with [`CITATION.cff`](CITATION.cff).

## Acknowledgements

Benang Merah builds on [MediaWiki](https://www.mediawiki.org/), [Semantic MediaWiki](https://www.semantic-mediawiki.org/), [Page Forms](https://www.mediawiki.org/wiki/Extension:Page_Forms) and [ONNX Runtime](https://onnxruntime.ai/). The evaluation uses NusaX ([Winata et al., 2023](https://aclanthology.org/2023.eacl-main.57/)) by Genta Indra Winata, Alham Fikri Aji, Samuel Cahyawijaya and colleagues, the same sentences in Indonesian, English and ten local languages, and LoraxBench ([Aji and Cohn, 2025](https://aclanthology.org/2025.emnlp-main.881/)) by Alham Fikri Aji and Trevor Cohn: 251 Indonesian sentences of IndoNLI ([Mahendra et al., 2021](https://aclanthology.org/2021.emnlp-main.821/)), by Rahmad Mahendra and colleagues, translated by native speakers into 19 languages of Indonesia.

Maintained by Raul Ilma Rajasa ([@raulilma](https://github.com/raulilma)).
