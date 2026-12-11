# Related work

Benang Merah is not the first tool that helps people make sense of a large amount of public input, and it borrows ideas from several. This page describes the closest open source projects, each from its own repository as of December 2026, and explains where Benang Merah takes a different path and why. The point is not that Benang Merah is better in general: it is shaped for one context, where the writers are young, many are under 18, many write in local languages with little training data, and the community already runs its own MediaWiki on a small budget.

## Closest projects

| Project | Maintainer | What it does | Licence |
|---|---|---|---|
| [Pol.is](https://github.com/compdemocracy/polis) | The Computational Democracy Project | Participants vote agree or disagree on short statements written by other participants; the system groups participants by their voting patterns and shows where groups agree and differ. | AGPL 3.0 |
| [Talk to the City](https://github.com/AIObjectives/talk-to-the-city-reports) | AI Objectives Institute | A pipeline that uses large language models to turn open-ended public input into interactive reports of topics and claims. | Apache 2.0 |
| [Sensemaking tools](https://github.com/Jigsaw-Code/sensemaking-tools) | Jigsaw (Google) | A proof of concept that uses Gemini models through an API key for topic modelling, quote extraction, quote ranking with classifiers, summarisation and simulated juries. | Apache 2.0 |
| [Decidim](https://github.com/decidim/decidim) | The Decidim community | A participatory democracy framework for proposals, votes, meetings and processes, used by cities and organisations. | AGPL 3.0 |

## Where Benang Merah differs, and why

**Processing stays on the organisation's server.** Tools built on large language models usually send the text to a hosted model. For writing by minors, that raises questions of consent and of Indonesia's Personal Data Protection Law. Benang Merah uses small multilingual models that run offline on a CPU, so young people's policy proposals never leave the wiki's own server.

**No ranking of people's words.** Ranking quotes by qualities such as reasoning is useful in some settings, but in a youth consultation it risks rewarding the writers who already write the way adults expect. Benang Merah shows the shape of shared ideas and lists unique voices; it does not score anyone or anything they wrote.

**No generated words in young people's mouths.** A generated summary can read like something young people said when none of them wrote it. Benang Merah shows the authors' original words first, uses no machine translation, and labels every machine-suggested group label as such.

**Local languages are measured, not assumed.** How well large models handle Balinese, Buginese, Banjar or Sasak is not well measured. Benang Merah publishes its [evaluation](evaluation.md) per language, including where it is weak, and plans speaker-made test sets for languages that public corpora leave out.

**Inside the platform the community already runs.** Benang Merah is a MediaWiki extension, so curation decisions are wiki edits with history, under the community's existing governance. The other tools mostly run as separate platforms or pipelines.

**Ideas, not people.** Pol.is groups participants by how they vote, which is powerful for finding consensus in a deliberation. Benang Merah groups written ideas and keeps no profile of participants.

## What Benang Merah borrows

- From Pol.is: the conviction that showing the structure of opinion, including minority positions, matters more than a single summary.
- From Talk to the City and the sensemaking tools: presenting groups through representative quotes, so readers meet people's own words.
- From Decidim: the idea that the tool belongs inside a participatory process with clear governance, not beside it.

## Licence

This document is licensed under [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt).
