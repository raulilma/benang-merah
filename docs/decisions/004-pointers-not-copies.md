# 004: Result pages point to proposals instead of copying them

[Bahasa Indonesia](004-pointers-not-copies.id.md)

- **Status:** decided, open for review with the panel, within the safety floor
- **Decided by:** the maintainer
- **Date:** 2026-12
- **Panel review:** not yet

Since [006](006-consent-by-default.md), a proposal is used only with its author's consent by default, and a proposal whose page was moved is followed to its new title. Since [#167](https://github.com/raulilma/benang-merah/issues/167), a result names each proposal's page by its id and the revision the engine screened, and a proposal is quoted only while it still says what was screened. Since [#191](https://github.com/raulilma/benang-merah/pull/191), a proposal whose writer is under 18 also needs, by default, a curator's record that a parent or guardian agreed, in addition to the writer's yes.

## Context

Earlier versions of the extension kept a copy of the words of every proposal a result quoted. Opting out hid the quote, but the words stayed in the result page, its history, its diffs, its raw view and the API, and a proposal whose page was deleted was still quoted in full ([#63](https://github.com/raulilma/benang-merah/issues/63)).

## Decision

A result page keeps only a pointer to each proposal: its id and the language it was written in. `Special:BenangMerah` reads the words from the proposal's own page every time it shows them, and only while that page exists, its text is not hidden, the reader may read it, and it has not opted out. Otherwise it says the proposal was withdrawn, without its words or its name. Since [#81](https://github.com/raulilma/benang-merah/pull/81), a proposal the engine flagged for a person to read is linked, not quoted. A save that would put the words back is refused ([#73](https://github.com/raulilma/benang-merah/pull/73), [privacy](../../mediawiki/README.md#privacy)).

This is now part of the [safety floor](../principles.md#the-floor-that-stays-fixed), so the panel can make it stricter but not undo it.

## Consequences

- A proposal that opts out, or whose page is deleted or hidden, leaves every view at once, and no revision of a result keeps its text. What stays in the history is each group's keywords, and the label the engine suggests from them: words that at least two of the group's proposals use ([principle 10](../principles.md#10-what-is-kept)).
- The history shows which proposals a decision was about, but not what they said at that moment. A quote shows a proposal as its page reads now, which is what the engine screened: once the page changes after the round, the views link to it with a note that it changed, without its words, until the next round.
- On a wiki without Semantic MediaWiki, the view links to each proposal instead of quoting it. A proposal whose page was moved counts as withdrawn.
- Results saved by earlier versions keep the words in their history until an administrator hides those revisions ([how](../../mediawiki/README.md#results-saved-by-earlier-versions)).

## Open questions for the panel

- If an author changes their proposal after it was grouped, should a quote show it as it reads now, or say that it changed?
- How should a group show a proposal that was withdrawn after grouping, and should it still be counted?
