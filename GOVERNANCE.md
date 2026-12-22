# Governance

[Bahasa Indonesia](GOVERNANCE.id.md)

Benang Merah was started by one person, and today that person still decides almost everything about it. That is not meant to last. This page says who decides what now, what the host wiki and a youth panel will decide once they take part, how the panel is chosen, paid and kept safe, and how every decision is written down so that anyone can check it.

It describes the plan as it stands in December 2026. Nothing here speaks for a wiki, an organisation or a young person who has not agreed to it. Until a host wiki works with the project, "the host wiki" below names a role, not an organisation.

## In short

| Who | Decides | Where it is written down |
|---|---|---|
| The maintainer | The code, what gets merged, and, until there is a youth panel, the draft principles | Pull requests and [decision records](docs/decisions/README.md) |
| The host wiki | Whether, where and how the tool runs on its own platform | Its own pages, and a decision record when this repository changes because of it |
| The youth panel | The open questions in the principles, and whether a change to what contributors see goes ahead | Decision records |
| Curators and juries | Which ideas matter | The history of the result page on the wiki |

Nobody, the maintainer included, can weaken the [safety floor](docs/principles.md#the-floor-that-stays-fixed) at the top of the principles. It can only be added to or made stricter.

## The maintainer

Raul Ilma Rajasa ([@raulilma](https://github.com/raulilma)) maintains the code. The maintainer reviews and merges pull requests, keeps the checks running, answers [security reports](SECURITY.md) and [code of conduct reports](CODE_OF_CONDUCT.md), and writes up decisions.

With one maintainer, nobody else reviews the maintainer's own changes. Until there are two, the checks that run on every pull request, the open history and the panel's review have to stand in for a second pair of eyes. The last quarter of the [roadmap](docs/roadmap.md#quarter-4-march-to-may-2028-handover) trains two maintainers from the community. Where the repository lives after that, for example under an account the community holds, is agreed with the host wiki in that quarter.

The maintainer does not decide which ideas matter, whether the tool runs on a wiki, or the questions that belong to the panel.

## The host wiki

The host wiki is a community wiki that runs Wikithons and chooses to install Benang Merah. On its own platform it decides:

- whether the tool runs, for which Wikithons, and when it stops;
- who gets which of the two rights: `benangmerah-curate`, to group proposals, and `benangmerah-consent`, to keep the consent records, read the consent log and see why a proposal is held back from quotes. Curators are whoever it gives them, and a curator can hold one without the other, so that, for example, young volunteers group proposals without seeing the consent records of writers under 18 ([rights](mediawiki/README.md#rights));
- its consent and opt-out process, including consent from parents or guardians ([principle 7](docs/principles.md#7-consent-and-the-right-to-be-left-out)), with wording agreed with the youth panel;
- the needs_care list it uses, in the languages its contributors write in, and who keeps it, with the youth panel's say on which words belong on it ([principle 8](docs/principles.md#8-care-when-someone-is-not-okay));
- before a Wikithon on a sensitive topic, who curators tell when a proposal worries them (also principle 8);
- with the maintainer, how the youth panel is chosen and paid, and who its safeguarding contact is (see below).

Together with the youth panel, it ratifies the draft principles or changes them. If more than one wiki uses the tool, each decides for its own platform.

## The youth panel

The [roadmap](docs/roadmap.md#who-decides) plans a panel of eight to twelve young people who write in Wikithons, from different regions and languages. It does not exist yet: quarter 1 (June to August 2027) is when it is meant to form.

### What it decides

- The questions at the end of the [principles](docs/principles.md#questions-to-work-out-with-young-people), such as how groups are named and what contributors see.
- With the host wiki, whether each draft principle is ratified, changed or dropped.
- Every decision record marked as open for review with the panel. The panel can keep the decision, change it, or ask for it to be undone.
- How the panel itself works: how often it meets (the roadmap plans monthly), whether it decides by consensus or by vote, and how a member brings up a question of their own. Its first decision record says so.

The maintainer can disagree, and the record says so, but does not overrule the panel on the questions that belong to it. If the maintainer cannot build what the panel asks for, for lack of time, money or skill, the record says that too, and the panel chooses what to do instead. Where the panel and the host wiki disagree, both views go in the record, and the draft stays as it is until they agree.

### How it can block a change

Once the panel exists, these pull requests wait for it:

- any change to the principles: to the draft, or an addition to the safety floor;
- any change to what contributors see: the consent and opt-out text, and how proposals are shown, quoted, labelled, grouped or counted, in the extension or on the demo site;
- anything new that contributors would be asked to do.

Such a pull request says in its first line that it waits for the panel. The maintainer brings it to the panel in plain Indonesian, with examples on synthetic data rather than a diff, and it is not merged until the panel's answer is written up as a decision record and linked from the pull request. If the panel says no, the change is not merged, though it can come back in another form. A change never goes in because the panel did not get to it.

One exception: a fix that closes a security hole or a privacy leak can be merged first, because waiting would put people at risk. It goes to the panel at its next meeting, and the panel can ask for it to be done differently.

### How members are chosen

How members are chosen is agreed with the host wiki before any call goes out, and written up as a decision record. What the maintainer will propose:

- an open call in Indonesian and in the languages the Wikithons use, so that nobody needs English to apply;
- a spread of regions, languages, ages and genders, with room for people who write mostly in a local language and for people whose proposals were never picked for a policy brief;
- no need to code, to use GitHub, or to agree with the project;
- a term agreed with the host wiki before the first meeting. A member can leave at any time without giving a reason.

### Paid for their time

Panel members are paid for their time, including the time it takes to read before a meeting, not only the meeting itself. The rate, how it is paid, and which other costs are covered, such as mobile data for online meetings or travel to meet in person, are agreed with the host wiki before the panel's first meeting and written up as a decision record. For a member under 18, how they are paid is agreed with their parent or guardian. Pay never depends on what a member says or how they vote.

Nobody is asked to sit on the panel unpaid, so the panel forms only once its members can be paid.

### Kept safe, especially under 18

Some panel members are likely to be under 18. These rules hold from the first contact. Where the host wiki has its own child protection policy, it applies too, and where the two differ, the stricter rule wins.

- **Consent.** A member under 18 joins only with written consent from a parent or guardian, as Indonesia's Personal Data Protection Law requires for a child's data, and with their own agreement. Either can withdraw it at any time, and the member leaves without having to explain why.
- **Two adults, always.** At least two adults from the project or the host wiki are present at every meeting, online or in person, and no adult is ever alone with a member under 18. Members and guardians know in advance who the adults are.
- **No private messages.** No adult messages or calls a member under 18 one to one. Messages go to the panel's group, or to the member with their parent or guardian copied in.
- **As little data as possible.** Only what is needed to reach members, pay them and keep their consent is collected. The host wiki keeps it where only the people who need it can see it, never in this repository or the panel's notes, and deletes it when a member leaves, apart from what the law requires to be kept for payments.
- **No pictures without asking.** No photos, recordings or screenshots of members without their consent, and for a member under 18, a guardian's as well. Decision records name the panel, not its members, unless a member asks to be credited by name, which under 18 also needs a guardian's agreement.
- **Trips.** A trip for a member under 18, such as presenting the pilot at an event, needs a guardian's written consent for that trip, and an adult the guardian agrees to travels with them.
- **Someone to tell.** Before the first meeting, the host wiki names a safeguarding contact who is not the maintainer. Members and guardians can bring any worry to that person, including a worry about the maintainer. A concern about how an adult behaved with a young member goes to the safeguarding contact and the guardian, and that adult steps back from the panel while it is looked into.

The [Code of Conduct](CODE_OF_CONDUCT.md) applies in every space the panel uses.

## How decisions are recorded

Each decision gets a short record in [`docs/decisions/`](docs/decisions/README.md), in English and Indonesian, made from the [template](docs/decisions/template.md). A record says what the question was, what was decided, what follows from it, who decided and when, and what is still open for the panel. A record is not rewritten later: when a decision changes, a new record says so, and the old one points to it.

After each panel meeting, the maintainer, or a member who wants to, writes up what the panel decided. The panel reads the record before it is published, and it is published even when it goes against the maintainer's view. Members never need to use GitHub for any of this.

## What holds today, while there is no panel

- The safety floor holds, as it always will.
- The maintainer decides and merges. Each decision that matters is recorded as decided by the maintainer and open for review with the panel; the first six are in [`docs/decisions/`](docs/decisions/README.md).
- The maintainer can still change the draft principles and what contributors would see. Each such change is recorded the same way, and the maintainer brings all of these records to the panel's first meetings.
- No real proposals are used. The project's first pilot on a real Wikithon does not start until the host wiki has agreed to it and the panel has reviewed the consent and opt-out text, as quarters 1 and 2 of the [roadmap](docs/roadmap.md#plan-by-quarter) plan.
- Security and code of conduct reports reach the maintainer alone. That is a gap, not a design. It narrows when the panel's safeguarding contact is named, and closes when a second maintainer joins.

## Changing this page

This page changes like everything else here: through a pull request, with a decision record, and once the panel exists, only after its review.

## Licence

This document is licensed under [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt).
