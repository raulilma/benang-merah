# 003: Curation happens as ordinary wiki edits

[Bahasa Indonesia](003-curation-as-wiki-edits.id.md)

- **Status:** decided, open for review with the panel
- **Decided by:** the maintainer
- **Date:** 2026-12
- **Panel review:** not yet

Since [#163](https://github.com/raulilma/benang-merah/pull/163), a curator can also move proposals between groups and to or from the unique voices, and make a new group of some of them. Since [#176](https://github.com/raulilma/benang-merah/pull/176), a new import carries the curators' work over, proposal by proposal, and only `--force` starts again from the engine's groups ([when the engine runs again](../../mediawiki/README.md#when-the-engine-runs-again)). So the third consequence below no longer holds.

Since [#346](https://github.com/raulilma/benang-merah/pull/346), the curator right covers the grouping only, and a second right, `benangmerah-consent`, covers the consent records, the consent log and why a proposal is held back from quotes. The host decides who holds which ([rights](../../mediawiki/README.md#rights)), so the first open question below is now two: who groups, and who keeps the consent records.

## Context

Deciding which proposals belong together, what a group is called and which groups matter most changes how young people's ideas are seen. Those decisions need to be visible, tied to a person, and easy to undo. A wiki already gives every edit a history, an author, a summary and an undo, and already has a way to give a right to the people it trusts.

## Decision

Every curator action (confirm, reject, rename, merge and undo a merge, mark or remove a priority, add a note) is an ordinary edit to the result page, with the curator's name, an edit summary, a change tag and a place in the page history, and any of them can be reverted like any other edit. Only people the wiki gives the `benangmerah-curate` right can make them. The tool suggests; people decide ([principle 5](../principles.md#5-people-decide-and-can-undo), [how it works](../../mediawiki/README.md#curation-history)).

## Consequences

- Who decided what, and when, is in plain view, and every decision can be undone with tools the wiki already knows.
- Curators need a wiki account and the right. There is no view made for contributors yet: none shows them which group their proposal joined, or lets them say that it belongs somewhere else.
- A curator can merge groups but cannot move one proposal to another group, and importing a new result starts again from the engine's groups ([known limits](../../mediawiki/README.md#known-limits)).
- A "priority" is a curator's mark. It can differ from what many young people raised.

## Open questions for the panel

- Who should hold the curator right: staff, jurors, panel members, contributors?
- Should contributors see which group their proposal joined and be able to say it belongs elsewhere? Who answers them, and how quickly?
- Should a curator's mark be called something other than "priority", so that it is not mistaken for the priorities that many contributors share?
