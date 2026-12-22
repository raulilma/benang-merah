# 006: Only proposals whose authors said yes are used, by default

[Bahasa Indonesia](006-consent-by-default.id.md)

- **Status:** decided, open for review with the panel, within the safety floor
- **Decided by:** the maintainer
- **Date:** 2026-12
- **Panel review:** not yet

Since [#191](https://github.com/raulilma/benang-merah/pull/191), the consent a curator records is the writer's own, given outside the wiki, such as on paper, and a parent's or guardian's agreement is a record of its own. By default a proposal whose writer is under 18, or gives no age band, needs both: the guardian's record comes in addition to the writer's yes, never instead of it ([the guardian's record](../runbook.md#the-guardians-record)). So the consent given outside the wiki that the decision below names is the writer's, not a parent's or guardian's.

Since [#346](https://github.com/raulilma/benang-merah/pull/346), the consent records sit in a log that only users with the `benangmerah-consent` right can read, a right the host gives apart from the right to group ([rights](../../mediawiki/README.md#rights)). So the last consequence below now reads that way, and the host answers who may record a guardian's consent by giving that right.

Since [#368](https://github.com/raulilma/benang-merah/issues/368), a no in opt-in mode also holds when someone else edits the page next: only the page's author, or a curator's newer record, gives the consent again. A curator's record that a guardian's agreement was withdrawn holds the same way, whatever the setting for guardians or an age band says.

## Context

The [safety floor](../principles.md#the-floor-that-stays-fixed) says that no real writing by young people is used without their consent, or without a parent's or guardian's when they are under 18. Yet the extension exported, grouped and quoted every proposal unless its page was in an opt-out category ([#90](https://github.com/raulilma/benang-merah/issues/90)). Anyone who could edit a page could take that category off, a moved page left it behind on a redirect, and a typo in the setting named an empty category while the export went on.

## Decision

The extension runs in opt-in mode unless a wiki sets otherwise. A proposal is exported, grouped and quoted only when its author said yes in an edit of their own, or when a curator recorded on `Special:BenangMerahConsent`, with a reason, consent given outside the wiki, such as a parent's or guardian's. A yes that someone else adds to the page does not count. A no, and a curator's record that consent was withdrawn, always win, from the next view and the next export on. A proposal whose page was moved is followed to its new title. A consent setting that cannot be used stops the export and keeps every proposal out of the views. Opt-out mode stays as a setting, for Wikithons where every writer is an adult ([privacy](../../mediawiki/README.md#privacy)).

This record does not decide how the consent question is worded. The development wiki's form holds a placeholder, marked as a draft, for the host and the youth panel to write, in Indonesian and the local language.

## Consequences

- A proposal without a yes is left out of the export and counted in its report, by reason, so a host can see how many proposals are still waiting for consent.
- Before Benang Merah uses anything on a wiki, the wiki needs a consent question in its form, a consent category and an opt-out category that both have pages, and a protected template.
- A proposal that someone else typed in for a young writer needs a curator's record, because its author is the account that created the page.
- Consent records sit in a log that only curators can read, each with a reason that another curator can check.

## Open questions for the panel

- What should the consent question say, in Indonesian and in each local language, and what should a parent or guardian be asked?
- Should a proposal that is still waiting for consent be counted in a group, without its words?
- Who may record a guardian's consent, and what should a curator keep as proof, and where?
