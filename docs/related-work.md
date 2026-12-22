# Related work

[Bahasa Indonesia](related-work.id.md)

Benang Merah is not the first tool that helps people make sense of a large amount of public input, and it borrows ideas from several. This page describes its closest neighbours: tools for making sense of public input, youth participation, setting priorities, machine translation in the Wikimedia world, the methods the engine could have used, and the language resources its evaluation stands on. It explains where Benang Merah takes a different path and why. The point is not that Benang Merah is better in general: it is shaped for one context, where the writers are young, many are under 18, many write in local languages with little training data, and the community already runs its own MediaWiki on a small budget.

What this page says about another project comes from that project's own published material (its repository, documentation, official page or paper), linked in each section and checked on 12 December 2026. Projects change, so read it as a picture of that day.

## Making sense of public input

| Project | Maintainer | What it does | Licence |
|---|---|---|---|
| [Pol.is](https://github.com/compdemocracy/polis) | The Computational Democracy Project | Participants vote agree or disagree on short statements written by other participants; the system groups participants by their voting patterns and shows where groups agree and differ. | AGPL 3.0 |
| [Talk to the City](https://github.com/AIObjectives/tttc-light-js) | AI Objectives Institute | An open source tool that uses large language models to analyse open-ended responses and organise similar claims into a tree of topics and subtopics, presented as a report. | Apache 2.0 |
| [Sensemaking tools](https://github.com/Jigsaw-Code/sensemaking-tools) | Jigsaw (Google) | A proof of concept that uses Gemini models through an API key for topic modelling, quote extraction, quote ranking with classifiers, summarisation and simulated juries. | Apache 2.0 |
| [Decidim](https://github.com/decidim/decidim) | The Decidim community | A participatory democracy framework for proposals, votes, meetings and processes, used by cities and organisations. | AGPL 3.0 |

Sources, checked 12 December 2026: the repositories linked in the table. Talk to the City's [earlier repository](https://github.com/AIObjectives/talk-to-the-city-reports), now archived, says that its development moved to the one linked here.

## Youth participation: U-Report Indonesia

[U-Report](https://ureport.in/) is UNICEF's community for young people, which it describes as "a free, anonymous and safe way to share your views". [U-Report Indonesia](https://indonesia.ureport.in/about/) asks young people to join by WhatsApp, Facebook Messenger or SMS, and then to take part in regular polls on issues that affect young people and teenagers; its home page counted 1,135,953 U-Reporters in Indonesia. Sign-up asks only for the region someone lives in, their age and their gender, never a name or address, and as a rule it shares only non-personal information, in aggregate. Its answers are collected with [RapidPro](https://rapidpro.github.io/rapidpro/), an open source platform for building messaging applications (AGPL 3.0, copyright Nyaruka and UNICEF), and its public [dashboard](https://github.com/rapidpro/ureport), built for UNICEF by Nyaruka, is AGPL 3.0 as well.

**What it does well.** It reaches young people on the apps they already use, at national scale, without asking who they are, and it suggests that anyone under 16 talk with a parent or guardian before using it.

**What it lacks for this brief.** U-Report is built to put a question to many young people and count their answers. Its published material describes polls and aggregate results; it does not describe reading long written proposals, or grouping them by idea across local languages, and it runs on messaging apps as a platform of its own, beside a community's wiki rather than inside it. Answers pass through the chat app a young person uses, and its privacy policy notes that they can stay there, suggesting that people delete the conversation after a poll on a sensitive topic. It also asks for region, age and gender, to understand who is answering, while Benang Merah keeps context such as age and school out of its results ([principle 3](principles.md#3-ideas-not-people)).

Sources, checked 12 December 2026: U-Report Indonesia's [about page](https://indonesia.ureport.in/about/), [home page](https://indonesia.ureport.in/) and [join page](https://indonesia.ureport.in/join/), the [U-Report site](https://ureport.in/), the [RapidPro project site](https://rapidpro.github.io/rapidpro/) and [repository](https://github.com/rapidpro/rapidpro), and the [U-Report dashboard repository](https://github.com/rapidpro/ureport).

## Setting priorities: All Our Ideas and Your Priorities

| Project | Maintainer | What it does | Licence |
|---|---|---|---|
| [All Our Ideas](https://allourideas.org/) | Created as a research project at Princeton University; the Citizens Foundation has taken over its open source maintenance | Wiki surveys: a question starts with a few seed ideas, participants are shown two ideas at a time and pick the one they prefer, and anyone can add an idea of their own. The votes build a ranked list. | BSD 3-Clause ([original code](https://github.com/allourideas/allourideas.org)); Your Priorities, which now includes it, is MIT |
| [Your Priorities](https://github.com/CitizensFoundation/your-priorities-app) | Citizens Foundation, a nonprofit | An open source platform for idea generation, debate and decisions, developed since 2008: people propose ideas, add points for and against each one, and vote. It also runs surveys, participatory budgeting and All Our Ideas wiki surveys, and its AI analytics cluster ideas automatically. | MIT |

**What they do well.** All Our Ideas makes taking part quick, one choice between two ideas at a time, and lets participants add ideas instead of only ranking the organisers' list. Its method is published ([Salganik and Levy, 2015](https://doi.org/10.1371/journal.pone.0123483)), and its site counts 27,620 wiki surveys with 60.8 million votes. Your Priorities covers a whole process, from ideas through debate to decisions, in thousands of projects across 45 countries by its own account, and its debate format collects separate points for and against each idea instead of comment threads.

**What they lack for this brief.** Both ask people to vote on ideas. The brief here starts a step earlier: the proposals are already written, often at length and in local languages, and the first need is to read them and see which ideas they share. A pair of ideas can only be judged by someone who reads both, so a wiki survey across many languages would need its ideas in a shared language first. Some of Your Priorities' features depend on outside services: its README names the Google Translate API for machine translation between 200 languages, the Perspective API for an automated toxicity score on all incoming content, and a GPT-4 based assistant. Benang Merah keeps proposals on the community's own server and scores neither people nor what they wrote ([the fixed floor](principles.md#the-floor-that-stays-fixed)). Both run as platforms of their own, not inside MediaWiki.

Sources, checked 12 December 2026: [allourideas.org](https://allourideas.org/) and its [repository](https://github.com/allourideas/allourideas.org); the [Your Priorities repository](https://github.com/CitizensFoundation/your-priorities-app) and its [welcome page](https://github.com/CitizensFoundation/your-priorities-app/blob/master/deployment/about-your-priorities-welcome.html), which says that All Our Ideas is now part of Your Priorities and that the Citizens Foundation has taken over its maintenance.

## Machine translation in the Wikimedia world: MinT

[MinT](https://www.mediawiki.org/wiki/MinT) (Machine in Translation) is a machine translation service by the Wikimedia Foundation's Language Team. It runs translation models released by other organisations (NLLB-200 from Meta, OpusMT, IndicTrans2, Softcatalà, and MADLAD-400 from Google Research) and is used in Content Translation and the Translate extension; a further project, MinT for Wiki Readers, aims to let readers use machine translation to read wiki content from other languages. The service is hosted on Wikimedia's infrastructure. Its [code](https://github.com/wikimedia/mediawiki-services-machinetranslation) is MIT licensed, and its models were optimised with CTranslate2 to run without a GPU, which, its page says, makes it easier for others to run their own instance.

**The languages here.** MinT's [configuration](https://github.com/wikimedia/mediawiki-services-machinetranslation/blob/master/config.yaml) translates Indonesian, Javanese, Balinese, Banjar and Buginese with the 600M NLLB-200 model, and Madurese with MADLAD-400, which the same file calls a fallback model of relatively low quality but wider language coverage. Sasak and Makassarese are not in it.

**The licence of its models.** Meta's [model card for NLLB-200](https://huggingface.co/facebook/nllb-200-distilled-600M) gives its licence as CC BY-NC 4.0, which allows only non-commercial use. The card also calls NLLB-200 a research model "not released for production deployment", meant for single sentences rather than whole documents. [MADLAD-400](https://huggingface.co/google/madlad400-3b-mt) is under Apache 2.0.

**What it does well.** It brings open models to languages that other services leave out (more than 70, by its own count), inside the tools wiki communities already use, on CPUs. Its disclaimer is plain that translations "may not always convey the intended meaning or context of the original content".

**What it lacks for this brief.** MinT translates; it does not group proposals or show which ideas they share. Two of the languages here are missing, and the model behind five of the others is licensed for non-commercial use only and described by its makers as a research model.

**How it relates to the principles.** As the principles stand, Benang Merah uses no machine translation, and nothing the tool generates is presented as something a young person said ([principle 1](principles.md#1-their-words-their-meaning)); one of the things it [will not do](principles.md#what-benang-merah-will-not-do) is translate proposals with a machine and present the result as the author's words. The [fixed floor](principles.md#the-floor-that-stays-fixed) also keeps proposals on the community's own server and never sends them to a third-party service, which rules out sending them to the MinT service that Wikimedia hosts. Principle 1, unlike the floor, is a draft until the youth panel and the host wiki ratify or change it, and how to show a proposal written only in a local language to readers who read only Indonesian is one of the [questions the principles leave to young people](principles.md#questions-to-work-out-with-young-people). This page describes MinT; it does not answer that question.

Sources, checked 12 December 2026: the [MinT page](https://www.mediawiki.org/wiki/MinT) on mediawiki.org, the [announcement of MinT](https://diff.wikimedia.org/2023/06/13/mint-supporting-underserved-languages-with-open-machine-translation/), MinT's [repository](https://github.com/wikimedia/mediawiki-services-machinetranslation) with its configuration, and the model cards for [NLLB-200](https://huggingface.co/facebook/nllb-200-distilled-600M) and [MADLAD-400](https://huggingface.co/google/madlad400-3b-mt).

## Methods: topic modelling and density clustering

[BERTopic](https://github.com/MaartenGr/BERTopic), maintained by Maarten Grootendorst under the MIT licence, is a library for topic modelling. By default it embeds each document with a sentence-transformers model, reduces their dimensions with UMAP, clusters them with HDBSCAN, and describes each cluster by the words that set it apart (c-TF-IDF). Each step can be swapped, k-means and agglomerative clustering included, and labels or summaries can be written by a large language model such as OpenAI's. A topic needs at least 10 documents by default (`min_topic_size`), and documents that fit no topic go to topic -1, which its README says "are typically ignored". With `language="multilingual"` it embeds with paraphrase-multilingual-MiniLM-L12-v2. The engine's registry holds an 8-bit export of that model as `minilm-l12`, and in the evaluation it fits a small server but finds the right translation less often than `e5-small`, the engine's default ([retrieval](evaluation.md#retrieval)).

HDBSCAN is hierarchical density-based clustering, as proposed by Campello, Moulavi and Sander. It is available in the [`hdbscan` library](https://hdbscan.readthedocs.io/) of scikit-learn-contrib (BSD 3-Clause) and, since version 1.3, in [scikit-learn](https://scikit-learn.org/stable/modules/generated/sklearn.cluster.HDBSCAN.html) itself (BSD 3-Clause). It finds clusters of varying density without being told how many to make, and labels the points that belong to none as noise (-1). Its main setting is the smallest group size: in scikit-learn, `min_cluster_size` is 5 by default, and "groupings smaller than this size will be left as noise".

**Why the engine groups the way it does.** The engine groups proposals by average linkage clustering on cosine distance, a kind of agglomerative clustering: two groups merge while the mean similarity between their members is at least a threshold. The [engine README](../engine/README.md#groups-and-the-threshold) and the [evaluation](evaluation.md#b-translation-threshold) explain the choices that matter for a Wikithon:

- **The threshold has a meaning a person can check.** It is a cosine similarity: how alike two proposals must be to share a group. The evaluation measures, on the same scale, where the translations of one sentence fall, and shows why that value is a ceiling for grouping by idea rather than a start ([why](evaluation.md#why-the-engine-does-not-start-from-it)).
- **What fits no group stays in view.** As with HDBSCAN's noise, a proposal that joins no group is not forced into one. The engine lists it as a unique voice, with the same care as the groups, and every proposal is counted exactly once ([principle 2](principles.md#2-every-voice-counts-including-the-unusual-one)). A group can be as small as two proposals.
- **Every choice is on the record.** The result records the threshold, where the search started, the range it tried and the stable range it kept. It marks each group that a threshold 0.01 higher would split, or 0.01 lower would join with other proposals, so a curator knows which groups deserve a closer look.
- **When in doubt, it splits.** On a tie, the stricter threshold wins: "a wrong merge hides what people said, while a wrong split only leaves a curator one more merge to make".

**How they compare on the same vectors.** The evaluation runs HDBSCAN from scikit-learn, with its main settings swept, and k-means next to the engine, on the vectors the engine groups on ([grouping methods](evaluation.md#grouping-methods)). Chosen without the answers, HDBSCAN groups NusaX translations about as well as the engine as it ships (ARI 0.87 each), and the synthetic proposals that share an idea in other words better (0.25 against 0.16), where the engine's floor keeps it from linking proposals that are no closer than unrelated sentences ([#109](https://github.com/raulilma/benang-merah/issues/109)). Whether to switch stays open ([#120](https://github.com/raulilma/benang-merah/issues/120)).

Sources, checked 12 December 2026: the [BERTopic repository](https://github.com/MaartenGr/BERTopic) and its documentation on [clustering](https://maartengr.github.io/BERTopic/getting_started/clustering/clustering.html) and [parameters](https://maartengr.github.io/BERTopic/api/bertopic.html); the [hdbscan documentation](https://hdbscan.readthedocs.io/) and [repository](https://github.com/scikit-learn-contrib/hdbscan); [scikit-learn's HDBSCAN](https://scikit-learn.org/stable/modules/generated/sklearn.cluster.HDBSCAN.html).

## Language resources

| Resource | Maintainer | What it holds | Licence |
|---|---|---|---|
| [NusaX](https://github.com/IndoNLP/nusax) ([paper](https://aclanthology.org/2023.eacl-main.57/)) | IndoNLP, researchers who work together on data and benchmarks for Indonesian NLP | A parallel corpus in 12 languages, made by translating a sentiment analysis dataset: Indonesian, English and 10 local languages (Acehnese, Balinese, Banjar, Buginese, Madurese, Minangkabau, Javanese, Ngaju, Sundanese and Toba Batak). With it comes NusaX-Lexicon, a parallel sentiment lexicon in the 10 local languages. | Data CC BY-SA 4.0, code Apache 2.0 |
| [LoraxBench](https://huggingface.co/datasets/google/LoraxBench) ([paper](https://aclanthology.org/2025.emnlp-main.881/)) | Published by Google on Hugging Face; the paper is by Alham Fikri Aji and Trevor Cohn | A benchmark for Indonesian and 19 local languages, Sasak among them, over six tasks, with two registers for three of the languages, professionally translated and checked by native speakers. | CC BY 4.0 |
| [NusaCrowd](https://github.com/IndoNLP/nusa-crowd) ([paper](https://aclanthology.org/2023.findings-acl.868/)) | IndoNLP | A joint effort to collect datasets for Indonesian languages and load them through one Python package. Its README counts 143 datasets registered, and each keeps its own licence. | Code Apache 2.0 |

**What they make possible.** NusaX holds the same sentences in Balinese, Banjar, Buginese, Javanese, Madurese and Indonesian, among others, so the evaluation can measure, language by language, whether a translation lands next to its original, and NusaX-Lexicon is the word list behind its [dictionary ablation](evaluation.md#d-dictionary-ablation). LoraxBench adds Sasak, which NusaX does not have ([LoraxBench in the evaluation](evaluation.md#loraxbench-sasak-and-four-languages-again)).

**What they lack for this brief.** Neither NusaX nor LoraxBench holds policy proposals. NusaX's sentences are translated comments and reviews, LoraxBench's are translated sentences from Indonesian Wikipedia, news and web text, and translations keep names, numbers and loanwords that proposals written in different words need not share ([limits](evaluation.md#limits)). Neither lets the evaluation measure Makassarese yet: NusaX does not include it, and the evaluation found that the sentences LoraxBench labels Makassarese are mostly Buginese ([what they hold](evaluation.md#what-the-makassarese-sentences-hold)). Nor does either hold proposals that share an idea in different words, which is what a threshold for grouping by idea needs; the [roadmap](roadmap.md#quarter-1-june-to-august-2027-understand-and-co-design) plans such a set, written with speakers, next to a speaker-made test set for languages that NusaX leaves out. NusaCrowd is a catalogue and a loader. The evaluation does not use it: it copies the NusaX files it needs, with their checksums, into [`eval/data/nusax/`](../eval/data/nusax/README.md).

Sources, checked 12 December 2026: the [NusaX repository](https://github.com/IndoNLP/nusax) and [paper](https://aclanthology.org/2023.eacl-main.57/), the [LoraxBench dataset card](https://huggingface.co/datasets/google/LoraxBench) and [paper](https://aclanthology.org/2025.emnlp-main.881/), and the [NusaCrowd repository](https://github.com/IndoNLP/nusa-crowd) and [paper](https://aclanthology.org/2023.findings-acl.868/).

## Why now

The public corpora that the evaluation measures local languages on are recent: NusaX was published at EACL in 2023, and LoraxBench, which added Sasak, at EMNLP in 2025. In the Wikimedia world, MinT, announced in June 2023, serves open translation models, optimised to run without a GPU, for all the languages here but Sasak and Makassarese. Jigsaw's sensemaking tools, by contrast, call Gemini models through an API key, and for writing by minors, sending text to a hosted model raises questions of consent and of Indonesia's Personal Data Protection Law of 2022 ([principle 7](principles.md#7-consent-and-the-right-to-be-left-out)). And it is still early: neither corpus holds policy proposals, Makassarese cannot be measured yet, and the proposals labelled by idea that a grouping threshold needs are still a plan ([language resources](#language-resources)).

## Where Benang Merah differs, and why

**Processing stays on the organisation's server.** Tools built on large language models usually send the text to a hosted model. For writing by minors, that raises questions of consent and of Indonesia's Personal Data Protection Law. Benang Merah uses small multilingual models that run offline on a CPU, so young people's policy proposals never leave the wiki's own server.

**No ranking of people's words.** Ranking quotes by qualities such as reasoning is useful in some settings, but in a youth consultation it risks rewarding the writers who already write the way adults expect. Benang Merah shows the shape of shared ideas and lists unique voices; it does not score anyone or anything they wrote.

**No generated words in young people's mouths.** A generated summary can read like something young people said when none of them wrote it. Benang Merah shows the authors' original words first, uses no machine translation, and labels every machine-suggested group label as such.

**Local languages are measured, not assumed.** How well large models handle Balinese, Buginese, Banjar or Sasak is not well measured. Benang Merah publishes its [evaluation](evaluation.md) per language, including where it is weak, and plans speaker-made test sets for languages that public corpora leave out.

**Inside the platform the community already runs.** Benang Merah is a MediaWiki extension, so curation decisions are wiki edits with history, under the community's existing governance. The other tools mostly run as separate platforms or pipelines; MinT is the exception, serving Wikimedia's own translation tools.

**Ideas, not people.** Pol.is groups participants by how they vote, which is powerful for finding consensus in a deliberation. Benang Merah groups written ideas and keeps no profile of participants.

## What Benang Merah borrows

- From Pol.is: the conviction that showing the structure of opinion, including minority positions, matters more than a single summary.
- From Talk to the City and the sensemaking tools: presenting groups through representative quotes, so readers meet people's own words.
- From Decidim: the idea that the tool belongs inside a participatory process with clear governance, not beside it.

## Licence

This document is licensed under [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt).
