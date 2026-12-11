# BenangMerah, the MediaWiki extension

This folder holds the wiki side of Benang Merah: a MediaWiki extension that takes the policy proposals written for a Wikithon out of a Semantic MediaWiki wiki, stores the grouping result that the engine makes from them, lets curators review the groups on the wiki, and shows the groups that matter most on any page.

1. `exportResponses.php` writes the proposals for a Wikithon to `responses.jsonl`. Each response page on the wiki holds one proposal and becomes one line.
2. The engine groups them into `clusters.json`.
3. `importClusters.php` saves that result as the page `BenangMerah:<Wikithon id>`.
4. Curators review the groups on `Special:BenangMerah`.
5. `{{#benangmerah:<Wikithon id>}}` shows the priority groups on any page.

Every curator decision is an ordinary edit to a page, with an edit summary, a change tag and a place in the page history. Nothing is decided by the machine alone, and nothing is deleted.

- [Requirements](#requirements)
- [Install](#install)
- [Configuration](#configuration)
- [Rights](#rights)
- [Using it](#using-it)
- [Curation history](#curation-history)
- [API](#api)
- [Privacy](#privacy)
- [Mapping onto a Semantic MediaWiki and Page Forms wiki](#mapping-onto-a-semantic-mediawiki-and-page-forms-wiki)
- [What is checked on save](#what-is-checked-on-save)
- [Development wiki and tests](#development-wiki-and-tests)
- [Known limits](#known-limits)

![Special:BenangMerah listing the example result and the engine's result for the synthetic Wikithon, in English](../docs/img/mediawiki-list-en.png)

## Requirements

- MediaWiki 1.43 LTS or newer, and PHP 8.1 or newer (8.3 or newer on MediaWiki 1.47, which needs it). Both long-term support releases are tested: 1.43, which has security support until December 2027, and 1.47, released on 30 November 2026 (see the [version lifecycle](https://www.mediawiki.org/wiki/Version_lifecycle), checked on 4 December 2026).
- [Semantic MediaWiki](https://www.semantic-mediawiki.org/) for `exportResponses.php` only. It is tested with Semantic MediaWiki 7.4.1 on MediaWiki 1.43 and uses class names that versions 5 and 6 also have.
- [Page Forms](https://www.mediawiki.org/wiki/Extension:Page_Forms) is not needed by the extension; the development wiki uses it, as Wikithon wikis do, to write proposals.

No other extension, library or external service is needed. JSON Schema checks use `justinrainbow/json-schema`, which MediaWiki core already ships.

### Tested versions

CI builds the [development wiki](#development-wiki-and-tests) on each long-term support release, on the oldest PHP that release supports, and runs the smoke test on it. It also runs the extension's lint and unit tests on that PHP, against the JSON Schema library that release ships. The development Mac (an Apple M3 Pro) ran both wikis and smoke tests on PHP 8.3.19.

| MediaWiki | PHP in CI | Semantic MediaWiki | Page Forms | `justinrainbow/json-schema` | What works |
|---|---|---|---|---|---|
| 1.43.13 | 8.1 | 7.4.1 | 6.0.11 | 5.3.4 | Everything |
| 1.47.0 | 8.3 | Not installed | 6.0.11 | 6.14.0 | Everything but `exportResponses.php` |

On MediaWiki 1.47, `setup.sh` and the smoke test do the same as on 1.43, apart from the export: importing results with `importClusters.php`, the result pages, `Special:BenangMerah` and its curator actions, merges and their undo, the API, opt-out, and `{{#benangmerah:}}`, which 1.47 renders with Parsoid, its default parser since that release. On both releases the smoke test found no PHP warning or deprecation notice from the extension.

`exportResponses.php` does not run on 1.47, because it reads the response pages through Semantic MediaWiki, which does not support MediaWiki 1.47 yet: version 7.4 is tested with MediaWiki 1.43.4 to 1.46 (its [compatibility table](https://github.com/SemanticMediaWiki/SemanticMediaWiki/blob/master/docs/COMPATIBILITY.md)), and support for Parsoid, which 1.47 uses by default, is still open as [SemanticMediaWiki issue 7205](https://github.com/SemanticMediaWiki/SemanticMediaWiki/issues/7205) (checked on 4 December 2026). The development wiki does not force Semantic MediaWiki onto 1.47 but goes without it there, and the smoke test checks instead that `exportResponses.php` stops with a message that it needs Semantic MediaWiki and writes nothing. A Wikithon wiki that uses Semantic MediaWiki stays on 1.43 until Semantic MediaWiki supports 1.47, and the extension runs there in full.

## Install

1. Put this folder's `BenangMerah` directory in the wiki's `extensions/` directory.
2. Add to `LocalSettings.php`:

   ```php
   wfLoadExtension( 'BenangMerah' );
   ```

3. Give curators the right (see [Rights](#rights)), and read [Privacy](#privacy) before the first export.

The extension has no database tables, so `update.php` is not needed for it.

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

A wiki's own setting is merged into the defaults, so it only names what differs. `null` drops a field. For example, a wiki whose proposals are in Javanese rather than Balinese, and whose date is a property of its own:

```php
$wgBenangMerahFieldMap = [
	'created' => 'Response date',
	'title' => [ 'jv' => 'Response title jv', 'ban' => null ],
	'text' => [ 'jv' => 'Response text jv', 'ban' => null ],
];
```

Language codes must be two or three lowercase letters, as in the responses format. `exportResponses.php` stops with a clear message when the map is not usable.

`Creation date` is Semantic MediaWiki's own record of when a page was created. It is only kept when the wiki asks for it:

```php
$smwgPageSpecialProperties = [ '_MDAT', '_CDAT' ];
```

### `$wgBenangMerahOptOutCategory`

The name of the category, without the `Category:` prefix, that a response page joins when its author opts out. Default: `Benang Merah opt-out`. See [Privacy](#privacy).

## Rights

| Right | Who has it | What it allows |
|---|---|---|
| `benangmerah-curate` | `sysop`, and the new group `benangmerah-curator` | Every curator action, and any edit to pages in the BenangMerah namespace |

Curators are added on `Special:UserRights` like any other group. The right also comes with the `editpage` grant, so a bot password or OAuth consumer of a curator can use the [API](#api).

## Using it

### 1. Export the responses

```sh
php maintenance/run.php BenangMerah:exportResponses \
	--wikithon Wikithon:Sampah_Upacara --output responses.jsonl
```

Pages are found with the Semantic MediaWiki query `[[Response wikithon::Wikithon:Sampah_Upacara]]` (without `--wikithon`, every page that has the property). Each page becomes one line of [`responses.jsonl`](../docs/data-format.md), checked against [`schema/responses.schema.json`](../schema/responses.schema.json) before it is written:

- `id` is the page title, such as `WikithonResponse:Sampah_01`;
- `title` and `text` hold one entry per language that has words, so an empty response comes out as `"text": {}` and is flagged by the engine, not lost;
- `created` is in UTC; a date without a time reads as midnight UTC;
- `url` is the page's address on the wiki;
- `meta` appears only for keys a wiki maps.

The records go to standard output or to `--output`; counts and warnings go to standard error, so the two never mix. A file written with `--output` appears whole or not at all, and only its owner can read it.

The report says how many responses were exported, how many were skipped because they opted out, and how many records have each field. A field with a count of 0 usually means a property name in the field map does not match the wiki.

### 2. Group them

Run the [engine](../engine/README.md) on `responses.jsonl`. It writes `clusters.json`:

```sh
cd engine
uv run benang-merah group responses.jsonl --wikithon wikithon.json -o clusters.json
```

`wikithon.json` holds the question, written like the `wikithon` object of the [clusters format](../docs/data-format.md); the engine's README describes it and the other options, such as a community word list for reading aids.

### 3. Import the result

```sh
php maintenance/run.php BenangMerah:importClusters clusters.json
```

The file is checked first (see [What is checked on save](#what-is-checked-on-save)); a file that fails is not saved, and the reasons are printed. The result goes to `BenangMerah:<Wikithon id>`, with an edit summary that gives its counts and the engine version, and the tag `benangmerah-import`.

| Option | Effect |
|---|---|
| `--dry-run` | Check the file and say whether the page would be created or updated, without saving |
| `--user` | Save as this user (default: the `Maintenance script` user) |
| `--summary` | Use this edit summary |
| `--force` | Replace a result that curators have already worked on. Their decisions stay in the page history |

Importing the same file twice changes nothing.

### 4. Review the groups

`Special:BenangMerah` lists every Wikithon with a result: its counts, its priority groups and its last change. `Special:BenangMerah/<Wikithon id>` shows one result:

- the question in each language it was asked in;
- the counts and the languages the proposals were written in;
- each group with its label, keywords, size, languages, status, curator note, and a few proposals that show it well, **in the contributors' own words first**, in their language, with a reading aid after it that is labelled as the author's own version or as word by word glosses from a dictionary;
- the unique voices, quoted like the groups' proposals;
- the flagged proposals and why they were flagged.

A quote stops after about 1,000 characters. Where the engine hid words that look like personal data or a link, or that are on the community's needs_care list, the quote shows `[…]` and a note says so. The proposal's own page, linked under each quote, keeps every word.

![The engine's result for the synthetic Wikithon on Special:BenangMerah, up to its third group, in Indonesian](../docs/img/mediawiki-result-id.png)

Curators also see, under each group:

| Action | What it does |
|---|---|
| Confirm, Reject | Sets the status. A rejected group stays visible, marked as rejected |
| Mark as priority, Remove priority | Priority groups are what `{{#benangmerah:}}` shows |
| Label | A label per language; the engine's suggestion becomes the curator's label. The engine suggests none for a group of two, which shows as "Group g12" until a curator names it |
| Note | Context for other curators and readers |
| Merge | Moves a group's proposals into another group. The merged group keeps its own members and can be split off again with Undo merge |

![The curator controls of one group, merge included, in English](../docs/img/mediawiki-curate-en.png)

Each form carries the curator's edit token and the revision it was made from. If someone else changed the result in between, nothing is saved and the curator is asked to look again.

### 5. Show the priorities

On any page:

```
{{#benangmerah:Wikithon:Sampah_Upacara}}
```

shows the priority groups of that result: label, size, languages and note, with a link to the full result. Until the Wikithon has a result, it shows a short note saying so. The result page counts as a template of the page that embeds it, so a curator decision or a new import refreshes the embedding pages through the job queue, as an edited template does. The function is counted as an expensive parser function.

### Screenshots

Taken from the MediaWiki 1.43 development wiki with `dev/screenshots.sh`. They show the synthetic Wikithon as the engine groups it on an Apple M3 Pro: 72 proposals, 50 of them in 19 groups, 20 unique voices and 9 flagged. Another CPU can group a few proposals near the threshold differently, so a development wiki built elsewhere may show other numbers.

| View | English | Indonesian |
|---|---|---|
| The list on `Special:BenangMerah`, with the example and the synthetic result | [mediawiki-list-en.png](../docs/img/mediawiki-list-en.png) | [mediawiki-list-id.png](../docs/img/mediawiki-list-id.png) |
| The synthetic result as readers see it, from the top to the end of its third group | [mediawiki-result-en.png](../docs/img/mediawiki-result-en.png) | [mediawiki-result-id.png](../docs/img/mediawiki-result-id.png) |
| Its largest group with the curator controls open, merge included | [mediawiki-curate-en.png](../docs/img/mediawiki-curate-en.png) | [mediawiki-curate-id.png](../docs/img/mediawiki-curate-id.png) |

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
| `op` | `confirm`, `reject`, `setpriority`, `clearpriority`, `rename`, `note`, `merge` or `unmerge` |
| `group` | Group id, such as `g3` |
| `lang`, `label` | For `rename`: one language's label. Other languages keep theirs |
| `note` | For `note`. Empty removes the note |
| `into` | For `merge`: the group to merge into |
| `baserevid` | The revision the decision is based on. If the page changed since, the call fails with `benangmerah-error-conflict` |

```
api.php?action=benangmerah&wikithon=Wikithon:Sampah_Upacara&op=merge&group=g3&into=g1&token=…
```

The answer gives the old and new revision ids and the edit summary, or `nochange` when the result already said so. Errors carry codes such as `benangmerah-error-permission` and `benangmerah-error-merged`.

## Privacy

Benang Merah handles the words of young people, so the defaults keep as little as they can:

- **No personal context leaves the wiki by default.** `meta` in `$wgBenangMerahFieldMap` is empty, so age bands, schools or user names are not exported unless a wiki maps them on purpose. Even then, the engine never copies `meta` into a result.
- **Contributors can opt out.** A response page in the opt-out category (`$wgBenangMerahOptOutCategory`, default `Category:Benang Merah opt-out`) is:
  - skipped by `exportResponses.php` before any of its data is read. The report gives only the number skipped; the titles are listed only with `--verbose`, for the person running the export;
  - not quoted on `Special:BenangMerah`, even in a result made before the author opted out: the quote is replaced by a short note, and the response is no longer linked. This is checked on every view, so it takes effect at once.

  A Page Forms wiki can offer opting out as a checkbox that adds the category; the development wiki's [form](dev/pages/Form-WikithonResponse.wikitext) and [template](dev/pages/Template-WikithonResponse.wikitext) show one way. The proposal itself stays on the wiki, as its author wrote it.
- **Some words are not quoted before a person has read them.** The engine hides what looks like a phone number, an email address, an ID number, a home address or a link, and words from the community's needs_care list, in every quote of a result, and flags the proposal so a curator reads it on its page. These flags do not judge or score anyone, and the proposal's page is not changed.
- **Quotes appear only where they can be withdrawn at once.** The result page and `{{#benangmerah:}}` are cached by MediaWiki, so they show counts, labels and notes but no quotes; quotes appear only on `Special:BenangMerah`, which applies opt-outs on every view.
- **Exports stay private.** A file written with `--output` can be read by its owner only.
- **Nothing leaves the server.** No external fonts, scripts, images, trackers or third-party services; the styles are Codex design tokens from MediaWiki itself.
- **Test data is synthetic.** The development wiki holds only the synthetic Wikithon from [`data/synthetic`](../data/synthetic) and the examples from [`docs/examples`](../docs/examples), and every response page says so.

## Mapping onto a Semantic MediaWiki and Page Forms wiki

The extension reads Semantic MediaWiki properties, so it works with whatever template and form a wiki already has. What it needs:

1. **One page per response**, with a property that links it to its Wikithon (`Response wikithon` by default). A Page type property is best: the export then writes the Wikithon as a page title, which is what `importClusters.php` uses to name the result page.
2. **One property per language and field**, such as `Response text id` and `Response title jv`, of type Text. Map them in `$wgBenangMerahFieldMap`.
3. **Semantic annotations in the response namespace.** If responses live in their own namespace, add it to `$smwgNamespacesWithSemanticLinks`, then run `php maintenance/run.php SemanticMediaWiki:rebuildData`.
4. **A date**, if the engine should know when responses were written: `Creation date` with `$smwgPageSpecialProperties[] = '_CDAT'`, or a Date property of the wiki's own.
5. **An opt-out**, such as a checkbox in the form that adds the opt-out category.

The development wiki is a complete example. Its template stores the fields with `#set`:

```
{{#set:Response wikithon={{{wikithon|}}}
|Response title id={{{title_id|}}}
|Response text id={{{text_id|}}}
|Response text jv={{{text_jv|}}}
…
}}
[[Category:WikithonResponse]]{{#switch:{{lc:{{{opt_out|}}}}}|yes|ya|true|on|1=[[Category:Benang Merah opt-out]]}}
```

and its namespaces, properties and settings are in [`dev/LocalSettings.dev.php`](dev/LocalSettings.dev.php) and [`dev/make_seed.py`](dev/make_seed.py).

## What is checked on save

Every save of a result page, whatever its source, is checked by the content handler, and a page that fails is not saved:

- **The schema.** The page must fit [`schema/clusters.schema.json`](../schema/clusters.schema.json). The check uses the JSON Schema library that MediaWiki core ships, `justinrainbow/json-schema` (5.3.4 in MediaWiki 1.43, 6.14.0 in 1.47), in its default mode, which follows draft 4. The schema is written in draft 2020-12, which neither version knows, so it is translated on load: `const` becomes a one-value `enum`, and `propertyNames` with `additionalProperties` becomes `patternProperties`. Both translations accept exactly the same documents; any keyword without an exact translation stops the check instead of being skipped. The extension keeps its own copy of the schema files, and CI fails if they drift from `schema/`.
- **The accounting rule** of the [data format](../docs/data-format.md#accounting): every response is in one group, among the unique voices, or flagged empty, exactly once, and the summary counts match.
- **Merges**: a merged group names the group it is merged into, that group exists and is not itself merged. Merging never chains: groups already merged into the one being merged move along with it.
- **The page title**: the result's `wikithon.id` must match the page it is saved on.

## Development wiki and tests

```sh
bash mediawiki/dev/setup.sh      # build the wiki in mediawiki/dev/.work
bash mediawiki/dev/smoke.sh      # check it end to end
php -S 127.0.0.1:8080 -t mediawiki/dev/.work/mediawiki   # browse it
```

These build MediaWiki 1.43. To build and check MediaWiki 1.47 instead, in `mediawiki/dev/.work-1.47` next to the 1.43 wiki, set `BENANG_MERAH_MEDIAWIKI=1.47` for each script, on PHP 8.3 or newer:

```sh
BENANG_MERAH_MEDIAWIKI=1.47 bash mediawiki/dev/setup.sh
BENANG_MERAH_MEDIAWIKI=1.47 bash mediawiki/dev/smoke.sh
php -S 127.0.0.1:8080 -t mediawiki/dev/.work-1.47/mediawiki
```

[`dev/versions.sh`](dev/versions.sh) holds the versions and checksums for each release. The 1.47 wiki has no Semantic MediaWiki (see [Tested versions](#tested-versions)), so its seed leaves out the property pages, and the template and pages that use Semantic MediaWiki call it only where `Special:Ask` exists.

`setup.sh` downloads MediaWiki 1.43.13 (or 1.47.0) and checks its SHA-256, installs Semantic MediaWiki 7.4.1 (on 1.43 only) and Page Forms 6.0.11 with Composer, installs the wiki on SQLite, links this extension in, creates an `Admin` and a `Curator` account (random passwords in `credentials.env` in the work folder), imports the properties (on 1.43 only), template, form, both Wikithons and their 76 response pages (72 from `data/synthetic`, 3 from `docs/examples`, and 1 synthetic page that opts out), rebuilds the Semantic MediaWiki data (on 1.43) and imports two results: `docs/examples/clusters.json`, and the synthetic Wikithon as the [engine](../engine/README.md) groups it with its default model and settings (`uv run --directory engine benang-merah group ...`, kept as `synthetic.clusters.json` in the work folder). The engine's first run downloads that model (135 MB) into its cache folder, `$BENANG_MERAH_CACHE` when set. Groups that sit near the threshold can come out differently on another CPU (see the engine's README), so the number of groups in the development wiki depends on the machine. Everything else stays in the work folder, `mediawiki/dev/.work` or `mediawiki/dev/.work-1.47`, which git ignores; run it again to pick up changes, or delete the folder to start over.

`smoke.sh` starts PHP's web server on a free port and checks, over HTTP: that the wiki runs the extension, with Semantic MediaWiki on 1.43 and without it on 1.47; the list and result views in English and Indonesian, and the styles they load; that the wide tables, the list of results and the table of groups, sit in a box that scrolls on a narrow screen, with `role="region"`, a tab stop and a name, and that this check fails when the box loses any of them; that the result page itself shows its groups and quotes nobody; curator actions with login and CSRF token, through the form and through the API, each making a new revision with the right summary, user and tag; that a stale base revision is refused and an undo works; that a reader without the right is refused; that the issue page follows a priority decision once the job queue has run; that opting a response out hides its words at once. On the engine's result for the synthetic Wikithon it checks that every synthetic response is placed exactly once, then merges the smallest group into the largest through the merge control and undoes it with Undo merge: each step is a tagged revision by the curator with its edit summary, the merge changes nothing but the merged group's status, readers see the merged group inside the one it joined, and after the undo the result is exactly as before. These checks pick their groups from the result and never expect a number of groups, because that number depends on the CPU. Then it runs `exportResponses.php` and checks that the 72 synthetic responses come back, valid against the schema, with the same Wikithon, titles, texts and times as `data/synthetic/responses.jsonl`, and that the opted-out page is skipped and only counted. On 1.47 it checks instead that `exportResponses.php` says it needs Semantic MediaWiki and writes nothing. Last, it checks that the extension raised no PHP warning or deprecation notice since `setup.sh` started; `LocalSettings.dev.php` has MediaWiki log both to `logs/error.log` in the work folder.

`screenshots.sh <path to chrome-headless-shell>` takes the pictures in `docs/img` with Playwright and a headless Chromium in a throwaway profile, after `smoke.sh` has left a priority decision on the example result for the list to show. Each picture is reduced to 256 colours.

The extension's own checks run from its folder, on PHP 8.1 or newer like the extension:

```sh
cd mediawiki/BenangMerah
composer install
composer test   # php -l, MediaWiki code style, file modes, unit tests
```

The CI workflow [`mediawiki.yml`](../.github/workflows/mediawiki.yml) runs `php -l` on every PHP file, and the code style and unit tests on PHP 8.1 with `justinrainbow/json-schema` 5.3.4, as MediaWiki 1.43 ships it, and on PHP 8.3 with 6.14.0, as 1.47 ships it. It builds the full development wiki and runs the smoke test on MediaWiki 1.43 with PHP 8.1, and on MediaWiki 1.47 with PHP 8.3.

## Known limits

- The engine's result in the development wiki depends on the CPU it is made on: proposals near the threshold can join other groups, as [issue #24](https://github.com/raulilma/benang-merah/issues/24) measures. The screenshots and the numbers above come from an Apple M3 Pro.
- `exportResponses.php` reads at most `$smwgQMaxLimit` responses (10000 by default) in one run and says so when there are more.
- On MediaWiki 1.47, `exportResponses.php` waits for Semantic MediaWiki to support that release (see [Tested versions](#tested-versions)); everything else runs.
- Merging is a curator decision about how to show groups; it does not move proposals between groups in the engine's sense, and a new import starts from the engine's groups again.
- The interface is in English and Indonesian.
