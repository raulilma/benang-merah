# Data format

Benang Merah has one input format and one output format. Both are defined as JSON Schema (draft 2020-12) in [`schema/`](../schema/), and every example in this repository is validated against them. The engine also reads the question the proposals answer, written like the `wikithon` object of the output, and checks it when it reads it.

| File | Schema | Written by | Read by |
|---|---|---|---|
| `responses.jsonl` | [`responses.schema.json`](../schema/responses.schema.json) | `exportResponses.php`, or any script | the engine |
| `wikithon.json` | the `wikithon` object of [`clusters.schema.json`](../schema/clusters.schema.json) | `exportResponses.php --question-output`, or by hand | the engine |
| `clusters.json` | [`clusters.schema.json`](../schema/clusters.schema.json) | the engine, then curators through the wiki | `Special:BenangMerah`, the demo site |

## Language codes

Text is keyed by language. Keys are BCP 47 primary language subtags: the two-letter ISO 639-1 code where one exists, otherwise the three-letter ISO 639-3 code. Since schema 1.1 a key may add a script, in lower case as MediaWiki writes it, so that a label or a keyword can be given for readers of one script: `ban-bali` is Balinese in Balinese script, and MediaWiki falls back from it to `ban` and then to `id`.

| Language | Key | Language | Key |
|---|---|---|---|
| Indonesian | `id` | Balinese | `ban` |
| English | `en` | Banjar | `bjn` |
| Javanese | `jv` | Buginese | `bug` |
| Sundanese | `su` | Makassarese | `mak` |
| Madurese | `mad` | Sasak | `sas` |

A key is two or three lower case letters, optionally followed by a hyphen and a script of four lower case letters (`ban-bali`, `ms-arab`), nothing more. There is no region: MediaWiki has no code with a region for a language of Indonesia, and a reader whose language has one, such as `en-gb`, falls back to a code without it. A key with a script counts as its language: `ban-bali` is a local language, as `ban` is. Codes that some corpora and programs use are read as the usual key: `ind`, `eng`, `jav` and `sun` (as in NusaX) and `msa` as `id`, `en`, `jv`, `su` and `ms`, and the withdrawn `in` and `jw` as `id` and `jv`.

Besides the table, the engine knows the other NusaX languages, Acehnese (`ace`), Minangkabau (`min`), Toba Batak (`bbc`) and Ngaju (`nij`), and the other languages that the [Unicode CLDR](https://cldr.unicode.org/) lists for Indonesia: `ms`, `bew`, `ljp`, `rej`, `gor`, `kge`, `aoz`, `kvr`, `lbw`, `gay`, `rob`, `mdr`, `sxn`, `sly`, `mwv`, `kaw` and `zh`. Any other code is kept, with a warning, but never outranks Indonesian or English as the original language (see below).

## Input: `responses.jsonl`

One response per line, in [JSON Lines](https://jsonlines.org/). Each response comes from one response page on the wiki, and a response page holds one policy proposal. Example: [`examples/responses.jsonl`](examples/responses.jsonl).

Save the file as UTF-8; a byte order mark at the start is fine, and so is UTF-16 that starts with one. A line ends with a line feed, optionally after a carriage return.

```json
{"id":"WikithonResponse:Contoh_ruang_curhat","wikithon":"Wikithon:Contoh_Kesehatan_Mental_di_Sekolah","title":{"id":"Ruang curhat yang aman","en":"A safe place to talk"},"text":{"jv":"Aku pengin ruang BK sing kepenak lan ora medeni, dudu mung kanggo bocah sing nduwe masalah.","id":"Saya ingin ruang BK yang nyaman dan tidak menakutkan, bukan cuma untuk anak yang bermasalah."},"created":"2026-11-20T09:15:00+08:00","url":"https://wiki.example.org/wiki/WikithonResponse:Contoh_ruang_curhat","meta":{"age_band":"16-18"}}
```

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | Stable identifier, normally the wiki page title. Read in Unicode NFC without spaces around it, as a wiki reads titles, and unique after that. It must not be only spaces or hold control or invisible characters. |
| `wikithon` | yes | The Wikithon the proposal was written for. |
| `text` | yes | The proposal, per language, in any script. The language key names the language, not the script: Javanese in Javanese script is still `jv`. Add the script (`ban-bali`) only where the wiki's form keeps two scripts of one language apart. Empty strings are allowed: they are flagged, never dropped. |
| `title` | no | The author's title, per language. It may be empty or a form default. |
| `created` | no | RFC 3339 timestamp. |
| `url` | no | Link back to the response page on its wiki: a full `http` or `https` address, without spaces, quotes or the brackets `<>[]{}`. Anything else is left out, with a warning. |
| `page_id`, `revision_id` | no | The id of the wiki page the response was read from, and of the revision whose words were read: the one a reviewer accepted where the wiki reviews proposals, the latest one otherwise. Whole numbers from 1 up, both or neither (since 1.1). The engine copies them into its result (see `revisions`), so that a wiki quotes a proposal only while it still says what the engine screened. |
| `meta` | no | Context such as an age band. **Never copied into any output.** |

Other fields are left out, with a warning.

The engine reads at most 20,000 characters of each `text` and `title`, after the spaces around them. Screening and the duplicate check take longer the longer a text is, so without a limit one very long proposal could hold up a whole round. A longer text or title is read only that far, with a warning, and the proposal is flagged `too_long` (see [Flags](#flags)): it is grouped and counted on what was read, and none of its words are quoted until a person has read it on its page. No real proposal comes near the limit: the longest proposal of the synthetic Wikithon has 297 characters, and the longest sentence of NusaX 539.

### Original language

A response can carry the same proposal in several languages, for example the author's Javanese text and the author's own Indonesian version. The engine treats the first non-empty field in a local language it knows as the original, then Indonesian, then English, then any other field. The original is what curators see first; another language written by the same author becomes a reading aid with `"source": "author"`.

This is an assumption about how wiki forms are used, not a fact about every proposal. A curator can always open the response page on its wiki.

## Input: the question, `wikithon.json`

The engine also reads the question the proposals answer, as one JSON object written like the `wikithon` object of `clusters.json` (see below), and copies it into the result:

```json
{
  "id": "Wikithon:Sintetis_Berani_Bercerita_di_Sekolah",
  "question": {
    "id": "Apa yang bisa dilakukan sekolah supaya siswa berani bercerita saat sedang tidak baik-baik saja?",
    "jv": "Apa sing isa ditindakake sekolah ben siswa wani crita nalika atine lagi ora kepenak?",
    "en": "What can schools do so that students feel able to speak up when they are not okay?"
  },
  "source": "synthetic"
}
```

`id` must be the Wikithon that every proposal names in its `wikithon` field. On a wiki, `exportResponses.php --question-output` writes this file from the Wikithon's page, with its `url` and without `source`, which the wiki cannot know ([how](../mediawiki/README.md#1-export-the-responses)). A file written by hand works as well. The example is [`data/synthetic/wikithon.json`](../data/synthetic/wikithon.json).

## Output: `clusters.json`

One file per Wikithon. Example: [`examples/clusters.json`](examples/clusters.json).

| Field | Meaning |
|---|---|
| `schema_version` | `"1.1"` from the engine today. Version 1.1 adds `borderline`, `keyword_langs` and `member_details` to groups, six flag reasons (`personal_data`, `link`, `needs_care`, `unscreened_script`, `too_long`, `unreadable_script`) and `read_first`, which only a wiki writes (see [Flags](#flags)), the `masked` and `truncated` marks on excerpts, `closest_group` on unique voices, `responses_unchecked_for_duplicates` in the summary, `chance`, `neighbours`, `glosses` and `revisions`. A reader of 1.1 also reads `"1.0"` files, where none of them appear. |
| `generated_at`, `generator` | When and how the result was produced, including the embedding model and settings, so a run can be repeated. `settings.threshold` records how the threshold was chosen and the model's `floor`, below which no two proposals share a group (`null` when the model has none). With an ONNX model, `settings.machine` records the CPU, the vector instructions it offers and the ONNX Runtime version: the 8-bit models round a little differently on different CPUs, so two results can only be compared knowing where each was made. `settings.chance` records the shares the [chance check](#compared-with-chance) counted with, or `null` when the model has none. |
| `wikithon` | The question, in the languages it was asked in, and `source`: `synthetic`, `nusax` or `wiki`. |
| `summary` | Counts: total, grouped, unique, flagged, and proposals per original language. When the duplicate check stopped at its limit on work, `responses_unchecked_for_duplicates` says how many proposals with words it did not compare with every earlier one (see [Flags](#flags)); left out when it compared them all. Since schema 1.1. |
| `chance` | Whether the proposals look no more alike than unrelated texts would be by chance, so that the groups are weak hints (see [Compared with chance](#compared-with-chance)). A note: it changes no group. Since schema 1.1. |
| `groups` | Proposals that share an idea (see below). |
| `unique` | One excerpt for each proposal that joined no group. These are kept on purpose: a single voice can matter. Each one the engine compared also names its `closest_group` (see below). |
| `flags` | Proposals that need a human look, with reasons. |
| `neighbours` | For each proposal the engine compared, up to three proposals in other languages that are closest to it, as pointers (see below). Left out when none are recorded. |
| `glosses` | With a dictionary, its word glosses for every proposal that may be quoted, quoted in the file or not (see [Glosses for every proposal](#glosses-for-every-proposal)). Words, not pointers, so a wiki leaves the field out. |
| `revisions` | For each proposal that came with `page_id` and `revision_id`, by response id, those two ids: `{"WikithonResponse:Contoh_ruang_curhat": {"page_id": 12, "revision_id": 345}}`. A wiki finds the proposal by its page, so a move keeps it and a page created again at its title is not it, and quotes it only while the revision it would read is that one, or has the same text. Left out when no proposal came with them. |
| `curation` | What curators decided beyond single groups, written by the wiki and never by the engine. `moved`: where a curator moved each proposal they moved, by response id, as a group id or `unique`. A proposal moved again has its latest place; one left alone in a group that a move removed has none, since no curator chose where it went, while an import that removes a merged group with one proposal left records that proposal in the group it joins. `new`: the proposals that the latest import carrying the curation over placed for the first time. `uncarried`: the decisions that an import could not give to a group of the new result without guessing, each with the `group` id it was about, which no group of the result has and no other entry gives, its `status` when curators confirmed or rejected it, its `label`, `note` and `priority`, and its `proposals` still in the result, until curators give them to a group or take them off the list. See [When the engine runs again](../mediawiki/README.md#when-the-engine-runs-again). Each field is left out while empty. Since schema 1.1. |

### Accounting

Every response is accounted for exactly once:

- a response with text is either a member of one group or listed in `unique`;
- a response with no text in any language appears only in `flags`, with the reason `empty`.

So `responses_total` equals `responses_grouped + responses_unique` plus the number of responses flagged `empty`. A flagged response that has text is still grouped or listed as unique. Every proposal in `neighbours`, as a key or as a neighbour, is grouped or listed as unique too, and none is its own neighbour or named twice in one list. Every proposal in `glosses` is grouped or listed as unique as well, and none is flagged `personal_data`, `link`, `needs_care`, `unscreened_script` or `too_long`. A group's `member_details` name exactly its members, a unique voice's `closest_group` is a group of the result, each proposal in `curation.moved` is where it says, the proposals in `curation.new` and in a group's `suggested` are grouped or listed as unique (a suggested one in another group than the one that suggests it), and an entry of `curation.uncarried` names no group of the result and only proposals that are grouped or listed as unique. The `chance` check counts no more pairs than the proposals placed make, and no more of them at the floor than it counts. The duplicate check leaves no more proposals unchecked (`summary.responses_unchecked_for_duplicates`) than the result places.

### Compared with chance

`chance` says whether the proposals the engine compared look no more alike than unrelated texts would be by chance ([#119](https://github.com/raulilma/benang-merah/issues/119)):

```json
"chance": {
  "available": true,
  "pairs": 2209,
  "at_or_above_floor": 33,
  "by_chance": 31.0312,
  "p": 0.3854,
  "alpha": 0.05,
  "unrelated": true
}
```

- `pairs` counts the pairs of proposals the engine compared, leaving out pairs of copies of one proposal (a proposal flagged `duplicate` and the one it repeats), and `at_or_above_floor` those at least as similar as the floor in `generator.settings.threshold`.
- `by_chance` is how many pairs at the floor or above different NusaX sentences would give: each pair in one language counts with the share of pairs of different sentences in one language that reach the floor, and each pair in two languages with the share of those in two. `generator.settings.chance` records the two shares, from the model's registry entry: `{"same_language": 0.0198, "cross_language": 0.0101}` for `e5-small` on centred vectors.
- `p` is the probability that a Poisson count with mean `by_chance` is at least `at_or_above_floor`, rounded to 0.0001. When it is at least `alpha` (0.05), `unrelated` is true: the proposals look no more alike than chance, and the groups are weak hints. The [evaluation](evaluation.md#choosing-the-grouping-rule) measured this check before the engine made it: it finds structure in every NusaX sample, and none in 40 proposals on unrelated topics or in the synthetic Wikithon.
- It is a note: whatever it says, the groups stay as the engine drew them. The wiki shows a sentence above the groups when `unrelated` is true, and curators get the numbers.
- When the check cannot run, `available` is false, the counts are left out and `reason` says why: `no_shares` when the model has no measured shares for its floor, as for the `hash` baseline, and `no_pairs` when no two proposals that are not copies of each other were compared. A result made before the check has no `chance` at all, and shows no note.

### Groups

| Field | Meaning |
|---|---|
| `id` | `g1`, `g2`, and so on. Stable once written, so curator edits can refer to it. |
| `label` | A short label per language. `source` is `auto` when the engine suggested it from the authors' words, `curator` once a person has changed it. The engine suggests a label only for a group of three or more whose members share words other than the question's own; otherwise `text` is empty until a curator names the group. |
| `keywords` | Words and phrases that are frequent in this group and rare in others. Each is used by at least two members. Proposals flagged `duplicate`, `personal_data`, `link`, `needs_care`, `unscreened_script` or `too_long` give no words, and words written like names are left out. |
| `keyword_langs` | The language of each keyword, one per keyword in the same order: the language that most of the members using the keyword wrote it in, where an author's own Indonesian version, or the dictionary's Indonesian rendering of a proposal in a local language, counts as Indonesian, as for the label. On a tie, Indonesian, then the code that sorts first. The wiki marks each keyword with it, so that a screen reader reads it in that language. Written by the engine since schema 1.1; without it, keywords carry no language. |
| `size`, `languages` | Number of members, and members per original language. |
| `cohesion` | Mean cosine similarity of members to the group centre: a hint for curators, never a score for any person. |
| `borderline` | Whether the group sits at the edge of the threshold. `split` is true when a threshold 0.01 higher would split it, `join` when a threshold 0.01 lower would put more proposals in it, from another group or from the unique voices. Either one means the group is less certain than it looks: another CPU, or a small change in the proposals, can draw it differently. Written by the engine since schema 1.1. |
| `representatives` | A few proposals that show the group well, each in its original language first. A proposal flagged `duplicate`, `field_mismatch`, `personal_data`, `link`, `needs_care`, `unscreened_script` or `too_long` is picked only when no other member can be. |
| `members` | Response ids. |
| `member_details` | For each member, by response id: `lang`, the language of its original words, and `similarity`, its mean cosine similarity to the other members of the group. A hint for curators: a member much less similar than the others may belong elsewhere. A proposal a curator moved into the group has a `lang` but no `similarity`, since the wiki cannot measure one. Written by the engine since schema 1.1. |
| `curation` | `status` (`auto`, `confirmed`, `merged`, `rejected`), `priority`, `note`, `merged_into` when merged, and, since schema 1.1, `suggested`: proposals placed elsewhere that the engine put together with the group's proposals at the latest import that kept the group as curators left it, and `declined`: proposals placed elsewhere that curators turned down as suggestions for the group, or for an earlier group whose proposals it holds now, which no import suggests for it again until a curator takes the decline back. A proposal is never both. |

A unique voice the engine compared carries `closest_group`: the `id` of the group whose members it is most similar to on average, and that `similarity`. With average linkage it is always below the threshold in `generator.settings.threshold`, or the engine would have put the proposal in that group; the gap says how far the proposal stayed from joining, and a curator can still move it there. Unique voices the engine did not compare (too short, only filler, or in a script the model cannot read) have none. Since schema 1.1.

### Excerpts and reading aids

An excerpt points to one response (`response_id`) and says the language of its original words (`lang`). In the engine's output it also holds those words (`text`), and it can carry one `gloss` to help readers who do not know that language:

- `"source": "author"`: the author's own text in another language, taken from another field of the same response;
- `"source": "dictionary"`: word-level glosses from a community dictionary.

A gloss is never presented as the author's words, and machine translation is not used.

`text` and `gloss` are optional in the schema, because a wiki keeps the pointer only. `importClusters.php` leaves them out when it saves a result, and the wiki refuses a result page that carries them. `Special:BenangMerah` reads the words from the response page each time it shows them, so a proposal whose author opts out, or whose page is deleted, is no longer quoted anywhere. The engine's report and the demo site read the words from the file, as before; run on a result taken from a wiki, the report lists each proposal by its id and language instead.

Two marks say when the engine's quote differs from the proposal's page:

- `"masked": true`: words that look like personal data or a link, or that are on the needs_care list, are replaced by `[…]`, in the original and in the gloss. When they were found only in the Latin reading of a text in Balinese, Javanese, Lontara or Makasar script, the engine cannot point to them in the script, so `text` is `[…]` alone and there is no `gloss`, as for a proposal flagged `unscreened_script` or `too_long`. A wiki keeps the mark but not the words, and `Special:BenangMerah` quotes no proposal flagged `personal_data`, `link`, `needs_care`, `unscreened_script` or `too_long`. The pages of the demo site quote neither those proposals nor one with a masked quote, by [one rule](../site/README.md#what-may-be-quoted) for every part that shows words;
- `"truncated": true`: the quote was cut after about 1,000 characters and ends with `…`. The model reads only the start of a long proposal, so a quote never shows text it did not read. `Special:BenangMerah` cuts the words it reads from a page the same way.

The engine also leaves the direction controls (U+061C, U+200E, U+200F, U+202A to U+202E and U+2066 to U+2069) out of `text` and `gloss`, without a mark. They change only the order in which a text is shown, so the quote shows its characters in the order the screening rules read them.

### Glosses for every proposal

Excerpts quote only a few proposals of each group. So that whoever shows any proposal can show its reading aid too, the engine also writes `glosses` when it runs with a dictionary: for each proposal that may be quoted, keyed by its response id, the gloss its excerpt would carry.

```json
"glosses": {
  "WikithonResponse:Sintetis_023": {
    "lang": "id",
    "text": "becike: sebaiknya; nyedhiyani: menyediakan; kothak: kotak; layang: surat; ora usah: tidak usah; nulis: menulis; jeneng: nama; mengko: nanti; mbales: membalas; ing: di",
    "source": "dictionary"
  }
}
```

- A proposal may be quoted when it has text and no flag `personal_data`, `link`, `needs_care`, `unscreened_script` or `too_long`. A proposal with one of those flags gets no gloss, as it gets no quote. A proposal the export leaves out, because its author has not said yes, has said no, or still waits for a curator's record that a parent or guardian agreed, never reaches the engine.
- A proposal gets an entry when its original is not in Indonesian, its author wrote no Indonesian version, and the dictionary knows some of its words. When the author wrote an Indonesian version, that version is the reading aid, and whoever shows the proposal reads it where it reads the proposal's words.
- An entry is written and cut as an excerpt's gloss is, and the two are the same for a proposal that has both. `source` is always `dictionary`.
- Without a dictionary the field is left out. An empty object means that the dictionary knows no word of any proposal that would get one.
- Glosses are words, not pointers. Each headword repeats the proposal's own words, in order, so together they rebuild much of what it says. A wiki keeps none of them: `importClusters.php` leaves the field out with the excerpts' words, an XML import drops it, and any other save that carries it is refused. On a wiki, a proposal's reading aid is its author's own Indonesian version, read from its page each time.

### Closest proposals in other languages

`neighbours` lists, for each proposal the engine compared, the proposals in other languages that are closest to it: at most three, closest first.

```json
"neighbours": {
  "WikithonResponse:Sintetis_001": [
    {"response_id": "WikithonResponse:Sintetis_002", "lang": "jv", "similarity": 0.416},
    {"response_id": "WikithonResponse:Sintetis_007", "lang": "jv", "similarity": 0.343}
  ],
  "WikithonResponse:Sintetis_009": []
}
```

- `lang` is the neighbour's original language, never the proposal's own. `similarity` is the cosine similarity of the two vectors, centred by language as the grouping compares them, to 3 decimals. On equal similarities the earlier proposal comes first.
- Every neighbour is at least as similar as the model's floor, which `generator.settings.neighbours` records with the most kept: `{"most": 3, "floor": 0.28, "applied": true}` for `e5-small`. Only one in a hundred pairs of different NusaX sentences in different languages is that similar. An empty list means that no proposal in another language comes that close. The [evaluation](evaluation.md#closest-proposals-in-other-languages) explains the floor and measures how often the neighbours hold a translation.
- Only proposals the engine compared have an entry, and only they can be neighbours: an empty proposal, one too short to carry an idea, one that is only filler, and one in a script the model cannot read have none. A proposal flagged `duplicate` is nobody's neighbour when the proposal it repeats was compared, so the same words do not take two places; it still gets neighbours of its own. A proposal with another flag can be a neighbour, as a pointer.
- A neighbour never carries words, in the engine's output either. Whoever shows it reads the words where it reads the excerpts', so on a wiki a proposal whose author opts out is no longer quoted next to another. Proposals whose authors opted out before the export never reach the engine.
- The floor was measured on centred vectors. Without centring (`--no-centre`, or fewer than 20 proposals), the engine records no neighbours and leaves the field out, as it does for a model without a floor.
- Neighbours help a reader who does not know a proposal's language find proposals to read next to it. They do not say that two proposals share an idea, and they take no part in the grouping.

### Flags

| Reason | When |
|---|---|
| `empty` | No text in any language. |
| `too_short` | Too few words to carry an idea on its own. |
| `placeholder` | The title or text is a form default or filler. |
| `duplicate` | Nearly identical to an earlier proposal; `duplicate_of` names it. Two long texts are compared on their first 1,000 words. The engine compares only the pairs that share a run of words long enough to reach the similarity, which finds the same duplicates as comparing every pair, and it stops at a limit on its work; the summary then counts the proposals it did not check (`responses_unchecked_for_duplicates`), and none of them has this flag. |
| `field_mismatch` | Text appears to be in a different language from the field it was typed into. |
| `personal_data` | Something looks like a phone number, an email address, a social media handle, a long ID number or a home address (since 1.1). |
| `link` | A web address, a bare domain or a short link (since 1.1). |
| `needs_care` | A word or phrase from the community's needs_care list (since 1.1). |
| `unscreened_script` | A text or title has script that screening cannot read word by word: Lontara or Makasar, whose reading loses final consonants, or Balinese or Javanese written without spaces between words. The proposal is grouped as usual, but none of its words are quoted (since 1.1). |
| `too_long` | A text or title is longer than the 20,000 characters the engine reads (see [Input](#input-responsesjsonl)), so the engine read and screened only its start. The proposal is grouped as usual on what was read, but none of its words are quoted (since 1.1). |
| `unreadable_script` | Every text is in a script the matching model cannot read, even after the engine has written the scripts it knows in Latin letters, so the proposal is listed in `unique` for a person to read (since 1.1). |
| `read_first` | Written by a wiki, never by the engine: the copy of a result that a wiki keeps gives it in place of `personal_data`, `link`, `needs_care`, `unscreened_script` and `too_long`, after the flag's other reasons, and drops the flag's `detail` and the `masked` mark of its excerpts (since 1.1). A flag with `read_first` gives none of the five and no `detail`. |

Flags are suggestions for a human, not judgements, and nothing is deleted because of them. `personal_data`, `link`, `needs_care`, `unscreened_script` and `too_long` do not judge or score anyone: they keep words from being quoted before a person has read them. Their `detail` says what kind of thing was found, and whether only the Latin reading of a traditional script showed it, or which script could not be read word by word, and never repeats it. `unreadable_script` says nothing about the writer or the script either, only about the model.

Which of the five a proposal has, and the `detail`, still tell a reader something about it that its words do not show at a glance, and anyone who may read a wiki page may read its history and its raw text. So the [MediaWiki extension](../mediawiki/README.md#privacy) keeps them only for users with the `benangmerah-consent` right, apart from the result page, which gives the one neutral reason `read_first` instead. A proposal with `read_first` is held back from quotes as for the five.

## Licence

This document is licensed under [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt).
