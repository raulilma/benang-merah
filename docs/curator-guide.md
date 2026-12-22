# Curator guide

[Bahasa Indonesia](curator-guide.id.md)

This guide is for you if a wiki that runs Benang Merah made you a curator. It says, in plain words, how to read a grouping result, what each button does, what to do after the engine runs again and, if you also keep consent records, how to record them. Buttons and messages are written here as the wiki shows them in English; the [Indonesian guide](curator-guide.id.md) gives them as the wiki shows them in Indonesian. The **Help** link at the top of `Special:BenangMerah` and of `Special:BenangMerahConsent` opens this guide, or the Indonesian one when the wiki is shown in Indonesian or in a language such as Javanese, Balinese or Banjar.

The pictures come from the project's test wiki, taken by its automatic tests on 22 December 2026. They show the synthetic Wikithon: 72 proposals invented for testing, not real writing.

## What a curator does

In a Wikithon, a wiki asks young people a question, and each answer is a proposal: a page of its own on the wiki, in the language its writer chose. Benang Merah reads the proposals that may be used and suggests groups of proposals that seem to share an idea, whatever language they are written in. Its suggestions are often incomplete: on synthetic test data, most of the groups it suggested were right, but it left most proposals that share an idea apart ([evaluation](evaluation.md)). So you read the proposals and fix the groups.

The host wiki decides who does what, with two rights:

- **The right to curate** (`benangmerah-curate`) lets you do everything on `Special:BenangMerah` that this guide describes, apart from the flagged proposals and the consent records.
- **The right to keep consent records** (`benangmerah-consent`) lets you record consent on `Special:BenangMerahConsent`, read the consent log and see which proposals are flagged and why. The host may give it to you, or not; you may hold one right without the other. These records say something about the writers, such as that a writer is under 18, so keep what you see in them to yourself and to the host's own process.

Every change you make is an ordinary edit of the result page: the page history shows your name, a short summary and the time, and anyone with the right to curate can undo it. You cannot break anything for good.

Benang Merah never scores, ranks or judges a person. It guesses nobody's mood and detects no crisis: a person reads every proposal. If a proposal worries you, tell the host's team.

## Find a result

![The list on Special:BenangMerah: a table of the Wikithons with a grouping result, with how many proposals, groups, unique voices, flagged proposals and priority groups each has, and who changed it last](img/mediawiki-list-en.png)

`Special:BenangMerah` lists the "Wikithons with a grouping result". For each one, the table gives how many proposals, groups, unique voices and flagged proposals it has, how many groups are a priority, and the last change. Choose a Wikithon to open its result.

## Read a result

![The synthetic result as readers see it: the summary, the table of languages, the note on chance, then the first groups with their facts, keywords and quotes](img/mediawiki-result-en.png)

From the top of a result:

- **Summary.** How many proposals the result has, how many groups, how many proposals are in a group, how many are unique voices and how many are flagged, then a table of the "Languages the proposals were written in". "Result page:" links to the page that holds the result and to its history.
- **The note on chance.** When the proposals look no more alike than unrelated texts would by chance, a note above the groups says: "These proposals are not more alike than unrelated texts would be by chance; read the suggested groups as weak hints." Open "How the engine compared them with chance" for three numbers: how many pairs of proposals are at least as similar as the engine's floor, about how many such pairs different sentences would give by chance, and how often chance alone gives as many or more. When the first two numbers are close, the groups are only weak hints: read every proposal, the unique voices too, before you trust a group.
- **Groups.** "Each group holds proposals that seem to share an idea, whatever language they were written in." Each group has a heading, its label, or a plain name such as "Group g12" when it has none: the engine suggests no label for a group of two, or for one whose proposals share no keyword other than words of the question, and you can give it one. Under the heading come the group's facts:
  - how many proposals it has, such as "5 proposals";
  - its id, such as "group g3", which stays when the label changes;
  - who gave its label, "label suggested by the engine" or "label set by a curator", only when it has one;
  - "cohesion" and a number from 0 to 1: how close its proposals are, on average, to the centre of the group. Higher means closer.

  A chip next to the heading shows its status, "Not reviewed", "Confirmed", "Rejected" or "Merged", with "Priority" for a priority group and "Borderline" for a group with that mark. Small chips give how many of its proposals are in each language, such as "Javanese: 2". Then come "Keywords:", words that at least two of its proposals share, and "In their words": a few proposals quoted in their writers' own words and language, each with "Written in Javanese:" and a link to its page, and, when its writer wrote one, "The author's own version in Indonesian". "All 5 proposals in this group" opens a list of them; a group of more than 50 links from there to a page of all of them. Once some of a group's proposals may no longer be shown, as after a withdrawal, the engine's label shows only while at least three others may be, and the keywords only while at least two may be, since both are the writers' own words.
- **Borderline.** A group marked "Borderline:" sits at the edge of the engine's threshold. If the engine grouped a little more strictly, the group would split; a little less strictly, and more proposals would join it. Another computer, or a few more proposals, may draw it differently. The mark says what to check: read its proposals again to see whether they share one idea, or look through the unique voices and the other groups for proposals that belong in it. "The mark is a hint about the grouping, not about the proposals or the people who wrote them." It changes nothing by itself; only a curator does.
- **Unique voices.** "Proposals that share no idea with the others. They are kept and shown, never dropped." An idea that only one person raised can matter as much as a large group, so read these too.
- **Flagged proposals.** "Proposals that may need a human look", such as one with no text, one nearly the same as an earlier one, or one with what looks like a phone number. "A flag is a suggestion, not a judgement, and nothing is deleted because of it." Only curators with the right to keep consent records see this list and the reasons. Everyone else, curators without that right too, sees one line in its place: "Some proposals are not quoted here. Each of them can be read on its own page."

A proposal is quoted only when it may be used: by default, its writer said yes and a curator recorded that a parent or guardian agreed, or that the writer is 18 or over (see [Keep consent records](#keep-consent-records)). A proposal you know of but cannot find may be waiting for one of these, or, on a wiki where edits are reviewed before readers see them, for a reviewer.

### What the numbers mean

The numbers below, about how close proposals are, are hints about what the computer measured, never a score for a proposal or a person. They go up to 1, and they are not percentages:

- **Cohesion**, on a group: how close its proposals are, on average, to its centre, from 0 to 1.
- **Similarity**, under each proposal on the page of a group's proposals: "similarity to the rest of the group the engine drew", up to 1. A proposal that a curator moved shows "moved here by a curator, so the engine did not measure it".
- **Closest group**, under each proposal on the page of the unique voices: the group it comes closest to and how similar, "below the grouping threshold" of the result.
- **The grouping threshold**, in the line above the list on those two pages: "the engine joined proposals into one group while the mean similarity between them was at least that."

Only curators see the similarities and the closest groups.

A high number does not prove that two proposals share an idea, and a low one does not prove that they do not. Only reading them tells you.

## Act on a group

![A group as a curator sees it, with "Review group g1" open: the buttons to confirm, reject or mark it as a priority, the label fields in English and Indonesian, the note, and the links to merge it and to move its proposals](img/mediawiki-curate-en.png)

Under each group, open "Review group g1" (with the group's own id) to see its controls. Under "Decision on group g1":

| Button | What it does |
|---|---|
| **Confirm** | Says that the group holds one idea. The group then keeps its proposals when the engine runs again. |
| **Reject** | Says that it does not. The group stays on the page, marked "Rejected", so its proposals are not lost. |
| **Mark as priority**, **Remove priority** | "Priority groups appear wherever the result is embedded": on any page of the wiki that shows them, such as the Wikithon's own page if it does. |
| **Save label** | Saves the fields "Label in English", "Label in Indonesian" and the other languages shown: "A short name for the idea the group shares. Leave a language empty to remove the label in that language." |
| **Save note** | Saves the "Note on group g1": "Context for other curators and readers. Save an empty note to remove it." Readers see it too, so write nothing there about a writer. |

Under the controls are two links.

**"Merge group g1 into another group"** opens a page of its own:

![The merge page of group g15, a group of two, marked borderline, with the menu of groups to merge it into, which starts at "Choose a group"](img/mediawiki-merge-en.png)

Read the group's proposals again first: the page links to all of them. In "Merge group g15 into", the menu starts at "Choose a group", so nothing happens by mistake. Choose the group and select **Merge**, or **Cancel** to go back to the group. "The proposals move into the chosen group. Nothing is deleted: the merge can be undone from that group." On that group, under "Merged into this group", **Undo merge** splits it off again.

**"Move proposals of group g1, or make a new group of some of them"** opens the page of the group's proposals, up to 500 at a time. Tick the box of each proposal to move. In "Move the chosen proposals to", the menu starts at "Choose where to move them": choose another group, or "the unique voices, out of every group", and select **Move**. Or select **Make a new group of the chosen proposals**, with at least two of them ticked; the new group has no label yet, for you to give it one. The unique voices have the same page: under them, open "Move unique voices into a group, or make a new group of some of them". "A group keeps at least two proposals: a group left with one is removed, and that proposal joins the unique voices."

After each action, the page opens where the change shows, such as at the group or on the list you chose proposals from, and says "Saved, with the edit summary" and the summary. Next to it, "see the change" shows what changed, and "undo" takes it back. If another curator changed the same group in the meantime, nothing is saved: the page shows the result as it is now, names the groups that changed and keeps what you typed, so you can look again and decide.

To undo an older change, open "history" next to "Result page:" and undo the edit there, as on any wiki page.

## After the engine runs again

While young people are still writing, the engine can group the proposals again every night, so new proposals find their place. Your work stays: a group you confirmed, rejected, merged or moved a proposal into keeps its proposals and your decisions, and a proposal you moved stays where you put it. Look for these:

- **new**: on the pages of a group's proposals and of the unique voices, a proposal that the latest run added is marked "new".
- **Suggestions.** A kept group can say "3 proposals are suggested for group g1 since the last import": the engine now puts them with proposals of that group. They stay where they are until you decide. On the page of the group's proposals, under "Suggested for this group", tick them and select **Move into this group**, or **Turn down**. A proposal turned down stays where it is, and the next run does not suggest it for that group again.
- **Turned down.** "2 suggestions turned down for group g1" opens the list of those turned down. **Take back** lets the next run suggest the ticked ones again; it does not move them.
- **Decisions to look at.** When a run cannot tell which new group a label, note or priority belongs to, it does not guess. It keeps them in "Decisions to look at", above the groups, with where that group's proposals are now. Choose a group in "Give the decisions of group g5 to" and select **Give**, or select **Take off the list** when they no longer apply.
- **Withdrawn proposals.** A proposal whose writer took it back leaves its group. A group you kept then loses the engine's label and its keywords, unless the engine drew the same group without that proposal: give it a label of your own. Labels and notes that curators wrote stay, so when you know that a proposal was withdrawn, take out the words that came from it.

The edit summary of each run, in the page history, says what it carried over and what needs a look.

## Close proposals in other languages

On the page of a group's proposals, and on that of the unique voices, a proposal can show a line "close proposals in other languages:" with up to three proposals in other languages that the engine found closest to it, closest first. Each is linked by its page name, with its language and where it is now: "this group", another group, linked to that group's proposals, or "a unique voice".

Use them when a proposal is written in a language you do not read: they point to proposals in another language to read next to it. "Close means that they seem to talk about similar things. That is a computer's guess, not a judgement of anyone, so read both before you move one." They show no numbers, and only curators see them on these pages. On the synthetic test data, 30 of the 36 close proposals the engine found were about the same idea, and 33 of the 63 proposals had none, so a proposal without them may still share its idea with others ([evaluation](evaluation.md#closest-proposals-in-other-languages-1)).

## Keep consent records

This part is only for you if the host gave you the right to keep consent records.

By default, Benang Merah uses a proposal only when both of these hold:

1. **Its writer said yes**: on the wiki, in an edit of their own, or outside the wiki, such as on paper, which you record.
2. **For a writer under 18, a parent or guardian agreed**, or the writer is 18 or over, as the host's own registration shows. You record this too. If the wiki asks writers for their age band on the page, a proposal whose page always gave 18 or over needs no such record, unless the host asks for one for every proposal.

A no always wins, and so does a record that consent was withdrawn, even when the page says yes. If consent is recorded again later, the latest record counts: for each proposal, the latest about the writer's consent, and the latest about the guardian's agreement or the writer's age. A record counts from the next view and the next export.

A no on the page also ends a consent you recorded before it. If someone other than the page's author takes that no off, the proposal stays out until the author says yes on the page, or you record consent again. Do that only when the writer has told you so. When a writer tells you no outside the wiki, record "Consent was withdrawn": nobody can undo that by editing the page.

### The form

On `Special:BenangMerahConsent` ("Record consent for a proposal"):

1. In "Proposal page:", write the title the page has now. Or, for many at once, use "Or several proposal pages, one per line:", at most 100 pages, such as a class whose forms came back together. Each page gets a record of its own in the log, with the same reason.
2. In "What to record:", choose one:
   - "The writer gave consent outside the wiki, for example on paper"
   - "Consent was withdrawn"
   - "A parent or guardian agreed, outside the wiki"
   - "The writer is 18 or over, as the host's own registration shows"
   - "The parent's or guardian's agreement, or the record that the writer is 18 or over, was withdrawn"
3. In "Reason:", "Say how and when this was given, so that other curators can check it. Write no names, contact details or ages: the record stays on the wiki."
4. Select **Record**.

The page then says what was recorded and, for a single page, links to "See the records for this page". A title that does not name a page you may read gets no record, and the page names it. Keep the signed form, or whatever the host's process asks for, where the host says, outside the wiki: Benang Merah only records that a guardian agreed.

### The waiting list

Under the form, "Waiting for a parent's or guardian's agreement" lists the proposals that wait only for that record: their writers already said yes (or, on a wiki in opt-out mode, did not say no). Choose the Wikithon in "Wikithon:" and select **Show the proposals that wait**. The menu offers only Wikithons whose page you may read, and the list gives only the titles of proposals you may read, 100 at a time.

Tick the proposals whose agreement came back and select **Put the ticked proposals in the form**, or take every proposal on that page of the list with **Put these 12 proposals in the form** (the button gives the number). They go into the field for several proposal pages. Choose what to record, give a reason and select **Record**. The list then shows the proposals that still wait.

A proposal marked "The agreement, or the record of 18 or over, was withdrawn." waits too, but a guardian may have said no. Read its records first, with the link next to it. It goes into the form only when you tick it, never with the button for the whole page.

If the wiki does not ask for a guardian's agreement, the page says so, and no proposal waits. A proposal whose agreement you recorded as withdrawn is still left out.

## Read more

- [The extension's README](../mediawiki/README.md), for hosts and administrators: every setting, the rights and what each view shows.
- [The runbook](runbook.md), for the wiki's own team: how a round runs, the guardian's record and how to remove everything.
- [The principles](principles.md): what Benang Merah will and will not do.
