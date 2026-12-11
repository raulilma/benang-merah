# 005: Only synthetic data and open corpora in this repository

[Bahasa Indonesia](005-synthetic-data-only.id.md)

- **Status:** decided, open for review with the panel
- **Decided by:** the maintainer
- **Date:** 2026-12
- **Panel review:** not yet

## Context

No contributor has agreed to have their writing used here, and many Wikithon writers are under 18. Anything pushed to a public repository is copied and kept by others, so it cannot be fully taken back.

## Decision

The repository, its tests, the demo site and the development wiki use only proposals invented for this project and marked as synthetic in every file ([the synthetic Wikithon](../../data/synthetic/README.md)), and openly licensed research corpora, NusaX and LoraxBench ([evaluation](../evaluation.md)). No real proposal is added, quoted or paraphrased anywhere here, including issues, screenshots and examples ([ground rules](../../CONTRIBUTING.md#ground-rules)).

Underneath this sits a line of the [safety floor](../principles.md#the-floor-that-stays-fixed): no real writing by young people is used without consent.

## Consequences

- Testing and demos expose nobody's words.
- The synthetic Wikithon asks one question, in Indonesian, Javanese and English, and was written for this repository. Whether it reads like real proposals, in length, in the way languages mix, or in style, is not known yet.
- What it measures says little about how real proposals group, and the grouping threshold is not yet set on proposals that share an idea in different words. The [roadmap](../roadmap.md#quarter-1-june-to-august-2027-understand-and-co-design) plans such a set, written with speakers.
- The demo's Wikithon has no proposals in Balinese, Banjar, Buginese or Sasak, and cannot have any until someone writes synthetic ones in those languages.

## Open questions for the panel

- Should speakers and panel members write the next synthetic set, so that it reads more like real proposals: their length, the way languages mix, local scripts?
- Could a contributor ever choose to give a real proposal as test data? If so, on what terms: who asks, how a parent or guardian agrees for someone under 18, and what happens if they change their mind, given that a public repository keeps copies?
