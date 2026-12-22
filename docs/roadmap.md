# Roadmap

[Bahasa Indonesia](roadmap.id.md)

This is a proposal, not a promise made on anyone's behalf. Benang Merah was started by one person, before any conversation with the young people whose words it is meant to serve. The first job of this roadmap is to change that: to put the tool in front of contributors, staff and juries, and let them reshape it or set parts of it aside.

## Where it stands (December 2026)

Built in the open, without any real policy proposals from a Wikithon:

- an engine that suggests groups of proposals across languages on a CPU, few and mostly right on synthetic data (pair precision 0.86, pair recall 0.10), keeps unique voices and flags entries for review;
- an evaluation on an openly licensed parallel corpus covering Indonesian, English and ten local languages, and on a second one for Sasak;
- a MediaWiki extension where curation happens as ordinary wiki edits;
- a public demo, the [principles](principles.md) that govern the work (a short safety floor that stays fixed, and a draft for the rest), and [records](decisions/README.md) of the decisions made so far.

Not there yet: anyone using it on a real Wikithon, any say from young contributors, any measurement on Makassarese, and a grouping threshold tuned on proposals that share an idea in different words. Translation pairs cannot tell us that, as the [evaluation](evaluation.md) explains. Sasak and Makassarese are not in NusaX. Sasak is measured on [LoraxBench](evaluation.md#loraxbench-sasak-and-four-languages-again) instead: on 250 translated Wikipedia and news sentences, `e5-small` puts the right Indonesian sentence first for 0.988 of them (95% interval 0.974 to 0.998), but a baseline that sees only spelling does as well (0.994, 0.984 to 1.000), so how Sasak proposals group is still unknown. The LoraxBench sentences labelled Makassarese are mostly Buginese.

## What done looks like after twelve months

Done is measured against the problem the [README](../README.md#why) describes, not by features shipped. Four signs, each with a way to check it:

1. **Readers understand proposals written in languages they do not read.** Check: staff and jurors who do not read a proposal's language say in their own words what it asks for, and a speaker of the language says whether they got it right; the pilot compares this with and without the tool's reading aids.
2. **Contributors can see, and contest, where their proposal sits.** Check: a contributor can find which group their proposal joined, and when they say it belongs elsewhere, a curator answers, and the answer or the change is in the page history.
3. **Juries find shared priorities the usual process missed.** Check: the pilot report lists ideas that many contributors raised and the usual shortlist left out, and the juries say which of them changed the policy brief.
4. **The panel's decisions ship.** Check: every decision of the youth panel has a [record](decisions/README.md), and each one that asks for a change links to the merged pull request, or says why it has not shipped.

For these signs to be checked at all:

- on at least one community wiki, curators use Benang Merah on real Wikithons, with the consent of the contributors whose proposals are used, and of a parent or guardian for those under 18, which each of them can take back;
- young contributors decided how key parts work (how groups are named, what contributors see, how consent is asked for), and the youth panel reviews changes;
- the evaluation covers the languages people actually write in on the wiki, using a test set written and checked by speakers, published under an open licence;
- the wiki's own team installs, runs and updates the tool without the maintainer.

## Who decides

- **The host wiki and its community** decide whether, where and how the tool is deployed on their platform.
- **A youth panel** of eight to twelve contributors from different regions and languages, paid for their time, meets monthly. It decides the questions listed at the end of the principles, ratifies or changes the draft principles with the host wiki, and can block a change to the principles or to what contributors see. Its decisions are written up as [decision records](decisions/README.md).
- **Curators and juries** decide which ideas matter. Curators are whoever the host wiki gives the right to review groups; it decides who they are, and which of them also keep the consent records. The tool only shows them the shape of what was written.

[GOVERNANCE.md](../GOVERNANCE.md) says how this works: how the panel is chosen, paid and kept safe, how it blocks a change, and what holds until it exists.

## Plan by quarter

The fellowship year would run from June 2027 to May 2028. Each quarter has deliverables and a signal that shows whether it worked.

### Before June 2027: show it, then listen

- Share the prototype with the wiki community and with a few young contributors, if they are open to it, and record what they say, including "this is not useful".
- Test more models, and test whether dictionary glosses help in the languages where models are weak.
- Plan, with speakers, how to build a small test set for the languages that NusaX leaves out.

**Signal:** written feedback from people who run or write in Wikithons, and at least one change to the plan because of it.

### Quarter 1 (June to August 2027): understand and co-design

- Map the current path from a Wikithon question to a policy brief with staff, facilitators and juries: where reading takes time, where ideas get lost.
- Run co-design sessions with young contributors in at least three language regions, online and in person.
- Form the youth panel. Agree on consent and opt-out wording with them.
- Start the speaker-made test set for at least two languages that NusaX leaves out, such as Sasak and Makassarese.
- Write, with speakers, a small set of proposals that share an idea in different words and languages (written for the purpose, never taken from a real Wikithon), and use it to set the grouping threshold for each model.

**Deliverables:** a design brief agreed with the youth panel; consent and opt-out text; test set plan with speakers. **Signal:** how many contributors took part, from how many regions and languages, and which decisions they made.

### Quarter 2 (September to November 2027): first pilot

- Install on a staging copy of the wiki, then on the live wiki for one Wikithon, with consent notices in place.
- Curators work with `Special:BenangMerah` alongside their usual process.
- Present the pilot at MozFest in October 2027, ideally with members of the youth panel.

**Deliverables:** pilot report covering reading time, shared priorities that the usual process missed, how far curators trusted the groups, how many people said yes, how many said no or withdrew, and why; speaker-made test set, first version, for at least two languages. **Signal:** curators choose to keep using it for the next Wikithon.

### Quarter 3 (December 2027 to February 2028): contributors and juries

- Build what co-design asked for. Likely candidates: a view where contributors find proposals like theirs in other languages, a jury view, and reading aids from the wiki's own community dictionary.
- A second pilot in another language region.

**Deliverables:** version 1.0, documentation in Indonesian, an independent accessibility review. **Signal:** contributors use the contributor view without being asked to, and the second region's curators reach the same verdict as the first.

### Quarter 4 (March to May 2028): handover

- The wiki's team runs a full Wikithon cycle with the tool while the maintainer only watches.
- Two maintainers from the community are trained; a maintenance guide covers upgrades, models and costs.
- The extension is listed on mediawiki.org, with its interface translated through the usual MediaWiki channels.
- The speaker-made test set is published under an open licence, so other projects can measure their tools on these languages.

**Deliverables:** maintenance guide, final report, public talk. **Signal:** a full cycle completed without the maintainer, and the monthly running cost measured.

## If co-design changes the direction

Quarter 1 can change this plan, and should if young contributors point somewhere else. Planned work then makes room in this order, unless the youth panel and the host wiki choose another:

1. Engine work and views that co-design did not ask for, such as testing more models, more tuning, or one of the quarter 3 views.
2. Polish for people outside the community: the listing on mediawiki.org, and calling a release 1.0.
3. The second pilot region, so that the first pilot is done well.

What never makes room: the safety floor, paying the youth panel, the consent and opt-out work, and the handover to the community.

## Risks

| Risk | What the plan does |
|---|---|
| The community wants something different | The prototype is a probe. Quarter 1 can change direction, and [what gets cut first](#if-co-design-changes-the-direction) is already written down. Only the safety floor in the principles is fixed; the rest is a draft for the youth panel and the host wiki. |
| Models are weak in some languages | Dictionary glosses, speaker-made test sets, and people deciding in the end. Weak results are published, not hidden. |
| Proposals reveal distress or personal details | The principles: no profiling, consent by default, local processing, and a safeguarding procedure agreed before sensitive topics. |
| Running costs | CPU only, small models, [measured costs](../engine/README.md#speed-and-memory). |
| The host wiki runs an older MediaWiki | The extension needs MediaWiki 1.43 LTS or newer, and CI tests it on both long-term support releases, 1.43 and 1.47 (released in November 2026). It runs in full on 1.43 with Semantic MediaWiki. On 1.47, which Semantic MediaWiki does not support yet, curators can review and curate results, but three things wait for Semantic MediaWiki: exporting proposals, quoting them (`Special:BenangMerah` links to each one instead) and reading age bands from pages. Without the export the engine has nothing to group, so a new Wikithon can be grouped only on 1.43 for now. A Wikithon wiki that uses Semantic MediaWiki can stay on 1.43, which has security support until December 2027, and move to 1.47 once Semantic MediaWiki supports it. If an upgrade is needed, it is planned with the wiki's team before the pilot and tried on a staging copy first; it also brings the wiki back under security support. |
| Everything depends on one person | The last quarter is a handover, with maintainers from the community and written guides. |

## Licence

This document is licensed under [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt).
