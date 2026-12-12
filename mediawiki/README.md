# BenangMerah, the MediaWiki extension

This folder holds the wiki side of Benang Merah: a MediaWiki extension that takes the policy proposals written for a Wikithon out of a Semantic MediaWiki wiki, stores the grouping result that the engine makes from them, lets curators review the groups on the wiki, and shows the groups that matter most on any page.

1. `exportResponses.php` writes the proposals for a Wikithon to `responses.jsonl`. Each response page on the wiki holds one proposal and becomes one line.
2. The engine groups them into `clusters.json`.
3. `importClusters.php` saves that result as the page `BenangMerah:<Wikithon id>`.
4. Curators review the groups on `Special:BenangMerah`.
5. `{{#benangmerah:<Wikithon id>}}` shows the priority groups on any page.

[`round/round.sh`](round/round.sh) runs steps 1 to 3 as one command on the wiki server, by hand or every night during a Wikithon. The [runbook](../docs/runbook.md) ([Bahasa Indonesia](../docs/runbook.id.md)) is for the wiki's own team: how to install it, the first round, rounds during a Wikithon, what each message means, updating, and removing everything.

Every curator decision is an ordinary edit to a page, with an edit summary, a change tag and a place in the page history. Nothing is decided by the machine alone, and nothing is deleted.

- [Requirements](#requirements)
- [Install](#install)
- [Configuration](#configuration)
- [Rights](#rights)
- [Using it](#using-it)
- [Curation history](#curation-history)
- [API](#api)
- [Privacy](#privacy)
- [Removing it](#removing-it)
- [Mapping onto a Semantic MediaWiki and Page Forms wiki](#mapping-onto-a-semantic-mediawiki-and-page-forms-wiki)
- [What is checked on save](#what-is-checked-on-save)
- [Development wiki and tests](#development-wiki-and-tests)
- [Known limits](#known-limits)

![Special:BenangMerah in English, listing two synthetic results: the example, whose one group a curator marked as a priority, and the synthetic Wikithon, with 72 proposals, 15 groups, 34 unique voices and 9 flagged](../docs/img/mediawiki-list-en.png)

*Taken by CI on 12 December 2026; more under [Screenshots](#screenshots).*

## Requirements

- MediaWiki 1.43 LTS or newer, and PHP 8.1 or newer (8.3 or newer on MediaWiki 1.47, which needs it). Both long-term support releases are tested: 1.43, which has security support until December 2027, and 1.47, released on 30 November 2026 (see the [version lifecycle](https://www.mediawiki.org/wiki/Version_lifecycle), checked on 4 December 2026).
- [Semantic MediaWiki](https://www.semantic-mediawiki.org/) for `exportResponses.php` only. It is tested with Semantic MediaWiki 7.4.1 on MediaWiki 1.43 and uses class names that versions 5 and 6 also have.
- [Page Forms](https://www.mediawiki.org/wiki/Extension:Page_Forms) is not needed by the extension; the development wiki uses it, as Wikithon wikis do, to write proposals.
- [FlaggedRevs](https://www.mediawiki.org/wiki/Extension:FlaggedRevs) and [Approved Revs](https://www.mediawiki.org/wiki/Extension:Approved_Revs) are not needed either. On a wiki that runs one of them, Benang Merah reads a proposal on a page it reviews from the revision a reviewer accepted, and leaves it out until there is one (see [Privacy](#privacy)). The development wiki runs Approved Revs 2.4.2 to check this; FlaggedRevs is checked [by hand](#reviewed-revisions-with-flaggedrevs).

No other extension, library or external service is needed. JSON Schema checks use `justinrainbow/json-schema`, which MediaWiki core already ships.

### Tested versions

CI builds the [development wiki](#development-wiki-and-tests) on each long-term support release, on the oldest PHP that release supports, and runs the smoke test on it. It also runs the extension's lint and unit tests on that PHP, against the JSON Schema library that release ships. The development Mac (an Apple M3 Pro) ran both wikis and smoke tests on PHP 8.3.19.

| MediaWiki | PHP in CI | Semantic MediaWiki | Page Forms | Approved Revs | `justinrainbow/json-schema` | What works |
|---|---|---|---|---|---|---|
| 1.43.13 | 8.1 | 7.4.1 | 6.0.11 | 2.4.2 | 5.3.4 | Everything |
| 1.47.0 | 8.3 | Not installed | 6.0.11 | 2.4.2 | 6.14.0 | Everything but `exportResponses.php`, and `Special:BenangMerah` links to proposals instead of quoting them |

On MediaWiki 1.47, `setup.sh` and the smoke test do the same as on 1.43, apart from the export and the quotes: importing results with `importClusters.php`, the result pages, `Special:BenangMerah` and its curator actions, merges and their undo, the API, consent in both modes (an author's own yes, a yes added by another user, a curator's record, a moved proposal and settings that cannot be used), which pages are proposal pages, reviewed revisions through Approved Revs, withdrawing a deleted proposal, and `{{#benangmerah:}}`, which 1.47 renders with Parsoid, its default parser since that release. On both releases the smoke test found no PHP warning or deprecation notice from the extension.

`exportResponses.php` does not run on 1.47, because it reads the response pages through Semantic MediaWiki, which does not support MediaWiki 1.47 yet: version 7.4 is tested with MediaWiki 1.43.4 to 1.46 (its [compatibility table](https://github.com/SemanticMediaWiki/SemanticMediaWiki/blob/master/docs/COMPATIBILITY.md)), and support for Parsoid, which 1.47 uses by default, is still open as [SemanticMediaWiki issue 7205](https://github.com/SemanticMediaWiki/SemanticMediaWiki/issues/7205) (checked on 4 December 2026). The development wiki does not force Semantic MediaWiki onto 1.47 but goes without it there, and the smoke test checks instead that `exportResponses.php` stops with a message that it needs Semantic MediaWiki and writes nothing. `Special:BenangMerah` reads the words it quotes through Semantic MediaWiki too (see [Privacy](#privacy)), so on 1.47 it links to each proposal it would quote, and the smoke test checks that it does. A Wikithon wiki that uses Semantic MediaWiki stays on 1.43 until Semantic MediaWiki supports 1.47, and the extension runs there in full.

## Install

1. Put this folder's `BenangMerah` directory in the wiki's `extensions/` directory, or unpack `BenangMerah-VERSION.tar.gz` from a [release](https://github.com/raulilma/benang-merah/releases) there. From 0.2.0 on, check the tarball first with `sha256sum --check --ignore-missing SHA256SUMS` and `gh attestation verify BenangMerah-VERSION.tar.gz --repo raulilma/benang-merah` ([how releases are built](../CHANGELOG.md)).
2. Add to `LocalSettings.php`:

   ```php
   wfLoadExtension( 'BenangMerah' );
   ```

3. Run `update.php`. It makes the extension's three tables: `benangmerah_answer`, where Benang Merah records what each new revision of a proposal page answers as it is saved, its age band included, and notes the newest revision the wiki has at that moment; `benangmerah_screening`, where it keeps what the engine's screening found, for curators only; and `benangmerah_reading`, which tells the reading box which results name a proposal (see [Privacy](#privacy)).
4. Once, right after that and before anyone changes the response template, record the answers of the revisions saved before:

   ```sh
   php maintenance/run.php BenangMerah:recordConsentAnswers
   ```

   It reads with the templates as they are now, and keeps, only what nothing else can tell: the answers of the revisions saved before `update.php` made the table, and, on a wiki that made it before Benang Merah recorded age bands, whether each revision already recorded gave an age band of 18 or over. Until it has run, Benang Merah reads the first again whenever it needs their answers, as earlier versions did, and counts the second as giving no age band, so that the proposals they belong to wait for a curator's record (see `$wgBenangMerahGuardianRecord`). A revision saved since `update.php` that has no answer is skipped, unless it holds what the revision before it held: reading it now would let a template changed since answer for it, so the views count it as unreadable, and so does the script. For the pages of an XML import, or of a namespace newly added to the proposal namespaces, name them with `--pages FILE` (one title per line) or `--revisions ID,ID`, right after the import or the change and before anyone changes a template: their revisions without an answer are read with the templates as they are now, after a warning that says so. On a wiki without proposals yet it has nothing to do.
5. Give curators the right (see [Rights](#rights)), and read [Privacy](#privacy) before the first export.
6. Before real proposals from young people go through it, go through the host's checklist, [Before real proposals](../docs/before-real-data.md) ([Bahasa Indonesia](../docs/before-real-data.id.md)): the decisions for the host and the youth panel, the safe settings, what to protect and how to run rounds.

The SQL for the tables, for MySQL and MariaDB, SQLite and PostgreSQL, is generated from [`sql/tables.json`](BenangMerah/sql/tables.json) with MediaWiki's `maintenance/generateSchemaSql.php`; `benangmerah_reading` and `benangmerah_screening`, which came after `benangmerah_answer`, also have a file each, made from [`sql/abstractSchemaChanges`](BenangMerah/sql/abstractSchemaChanges), for a wiki that has the first table already, and so does the column `bma_adult` of `benangmerah_answer`, made with `maintenance/generateSchemaChangeSql.php`. Removing the extension drops all three tables, `benangmerah_answer`, `benangmerah_screening` and `benangmerah_reading`, once it is out of `LocalSettings.php`, after the result pages and the rest of what it keeps are gone: see [Removing it](#removing-it).

On a wiki that had results before the reading index, run `php maintenance/run.php refreshLinks --namespace 2440` once after `update.php`, so that the reading box finds the results already saved, and see [Results saved by earlier versions](#results-saved-by-earlier-versions).

### Namespace

Results live in their own namespace, so that only curators can change them and nothing else can be saved there:

| Constant | Number | Name |
|---|---|---|
| `NS_BENANGMERAH` | 2440 | `BenangMerah` |
| `NS_BENANGMERAH_TALK` | 2441 | `BenangMerah_talk` (`Pembicaraan_BenangMerah` in Indonesian) |

The numbers follow [Extension default namespaces](https://www.mediawiki.org/wiki/Extension_default_namespaces): extensions use 200 to 2999 or 5000 to 9999, and 3000 to 4999 is left to wikis. No extension listed there uses 2440 or 2441 (checked on 4 December 2026); they are not registered on that page yet. A wiki that already uses these numbers can pick others by defining the constants before loading the extension:

```php
define( 'NS_BENANGMERAH', 2450 );
define( 'NS_BENANGMERAH_TALK', 2451 );
wfLoadExtension( 'BenangMerah' );
```

The result for the Wikithon `Wikithon:Sampah_Upacara` is the page `BenangMerah:Wikithon:Sampah_Upacara`. Its content model is `BenangMerahClusters`: JSON in the format of [`schema/clusters.schema.json`](../schema/clusters.schema.json), shown as a readable summary rather than as a table of keys.

## Configuration

### `$wgBenangMerahFieldMap`

Which Semantic MediaWiki property holds each field of a response. `title` and `text` map a language code to a property; `meta` maps a key to a property and is empty by default. The defaults:

| Field | Property |
|---|---|
| `wikithon` | `Response wikithon` |
| `created` | `Creation date` |
| `title.id`, `title.ban`, `title.en` | `Response title id`, `Response title ban`, `Response title en` |
| `text.id`, `text.ban`, `text.en` | `Response text id`, `Response text ban`, `Response text en` |
| `meta` | (nothing) |
| `question.id`, `question.ban`, `question.en` | `Wikithon question id`, `Wikithon question ban`, `Wikithon question en` |

A wiki's own setting is merged into the defaults, so it only names what differs. `null` drops a field. For example, a wiki whose proposals are in Javanese rather than Balinese, and whose date is a property of its own:

```php
$wgBenangMerahFieldMap = [
	'created' => 'Response date',
	'title' => [ 'jv' => 'Response title jv', 'ban' => null ],
	'text' => [ 'jv' => 'Response text jv', 'ban' => null ],
];
```

Language codes are written as in the responses format: two or three lowercase letters, with a script of four after a hyphen if any, such as `ban-bali`. `exportResponses.php` stops with a clear message when the map is not usable.

`question` names properties of the Wikithon page itself, not of a response: `exportResponses.php --question-output` reads the Wikithon's question from them (see [Export the responses](#1-export-the-responses)). A wiki whose Wikithon pages do not store their question can leave them as they are, or set each to `null`.

`Special:BenangMerah` reads the words it quotes through the same `text` properties, each time it shows them (see [Privacy](#privacy)). When the map is not usable, it links to the proposals instead of quoting them and logs a warning in the `BenangMerah` log channel.

The export and the views read these properties from one revision of each proposal page, the one a reviewer accepted where FlaggedRevs or Approved Revs reviews the page and the latest one otherwise: from what that revision's own text sets, as Semantic MediaWiki reads it when it parses the revision, which is how a template or a form sets them. A property that Semantic MediaWiki records itself when it stores a page, such as `Creation date`, is in no revision's text, so it comes from Semantic MediaWiki's data for the page.

`Creation date` is Semantic MediaWiki's own record of when a page was created. It is only kept when the wiki asks for it:

```php
$smwgPageSpecialProperties = [ '_MDAT', '_CDAT' ];
```

### `$wgBenangMerahProposalNamespaces`

The namespaces that hold proposal pages, as a list of numbers or names, such as `[ NS_WIKITHONRESPONSE ]` or `[ 'WikithonResponse' ]`. A name may be canonical or in the wiki's language. Default: `[ NS_MAIN ]`, the main namespace. A wiki's own list replaces the default instead of adding to it.

Only pages in these namespaces are proposals. `exportResponses.php` reads no other page, and only counts the other pages that carry the Wikithon property; `Special:BenangMerah` neither quotes, links nor names them, even when a result names them. A user page or a sandbox that uses the response template, on purpose or by mistake, therefore stays out. While the setting is not a list, or names a namespace the wiki does not have (a typo, say), no proposal is used and the export stops, with a message that names the setting.

Benang Merah records the consent answer of every revision saved in these namespaces, and elsewhere only of a revision that says yes or no (see [Privacy](#privacy)). When the list gains a namespace that already holds proposals, run `php maintenance/run.php BenangMerah:recordConsentAnswers --pages FILE` once, with the titles of those pages in the file, one per line, before anyone changes a template: until then, a revision saved there that said neither has no answer, so a yes given in a later revision is not confirmed. Without `--pages` the script skips them, since they were saved after Benang Merah began recording answers.

### `$wgBenangMerahProposalCategory`

A category that proposal pages are in, for a wiki whose proposal namespace also holds other pages. Default: `null`, no category. When a wiki names one, a proposal page must be both in one of `$wgBenangMerahProposalNamespaces` and in this category, with or without the `Category:` prefix. Like the consent categories, it must name a category that has a page, or no proposal is used and the export stops. Anyone who can edit a page can put it in a category, and a template may put every page that uses it there, as the development wiki's does with `Category:WikithonResponse`; the namespaces are what keep user pages out.

### `$wgBenangMerahConsentMode`

Which proposals Benang Merah may use. Default: `opt-in`.

- `opt-in`: only proposals whose authors said yes, or whose consent a curator recorded. See [Privacy](#privacy) for what counts. Keep this whenever any writer may be under 18.
- `opt-out`: every proposal except those that said no, or whose consent a curator recorded as withdrawn. Only for a Wikithon where every writer is an adult and knew, before writing, that their words are grouped and quoted unless they say no.

Any other value, such as `Opt-in` or `optin`, keeps every proposal out of `Special:BenangMerah` and stops the export, with a message that names the setting.

### `$wgBenangMerahConsentCategory`

The category a response page joins when its author says yes, such as through a field in the form. Default: `Benang Merah consent`, with or without the `Category:` prefix. Used in opt-in mode. While the setting names a page outside the Category namespace, or a category without a page (a typo, say), no proposal is used and the export stops.

### `$wgBenangMerahOptOutCategory`

The category a response page joins when its author says no. Default: `Benang Merah opt-out`, with or without the `Category:` prefix. It wins over any yes and any recorded consent, in both modes. Like the consent category, it must name a category that has a page.

### `$wgBenangMerahGuardianRecord`

Which proposals need a curator's record, on `Special:BenangMerahConsent`, that a parent or guardian agreed, or that the writer is 18 or over, in addition to the consent `$wgBenangMerahConsentMode` asks for (see [Privacy](#privacy)):

- `'under18'`, the default: each proposal whose page ever gave an age band under 18, or none. With `$wgBenangMerahAgeBandProperty` unset, as by default, that is every proposal.
- `'all'`: every proposal, as for a Wikithon that asks no age.
- `'none'`: none, as for a Wikithon of adults only, or one whose host has its own process for guardians and keeps it outside the wiki. Choose it only when that is so.

Either record spares a proposal: a curator records that the writer is 18 or over from the host's own registration, so that no age band needs to be on the wiki. Any other value keeps every proposal out, with an error that names the setting. The [runbook](../docs/runbook.md#the-guardians-record) says how to choose.

### `$wgBenangMerahAgeBandProperty`

The Semantic MediaWiki property that holds the age band a writer gave, read only to decide whether a proposal needs a guardian's record. Default: `null`, which reads none, so that every proposal needs one of the two curator records above. **An age band on a page is public**: anyone can read it in the page's text, its history, Semantic MediaWiki's queries and the API. Keep it off the pages for any Wikithon open to school pupils, and take the age from the host's own registration instead. Where a band stays on the page, set this to its property, such as `'Response age band'`, the property of the development wiki's template, and have the form ask only "under 18" or "18 or over".

Benang Merah reads the band as each revision is saved, from the same rendering as its consent answer, and keeps in `benangmerah_answer` only whether it was 18 or over, never the band itself. A proposal is spared the record by its band only when the account that created its page is a named one, and every revision of the page, by its author or anyone else, an edit that waits for review included, gave a band of 18 or over when it was saved. So nobody else can lift the requirement, by editing the page or a template, and it goes one way: once any revision gave a band under 18, or none, the proposal needs a curator's record until one is made. A band counts as 18 or over only when it is a number, or a range whose lowest age is, such as `18`, `18+`, `18-19`, `20 to 21` or `18 or over` (also `sampai`, `hingga`, `s.d.`, `tahun`, `ke atas` and `atau lebih`); anything else, a word or a typo included, counts as under 18, so that a mistake keeps a proposal out rather than in. Without Semantic MediaWiki no band can be read, as with `null`. It is never exported: `meta` in `$wgBenangMerahFieldMap` decides what context leaves the wiki.

### `$wgBenangMerahSubobjects`

Whether a subobject of a page, such as one that Semantic MediaWiki's `#subobject` makes, may be a proposal. Default: `false`. Benang Merah needs one page per proposal: consent, the author and review are decided for a whole page, so the proposals kept on one page would all share the yes of whoever created it. With the default, `exportResponses.php` leaves out every subobject that carries the Wikithon property and counts it as a subobject, and `Special:BenangMerah` withdraws any that a result names (`Page#name`). Set it to `true` only for a Wikithon where every proposal on a page has the same writer, who answered once for all of them.

### `$wgBenangMerahReadingBox`

`false` by default. When `true`, each proposal page shows a reading box under its content: up to three proposals in other languages that the engine found close to it (its `neighbours` in the result, since schema 1.1), each linked, with its title as its page holds it now and the language it was written in, and a plain note on what "close" means. Without Semantic MediaWiki the box shows page names, as the views link instead of quoting, and so it does for a close proposal that changed since the last round, whose new title the engine has not screened. It shows no words of the engine and no scores.

The box decides like every view (see [Privacy](#privacy)): a close proposal is listed only while `ProposalPolicy` lets the views use it (a proposal page, with a yes that counts and no opt-out, and an accepted revision where pages are reviewed) and the reader may read it, and never when the result flags it for words a person should read first (`personal_data`, `link`, `needs_care`, `unscreened_script` or `too_long`). The box appears only on a proposal page that the views may show themselves. It is made at each view of the page's current revision, so a withdrawn proposal leaves it at once, and a page that shows it tells browsers and caches not to keep it. To find the proposal, a view looks it up in the table `benangmerah_reading`, by the id of its page, or, for a result made before results named pages, by its title or one it had before a move, and reads only the results the table names, at most 10, and only those its reader may read: a wiki that keeps a result from some readers, with an extension such as Lockdown, keeps the box from showing them what the result says. Each save of a result updates the table, so it costs the same on a wiki with many large results as on one with a single small one.

It is off by default because whether contributors want to see other people's proposals on their own page is a question for the youth panel. The sketch for contributors on the project site ([`site/en/index.html`](../site/en/index.html), "For fellow contributors") leaves it to young people: "Is it all right to see other people's proposals next to yours, including ones written in languages you do not read?" Turn it on only once they have answered.

## Rights

| Right | Who has it | What it allows |
|---|---|---|
| `benangmerah-curate` | `sysop`, and the new group `benangmerah-curator` | Every curator action, any edit to pages in the BenangMerah namespace, recording consent on `Special:BenangMerahConsent`, and reading its log |

Curators are added on `Special:UserRights` like any other group. The right also comes with the `editpage` grant, so a bot password or OAuth consumer of a curator can use the [API](#api).

## Using it

### 1. Export the responses

```sh
php maintenance/run.php BenangMerah:exportResponses \
	--wikithon Wikithon:Sampah_Upacara --output responses.jsonl
```

Pages are found with the Semantic MediaWiki query `[[Response wikithon::Wikithon:Sampah_Upacara]]` (without `--wikithon`, every page that has the property), and only proposal pages are read (see [`$wgBenangMerahProposalNamespaces`](#wgbenangmerahproposalnamespaces)). Each page becomes one line of [`responses.jsonl`](../docs/data-format.md), checked against [`schema/responses.schema.json`](../schema/responses.schema.json) before it is written:

- `id` is the page title, such as `WikithonResponse:Sampah_01`;
- `title` and `text` hold one entry per language that has words, so an empty response comes out as `"text": {}` and is flagged by the engine, not lost;
- `created` is in UTC; a date without a time reads as midnight UTC;
- `url` is the page's address on the wiki;
- `page_id` and `revision_id` are the page's id and the revision whose words were read: the one a reviewer accepted where the wiki reviews proposals, the latest one otherwise. The engine carries both into its result, so that the views quote a proposal only while it still says what was screened;
- `meta` appears only for keys a wiki maps.

The records go to standard output or to `--output`; counts and warnings go to standard error, so the two never mix. A file written with `--output` appears whole or not at all, and only its owner can read it.

With `--question-output wikithon.json`, the export also writes the question file that the engine reads (see [Group them](#2-group-them)), from what the wiki knows, so that nobody has to write it by hand:

- `id` is the Wikithon, as the records name it;
- `question` holds the question in each language of `question` in [`$wgBenangMerahFieldMap`](#wgbenangmerahfieldmap) that the Wikithon page has a value for;
- `url` is the Wikithon page's address.

It leaves out `source`, since the wiki cannot tell a real Wikithon from a test. A Wikithon page that does not exist, or holds no question, gives a file without one and a warning; the engine still groups the proposals, and the result shows no question. `--question-output` needs `--wikithon`, and its file, too, appears whole or not at all.

The report says how many responses were exported, which pages are proposal pages, the consent mode, and on a wiki that reviews pages, through which extension and how many proposals were exported from an older accepted revision, while a later edit of their page waits for review; how many proposals were left out for each reason (opted out, consent withdrawn, and in opt-in mode no consent, or consent not given by the author; where pages are reviewed, not reviewed yet; and a revision that is hidden or cannot be read); how many other pages carry the Wikithon property and were not read; and how many records have each field. With `--verbose` it also lists the titles of the pages left out and of those other pages, on standard error only. A field with a count of 0 usually means a property name in the field map does not match the wiki. While a setting of Benang Merah cannot be used, the export stops before it reads any proposal, writes nothing, says which setting is wrong and exits with an error. So does an export with a `--wikithon` that no page carries in the Wikithon property, most often a misspelt id, so that an empty file never stands in for a Wikithon's proposals. A Wikithon whose pages are all left out exports no record, and the report says why.

### 2. Group them

Run the [engine](../engine/README.md) on `responses.jsonl`. It writes `clusters.json`:

```sh
cd engine
uv run benang-merah group responses.jsonl --wikithon wikithon.json -o clusters.json
```

`wikithon.json` holds the question, written like the `wikithon` object of the [clusters format](../docs/data-format.md). `exportResponses.php --question-output wikithon.json` writes it from the Wikithon page; a file written by hand works as well, for example one that says `"source": "synthetic"`. The engine's README describes it and the other options, such as a community word list for reading aids.

### 3. Import the result

```sh
php maintenance/run.php BenangMerah:importClusters clusters.json
```

The file is checked first (see [What is checked on save](#what-is-checked-on-save)); a file that fails is not saved, and the reasons are printed. A result larger than a page of the wiki may be is not saved either, even with `--force`, and the script says how large it would be and what the limit is. That limit is `$wgMaxArticleSize`, 2 MiB by default. As the wiki stores it, a result takes about 460 to 840 bytes per proposal, depending mostly on how many closest proposals in other languages it lists. The engine's result for the 72 synthetic proposals takes 487: about 100 of them for its 42 neighbours (about 106 bytes each, and 40 for each proposal the engine compared) and 80 for the similarity of each member and the closest group of each unique voice (about 86 for each proposal the engine compared). It names no pages, as its proposals come from no wiki. A result made from an export names the page and revision of each proposal (`revisions`, since [#172](https://github.com/raulilma/benang-merah/pull/172)), which adds about 85 bytes per proposal with the short ids of the development wiki and about 93 with the 7 and 9 digit ids of a large wiki. The synthetic results of the [scale test](#measured-at-scale) list no neighbours, similarities or pages and take 276; with the similarities and the pages of a large wiki, they would take 456. If every synthetic proposal had three neighbours, its result would take about 750, and about 840 with those pages. So the default holds roughly 2,500 to 4,600 proposals; the scale test's result for 8,000, without similarities or pages, takes 2.2 MB and is refused. The result goes to `BenangMerah:<Wikithon id>`, with an edit summary that gives its counts and the engine version, and the tag `benangmerah-import`.

The page keeps a pointer to each proposal the result quotes, not its words: the script leaves out each excerpt's `text` and `gloss`, says how many proposals that concerns, and `Special:BenangMerah` reads the words from the proposal pages when it shows them (see [Privacy](#privacy)). It leaves out the dictionary glosses the engine writes for every proposal that may be quoted (`glosses`, since schema 1.1) as well, because their headwords repeat the proposals' words. The closest proposals in other languages that the engine lists for each proposal (`neighbours`, since schema 1.1) are pointers already, and are kept as they are.

| Option | Effect |
|---|---|
| `--dry-run` | Check the file and say whether the page would be created or updated, without saving |
| `--user` | Save as this user (default: the `Maintenance script` user) |
| `--summary` | Use this edit summary |
| `--force` | Start again from the engine's result instead of carrying the curators' work over (see [When the engine runs again](#when-the-engine-runs-again)), and replace a page that holds no result this wiki can read (see [Reading a result](#reading-a-result)), or a result with proposals by one without any. The page history keeps what was there |

A result that curators have worked on is not replaced: the import carries their work over to the new result, as [When the engine runs again](#when-the-engine-runs-again) describes. Importing the same file twice changes nothing. A result without proposals, whose views say that it holds none, does not replace one with proposals unless `--force` is given, since an export that found nothing, under a misspelt Wikithon id for one, is the likely cause. While the wiki is read-only, nothing is saved, and the script gives the reason the administrator set.

### 4. Review the groups

`Special:BenangMerah` lists every Wikithon with a result its reader may read: its counts, its priority groups and its last change. `Special:BenangMerah/<Wikithon id>` shows one result:

- the question in each language it was asked in;
- the counts and the languages the proposals were written in;
- each group with its label, keywords, size, languages, status, curator note, its borderline mark when the engine gave it one (see below), and a few proposals that show it well, **in the contributors' own words first**, in their language, as their pages hold them at that moment, with the author's own Indonesian version after them when there is one, labelled as such (word by word glosses from a dictionary are in the engine's report and the demo site only);
- the unique voices, quoted like the groups' proposals;
- for curators, the flagged proposals and why they were flagged: each reason in the reader's language, then the engine's own note, labelled as such and marked as English. When the engine's duplicate check stopped at its limit on work (`summary.responses_unchecked_for_duplicates`, see the [engine](../engine/README.md#screening)), a line above the list says that some proposals nearly the same as an earlier one may not be flagged. A flag asks a person to read a proposal before anything else happens to it, so for anyone else a list of them would be a list of where to look. Other readers see one line instead, when the engine held any proposal back from quotes: that some proposals are not quoted here and that each can be read on its own page. It names none of them.

Every count and every list leaves out the proposals the reader may not see: one that was withdrawn, whose consent does not count, or whose page the reader may not read (see [Privacy](#privacy)). Such a proposal is in no count, no group size, no mix of languages and no list, of a group's proposals, the unique voices or the flagged proposals, on `Special:BenangMerah`, the result page and `{{#benangmerah:}}` alike, and a list that comes a page at a time counts only the others. Only a group's quotes still say, in place of the words, that one of them was withdrawn. The mix of languages leaves such a proposal out by the language the result gives it, in its group's `member_details` (since schema 1.1), an excerpt or a pointer to it. When the result gives none, the language is worked out from the group's counts, which works when the group's other proposals leave a single language for it; otherwise the view says that the mix is not shown, rather than give a wrong one. The edit summary of an import counts the result as the engine made it, and so does the note on chance with its numbers. A group stays listed when none of its proposals may be shown, with a size of 0.

A group that sits at the edge of the engine's threshold is marked **Borderline**, with a short note on what that means and what to check: if the engine grouped a little more strictly, the group would split (`split`), so read its proposals again to see whether they share one idea; if a little less strictly, more proposals would join it from another group or from the unique voices (`join`), so look through those for proposals that belong here. Another CPU, or a few more proposals, may draw such a group differently ([Results on other CPUs](../engine/README.md#results-on-other-cpus)). The mark shows wherever a group is listed or shown: on its card, the page of its proposals and its merge page, in the table of groups on the result page, in the merge menu, and in `{{#benangmerah:}}`. It is a hint for curators about the grouping only: it hides, moves or changes no group, and says nothing about the proposals or the people who wrote them. A result without the field (schema 1.0) shows no mark.

When the engine found that a result's proposals look no more alike than chance (`chance`, since schema 1.1), the result view, the result page and `{{#benangmerah:}}` say so in one sentence above the groups: "These proposals are not more alike than unrelated texts would be by chance; read the suggested groups as weak hints." About as many pairs of them reach the engine's floor as pairs of different sentences would ([how the engine checks](../engine/README.md#compared-with-chance)). On `Special:BenangMerah` curators also get the numbers behind it, in a fold: how many pairs of proposals reach the floor, how many different sentences would give by chance, and how often chance alone gives as many. Like the borderline mark, it is a note on how far to trust the groups: it hides, moves or changes no group. A result whose check found the proposals more alike than chance, could not run it, or does not record it shows nothing.

Long lists come a page at a time, and each page says which items it shows: 50 groups, 50 unique voices and 50 flagged proposals of a result (for curators), and 50 results on the list. A group lists its first 50 proposals and links to a page of all of them, 500 at a time. The result page itself (`BenangMerah:<Wikithon id>`) lists the first 50 groups in a table, says how many there are, and links to the next ones on `Special:BenangMerah`; it quotes no proposal, and it cannot turn pages itself. It counts for its reader, as `Special:BenangMerah` does, so MediaWiki makes it again at each view, and neither MediaWiki, a cache in front of the wiki nor the browser keeps it. To count, each view decides for every proposal of the result whether its reader may see it, so a view of a large Wikithon takes longer than one of a small one, though it is no larger; it reads the words only of the proposals it quotes (see [Measured at scale](#measured-at-scale)).

A quote stops after about 1,000 characters, with a note, as the engine's quotes do. The direction controls (U+061C, U+200E, U+200F, U+202A to U+202E and U+2066 to U+2069) are left out of the quote and its reading aid before it is cut, as the engine leaves them out of its own quotes, so that a right to left override in a proposal cannot show a word or a number backwards. The same goes for every other text the views take from a page or a result: the question, labels, keywords, notes, flag details and the titles of proposal pages. Each of them sits in an element of its own with `dir="auto"` (or in `<bdi>`), so that a word in a right to left script cannot move the words around it, and a curator's label, note and edit summary are saved without the controls. A proposal that the engine flagged `personal_data`, `link`, `needs_care`, `unscreened_script` or `too_long` is not quoted at all: a note and a link to its page stand in for its words (see [Privacy](#privacy)). The proposal's own page, linked under each quote, keeps every word.

Each text a view takes from a result or a page is marked with its language when the result or the page gives it, so that a screen reader reads it in that language: the question, the labels, the proposals and their Indonesian versions, and the keywords, whose languages a schema 1.1 result gives in `keyword_langs` (the keywords of a schema 1.0 result stay unmarked). A group's label shows in the reader's language, or else in the first language it has along MediaWiki's fallbacks from the reader's language, then the wiki's language, Indonesian and English; so a reader of Javanese gets the Indonesian label when there is no Javanese one. Numbers, lists and dates in the views and edit summaries are written the way the language of the message writes them. The views fit a screen 320 px wide, in Vector 2022 and in MinervaNeue: a long label, word or address breaks instead of widening the page, and a wide table scrolls in a box of its own, which is a tab stop only while it can scroll. [`a11y.sh`](#development-wiki-and-tests) checks them in both skins.

![The engine's result for the synthetic Wikithon on Special:BenangMerah as readers see it, in Indonesian: the question, the counts and the languages, the note that the proposals look no more alike than chance, and the first three groups, with proposals in their writers' own words](../docs/img/mediawiki-result-id.png)

*Taken by CI on 12 December 2026; more under [Screenshots](#screenshots).*

Curators also see, under each group:

| Action | What it does |
|---|---|
| Confirm, Reject | Sets the status. A rejected group stays visible, marked as rejected |
| Mark as priority, Remove priority | Priority groups are what `{{#benangmerah:}}` shows |
| Label | A label per language; the engine's suggestion becomes the curator's label. The engine suggests none for a group of two, or for a group whose members share no keyword; such a group shows as "Group g12" until a curator names it. The form has a field for each language the group has a label in, and for the wiki's language, Indonesian, English and the curator's own language, each one whose code the schema can store, so a curator who reads Balinese script gets a field for `ban-bali`. A view shows the label in the reader's language, or in the first one MediaWiki falls back to from it (from `ban-bali` to `ban`, then to `id`), then in the wiki's language, Indonesian and English |
| Note | Context for other curators and readers |
| Merge | Moves a group's proposals into another group. The link under the group opens a page with one menu of the groups that can take it; the menu starts empty, so nothing is merged until a curator chooses a group. The merged group keeps its own members and can be split off again with Undo merge |
| Move, New group | Moves some proposals into another group or out of every group, or makes a new group of some. The link under the group opens the page of its proposals, with a box to choose each one and one menu of where the chosen ones go: another group, or the unique voices. The menu starts empty, so nothing moves until a curator chooses a place. The second button makes a new group of the chosen proposals instead, at least two, right after the group they came from. The unique voices have such a page too, linked under them, from which they move into a group or make a new one |

![The groups of the synthetic result as a curator sees them, in English: the note on chance with its numbers open, then the largest group with the curator controls open, to confirm, reject or mark it as a priority, fields for its label in English and Indonesian and for a note, and the links to merge it into another group and to move its proposals or make a new group of some of them](../docs/img/mediawiki-curate-en.png)

![The merge page of group g15, a group of two, in Indonesian: the borderline mark, which says that the group would split if the engine grouped a little more strictly and asks to read its proposals again, and the menu of groups to merge it into, which starts empty](../docs/img/mediawiki-merge-id.png)

*Taken by CI on 12 December 2026; more under [Screenshots](#screenshots).*

On those pages a curator also sees how close each proposal is, as the engine measured it when it drew the groups. A member shows its similarity to the rest of its group (`member_details`, since schema 1.1). A unique voice shows the group it is closest to and its similarity to that group (`closest_group`), labelled as below the grouping threshold when it is: with the engine's average linkage it always is, since a proposal that close would have joined the group. A proposal that a curator moved shows that a curator moved it, as the engine never measured it against its new group; the others keep the similarity the engine measured, against the group it drew. A group whose proposals changed loses its cohesion and its borderline mark, which describe the group the engine drew. Readers see the lists without boxes or similarities.

A group keeps at least two proposals. A group that a move leaves with one is removed, and that proposal joins the unique voices, or the group it was merged into; the edit summary says so, as in `Benang Merah: moved 1 proposal from group g4 to group g2; group g4 had one proposal left, which joined the unique voices, so the group was removed`. A move that would leave a group with fewer than two proposals of its own while another group is merged into it is refused: undo that merge first. A new group gets the next free id, above the groups on the list of decisions an import could not carry over too ([When the engine runs again](#when-the-engine-runs-again)), an empty label for curators to fill in, and the proposals' languages; it quotes the proposals that were quoted in their old group, or else its first proposal the engine did not flag. As many as 500 proposals move at once, as many as the page lists. A withdrawn proposal, or one the curator may not read, is not moved, and the message does not name it. Each move is one edit, which undo takes back. The result records where a curator moved each proposal (`curation.moved`, see the [data format](../docs/data-format.md)), so `importClusters.php` counts a move as curator work and replaces it only with `--force`.

Each form names the group it acts on, for a screen reader too, and after an action the page opens at that group and says there what was saved, as a status that a screen reader announces. Each form carries the curator's edit token and the revision it was made from. When another curator saved a change in between, the action is saved on top of it, unless that change was to the same group (for a merge, to either group, or to a group merged into the one being merged since; for a move or a new group, to the group the proposals come from or a group merged into it, the group they go to, or a group that held one of them; for the decisions on the list of [When the engine runs again](#when-the-engine-runs-again), to the entry or the group that takes them). Then nothing is saved: the page shows the result as it is now, names the groups that changed, and keeps what the curator typed in the form. While the wiki is read-only, curators see the reason the administrator gave, and nothing is saved.

### When the engine runs again

During a Wikithon the engine can run every night ([`round/round.sh`](round/round.sh)), while curators work on the result. So an import keeps their work: it carries the curation of the result on the wiki over to the engine's new result, proposal by proposal, by these rules.

- **Kept groups.** A group that curators confirmed, rejected or merged into another, a group that another is merged into, and a group that a curator moved a proposal into or made keep their id, their proposals and every decision about them, whatever the engine's new result says about those proposals. A rejected group stays rejected.
- **Moves.** A proposal a curator moved stays where they put it: in its kept group, or among the unique voices.
- **Suggestions.** Where the engine now puts other proposals together with proposals of a kept group, those others do not join it: they stay where the engine puts them, and the kept group lists them as suggested, marked as new, for curators to move in or turn down. A rejected group gets no suggestions, and no group gets one that curators turned down for it, or for a group merged into it.
- **The engine's groups.** Every other proposal goes where the engine puts it. A group of the new result keeps its proposals that are not kept elsewhere; left with one, it is no group, and that proposal joins the unique voices.
- **Labels, notes and priority** of a group that is not kept follow the group of the new result that holds more than half of its proposals, and that group takes its id as well. Where no group does, or where one group holds more than half of the proposals of two groups with such decisions, the decisions go on a list for curators, with where the group's proposals are now, instead of being guessed. A group of the new result that holds more than half of the proposals of a group without decisions takes its id too, so a group that did not change keeps its id; every other group gets a new id, above every id the result has used.
- **New proposals**, which the result on the wiki did not place, go where the engine puts them, marked as new until the next import.
- **Withdrawn proposals.** A proposal the new result does not place, because its consent was withdrawn, its page was deleted or its text was emptied, leaves every group and the record of moves. A kept group left with one proposal is removed, and its decisions go on the list: that proposal joins the group its group was merged into, and stays there as a moved proposal does, or else goes where the engine puts it. A group kept only because of a group removed this way (merged into it, or the group it was merged into), or because of a moved proposal that is gone, is kept no longer: its proposals and decisions follow the rules for groups that are not kept. So the next import keeps the same groups.

The list stays across imports until curators act on it, and each import makes the suggestions again. Curators act on both from the views or the API (`give`, `dismiss`, `take`, `decline` and `undecline`, see [API](#api)):

- **An entry on the list.** On `Special:BenangMerah`, under each entry, a menu of groups and **Give** hand its decisions to the group chosen in one step: the group takes the entry's label, note, status and priority, those the entry gives, in place of its own, as if a curator had made each decision on it, and the entry leaves the list. A group merged into another takes none, and a rejected group takes no priority. **Take off the list** drops an entry whose decisions no longer apply.
- **A suggestion.** On the page of a group's proposals, each proposal suggested for the group has a box. **Move into this group** moves the chosen ones in, each from where it is, as a move does, so the next import keeps them there. **Turn down** leaves them where they are and records them in the group's `curation.declined` (schema 1.1), so that no import suggests them for that group again, nor for the group it is merged into; a proposal that a curator later moves into the group by hand leaves that record.
- **A suggestion turned down.** The same page lists, for curators only, the proposals turned down for the group or for a group merged into it, each with where it is now and a box, and the group's card links to that list with how many there are. **Take back** takes the chosen ones off the record of the group that turned them down. They stay where they are, and are not suggested again at once: the next import suggests them for the group if the engine still puts them with its proposals.

Each is an ordinary edit with its own summary, such as `Benang Merah: gave the decisions listed for group g5 to group g2`, `Benang Merah: turned down 1 suggested proposal for group g1` or `Benang Merah: took back turning down 1 suggested proposal for group g1`, which undo takes back. Like a move, none acts on a proposal that is withdrawn, or that the curator may not read, and none is refused as a conflict unless what it acts on changed since the curator looked: the entry and the group that takes its decisions; the group and the groups the proposals are in; or, to take a decline back, the group and the groups merged into it.

The edit summary of an import says what was carried over and what needs a look, as in `Benang Merah: imported a grouping result (…), made on … by Benang Merah … with …; carried over the curators' work: 2 groups kept with their proposals, 1 move, and the decisions of 1 group; to look at: 2 new proposals and 1 suggestion for kept groups; the decisions of group g5, which no group took over, are on the list for curators; 1 proposal no longer in the result left its place`. Importing the same file again changes nothing, and `--force` starts again from the engine's result, with no curation; the page history keeps what was there.

For example, curators worked on this result: they confirmed `g1` and moved the unique voice K into it, named `g2` and wrote a note on it, rejected `g4`, and marked `g5` as priority. Then the consent of B was withdrawn, and two new proposals, M and N, came in.

| Group | On the wiki | In the engine's new result | After the import |
|---|---|---|---|
| `g1` | A, B, C, K: confirmed | A, C, M | A, C, K: confirmed and kept, without B; M suggested |
| `g2` | D, E, F: named, with a note | D, E | D, E: the name and the note, since it holds two of the three |
| `g3` | G, H | F, G, H | F, G, H: holds both proposals of `g3`, so it keeps the id |
| `g4` | I, J: rejected | I, J, L | I, J: rejected and kept |
| `g5` | O, P, Q, R: priority | O, P | `g6`, O, P: holds two of four, not more than half |
| | | `g6`: Q, R | `g7`, Q, R |
| Unique voices | L | K, N | L, M and N, the last two marked as new |

The priority of `g5` goes on the list, with its proposals now in `g6` and `g7`. M is a unique voice, as its group in the new result keeps no proposal but M once A and C stay in `g1`, and L likewise once I and J stay in `g4`.

### When a Wikithon is renamed

A result page cannot be moved: it is named after its Wikithon, and the views, the curator actions and the imports find the result by that name. The one move allowed is to the title that the result names, which puts right a page that came in under another title, such as through an XML import. To rename a Wikithon, move its page, then check with `exportResponses.php --wikithon <new id> --verbose` that its proposals are found under the new id; proposal pages that still name the old id need the new one. Then run a round for the new id. The old result page can be deleted, or kept as a record, and a page that embeds it with `{{#benangmerah:}}` needs the new id.

### 5. Show the priorities

On any page:

```
{{#benangmerah:Wikithon:Sampah_Upacara}}
```

shows the priority groups of that result: label, size, languages and note, with a link to the full result. Until the Wikithon has a result, it shows a short note saying so. The sizes and languages count the proposals that a reader who is not logged in may see now, so MediaWiki makes a page that embeds a result again at each view, and no cache keeps it: a withdrawn proposal leaves the counts at once, and a curator decision or a new import shows at the next view. The result page counts as a template of the page that embeds it, so `Special:WhatLinksHere` lists the pages that embed it. The embed reads the result's latest revision from the database, so a new import from the command line shows there too when the wiki keeps its object cache in the web server (APCu), which the import cannot clear. The function is counted as an expensive parser function.

The embed shows every reader the same groups, as a reader who is not logged in would see them, so the groups show only when such a reader may read the result page. Otherwise the page shows a link to the result instead, and `Special:BenangMerah` shows the result to those who may read it. A wiki that keeps its results from some readers, with an extension such as Lockdown, keeps them from those readers on the pages that embed them too.

### Screenshots

Taken on 12 December 2026 by CI, in the accessibility job on MediaWiki 1.43 (see [Development wiki and tests](#development-wiki-and-tests)), on a GitHub runner with an AMD EPYC 9V74, from commit `420dc0b` on main. They show the synthetic Wikithon as the engine grouped it there: 72 proposals, 36 of them in 15 groups, 34 unique voices and 9 flagged, the same counts as on an Apple M3 Pro, though not all the same groups (see [Known limits](#known-limits)). One group carries the borderline mark ([#68](https://github.com/raulilma/benang-merah/issues/68)): `g15`, the pair `Sintetis_054` and `Sintetis_055`, which a threshold 0.01 higher would split; the pictures of the merge page show that group, with its mark and what to check. Above the groups the result says that its proposals look no more alike than chance ([#119](https://github.com/raulilma/benang-merah/issues/119)), and in the fold under that note a curator finds the numbers: 32 of the 2,209 pairs of proposals reach the engine's floor, different sentences would give about 31 such pairs, and chance alone gives as many or more 45% of the time. Another CPU can group a few proposals near the threshold differently and count a pair or two more or fewer at the floor, so a development wiki built elsewhere may show other groups and numbers: on an AMD EPYC 7763 the same job counted 31 pairs, and the synthetic result on the [demo site](https://raulilma.github.io/benang-merah/en/) counts 33.

| View | English | Indonesian |
|---|---|---|
| The list on `Special:BenangMerah`: the example, whose group a curator marked as a priority, and the synthetic result | [mediawiki-list-en.png](../docs/img/mediawiki-list-en.png) | [mediawiki-list-id.png](../docs/img/mediawiki-list-id.png) |
| The synthetic result as readers see it, from the top to the end of its third group, with the note on chance above the groups | [mediawiki-result-en.png](../docs/img/mediawiki-result-en.png) | [mediawiki-result-id.png](../docs/img/mediawiki-result-id.png) |
| Its groups as a curator sees them, from their heading to the end of the largest group: the note on chance with its numbers open, and the curator controls | [mediawiki-curate-en.png](../docs/img/mediawiki-curate-en.png) | [mediawiki-curate-id.png](../docs/img/mediawiki-curate-id.png) |
| The merge page of its borderline group, with the mark and the menu of groups to merge it into | [mediawiki-merge-en.png](../docs/img/mediawiki-merge-en.png) | [mediawiki-merge-id.png](../docs/img/mediawiki-merge-id.png) |

## Curation history

A curator action is an edit to `BenangMerah:<Wikithon id>` made by the curator, with:

- an edit summary in the wiki's language, such as `Benang Merah: merged group g3 into group g1`;
- the change tag `benangmerah-curation` (imports carry `benangmerah-import`), so `Special:RecentChanges` and page histories can be filtered by either;
- a normal revision, so the history shows who decided what and when, diffs show the exact change, and any decision can be undone or rolled back with the usual tools.

The same checks run however the page is saved: by a curator action, an import, the API, an undo or a raw edit of the JSON.

## API

`action=benangmerah` makes one curator decision. It needs a POST request, a CSRF token and the `benangmerah-curate` right.

| Parameter | |
|---|---|
| `wikithon` | Wikithon id, such as `Wikithon:Sampah_Upacara` |
| `op` | `confirm`, `reject`, `setpriority`, `clearpriority`, `rename`, `note`, `merge`, `unmerge`, `move` or `split` (a new group); for what an import left curators (see [When the engine runs again](#when-the-engine-runs-again)), `give` and `dismiss` for an entry on the list of decisions to look at, `take` and `decline` for suggestions, and `undecline` to take back turning a suggestion down |
| `group` | Group id, such as `g3`. For `move` and `split`: the group the proposals are in, or `unique` for the unique voices. For `give` and `dismiss`: the group the entry names. For `take` and `decline`: the group the proposals are suggested for. For `undecline`: the group they were turned down for, or the group it is merged into |
| `lang`, `label` | For `rename`: one language's label. Other languages keep theirs |
| `note` | For `note`, where it is required. Empty removes the note |
| `into` | For `merge`: the group to merge into. For `move`: the group to move the proposals into, or `unique` to move them out of every group. For `give`: the group that takes the decisions |
| `proposals` | For `move`, `split`, `take`, `decline` and `undecline`: the proposals, by the titles of their pages, separated by `\|`; at most 500 |
| `baserevid` | The revision the decision is based on. If a group or an entry on the list that the decision acts on changed since, the call fails with `benangmerah-error-conflict`; a change to another group is kept, and the decision is made on the latest revision |

```
api.php?action=benangmerah&wikithon=Wikithon:Sampah_Upacara&op=merge&group=g3&into=g1&token=…
api.php?action=benangmerah&wikithon=Wikithon:Sampah_Upacara&op=move&group=unique&proposals=WikithonResponse:A|WikithonResponse:B&into=g1&token=…
```

The answer gives the old and new revision ids and the edit summary, or `nochange` when the result already said so. Errors carry codes such as `benangmerah-error-permission` and `benangmerah-error-merged`, and `readonly` while the wiki is read-only.

## Privacy

Benang Merah handles the words of young people, so the defaults keep as little as they can:

- **No personal context leaves the wiki by default.** `meta` in `$wgBenangMerahFieldMap` is empty, so age bands, schools or user names are not exported unless a wiki maps them on purpose. Even then, the engine never copies `meta` into a result. What a page holds is public on the wiki, though: an age band in the form is in the page's text and history for anyone to read. Benang Merah needs none (see `$wgBenangMerahAgeBandProperty`).
- **Result pages point to proposals and keep none of their words.** A result names the proposals it groups and quotes, and, since schema 1.1, for each proposal the closest proposals in other languages, by id, language and similarity; the reading box lists them on proposal pages, without the similarity, when `$wgBenangMerahReadingBox` is on ([how](#wgbenangmerahreadingbox)). The engine's file also carries the words of the ones it quotes, and the dictionary glosses of every proposal that may be quoted, for its report and the demo site, but the wiki does not keep them: `importClusters.php` and every curator action leave out each excerpt's `text` and `gloss` and the `glosses`, an XML import drops them, and any other save that carries them is refused (see [What is checked on save](#what-is-checked-on-save)). No revision of a result page holds a proposal's words, only its id and the language it was written in, so neither do its diffs, raw view, API answers, search index or exports.
- **Quotes are read from the proposal, each time.** `Special:BenangMerah` is the only view that quotes proposals. On every view it reads the quoted proposals' words from their pages, through Semantic MediaWiki and `$wgBenangMerahFieldMap`, as `exportResponses.php` reads them, from the same revision (see below), and neither MediaWiki nor the browser keeps a copy of the view. It shows a proposal's words, and links or names it, only while all of these hold:
  - its page is a proposal page (see the next point);
  - its page exists. A result names each proposal's page by its id (since schema 1.1), so a proposal whose page was moved is found at its new title, with or without a redirect, and a page deleted and created again, or another page at its old title, is not taken for it. A result made before names titles only: a moved proposal is followed to its new title through the move log, unless the log entry was hidden; a page counts only if its first revision is older than the result; and a redirect made by hand is not followed;
  - the revision it is read from is neither hidden nor suppressed (see below);
  - the reader may read it;
  - where its page is reviewed, a reviewer accepted a revision of it (see below);
  - its consent counts (see below).

  Otherwise it says the proposal was withdrawn, with neither its words nor its name. A change of mind, a deletion or a hidden revision shows on the next view.

  It quotes a proposal only while the revision it would read now holds the words the engine screened in the last round: the revision the result names (since schema 1.1), or one with the same text, as a move leaves it. Once the author edits it, or a reviewer accepts a later revision, its new words have not been screened, so the view links to it with a note that it changed since the last round, without its words, until the next result is imported. A result made before names no revision, so the last revision its page had before the result was made stands in for it. The result page and `{{#benangmerah:}}` quote nobody: they show counts, labels and notes, and their counts, made again at each view, leave out every proposal that may not be shown. The reading box on proposal pages, off unless a wiki turns it on, shows the titles of close proposals under the same rules, read at each view, and the name of the page instead of the title of one that changed since the last round (see [`$wgBenangMerahReadingBox`](#wgbenangmerahreadingbox)). The engine screens titles as it screens texts.

  On a wiki without Semantic MediaWiki there is nowhere to read the words from, so `Special:BenangMerah` links to each proposal it would quote, under the same conditions, and says the author's own words are on that page.
- **Only proposal pages are read.** A proposal page is a page in `$wgBenangMerahProposalNamespaces`, the main namespace by default, and, when a wiki names one, in `$wgBenangMerahProposalCategory`. Any other page that carries the Wikithon property, such as a user page that uses the response template, is never exported, quoted, linked or named; the export only counts such pages. A proposal moved out of these namespaces is withdrawn, like one whose page was deleted.
- **Where pages are reviewed, only what a reviewer accepted is used.** A wiki where minors write may have every edit checked before readers see it, with FlaggedRevs or Approved Revs. On such a wiki, a proposal on a page that the extension reviews, by its own settings, is read from the revision a reviewer accepted (the stable revision in FlaggedRevs, the approved one in Approved Revs), which is what readers see. While a later edit waits for review, the proposal is still exported and quoted with the accepted words, never with those of the edit that waits, and the export report counts how many proposals came from such an older accepted revision. A reviewer's approval brings the new words into the next export at once, and into the views once the next round has screened them (see above). A proposal that no reviewer has accepted yet is left out of the export, counted as not reviewed yet, and reads as withdrawn in the views. A page that the extension does not review, and every page on a wiki that runs neither extension, is read from its latest revision, as before. When the extension cannot say what was accepted, the proposal waits as if it were not reviewed yet.

  Consent is decided on the accepted revision too, so the words that are used and the yes that lets them be used come from the same revision: the yes has to be in the accepted revision, saved by the author, and a yes added in an edit that waits does not count before a reviewer accepts it. A no needs no reviewer: when an edit that waits says no, or takes the yes away, the proposal is left out at once.

  Benang Merah reads the revision it uses itself, on every page, reviewed or not: it parses that revision, through MediaWiki's parser cache, takes the properties of `$wgBenangMerahFieldMap` from what Semantic MediaWiki records while it parses, and reads the consent categories of an accepted revision from the same revision. So the export can name the revision each proposal was read from, and the views can tell whether a proposal still says what the engine screened. It does not use Semantic MediaWiki's data for the page, which holds one revision only, can lag behind the page after a failed update, and on a reviewed page is not always the accepted one: with FlaggedRevs it is the latest, which may wait for review, and with Approved Revs 2.4.2 and Semantic MediaWiki 7.4, approving a revision that was saved earlier leaves the words approved before in that data until it is rebuilt. Checking that the data belongs to the accepted revision before using it would be the other way, and it is not simpler: Semantic MediaWiki records a revision id with its data, but in that Approved Revs case it records the new revision next to the words approved before, so the check would pass on the wrong words, and wherever it failed the words would still have to be read from the revision itself.
- **Hidden revisions are never read.** A revision whose text an administrator hid with revision deletion, or that was suppressed, is never read: neither its words nor its categories. A proposal whose revision to use is one of them is left out of the export, counted as a revision that is hidden or cannot be read, and reads as withdrawn in the views. When Benang Merah reads a page's history back to find who saved the yes and meets such a revision, the yes is not confirmed; a curator can record consent instead.
- **Only proposals whose authors said yes are used, by default.** In opt-in mode (`$wgBenangMerahConsentMode`, the default) a proposal is used only when one of these holds:
  - its page is in the consent category (`$wgBenangMerahConsentCategory`, default `Category:Benang Merah consent`) and the page's author saved that yes. The author is the account that created the page. Benang Merah reads the page history back from the current revision (where pages are reviewed, the accepted one) to the edit that added the category, and the yes counts only if the author made that edit. A yes that someone else adds to the page, or adds back after it was taken away, does not count, and neither does a yes saved without an account, since a school's shared IP address says nothing about who wrote it. A temporary account, which MediaWiki gives a logged-out writer on a wiki that turns them on, counts the same as an IP address, on purpose: it belongs to a browser, which a whole class may share, not to a person, and once it expires nobody can edit as it again, so a writer who used one needs a curator's record instead. A wiki that turns temporary accounts off again should keep `$wgAutoCreateTempUser['known'] = true`, as MediaWiki asks, or their names count as accounts once more. Later edits by others that keep the yes, such as a move or a typo fix, do not take it away.
  - What a revision says is what it answered when it was saved. As each revision of a proposal page is saved, Benang Merah records in the `benangmerah_answer` table whether it put the page in the consent category and in the opt-out category, from the same rendering that gives the page its category links, and decides from those records, for the current revision and for every older one it reads. So a later change to the response template, or to a template it calls, cannot turn old revisions into a yes, even when the page's category links show the new answer: an administrator who gives the consent switch a default changes what new saves answer, not what anyone said before. A revision that MediaWiki adds without an edit, such as when a page is moved or protected, holds the same words as the one before it and says what that one said. A page's latest revision rendered again later, as MediaWiki does to update its links after a template changed, is never recorded. Only a revision saved before the wiki ran `update.php` for this version of the extension is read again, with the templates as they are now, until `recordConsentAnswers.php` records it (see [Install](#install)); by default that script reads no other revision now. An answer is kept by the category's name: when a setting names another category, a revision counts only for the category it was recorded with.
  - a curator recorded consent that the writer gave outside the wiki, such as on paper, on `Special:BenangMerahConsent`, with a reason. Each record is an entry in the Benang Merah consent log, which only users with `benangmerah-curate` can read; records are not shown in recent changes. The latest record for a page counts, so a curator who records that consent was withdrawn keeps the proposal out, even when its author said yes.
- **A writer under 18 also needs a parent's or guardian's agreement.** With `$wgBenangMerahGuardianRecord`, by default, a proposal is used only once a curator also recorded on `Special:BenangMerahConsent`, with a reason, that a parent or guardian agreed, or that the writer is 18 or over, as the host's own registration shows; this comes in addition to the consent above, in either mode, and never stands in for it. Where a wiki keeps age bands on its pages and names their property in `$wgBenangMerahAgeBandProperty`, a proposal whose author gave a band of 18 or over in every revision needs neither (see that setting for who can change that, and how). A curator records it for one proposal, or for up to 100 at once, one page per line, as for a class whose forms came back together; each page still gets an entry of its own in the log, with who recorded it and when, and the latest of the two records, or their withdrawal, counts for a page, so a recorded withdrawal takes the proposal out again. A page the curator may not read is skipped, in the same words as a title without a page, so the form never tells whether a page exists, and each page recorded counts towards `$wgRateLimits['benangmerah-consent']`, 1,000 an hour for each curator by default (administrators have `noratelimit` and are not limited). The age band is never exported. Benang Merah records only that a guardian agreed: what a guardian is asked, and how, is for the host and the youth panel to write, and the curator keeps the signed form, or whatever the host's own process asks for, outside the wiki.

  A page in the opt-out category (`$wgBenangMerahOptOutCategory`, default `Category:Benang Merah opt-out`), where its author said no, is never used, whatever else holds. Here both count: the no its revision recorded when it was saved, and the page's category links when they say no now, since a no always wins. A proposal that is not used is:
  - left out by `exportResponses.php` before any of its words are read. The report counts the pages left out for each reason; the titles are listed only with `--verbose`, for the person running the export;
  - withdrawn from `Special:BenangMerah` at once, even in a result made before: it is neither quoted, linked, named nor counted, there, on the result page or in `{{#benangmerah:}}`. Taking a yes back, saying no or a recorded withdrawal shows on the next view and in the next export.

  The proposal itself stays on the wiki, as its author wrote it. A Page Forms wiki can ask the question in its form, with a field that adds the consent category for yes and the opt-out category for no; the development wiki's [form](dev/pages/Form-WikithonResponse.wikitext) and [template](dev/pages/Template-WikithonResponse.wikitext) show one way. The wording there is a placeholder, marked as a draft, for the host and the youth panel to replace with their own, in Indonesian and the local language. Protect the template, so that only administrators can change which answer adds which category: a change counts for every revision saved after it.
- **Opt-out mode is for adult-only Wikithons.** With `$wgBenangMerahConsentMode = 'opt-out';` every proposal is used except those in the opt-out category or with a recorded withdrawal. Use it only when every writer is an adult and knew, before writing, that their words are grouped and quoted unless they say no. In this mode anyone who can edit a page can also take the opt-out category off it again, so a curator's recorded withdrawal is the no that lasts.
- **A setting that cannot be used stops everything.** An unknown consent mode or guardian setting, a consent, opt-out or proposal category setting that names a page outside the Category namespace or a category without a page, or a list of proposal namespaces that is not a list or names a namespace the wiki does not have, keeps every proposal out of `Special:BenangMerah`, with an error at the top that names the setting, and stops `exportResponses.php` before it reads any proposal, with the same message and a non-zero exit. A typo therefore never leaves the opt-out category empty while the export goes on.
- **Some proposals are not quoted until a person has read them, and only curators see why.** The engine flags what looks like a phone number, an email address, an ID number, a home address or a link, words from the community's needs_care list, text in a script it cannot check word by word, and a text too long for it to read in full (`personal_data`, `link`, `needs_care`, `unscreened_script` and `too_long`). `Special:BenangMerah` quotes no proposal with such a flag: it shows a short note and a link to the proposal's page instead, so a curator reads it there first. These flags do not judge or score anyone, and the proposal's page is not changed.

  Which of these the engine gave, and its note on what it found, say something about a proposal that its words do not show at a glance, so only curators see them, in the flagged proposals on `Special:BenangMerah`; other readers see that some proposals are not quoted, and no list of them. Anyone who may read a page may read every revision of it, its raw text and what the API says of it, and a search index or a dump takes what the page holds, so the result page keeps none of it. `importClusters.php`, every curator action and an XML import give one neutral reason, `read_first`, in place of those five, after the flag's other reasons, and leave out the flag's note (`detail`) and the `masked` mark of its excerpts (schema 1.1; the engine's own file does not change). Any other save that carries them is refused (see [What is checked on save](#what-is-checked-on-save)). The views hold a proposal with `read_first` back from quotes as they do for the five, and an import carries the curators' work over with it in the same way.

  The reasons and the note go to the table `benangmerah_screening` instead, one row for each result page, which `importClusters.php` writes whenever it saves or keeps a result and only the curators' view reads. It is the simplest place that none of those ways reaches: it is not a page, so it has no revisions, raw text or search index; no API module reads it; and `dumpBackup.php` does not dump it. A log that only curators may read was the other choice, but a log keeps every entry, so the reasons of a result imported again would stay in it; files kept by the operator would need a view of their own, and a copy on every web server. The row goes when the result page is deleted. A result that came in through an XML import has no row until `importClusters.php` saves it again, and its curators see `read_first` with a note that the reasons are not recorded.
- **Exports stay private.** A file written with `--output` can be read by its owner only. [`round.sh`](round/round.sh) keeps the export and the engine's result in a folder that only its user can read, and deletes them as soon as the round ends, whether it succeeded or not.
- **Nothing leaves the server.** No external fonts, scripts, images, trackers or third-party services; the styles are Codex design tokens from MediaWiki itself.
- **Test data is synthetic.** The development wiki holds only the synthetic Wikithon from [`data/synthetic`](../data/synthetic) and the examples from [`docs/examples`](../docs/examples), and every response page says so.

### Results saved by earlier versions

Earlier versions of the extension kept the words of the quoted proposals in the result page, and, until this version, the screening reasons of its flags, the engine's notes on them and the `masked` marks. No view shows them to readers any more, but the revisions saved then still hold them, and so do their diffs, the raw page and the API. To clean such a result up:

1. **Save a version without them.** Run `importClusters.php` again with the same file; it carries the curators' work over, as after any round. Or take any curator action on `Special:BenangMerah`, such as a note. Either saves the result without the words and with `read_first` in place of the reasons, and keeps the reasons for curators (see [Privacy](#privacy)). MediaWiki does not hide the text of a page's current revision, so this comes first.
2. **Hide the text of every older revision.** On the page's history, tick each revision before that save, choose **Change visibility of selected revisions**, tick **Revision text**, give a reason and apply. This needs the `deleterevision` right, which administrators have. A user with the `suppressrevision` right (oversight) can also tick **Suppress data from administrators as well as others**, so that administrators cannot read them either. The API does the same with `action=revisiondelete&type=revision&target=<page>&ids=<revision ids>&hide=content`, adding `suppress=yes` to suppress.

The hidden revisions stay in the history with their date, user and edit summary, so curators can still see who decided what and when.

## Removing it

Taking the extension out of `LocalSettings.php` is not enough: Benang Merah keeps data in several places, and its consent log would become public without it. The [runbook](../docs/runbook.md#removing-everything) ([Bahasa Indonesia](../docs/runbook.id.md#menghapus-semuanya)) gives the steps, in order, for the host and the wiki's team. This is what they remove.

| What | Where | What it holds | How it goes |
|---|---|---|---|
| Result pages | The BenangMerah namespace (2440, or the number the wiki picked) | Pointers to proposals and the curators' decisions, labels and notes; revisions saved by earlier versions also hold quoted proposals' words and screening reasons | `removeData.php --remove` deletes them and removes every revision for good, deleted ones included, with their text |
| Talk pages about results | The BenangMerah_talk namespace (2441) | What people wrote about a result | The same |
| A result elsewhere | Any other page whose content model is `BenangMerahClusters` | A result | The same |
| Answers of revisions | The table `benangmerah_answer` | What each revision of a proposal page answered when it was saved, such as whether it said yes or no, and whether its age band was 18 or over | [`sql/drop-tables.sql`](BenangMerah/sql/drop-tables.sql) drops the table |
| Screening reasons | The table `benangmerah_screening` | For each result page, why the engine flagged each proposal it flagged, `needs_care` among the reasons, with the engine's notes, for curators | `sql/drop-tables.sql` drops the table, with any row left |
| Reading index | The table `benangmerah_reading` | Which results name which proposal | `sql/drop-tables.sql` drops the table |
| When answers began | The row `BenangMerah-answers-start` of MediaWiki's `updatelog` | The newest revision when the extension began to record answers | `sql/drop-tables.sql` deletes it |
| Consent log | Log entries of type `benangmerah` | The curators' records of consent, withdrawals and guardians' agreements, with their reasons | `removeData.php --remove --consent-log` deletes it; or `--keep-consent-log` keeps it, and then `$wgLogRestrictions['benangmerah'] = 'deletelogentry';` keeps it from readers |
| Edit summaries and reasons | MediaWiki's `comment` table | The summaries of the result pages' revisions and the curators' reasons in the consent log | `removeData.php` deletes those that nothing else uses; MediaWiki keeps each text once for everything that says it |
| Change tags | `benangmerah-import` and `benangmerah-curation` | Which revisions of results an import or a curator saved | `removeData.php --remove` |
| Watchlist entries | MediaWiki's `watchlist` | Who watches a result or its talk page | `removeData.php --remove` |
| Curators | The group `benangmerah-curator` | Who is a curator | `emptyUserGroup.php benangmerah-curator` |
| Embeds | Pages with `{{#benangmerah:}}` | A result's priorities shown on another page | Edited by hand; `removeData.php` lists them |
| Cache entries | MediaWiki's object cache | What a revision answered, and whether a result's JSON checks out | They expire within a week |

`removeData.php` runs while the extension is installed, since MediaWiki needs the extension's content handler to delete a result page, and changes nothing without `--remove`: it counts what there is and lists the pages that embed a result. With `--remove` it deletes each page as MediaWiki does, which clears its links, its search entries and its rows in the extension's tables, then removes the deleted revisions from the archive for good, with their slots and change tags, and their content, text and edit summaries where nothing else uses them, and says how many texts the wiki keeps in external storage, which it cannot reach. It never changes a proposal page. `sql/drop-tables.sql` runs once the extension is out of `LocalSettings.php`, through MediaWiki's `sql.php`, which adds the wiki's table prefix. It drops the three tables whatever rows they still hold, so nothing depends on which result pages were deleted before. What stays: the proposal pages; MediaWiki's own logs of the result pages, as for any page; the consent log, if the host keeps it; summaries and reasons that something else uses too; MediaWiki's record of who was once a curator; and backups made before. `smoke_removal.sh` checks all of this on the development wiki ([below](#development-wiki-and-tests)).

## Mapping onto a Semantic MediaWiki and Page Forms wiki

The extension reads Semantic MediaWiki properties, so it works with whatever template and form a wiki already has. What it needs:

1. **One page per response**, with a property that links it to its Wikithon (`Response wikithon` by default). A Page type property is best: the export then writes the Wikithon as a page title, which is what `importClusters.php` uses to name the result page. A response kept as a subobject of another page is left out, unless [`$wgBenangMerahSubobjects`](#wgbenangmerahsubobjects) says otherwise, since consent is decided for a whole page.
2. **One property per language and field**, such as `Response text id` and `Response title jv`, of type Text. Map them in `$wgBenangMerahFieldMap`.
3. **Semantic annotations in the response namespace.** If responses live in their own namespace, add it to `$smwgNamespacesWithSemanticLinks`, then run `php maintenance/run.php SemanticMediaWiki:rebuildData`, and name it in `$wgBenangMerahProposalNamespaces`, so that Benang Merah reads proposals there and nowhere else.
4. **A date**, if the engine should know when responses were written: `Creation date` with `$smwgPageSpecialProperties[] = '_CDAT'`, or a Date property of the wiki's own.
5. **A consent question**, such as a yes or no field in the form whose yes adds the consent category and whose no adds the opt-out category. Create both category pages: a setting that names a category without a page stops the export.
6. **The question on the Wikithon page**, if the export should write the engine's question file: one property per language, such as `Wikithon question id`, of type Text, set on the page the Wikithon property points to. Map them under `question` in `$wgBenangMerahFieldMap`.

The development wiki is a complete example. Its template stores the fields with `#set`:

```
{{#set:Response wikithon={{{wikithon|}}}
|Response title id={{{title_id|}}}
|Response text id={{{text_id|}}}
|Response text jv={{{text_jv|}}}
…
}}
[[Category:WikithonResponse]]{{#switch:{{lc:{{{consent|}}}}}|yes|ya=[[Category:Benang Merah consent]]|no|tidak=[[Category:Benang Merah opt-out]]}}
```

Its Wikithon pages store their question the same way, with `{{#set:Wikithon question id=...}}`, and its namespaces, properties and settings are in [`dev/LocalSettings.dev.php`](dev/LocalSettings.dev.php) and [`dev/make_seed.py`](dev/make_seed.py).

## What is checked on save

Every edit of a result page, through the wiki, the API, a curator action or `importClusters.php`, is checked by the content handler, and a page that fails is not saved:

- **The format version.** `schema_version` must be one that this version of the extension reads, 1.0 or 1.1. A result in another version, such as one made by a newer engine, is refused with a message that names both, instead of with the schema errors that follow from it.
- **The schema.** The page must fit [`schema/clusters.schema.json`](../schema/clusters.schema.json). The check uses the JSON Schema library that MediaWiki core ships, `justinrainbow/json-schema` (5.3.4 in MediaWiki 1.43, 6.14.0 in 1.47), in its default mode, which follows draft 4. The schema is written in draft 2020-12, which neither version knows, so it is translated on load: `const` becomes a one-value `enum`, and `propertyNames` with `additionalProperties` becomes `patternProperties`. Both translations accept exactly the same documents; any keyword without an exact translation stops the check instead of being skipped. The extension keeps its own copy of the schema files, and CI fails if they drift from `schema/`.
- **The accounting rule** of the [data format](../docs/data-format.md#accounting): every response is in one group, among the unique voices, or flagged empty, exactly once, and the summary counts match.
- **Merges**: a merged group names the group it is merged into, that group exists and is not itself merged. Merging never chains: groups already merged into the one being merged move along with it.
- **Neighbours**: the closest proposals in other languages (since schema 1.1) are listed only for proposals in a group or among the unique voices, and point only to such proposals, never to the proposal itself, and to each one once.
- **The page title**: the result's `wikithon.id` must match the page it is saved on.
- **What curators did** (since schema 1.1): the record of moves says where each proposal it names is; the proposals marked as new, those a group suggests and those it turned down are placed, a suggested one or a turned down one elsewhere than in that group and never both; and the list of decisions an import could not carry over names no group of the result, each group once, and only placed proposals.
- **No words**: each excerpt points to a proposal with its `response_id` and `lang` and carries no `text` or `gloss`, neither does a pointer to a neighbour, and there are no `glosses`. An edit that has them is refused with the number of places that carry them and where the first one is; `importClusters.php` and the curator actions take them out before they save.
- **No screening reasons**: no flag gives `personal_data`, `link`, `needs_care`, `unscreened_script` or `too_long`, a flag with one of them or with `read_first` has no `detail`, and no excerpt says `masked`. An edit that has them is refused in the same way; `importClusters.php` and the curator actions put `read_first` in their place before they save (see [Privacy](#privacy)).

Apart from these checks, a curator action or `importClusters.php` that would save a result larger than `$wgMaxArticleSize` saves nothing and says so (see [Import the result](#3-import-the-result)). MediaWiki makes that check on its edit page, but not when other code saves a page.

An XML import (`Special:Import`, `importDump.php`) stores revisions without these checks. It takes the words and the screening reasons out of each result page it brings in, and checks nothing else. Whatever else stores a revision without them, such as `importTextFiles.php`, is still refused when the result carries words or screening reasons: the content model counts such a page as not valid, and MediaWiki does not store content that is not valid.

### Reading a result

Since an XML import checks nothing but the words and the screening reasons, a result page can hold JSON that is not a result, a result in a format version this version of the extension does not read, or the result for another Wikithon. So every view reads a result with the checks above, apart from those for words and screening reasons, and a page that fails them counts as holding no result. `Special:BenangMerah` lists it as a page it cannot read; its view there and the page itself say what is wrong, up to ten problems, and how to put it right; an embed says it cannot be read and links to that view; curator actions refuse it; and `importClusters.php` replaces it only with `--force`. The answer of the schema check is kept in the object cache under a hash of the page's text, so a large result is checked once, not on every view.

## Development wiki and tests

```sh
bash mediawiki/dev/setup.sh      # build the wiki in mediawiki/dev/.work
bash mediawiki/dev/smoke.sh      # check it end to end
bash mediawiki/dev/smoke_round.sh   # check the one command for a round on it
bash mediawiki/dev/smoke_removal.sh   # remove the extension from it, check, and put it back
php -d opcache.jit=disable -S 127.0.0.1:8080 -t mediawiki/dev/.work/mediawiki   # browse it
```

These build MediaWiki 1.43. To build and check MediaWiki 1.47 instead, in `mediawiki/dev/.work-1.47` next to the 1.43 wiki, set `BENANG_MERAH_MEDIAWIKI=1.47` for each script, on PHP 8.3 or newer:

```sh
BENANG_MERAH_MEDIAWIKI=1.47 bash mediawiki/dev/setup.sh
BENANG_MERAH_MEDIAWIKI=1.47 bash mediawiki/dev/smoke.sh
php -d opcache.jit=disable -S 127.0.0.1:8080 -t mediawiki/dev/.work-1.47/mediawiki
```

The JIT stays off because on PHP 8.1 it crashes the built-in server partway through serving MediaWiki's ResourceLoader, a PHP bug found in [#162](https://github.com/raulilma/benang-merah/issues/162).

[`dev/versions.sh`](dev/versions.sh) holds the versions and checksums for each release. The 1.47 wiki has no Semantic MediaWiki (see [Tested versions](#tested-versions)), so its seed leaves out the property pages, and the template and pages that use Semantic MediaWiki call it only where `Special:Ask` exists.

`setup.sh` downloads MediaWiki 1.43.13 (or 1.47.0) and checks its SHA-256, installs Semantic MediaWiki 7.4.1 (on 1.43 only), Page Forms 6.0.11 and Approved Revs 2.4.2 with Composer, installs the wiki on SQLite with the Vector 2022 and MinervaNeue skins that come with MediaWiki (in a work folder made before MinervaNeue was kept, it takes the skin from the checked download), links this extension in, creates four accounts, `Admin`, `Curator`, and two writers without any special right, `Writer` and `Classmate` (random passwords in `credentials.env` in the work folder), imports the properties (on 1.43 only), template, form, consent and opt-out categories, both Wikithons and their 76 response pages (72 from `data/synthetic` and 3 from `docs/examples`, each saying yes in the revision that created it, and 1 synthetic page that says no), rebuilds the Semantic MediaWiki data (on 1.43) and imports two results: `docs/examples/clusters.json`, and the synthetic Wikithon as the [engine](../engine/README.md) groups it with its default model and settings (`uv run --directory engine benang-merah group ...`, kept as `synthetic.clusters.json` in the work folder). The engine's first run downloads that model (135 MB) into its cache folder, `$BENANG_MERAH_CACHE` when set. Groups that sit near the threshold can come out differently on another CPU (see the engine's README), so the number of groups in the development wiki depends on the machine. Everything else stays in the work folder, `mediawiki/dev/.work` or `mediawiki/dev/.work-1.47`, which git ignores; run it again to pick up changes, or delete the folder to start over. [`dev/LocalSettings.dev.php`](dev/LocalSettings.dev.php) names `WikithonResponse` as the proposal namespace, asks no guardian's record, since every proposal there is synthetic, names the form's age band property, which the smoke test reads, turns on Vector 2022's layout for narrow screens, as a wiki that serves phones with that skin would, and has Approved Revs review only the pages that the smoke test writes to check reviews, so every other page works as it would without it.

`smoke.sh` starts PHP's web server on a free port and checks, over HTTP: that the wiki runs the extension, with Semantic MediaWiki on 1.43 and without it on 1.47; the list and result views in English and Indonesian, and the styles they load; that only a curator sees the flagged proposals and their reasons; that the wide tables, the list of results and the table of groups, sit in a box that scrolls on a narrow screen, with `role="region"`, a tab stop and a name, and that this check fails when the box loses any of them; that `Special:BenangMerah` quotes a proposal as its page holds it, original words first (on 1.47, links to it instead); that the result page itself shows its groups and quotes nobody, and that both result pages keep pointers and none of the words, in the API and the raw view; that an edit that puts the words back is refused, and so is `importTextFiles.php`, while an XML import drops them, even from next to a pointer to a neighbour; curator actions with login and CSRF token, through the form and through the API, each making a new revision with the right summary, user and tag; that a stale base revision is refused and an undo works; that a reader without the right is refused; that the issue page follows a priority decision at once, before any job runs, and that it and the result page tell browsers and caches not to keep them; that a curator can give a label in Balinese script (`ban-bali`), which a reader of that script then sees, or else the Latin Balinese label, or else the Indonesian one; that once a quoted proposal is opted out, and once its page is deleted, `Special:BenangMerah` says it was withdrawn, without its words or its name, the result view, the result page and the embed count it nowhere, a curator action then makes a revision whose content, diff, raw view and API answers hold none of the words, nor does the page that embeds the result, and the proposal comes back, in the counts too, when it is restored; and that no revision of either result page ever held a proposal's words. On the engine's result for the synthetic Wikithon it checks that every synthetic response is placed exactly once and that the wiki keeps the closest proposals in other languages that the engine found, as pointers, then merges the smallest group into the largest through the link under the group and its merge page, after checking that the page has one required menu that starts empty and that a merge without a chosen group saves nothing, and undoes it with Undo merge: each step is a tagged revision by the curator with its edit summary, the merge changes nothing but the merged group's status, readers see the merged group inside the one it joined, and after the undo the result is exactly as before. These checks pick their groups from the result and never expect a number of groups, because that number depends on the CPU. Then what happens when something goes wrong: result pages that an XML import filled with a result the wiki cannot read, one that does not fit the schema and one in a newer format version, are listed, shown and embedded with what is wrong, refused by curator actions, and replaced by `importClusters.php` only with `--force`; a result page cannot be moved, except to the title its result names; of two curators who opened a result at the same revision, the second is refused only for a group the first one changed, and the note typed stays in the form; the API needs a note for `op=note`, and an empty one removes it; curators move proposals between groups, into them from the unique voices and out of them, one or several at once, and make a new group of some, through the API and the forms, each move an edit with its own summary that undo takes back, refused as a conflict only when a group it acts on changed, and never for a withdrawn proposal; a refused move keeps the boxes chosen; readers see the lists without boxes or similarities; over two rounds with curation between them, the second import keeps a confirmed and a rejected group, a move and a name, suggests what the engine now puts with a kept group, marks a new proposal, lists a note it cannot place and lets go of a withdrawn proposal, says so in its edit summary, changes nothing when run again, and starts again from the engine with `--force`; that curators then turn the suggestion down through the form, which the next import keeps; that it is then on the list of what curators turned down, which readers do not see, linked from the result view; that taking the decline back through the form is an edit that leaves the proposal where it is, after which an import would suggest it again, that the same form again is refused as a conflict and the API refuses a decline no longer there, and that undo turns it down again; that curators undo the decline, move it in through the API, give the note on the list to a group through the form and take it off the list through the API, each an edit with its own summary that undo takes back, refused as a conflict only when what it acts on changed, and never for a withdrawn proposal, which neither the link to the suggestions, the list of what was turned down nor the summary counts; a group id, an operation or a language code with wikitext in it, sent to the API or the form, and a proposal id with wikitext in it, in a result page that a curator saves, show in the error as the text they are, never as a link or a template; while the wiki is read-only, which a reason in `read-only.txt` in the work folder makes it (`LocalSettings.dev.php` names that file as `$wgReadOnlyFile`), the form, the API, `importClusters.php` and the consent page say so, with the reason, and save nothing; on 1.43 an export for a misspelt Wikithon id stops and writes nothing; and a result without proposals replaces one with proposals only with `--force`, and its views say that it holds none. Then it runs `exportResponses.php` and checks that the 72 synthetic responses come back, valid against the schema, with the same Wikithon, titles, texts and times as `data/synthetic/responses.jsonl`, and that the page that says no is left out and only counted. On 1.47 it checks instead that `exportResponses.php` says it needs Semantic MediaWiki and writes nothing. Then, on a proposal that `Writer` writes and a result that quotes it, it checks consent: the proposal is shown once its author says yes, and withdrawn at once when the author takes the yes back, when `Classmate` says yes on the author's page, or when the author says no; in opt-out mode it is shown without the author's yes; only a curator can record consent on `Special:BenangMerahConsent`, with a reason, in a log that readers cannot see, and a recorded withdrawal wins over the author's yes; a moved proposal is followed, with and without a redirect; and a consent mode it does not know, a category without a page or a page outside the Category namespace keeps every proposal out of the view, with an error that names the setting. On 1.43 it also checks that the export agrees in each case, and that it stops, writes nothing and exits with an error while a setting cannot be used. Then what each revision answered as it was saved: `Writer` saves a proposal without a yes and an administrator gives the response template's consent switch a default, which puts the page in the consent category, as its category links then show, yet the proposal stays withdrawn, and so it does once `Classmate` adds a yes, though rendering `Writer`'s first revision now would say yes; once `Writer` saves a yes, it is used. A proposal that a logged-out visitor writes with a temporary account, and says yes in, is withdrawn as well, while opt-out mode uses it. On 1.43 the export agrees, and leaves out a second proposal kept as a subobject of a page, counted as a subobject. `recordConsentAnswers.php` skips a page in `Writer`'s user space, saved without an answer before the setting named the User namespace, and says so; named with `--pages`, it is read after a warning, and named again, nothing is recorded. Then the guardian's record, with `$wgBenangMerahGuardianRecord` at its default: a proposal whose writer gives an age band under 18 waits for it, and the note under the result says so, while one whose writer is 18 or over is used (on 1.47, where no age band can be read, it waits too); an age band of 18 or over that `Classmate` saves on the first page spares it nothing, nor does one its writer saves later; with no age band property set, both wait, and a curator's record that the second writer is 18 or over lets that one be used; a page the curator may not read, named on `Special:BenangMerahConsent` (the setting `BenangMerahDevLocked` locks it away from all but administrators), is skipped in the words a title without a page gets; once a curator records, for both pages at once, that a parent or guardian agreed, each page with an entry of its own in the log, both are used, and a recorded withdrawal takes the first out again; a value the setting does not know keeps every proposal out, with an error that names it. On 1.43 the export agrees. Then it checks which pages are proposals: a page in `Writer`'s user space that uses the response template, in a result next to a proposal, is neither quoted, linked nor named, while the proposal is named, and the export leaves it out and only counts it; it is used once the setting names the User namespace too, by number; with a category the proposal is not in, neither page is used; and a namespace the wiki does not have, a setting that is not a list or a category without a page keeps every proposal out, with an error that names the setting. Then reviewed revisions, on a proposal that Approved Revs reviews: it reads as withdrawn until an administrator approves it through the API, is quoted once approved, is still quoted with the approved words, and never the new ones, while a change by its author waits for review, reads as withdrawn as soon as a change that waits says no, is quoted again when the changes are undone, is linked as changed since the last round once a later change is approved, and is quoted with its new words once a new result names that revision, without rebuilding Semantic MediaWiki's data. On 1.43 the export agrees each time, with the page and revision of each record, counting the proposal as not reviewed yet or opted out when it leaves it out, and as exported from an older accepted revision while a change waits. The other settings go in `consent-settings.json` in the work folder, which `LocalSettings.dev.php` reads and the smoke test removes again; so does the switch that turns temporary accounts on for logged-out visitors. Then a result that names its proposal's page and revision: the proposal is quoted, linked as changed since the last round as soon as its author edits it, quoted again once its words are the screened ones again, and after a move; it reads as withdrawn once its page is deleted, and stays withdrawn when a new page with the same words is created at its title, until a new result names that page. Then direction controls: on a proposal whose words, Indonesian version and title hold them, and a result whose question, label, keyword, note and flag detail hold the rest of the twelve, no view shows one (the result view, the curator view, the page of a group's proposals, the result page, the page that embeds it and the list of results), each text shows as stored without them, in an element of its own with `dir="auto"` or in `<bdi>`, and a curator's label and note are saved without them, as is the edit summary. Then the borderline mark: on the engine's own result each group shows the marks this CPU gave it, and on a copy with marks chosen by the test (`split`, `join` and both, the last on a priority group) the result view, the page of a group's proposals, its merge page, the merge menu, the table of groups on the result page and the embed mark exactly those groups and say what to check, in English and Indonesian, while the groups keep their order; a schema 1.0 result, without the field, shows no mark. Then the note on chance: on the engine's own result it shows exactly when the engine's check says so, and on a copy whose check says so, the result view, the result page and the embed say it once, above the groups, in English and Indonesian, curators also get its numbers in a fold and readers do not, and the groups keep their order; then each new import of a copy whose check found the proposals more alike than chance, one whose check did not run and one without the field takes the note away from every view, the embed included, once the job queue has run, with no purge. Then the note that the engine's duplicate check stopped at its limit on work: on a copy whose summary says so, a curator reads it once, above the flagged proposals, in English and Indonesian, and a reader does not; a new import of a copy without the count takes it away. Then what the engine's screening found, on a result whose flags give each screening reason, with a note, and a quote it masked: `importClusters.php` saves `read_first` in their place and says so; no revision of the result page, in the API or the raw view, names them, nor does a dump of the wiki; an edit that puts one back is refused, and an XML import drops them; a reader sees one line saying that some proposals are not quoted and no flagged proposal, reason or note, while a curator sees each reason and the note, also after a curator action, and, for a result that came in an XML import, `read_first` with a note that the reasons are not recorded; and once the result is kept from readers who are not curators (the setting `BenangMerahDevHidden` in `consent-settings.json` hides pages, as an extension such as Lockdown would), the list of results leaves it out for them and a page that embeds it links to it instead of showing its groups. Then the reading box: off by default; turned on, a proposal's page lists the close proposal in another language that may be shown, with its title (its page name on 1.47) and language, in English and Indonesian, and none that the result flags for personal data, that waits for a reviewer or that has no page; a reader who may not read the result gets no box from it; it follows a moved page, sends `Cache-Control: no-store`, drops a proposal at once when its author says no, and lists some of the engine's own neighbours on a synthetic proposal's page. Then it measures the views at scale and checks their paging and the page size limit (see [Measured at scale](#measured-at-scale)). Last, it checks that the extension raised no PHP warning or deprecation notice since `setup.sh` started; `LocalSettings.dev.php` has MediaWiki log both to `logs/error.log` in the work folder.

`smoke_round.sh` runs the one command for a grouping round, [`round/round.sh`](round/round.sh), as a wiki admin would, and checks on the wiki what each round did. On 1.43: that `exportResponses.php --question-output` writes the synthetic Wikithon's id, its question in Indonesian, Javanese and English from the Wikithon page, and the page's address, and leaves out `source`; that `--check` finds what a round needs; that a round with `OFFLINE=yes` and the question file from `data/synthetic`, written by hand, saves a new result that keeps its question and stays marked synthetic; that a dry run with the question from the wiki saves nothing; that a round does not start while another holds the lock, and takes over a lock left by a round that is gone; that a round over a result with a curator's note saves the new result with the note carried over, and `--force` starts again from the engine; that a round for a Wikithon that no page names stops at the export, and says why; that each round leaves only its log in its work folder, and no proposal's words in it; and that no round made the extension raise a PHP warning or deprecation notice. On 1.47, a round stops at the export, which needs Semantic MediaWiki, and saves nothing. `python3 mediawiki/round/test_round.py` tests the rest of `round.sh` without a wiki, with fake PHP and engine programs: its settings, the order of the steps, the lock, a stop at each step or by a signal, the log, and what reaches the engine.

`smoke_removal.sh` comes last, after the smoke test: it removes Benang Merah from the wiki as the [runbook](../docs/runbook.md#removing-everything) says, from what the smoke test left there, and checks that nothing it kept is left. `Curator` writes twice on a talk page about a result and watches it. Then it checks that the wiki holds result and talk pages, deleted results, consent log entries, watchlist entries, pages that embed a result, a curator, change tags, the three tables and the note of `update.php`; that `removeData.php` without `--remove` counts each as the database holds it, lists the pages that embed a result and changes nothing; and that `--remove` refuses to start while the consent log has entries and neither `--consent-log` nor `--keep-consent-log` is given, and changes nothing. It runs `--remove --consent-log`, checks what it says it removed and that a second run finds none of it, and then, as on a wiki whose `LocalSettings.php` no longer loads the extension (`LocalSettings.dev.php` leaves it out for scripts run with `BENANG_MERAH_DEV_REMOVED=1`), runs `sql/drop-tables.sql`, `emptyUserGroup.php` and `update.php`. Last, it reads the wiki's SQLite database itself: no table whose name starts with `benangmerah_` and no note of `update.php`, which made none of the tables again; no page, revision or deleted revision in the two namespaces, and no slot, content or text that one of them had; every other page, revision and deleted revision as it was, with its text; no consent log entry, change tag, curator, watchlist entry or recent edit of a result; no edit summary of theirs or consent reason that nothing else uses, and no row that points at a comment that is gone; and no PHP warning or deprecation notice from the extension. It copies the wiki's data folder first and puts it back when it ends, so the wiki keeps Benang Merah.

`a11y.sh` checks the accessibility of the extension's views in a headless Chromium, with the axe-core and Playwright that the [site check](../site/README.md#check-it) uses. It adds a Wikithon of its own, which the smoke test does not expect, so run it on a wiki that `setup.sh` has just built, and build the wiki again before the smoke test:

```sh
(cd tools/site-check && npm ci)   # once, for axe-core and Playwright
bash mediawiki/dev/setup.sh && bash mediawiki/dev/a11y.sh
```

Set `CHROMIUM_PATH` to use a Chromium headless shell that Playwright did not install. `a11y.sh` starts PHP's web server on a free port, has `Writer` write 13 synthetic proposals in Indonesian, Javanese and English, and imports a synthetic result made for the check, [`dev/a11y.clusters.json`](dev/a11y.clusters.json): a confirmed priority group with labels in two languages, keywords in two, a note and a long address, a group merged into it, a borderline group, a rejected group, unique voices with their closest groups, members with their similarities and one a curator moved, proposals new since the last import, suggestions for a group, decisions an import could not carry over, three flagged proposals, one of them held back from quotes for a link, whose reason only the curator's view shows, and the note that its proposals look no more alike than chance, with its numbers for curators. Then [`tools/site-check/wiki.mjs`](../tools/site-check/wiki.mjs) opens eleven views in Vector 2022 and in MinervaNeue, 320 and 1280 px wide: the list of results, the result view as a reader and as a curator just after an action, the page of a group's proposals as a reader and as a curator, the page of the unique voices as a curator, the merge page, the consent page, the result page, a page that embeds it, and a proposal's page with the reading box turned on. In each, first as loaded and then with every fold open, a run fails on a violation of WCAG 2.0, 2.1 or 2.2 at level A or AA that axe-core finds, on text with less contrast than level AA asks for, on anything wider than the window, and on a request to another site, which it blocks, so the check never reaches the network. It looks at what the extension shows: the title, subtitle and content of its special pages and result pages, and its own box on the pages around which the wiki writes the rest; the skins' menus, header and footer are left to the skins. Last, it checks that the extension raised no PHP warning or deprecation notice.

`a11y.sh` runs PHP's web server with opcache's JIT off. opcache counts that server as a web server, so it runs the JIT wherever php.ini turns it on, as setup-php does for PHP 8 in CI, and on PHP 8.1 code that the JIT compiled crashed the server partway through the check ([#162](https://github.com/raulilma/benang-merah/issues/162)). Should the server stop all the same, `a11y.sh` starts it again and says how it stopped, with its exit status or signal. A view that then gets no answer, its connection refused or reset, is loaded again up to three times, after 1, 2 and 4 s, each time on a line marked `wait`, and the curator logs in again before the next view that needs it, since the new server has none of the old one's sessions. What was measured in a load that got no answer does not count, and a run that fails a check is never tried again.

`screenshots.sh` takes the pictures in `docs/img`, or in the folder it is given, with Playwright and a headless Chromium in a throwaway profile: the Chromium headless shell that the site check's Playwright installs, or the one `CHROMIUM_PATH` names. Run it on a wiki that `setup.sh` has built. It logs in as `Curator` and marks the example's group as a priority, so that the list shows a curator's decision, moves Vector's Tools and Appearance menus into the header, so that the views show at full width, and at the end gives the wiki back the database it had before, so that `a11y.sh` or `smoke.sh` can run next. Each picture is reduced to 256 colours. CI takes them in the accessibility job on MediaWiki 1.43, right before `a11y.sh`, and keeps them with the run as the artifact `mediawiki-screenshots`, together with the engine's result for the synthetic Wikithon that they show and `machine.txt`, which names the commit and the CPU; `gh run download <run id> -n mediawiki-screenshots` fetches them.

The extension's own checks run from its folder, on PHP 8.1 or newer like the extension:

```sh
cd mediawiki/BenangMerah
composer install
composer test   # php -l, MediaWiki code style, file modes, unit tests
```

`composer install` takes the development tools, and everything they need, from `composer.lock`, which is resolved for PHP 8.1 (`config.platform.php` in `composer.json`), so every PHP from 8.1 on gets the same versions.

The CI workflow [`mediawiki.yml`](../.github/workflows/mediawiki.yml) runs `php -l` on every PHP file, and the code style and unit tests on PHP 8.1 with `justinrainbow/json-schema` 5.3.4, as MediaWiki 1.43 ships it, and on PHP 8.3 with 6.14.0, as 1.47 ships it: each run asks for its version with `composer require --no-update` and installs it with `composer update justinrainbow/json-schema --with-all-dependencies`, which leaves every other tool as the lock file has it. It builds the full development wiki and runs the smoke test, `smoke_round.sh` and `smoke_removal.sh` on MediaWiki 1.43 with PHP 8.1, and on MediaWiki 1.47 with PHP 8.3, and builds another on each for `a11y.sh`. It lints and formats the development wiki's Python scripts as the engine's are, with the engine's ruff and settings. It also runs ShellCheck on `round.sh` and its tests under dash, the `/bin/sh` of Debian and Ubuntu, and under bash, and checks that the example systemd units load.

### Reviewed revisions with FlaggedRevs

The development wiki runs Approved Revs but not FlaggedRevs, which is not on Packagist and reviews the main namespace, files and templates unless told otherwise. Benang Merah asks FlaggedRevs the same two things it asks Approved Revs, whether it reviews a page and which revision a reviewer accepted, and the rule it applies to the answers has unit tests. To check FlaggedRevs by hand on the 1.43 development wiki:

1. Put FlaggedRevs for that release (its `REL1_43` branch) in `extensions/FlaggedRevs` of the wiki, add these lines at the end of its `LocalSettings.php`, and run `php maintenance/run.php update --quick`:

   ```php
   wfLoadExtension( 'FlaggedRevs' );
   $wgFlaggedRevsNamespaces = [ NS_WIKITHONRESPONSE ];
   ```

2. Open `Special:BenangMerah/Wikithon:Contoh_Kesehatan_Mental_di_Sekolah`: its quoted proposal reads as withdrawn, because no reviewer has accepted it yet, and `exportResponses.php --wikithon Wikithon:Contoh_Kesehatan_Mental_di_Sekolah --verbose` leaves the example's proposals out as not reviewed yet.
3. As `Admin`, accept `WikithonResponse:Contoh_ruang_curhat` with the review form at the bottom of the page. It is quoted again and exported.
4. As `Writer`, edit it. It is still quoted with the words `Admin` accepted, not the new ones, and the export counts it as exported from an older accepted revision, until `Admin` accepts the change, which brings the new words at once. An edit that says no takes it out at once.

Remove the two lines and the folder again afterwards.

### Measured at scale

The smoke test measures `Special:BenangMerah` and the result page on synthetic Wikithons of 72, 1,000 and 3,000 proposals. `make_scale.py` writes 3,000 proposal pages, each with the words of one of the synthetic responses, and results in the shape of the engine's result for the synthetic Wikithon before the threshold rule of [#24](https://github.com/raulilma/benang-merah/issues/24): per 72 proposals, 19 groups, 20 unique voices and 9 flags. Each view is timed three times on a PHP web server that stops a request after 120 seconds, and the median is kept; the table goes to the summary of each CI run. With the same pages the test checks the paging and the page size limit: that the groups, the unique voices and the flagged proposals of a result, the table of groups on its result page, the proposals of a group of 694 and a list of 56 results come a page at a time and say what they show, and that `importClusters.php` and a curator action refuse a result of 8,000 proposals (2.2 MB) and save nothing.

On GitHub's x86 runners, before ([run](https://github.com/raulilma/benang-merah/actions/runs/48826812624)) and after ([run](https://github.com/raulilma/benang-merah/actions/runs/48831124612)) the views showed long lists a page at a time and merging moved to a page of its own ([#88](https://github.com/raulilma/benang-merah/pull/88)):

| MediaWiki | Proposals | Reader view, before | Reader view, after | Curator view, before | Curator view, after | Merge page |
|---|---:|---|---|---|---|---|
| 1.43, Semantic MediaWiki | 72 | 94 kB in 0.13 s | 94 kB in 0.09 s | 205 kB in 0.16 s | 170 kB in 0.09 s | 33 kB in 0.03 s |
| 1.43, Semantic MediaWiki | 1,000 | 947 kB in 0.99 s | 239 kB in 0.15 s | 6.5 MB in 9.71 s | 426 kB in 0.16 s | 49 kB in 0.05 s |
| 1.43, Semantic MediaWiki | 3,000 | 2.8 MB in 3.46 s | 325 kB in 0.18 s | failed (HTTP 500) after 120 s | 512 kB in 0.18 s | 83 kB in 0.08 s |
| 1.47, no Semantic MediaWiki | 72 | 86 kB in 0.08 s | 86 kB in 0.08 s | 191 kB in 0.12 s | 156 kB in 0.06 s | 33 kB in 0.03 s |
| 1.47, no Semantic MediaWiki | 1,000 | 773 kB in 0.34 s | 210 kB in 0.06 s | 6.4 MB in 12 s | 392 kB in 0.08 s | 49 kB in 0.04 s |
| 1.47, no Semantic MediaWiki | 3,000 | 2.3 MB in 1.45 s | 296 kB in 0.09 s | failed (HTTP 500) after 120 s | 478 kB in 0.10 s | 83 kB in 0.07 s |

A curator action took 0.10 to 0.25 s after, at every size, and the list of results about 30 kB in 0.03 s. Before, a result of 8,000 proposals was saved anyway; now it is refused. The views still grew a little with the size of a Wikithon then, because the flagged proposals on `Special:BenangMerah` and the table of groups on the result page were listed in full: 375 and 790 rows for 3,000 proposals. Since [#137](https://github.com/raulilma/benang-merah/pull/137) they come a page at a time too. Before ([run](https://github.com/raulilma/benang-merah/actions/runs/48865254727)) and after ([run](https://github.com/raulilma/benang-merah/actions/runs/48865886310)) that change, on the same runners:

| MediaWiki | Proposals | Reader view, before | Reader view, after | Result page, before | Result page, after |
|---|---:|---|---|---|---|
| 1.43, Semantic MediaWiki | 1,000 | 250 kB in 0.24 s | 224 kB in 0.10 s | 105 kB in 0.05 s | 44 kB in 0.03 s |
| 1.43, Semantic MediaWiki | 3,000 | 341 kB in 0.27 s | 223 kB in 0.11 s | 259 kB in 0.07 s | 44 kB in 0.03 s |
| 1.47, no Semantic MediaWiki | 1,000 | 218 kB in 0.12 s | 192 kB in 0.06 s | 112 kB in 0.05 s | 50 kB in 0.03 s |
| 1.47, no Semantic MediaWiki | 3,000 | 310 kB in 0.16 s | 192 kB in 0.06 s | 266 kB in 0.08 s | 50 kB in 0.03 s |

The curator view no longer grows either: 411 kB at 1,000 and at 3,000 proposals on 1.43 (437 and 529 kB before), and 374 kB on 1.47 (400 and 492 kB before). At 72 proposals every list fits on one page, and the views are as large as before. The before column was measured on the main branch of that day, so it differs a little from the after column of #88.

Since [#207](https://github.com/raulilma/benang-merah/pull/207) every count leaves out the proposals the reader may not see, so each view decides for every proposal of the result whether it may be shown, and the result page is made again at each view instead of coming from MediaWiki's parser cache. The views are as large as before, but a view of a large Wikithon takes longer again. Before ([run](https://github.com/raulilma/benang-merah/actions/runs/48932860519)) and after ([run](https://github.com/raulilma/benang-merah/actions/runs/48934342795)) that change, on the same runners:

| MediaWiki | Proposals | Reader view | Curator view | Merge page | Result page | Curator action |
|---|---:|---|---|---|---|---|
| 1.43, Semantic MediaWiki | 72 | 0.12 s, now 0.14 s | 0.12 s, now 0.12 s | 0.03 s, now 0.04 s | 0.03 s, now 0.04 s | 0.11 s, now 0.24 s |
| 1.43, Semantic MediaWiki | 1,000 | 0.23 s, now 0.26 s | 0.25 s, now 0.27 s | 0.05 s, now 0.13 s | 0.04 s, now 0.10 s | 0.11 s, now 0.24 s |
| 1.43, Semantic MediaWiki | 3,000 | 0.23 s, now 0.40 s | 0.25 s, now 0.40 s | 0.09 s, now 0.30 s | 0.04 s, now 0.22 s | 0.25 s, now 0.66 s |
| 1.47, no Semantic MediaWiki | 72 | 0.09 s, now 0.09 s | 0.07 s, now 0.07 s | 0.04 s, now 0.04 s | 0.03 s, now 0.04 s | 0.13 s, now 0.14 s |
| 1.47, no Semantic MediaWiki | 1,000 | 0.08 s, now 0.13 s | 0.10 s, now 0.15 s | 0.06 s, now 0.12 s | 0.03 s, now 0.09 s | 0.14 s, now 0.25 s |
| 1.47, no Semantic MediaWiki | 3,000 | 0.08 s, now 0.26 s | 0.10 s, now 0.27 s | 0.13 s, now 0.30 s | 0.04 s, now 0.21 s | 0.32 s, now 0.67 s |

The list of results, with these three results and those of the smoke test, took 0.29 s on 1.43 and 0.26 s on 1.47, against 0.04 and 0.03 s before: it looks up every proposal of every result it lists. An import of 3,000 proposals took 1.10 and 1.13 s, against 0.61 and 0.71 s, and a curator action takes longer too, because saving a result page makes its view, with the counts, once. The page of a group's proposals, which the test does not time, looks up every proposal of the result as well, for the sizes in its menu of groups, and a page that embeds a result looks up the proposals of its priority groups. Making this cheaper is [#209](https://github.com/raulilma/benang-merah/issues/209).

## Known limits

- The engine's result in the development wiki depends a little on the CPU it is made on. For the synthetic Wikithon an Apple M3 Pro and GitHub's x86 runners all choose the floor, 0.28, but a few pairs near it form differently: `Sintetis_029` and `Sintetis_057` pair on the Mac only, and `Sintetis_054` and `Sintetis_055` on x86 only, each marked borderline where it forms, and `Sintetis_038` joins `Sintetis_037` on the Mac and the EPYC 7763 but `Sintetis_063` on the AVX-512 VNNI runners, unmarked ([how often this happens](../engine/README.md#results-on-other-cpus)). The views show the borderline mark (see [Review the groups](#4-review-the-groups)), and `e5-small-fp32` gives the same groups on every CPU measured ([the same groups on any CPU](../engine/README.md#the-same-groups-on-any-cpu)). The numbers above, apart from the [measurements at scale](#measured-at-scale), come from an Apple M3 Pro, and the screenshots from a GitHub runner (see [Screenshots](#screenshots)).
- `exportResponses.php` reads at most `$smwgQMaxLimit` responses (10000 by default) in one run and says so when there are more.
- On MediaWiki 1.47, `exportResponses.php` waits for Semantic MediaWiki to support that release (see [Tested versions](#tested-versions)), and `Special:BenangMerah` links to proposals instead of quoting them; everything else runs.
- A redirect made by hand, rather than by moving the page, is not followed: a quoted proposal whose title became such a redirect counts as withdrawn.
- The author of a proposal is the account that created its page. If someone else started the page for a young writer, such as a teacher typing it in, a curator has to record consent on `Special:BenangMerahConsent`. Pages brought in with an XML import count the user named in the import as their author, so an import should bring in only proposals whose consent was given. An import may leave older revisions without an answer, such as those it adds before a page's latest one; right after it, run `recordConsentAnswers.php --pages FILE` with the imported titles, which reads them with the templates as they are then, after a warning that says so.
- To check who saved a yes, Benang Merah reads at most 50 older revisions of the page. When more than 50 edits by others came after the author's yes, the yes does not count until the author takes it back and gives it again, or a curator records consent.
- The answer of a revision is recorded right after it is saved, with its page's other links. For a moment after a save, until that is done, the revision has no answer, and the proposal reads as without consent. A revision saved since the wiki ran `update.php` that has no answer for another reason, such as an update that failed, stays without one, and `recordConsentAnswers.php` skips it, since the templates may have changed since it was saved; its yes is not confirmed and its age band counts as none, which fails safe. Where the templates are known not to have changed since, name it with `--revisions ID` to record it from the templates as they are then.
- Revisions saved before the wiki ran `update.php` for this version are read with the templates as they are now, as before, until `recordConsentAnswers.php` has recorded them.
- Anyone who can edit a proposal can take its yes off or add the no, which keeps it out. This fails safe, and the page history shows who did it; the author or a curator can put it right.
- Hiding an entry in the consent log does not undo it. A curator records the opposite instead.
- Where a wiki reads age bands from its pages, the band is what the writer gave in the form, and nothing checks it: a writer under 18 who gives an adult's age band in every revision is used without a guardian's record. Where that matters more than the extra work, leave `$wgBenangMerahAgeBandProperty` unset, as by default, and have a curator record each writer's age from the host's own registration. Without Semantic MediaWiki, as on MediaWiki 1.47 for now, no age band can be read, so the default asks a curator's record of every proposal.
- A guardian's record, like any consent record, belongs to the page, not to one revision: it still counts after the writer edits the proposal. An age band works the other way: once any revision of a page gave a band under 18, or none, no later band spares it the record, not even its author's.
- A wiki that made `benangmerah_answer` before Benang Merah recorded age bands has revisions with no age band recorded. Until `recordConsentAnswers.php` has filled them in, their pages need a curator's record, where `$wgBenangMerahAgeBandProperty` names a property.
- A view parses the revision of each proposal it quotes, and the export the revision of each proposal it writes, through MediaWiki's parser cache; for a proposal with an edit that waits for review, a view also reads the categories of both revisions, and for one that changed since the last round, it compares the text of the two revisions. A cold parser cache makes the first view after a round, and an export, slower; neither was measured at scale.
- Any edit after a round, a typo fix included, stops the quote until the next round, which the nightly round keeps short.
- The export finds proposals through Semantic MediaWiki's data for each page, which can be of another revision than the one it reads. While an edit that waits for review moves a proposal to another Wikithon, the export of the Wikithon its accepted revision answers can miss it, and the export of the new one leaves it out as not reviewed yet. A page whose data in Semantic MediaWiki is behind its latest revision is exported only once that data names the Wikithon the revision answers; the export warns about such a page.
- A result made before results named pages and revisions finds its proposals by title, as above, and takes the last revision each page had before the result was made for the one the engine screened. That is not always so: on a reviewed page with an edit waiting at the time, the accepted revision was screened, and such a proposal is linked until the next round.
- Word by word glosses from a dictionary are not shown on the wiki, because it keeps no copy of them and has no dictionary to make them again. The engine's report and the demo site show them.
- A result page saved by an earlier version still holds the words in its history until an administrator hides them (see [Results saved by earlier versions](#results-saved-by-earlier-versions)).
- The interface is in English and Indonesian.
