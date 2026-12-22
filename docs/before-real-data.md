# Before real proposals

[Bahasa Indonesia](before-real-data.id.md)

A checklist for the host and the wiki's team, before real proposals from young people go through Benang Merah. The details are in the [extension's README](../mediawiki/README.md) and the [runbook](runbook.md). The first pilot on a real Wikithon waits until the host agrees and the youth panel has reviewed the consent and opt-out text ([governance](../GOVERNANCE.md#what-holds-today-while-there-is-no-panel)).

## Decisions for the host and the youth panel

Benang Merah writes none of these; this page only names them.

- [ ] **Consent texts:** the question in the form, how to take a yes back, and the note on the Wikithon page, in Indonesian and the local language ([principle 7](principles.md#7-consent-and-the-right-to-be-left-out)). The development wiki's wording is a placeholder.
- [ ] **Guardian consent:** what a parent or guardian is asked, how, and where the signed forms are kept, outside the wiki ([the guardian's record](runbook.md#the-guardians-record)).
- [ ] **Age bands:** an age band on a page is public, in its text, history, Semantic MediaWiki's queries and the API. For any Wikithon open to school pupils, keep it off the page and take each writer's age from the host's own registration. Where a band stays, the form asks only "under 18" or "18 or over" ([keep the age off the wiki](runbook.md#the-guardians-record)).
- [ ] **Accounts:** writers need their own, since a yes saved logged out, with a temporary account, or on a page someone else made does not count; a curator has to record it instead.
- [ ] **Curators:** who groups proposals, with `benangmerah-curate`, and who keeps the consent records, with `benangmerah-consent`. The second shows why a proposal is not quoted and the consent log, so give it to a few named people only. The host decides who holds which: young volunteers can group without seeing either. By default the Benang Merah curators and administrators hold both; `$wgGroupPermissions['sysop']['benangmerah-curate'] = false;` takes both from administrators ([rights](../mediawiki/README.md#rights)).
- [ ] **Care:** who curators tell when a proposal worries them, and who keeps the community's needs_care list ([principle 8](principles.md#8-care-when-someone-is-not-okay)).

## Settings

In `LocalSettings.php` ([configuration](../mediawiki/README.md#configuration)):

- [ ] **`$wgBenangMerahConsentMode = 'opt-in';`** (the default), since a proposal is used only with its writer's yes, given on the wiki or recorded by a curator. `'opt-out'` is for adults who knew before they wrote.
- [ ] **`$wgBenangMerahGuardianRecord = 'under18';`** (the default), or `'all'`, since under 18 a writer also needs a parent's or guardian's consent under Indonesia's Personal Data Protection Law. `'none'` only for adults, or when the host has every guardian's agreement first ([how to choose](runbook.md#the-guardians-record)).
- [ ] **`$wgBenangMerahAgeBandProperty`** stays unset (the default), so that no age band needs to be on the wiki: every proposal then waits for a curator's record that a guardian agreed, or that the writer is 18 or over, from the host's registration. Name a property only where the band stays on the page.
- [ ] **`$wgBenangMerahReadingBox = false;`** (the default) until the youth panel decides whether writers want other people's proposals on their page ([reading box](../mediawiki/README.md#wgbenangmerahreadingbox)).
- [ ] **`$wgBenangMerahSubobjects = false;`** (the default), since consent and authorship are decided per page, so each proposal needs a page of its own.
- [ ] **`$wgBenangMerahProposalNamespaces`** names only the proposals' namespace, so user pages stay out, and **`meta`** in `$wgBenangMerahFieldMap` stays empty (the default), so no age band or school is exported.
- [ ] **Reviewed revisions:** where FlaggedRevs or Approved Revs runs, let it review the proposals' namespace, so only the words and the yes a reviewer accepted are used; a no counts at once ([privacy](../mediawiki/README.md#privacy)).

## Protection

- [ ] **Protect the proposal template, the templates it uses, and the form** at administrator level, since they decide what each new save answers; old answers are recorded already.
- [ ] **Neutral page names**, such as a number, since results and their history name proposals by page name, also after a withdrawal. In Page Forms: `{{{info|page name=WikithonResponse:<unique number;start=1>}}}`, linked with `#formlink`, as `#forminput` asks for a name ([Page Forms](https://www.mediawiki.org/wiki/Extension:Page_Forms/Linking_to_forms#The_one-step_process)).
- [ ] **Who reads results:** by default, everyone who reads the wiki. Results quote no proposal, but they name proposal pages, give each group's keywords, words that at least two of its proposals use, and show the curators' labels and notes, so notes carry no names, contacts or ages. Their history keeps all of this, also after a withdrawal. Restricting them takes an extension such as Lockdown, which MediaWiki advises not to rely on ([why](https://www.mediawiki.org/wiki/Security_issues_with_authorization_extensions)). Benang Merah follows it, and `{{#benangmerah:}}` shows a link instead of the groups when a logged-out reader may not read the result ([embeds](../mediawiki/README.md#5-show-the-priorities)).

## Operations

- [ ] **A round every night** while proposals can change, with `OFFLINE=yes` and `TIME_LIMIT` (`1h` per step by default), since an edited proposal is only linked until the next round screens it, and a stuck step is stopped ([during a Wikithon](runbook.md#during-a-wikithon)).
- [ ] **Cron mail and the journal for administrators only** (`MAILTO=`, the groups `adm` and `systemd-journal`), since what a round prints can name proposal pages ([cron](runbook.md#or-with-cron)).
- [ ] **Logs and backups for administrators only**, since `round.log` can name pages and database backups hold every proposal, the consent log and the screening reasons. Back up the extension's three tables too: `benangmerah_answer` cannot be made again once a template has changed.
- [ ] **Know what a result records**, for anyone who may read it: the engine's version, model and settings, and, by design, the server's processor name and features ([principle 6](principles.md#6-open-to-inspection)); each proposal's page, revision, language and flags, with `read_first` for the screening reasons. Never words, ages or schools.
- [ ] **Forget a writer who asks:** record the withdrawal on `Special:BenangMerahConsent`, so the proposal leaves the next view and export; after the next round, hide the text of the result page's older revisions ([how](../mediawiki/README.md#results-saved-by-earlier-versions)). The consent log keeps its entry.
- [ ] **When the pilot ends, remove everything in the runbook's order** ([removing everything](runbook.md#removing-everything)). Taking the extension out of `LocalSettings.php` alone leaves its three tables, the result pages with every revision, and the consent log, which MediaWiki then shows to everyone. `removeData.php` removes the results for good and, as the host decides, the consent log; the tables go after it.

## What the tool cannot do

- **Check a writer's age band.** Where the wiki reads bands from its pages, a writer under 18 who gives an adult's band in every revision is used without a guardian's record; leave `$wgBenangMerahAgeBandProperty` unset where that matters. Nobody else can lift the record by editing the page or a template: only the author's band counts, and a band under 18, or none, in any revision keeps the proposal waiting.
- **Check that a guardian agreed, or who is behind an account.** It trusts a curator's record and the account that made the page.
- **Find all personal data.** It finds a few patterns, such as phone numbers, addresses with `Jl.` or `RT` and links, plus the words on the needs_care list; a name or a story that points to someone is quoted ([screening](../engine/README.md#screening)). It detects no crisis: a person still reads every proposal.
- **Hide or delete a proposal page**, or what old backups hold.
- **Group well on its own.** It suggests few groups, says when the proposals look no more alike than chance, and leaves most of the grouping to curators ([evaluation](evaluation.md#choosing-the-grouping-rule)).

## What was checked

A security and privacy review that the maintainer ran in December 2026, not an external audit, found these sound: the views show proposals and results as plain text, never as HTML; every change needs the curator right and an edit token; result pages quote no proposal; quotes are read at each view, only while consent counts and the reader may read the page; hidden revisions are never read; the consent log is only for those who keep the consent records, and a no always wins; a round's files are private and deleted when it ends; models are pinned by checksum, with no telemetry. Most changes it asked for are in the code now, such as quotes pinned to the screened revision, screening in linear time with a 20,000 character cap, time limits, answers recorded per revision, the guardian's record and screening reasons only for those who keep the consent records. The rest is on this page.

## Licence

This document is licensed under [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt).
