# Benang Merah engine

The Python package behind Benang Merah. It suggests groups among the policy proposals written for one Wikithon, across local languages, keeps every voice visible, and flags entries that need a human look. On the synthetic Wikithon its groups are few and mostly right (pair precision 0.86, pair recall 0.10), so curators do most of the grouping ([evaluation](../docs/evaluation.md#choosing-the-grouping-rule)). It runs on an ordinary CPU, with no GPU and no third-party AI service.

It has two parts: a registry of small multilingual embedding models with one interface to run them ([#10](https://github.com/raulilma/benang-merah/issues/10)), and the grouping engine with its command line ([#1](https://github.com/raulilma/benang-merah/issues/1)). The evaluation ([#2](https://github.com/raulilma/benang-merah/issues/2)) uses the same code, so it measures exactly what the engine ships.

## Install

You need [uv](https://docs.astral.sh/uv/).

```sh
cd engine
uv sync
```

In this folder uv takes Python 3.13, as [`.python-version`](.python-version) says, and downloads it when the machine has none. The tests run on Python 3.11 and 3.13; to install for 3.11, run `uv sync --python 3.11`. Left to choose, uv could take Python 3.15, for which ONNX Runtime has no package yet.

## Group proposals

```sh
uv run benang-merah group ../data/synthetic/responses.jsonl \
    --wikithon ../data/synthetic/wikithon.json \
    --dictionary ../data/synthetic/dictionary.tsv \
    -o synthetic.clusters.json
uv run benang-merah report synthetic.clusters.json > laporan.md
uv run benang-merah report synthetic.clusters.json --lang en > report.md
```

The first run downloads the default model (135 MB, see [Model files](#model-files)). `uv run benang-merah models` lists the models and which ones are downloaded; `--fetch NAME` downloads one ahead of time and `--remove NAME` deletes it.

`group` reads:

- `responses.jsonl`: one proposal per line, as described in [docs/data-format.md](../docs/data-format.md) and [schema/responses.schema.json](../schema/responses.schema.json). Each response comes from one response page on the wiki and holds one proposal. All responses must be for the same Wikithon. Errors name the file and line.
- `--wikithon`: a JSON file with the question, written like the `wikithon` object of the clusters format: `id`, `question` per language, and optionally `source` and `url`. It is copied into the output.
- `--dictionary` (optional): a word list, tab separated, with the header `headword`, `lang`, `gloss_id`. Lines that start with `#` are comments. A headword can be several words; the longest match wins. Cells in double quotes, as spreadsheets export them, are read without the quotes.
- `--needs-care` (optional, repeatable): the community's word list for the `needs_care` flag, one word or phrase per line, with `#` for comments. See [Screening](#screening).

The files can be saved as UTF-8, with or without a byte order mark (Excel and Notepad add one), or as UTF-16 with one (Excel's "Unicode Text"). For a file that an older Windows program saved as Windows-1252, pass `--encoding cp1252`. A line that cannot be read stops the run and is named, and a JSON error also gives the column and a hint, such as "it seems cut off, or has a line break inside a text". These checks, the check that the proposals are for this question, and the check that the output can be written all run before the model loads, so a problem shows within a second or two.

It writes a `clusters.json` that follows [schema/clusters.schema.json](../schema/clusters.schema.json), through a temporary file next to it that only this run uses and that is moved into place once complete, so the file is never half written. `report` turns it into Markdown for reading, in Indonesian (default) or English. A result exported from a wiki holds pointers to the proposals, not their words ([why](../docs/decisions/004-pointers-not-copies.md)): the report then says so once and lists each proposal by its id and language, linked to its page when the pointer gives the address, with no empty quotes. The report escapes every string it takes from the file, so a proposal, an id or a label edited by hand cannot become a link, a heading or HTML, and only `http` and `https` addresses become links. It writes a direction control in any of them as its code, such as `[U+202E]`, so a hand edit cannot turn a line around unseen.

| Option | Default | What it does |
|---|---|---|
| `--model NAME` | `e5-small` | Embedding model from the [registry](#embedding-models). |
| `--threshold auto` or a number | `auto` | How similar two proposals must be, as a cosine similarity above 0 and at most 1, to share a group. A number below the model's floor is raised to it. See [Groups and the threshold](#groups-and-the-threshold). |
| `--centre`, `--no-centre` | on | Centre the vectors of each language. See [Centring by language](#centring-by-language). |
| `--dictionary FILE` | none | Word list for reading aids and keywords. |
| `--dictionary-signal` | off | Also embed the dictionary rendering of local language proposals that have no Indonesian version. Needs `--dictionary`. |
| `--min-words N` | 4 | Fewer words than this in the longest text is `too_short`. |
| `--duplicate-similarity R` | 0.9 | Word sequence similarity, above 0 and at most 1, from which a proposal is a `duplicate` of an earlier one. |
| `--placeholder TEXT` | none | One more form default or filler text. Repeat it for more. |
| `--needs-care FILE` | the starting list | The community's word list for the `needs_care` flag, one word or phrase per line. It replaces the [starting list](src/benang_merah/needs_care.txt); repeat it to combine lists. See [Screening](#screening). |
| `--threads N` | automatic | ONNX Runtime threads. |
| `--batch-size N` | 1 | Texts per model call. The default encodes each text on its own. Larger batches can be faster, but every text in a batch is padded to the longest one, so one long text slows its whole batch, and each vector depends slightly on its batch mates. |
| `--cache-dir DIR` | `$BENANG_MERAH_CACHE` | Folder with model files. |
| `--generated-at TIME` | now | Fixed time for `generated_at`, for reproducible files. `SOURCE_DATE_EPOCH` works too. |
| `--encoding NAME` | `utf-8` | Encoding of input files without a byte order mark, such as `cp1252` for files from older Windows programs. `report` has it too. |
| `-o FILE` | standard output | Where to write. Either way the text is UTF-8, on every platform. |
| `--debug` | off | When something goes wrong, also print the traceback. Works before or after the command name. |

Every setting that shapes the result is recorded in `generator.settings` of the output, including the threshold that was chosen and why, and with an ONNX model the machine it ran on (see [Results on other CPUs](#results-on-other-cpus)).

Every problem ends the run with one line on standard error that says what went wrong and what to do; `--debug` adds the traceback. The exit code is 0 when all went well, 2 for a problem with the input, the output path or a setting (a missing file, an invalid line, proposals for another Wikithon, a folder that cannot be written), and also for anything unexpected, 3 when the model files are missing, damaged or could not be downloaded, and 1 when the program reading standard output stopped early, as `head` does.

From Python:

```python
from benang_merah.dictionary import load_dictionary
from benang_merah.embed import load_embedder
from benang_merah.pipeline import Options, build_document
from benang_merah.responses import load_responses, load_wikithon

doc = build_document(
    load_responses("responses.jsonl"),
    load_wikithon("wikithon.json"),
    load_embedder("e5-small"),
    Options(dictionary=load_dictionary("dictionary.tsv")),
)
```

`doc` is the clusters document as plain JSON data.

## How grouping works

### What is read

The engine reads `id`, `wikithon`, `text`, `title`, `created`, `url`, `page_id` and `revision_id` of each response, and warns about any other field (`teks` gets "did you mean text?"). It copies `page_id` and `revision_id`, which come together, into the result's `revisions`, so that a wiki quotes a proposal only while the page it was read from still holds the words the engine screened. It never reads `meta`, so an age band, a school or anything else kept there cannot reach the output; a test puts a marker in `meta` and checks that it does not appear. The original language follows the data format: the first non-empty field in a local language the engine knows, then Indonesian, then English, then any other field, so a typo or a test code such as `zzz` cannot push the author's Indonesian aside.

Ids are compared the way a wiki compares page titles: in Unicode NFC and without spaces around them, so an accent written in two ways is still one id. An id that is only spaces or holds a control or invisible character stops the run, as does a language key that is not two or three lower case letters, with a script of four after a hyphen if any (`ban-bali`). Some input is repaired or left out, and the engine says so: half of a character, as a form leaves when it cuts an emoji in two, becomes the replacement character U+FFFD; a `url` that is not a full `http` or `https` address is left out; and the codes `ind`, `eng`, `jav`, `sun` and `msa`, and the withdrawn `in` and `jw`, are read as `id`, `en`, `jv`, `su` and `ms`. See [Language codes](../docs/data-format.md#language-codes) for the codes the engine knows.

### Traditional scripts

The model never reads a proposal exactly as it was typed: every text first goes through `matching_text` in [`matching.py`](src/benang_merah/matching.py), a short list of steps from text to text. What people see, in excerpts, keywords and the report, is always the author's own text.

Today the one step writes Balinese, Javanese, Buginese (Lontara) and Makasar script in Latin letters, by rule ([`aksara.py`](src/benang_merah/aksara.py)). The default model's tokenizer knows no letter of these scripts, so every word written in them would be a single unknown token, and two different proposals of the same length would look alike. Balinese and Javanese are read after the ALA-LC romanization tables of the Library of Congress: the vowel signs, the virama (pangkon, adeg-adeg), consonant clusters, the final consonant signs (cecak, layar and wignyan; cecek, surang and bisah), the letters with three dots for f, z and kh, digits and punctuation, so ꦱꦼꦏꦺꦴꦭꦃ is read sekolah. Lontara and Makasar write open syllables only, with no sign for a final or doubled consonant, so ᨅᨒᨗ can be bali, balli, balik or baling, and the engine reads bali. Those readings are a guess, kept because they still match far better than the unread script ([evaluation](../docs/evaluation.md#traditional-scripts-read-by-rule)). The reading is used for matching and [screening](#screening) only, and is not shown.

Then each text field is checked against the model's tokenizer. When half or more of its letters fall in tokens the model does not know, the field is not used for matching. A proposal with no field left, for example one written only in Sundanese script, gets the `unreadable_script` flag and is listed as a unique voice, so that a person reads it. An Indonesian sentence with a word or two in such a script stays readable, and a proposal in Sundanese script with the author's own Indonesian version is grouped by its Indonesian. The `hash` backend reads every character, so it never raises this flag. `generator.settings.matching` records the steps, the scripts read and the share.

What reading by rule cannot do:

- Where the script writes ha only as a seat for a vowel, at the start of a word and between vowels, the h is lost (ꦲꦏ꧀ is read ak, not hak), and Latin spellings without a glide come back with one (Supian as supiyan). A dictionary of roots could restore some of these; the engine has none.
- Script written without spaces between words, as it often is by hand, is read as one long word, which matches less well. The engine does not split it into words. Screening cannot read it word by word either, so it is flagged `unscreened_script` and not quoted ([Screening](#screening)). For `too_short` each run between spaces or punctuation counts as one word, so a short proposal written this way can be flagged `too_short` and listed as a unique voice.
- Keywords, labels and the language check read the author's text as written, not its reading.
- Other scripts are not read by rule. Text in Sundanese script is flagged as above; Pegon, Javanese written in Arabic letters, is not, since the tokenizer knows most of its letters.

### One vector per response

Each non-empty text field is embedded on its own, as the model reads it (see [Traditional scripts](#traditional-scripts)). A Javanese proposal with the author's own Indonesian version gives two vectors, both the author's words, with equal weight. The vectors are centred (next section), averaged and scaled to length 1. Proposals that are empty, too short, only filler or in a script the model cannot read are not embedded (see [Flags](#flags)).

Each text is also encoded on its own, one per model call, so adding or removing a proposal, for example when someone opts out, never changes another proposal's vector. The 8-bit model files quantise their activations with one scale for everything in a call, so in a batch a text's vector depends slightly on the other texts in it: in batches of 32, as the engine used to run, a sentence's vector had a cosine of 0.997 to 0.998 with the same sentence encoded alone, enough to move proposals that sit near the threshold ([#28](https://github.com/raulilma/benang-merah/issues/28)). A test checks that a vector is byte for byte the same alone or among other texts. `--batch-size` can still run several texts per call, which is faster, at the cost of that independence. Centring and the threshold search do look at all the proposals together, by design, so an opt out can still move a proposal that sits near the threshold; it just no longer changes what the model makes of anyone else's words.

### Centring by language

Multilingual models place texts of one language near each other, whatever they say. Without a correction, proposals tend to group by language rather than by idea. The engine therefore subtracts each language's mean vector before averaging, which removes much of that language signal. The method follows Jindřich Libovický, Rudolf Rosa and Alexander Fraser (2020), "On the Language Neutrality of Pre-trained Multilingual Representations", in *Findings of the Association for Computational Linguistics: EMNLP 2020*, pages 1663 to 1674, [doi:10.18653/v1/2020.findings-emnlp.150](https://doi.org/10.18653/v1/2020.findings-emnlp.150).

The means come from the proposals themselves. A language with few proposals has an unreliable mean, so each language mean is pulled towards the mean of all texts, as if five average texts were added to it (`CENTRE_PRIOR` in [`grouping.py`](src/benang_merah/grouping.py)).

Centring has a cost. When most proposals in one language are about one topic, or a language has very few proposals, that language's mean is partly the topic itself, and subtracting it can remove topic signal: those proposals move away from proposals on the same topic in other languages. The pull towards the overall mean limits this for small languages but does not remove it. If a group of proposals in one language looks split from the same idea in other languages, compare with `--no-centre`.

Three more rules:

- Fewer than 20 proposals to group are not centred. The means of a handful of texts are mostly the content of those texts: centring two proposals makes them exact opposites. The output records this as `generator.settings.centre.applied`.
- With `--dictionary-signal`, the dictionary renderings are centred as a language of their own, under an internal key (`id-x-dict`) that never reaches the output. Nobody wrote them, and there is one for every local language proposal without an Indonesian version, so counted as Indonesian they outnumbered the real Indonesian texts and dragged that mean. The evaluation in #2 found that this made the dictionary signal hurt grouping.
- A threshold in the registry applies to centred vectors only, so with `--no-centre`, or below 20 proposals, the automatic threshold starts from the data as described below. No model has one yet.

`--no-centre` turns centring off, and the output records the choice in `generator.settings.centre`. `centre_by_language` in `benang_merah.grouping` is public, so the evaluation can use the same function.

As a sanity check, [`scripts/centring_check.py`](scripts/centring_check.py) compares proposal vectors without and with centring on the synthetic Wikithon, using the idea each invented proposal was written to express (`meta.intended_idea`, which only this script reads). Its output is in [`benchmarks/centring.json`](benchmarks/centring.json).

| Model | Vectors | Pair AUC | Nearest neighbour | Same idea, other language | Other idea, same language |
|---|---|---:|---:|---:|---:|
| `e5-small` | raw | 0.654 | 0.579 | 0.865 | 0.872 |
| `e5-small` | centred | 0.794 | 0.719 | 0.126 | -0.034 |
| `hash` | raw | 0.538 | 0.298 | 0.144 | 0.206 |
| `hash` | centred | 0.617 | 0.421 | 0.023 | -0.027 |

Pair AUC is the chance that a random pair of proposals with the same intended idea is more similar than a random pair with different ideas (0.5 is chance). Nearest neighbour is the share of proposals whose most similar other proposal has the same idea, counting proposals whose idea has at least two proposals. The last two columns are mean cosine similarities. Without centring, `e5-small` rates another idea in the same language as closer than the same idea in another language (0.872 against 0.865); after centring the order is the right way round.

These are 63 invented proposals with 14 intended ideas, not real Wikithon proposals. They show that centring does what it should on this set; they are not evidence that it works on real proposals. The [evaluation](../docs/evaluation.md) measures it on NusaX, whose translations are not real proposals either.

### Groups and the threshold

Proposals are grouped by average linkage clustering on cosine distance: two groups merge while the mean similarity between their members is at least the threshold. A proposal that joins no group is a unique voice and is listed under `unique`. Nothing is dropped.

With `--threshold auto` the engine starts from a prior:

- the model's `threshold` in the registry, when one is set and the vectors are centred. None is set yet. The NusaX evaluation gives each model a translation threshold, the similarity that best puts the translations of one sentence together, but proposals that share an idea in different words are less alike than translations, so that value is a ceiling for grouping by idea rather than a start ([why](../docs/evaluation.md#why-the-engine-does-not-start-from-it));
- otherwise the similarity that only 5% of the pairs of proposals in this Wikithon reach. This adapts to the model's similarity scale, but not to how many ideas the proposals really contain. A prior from proposals that speakers have labelled by idea is on the roadmap.

It then rounds the prior to a multiple of 0.01 and tries every multiple of 0.01 within 0.05 of it. Neighbouring thresholds that give the same groups form a stable range. The engine keeps the range that holds the rounded prior, unless the grouping of another range has a higher mean silhouette (on cosine distance, with unique voices counting 0): higher by more than 0.005 for a stricter range, or by more than 0.02 for a looser one. When several ranges qualify, the highest silhouette wins. The engine takes the threshold in the middle of the range it keeps. When the middle falls between two values, or two ranges score the same, the stricter one wins: a wrong merge hides what people said, while a wrong split only leaves a curator one more merge to make. The output records the mode, the value, the prior and where it came from, the silhouette, the range searched and the stable range the value sits in.

However the threshold is chosen, it is never below the model's floor, so two proposals never share a group while they are no closer than unrelated sentences ([#109](https://github.com/raulilma/benang-merah/issues/109)). The floor follows the rule of the [neighbour floor](#closest-proposals-in-other-languages): the similarity that only one pair in a hundred of different NusaX sentences in different languages reaches, on the validation split, focus languages, rounded to 0.01. Vectors that are not centred sit much closer together, so it is measured twice: on centred vectors (`group_floor` in the registry, 0.28 for `e5-small`) and on raw ones, which the engine uses below 20 proposals or with `--no-centre` (`raw_group_floor`, 0.90). When the prior is lower, the search starts at the floor and tries only the values above it. A number given with `--threshold` below the floor is raised to it, and the command says so. The output records the floor in `generator.settings.threshold`. Every model in the registry has both floors, measured the same way, and since [#118](https://github.com/raulilma/benang-merah/issues/118) the evaluation measures each model's grouping with its own ([Embedding models](#embedding-models)); `e5-small-fp32`, the full precision file of `e5-small`, has the same floors ([The same groups on any CPU](#the-same-groups-on-any-cpu)).

Before the floor, the closest 5% of the pairs of proposals always shared a group, however unrelated. In a review of the engine's inputs, 40 proposals on unrelated topics formed 13 groups, one of them of 9, and the first 10 of them, too few to centre, formed a group of 8. With the floor the 10 form no group, and the 40 form 4 pairs. One of these shares a topic (electric cars, and saving electricity); the other three are as close as unrelated sentences sometimes come, between 0.34 and 0.44: one or two pairs in a hundred of different sentences reach the floor, and 40 proposals make 780 pairs. A floor that stopped those would split nearly every group of proposals that share an idea in different words, so the floor is a bound on each pair, not a test that a Wikithon has shared ideas at all. That test is a note of its own ([Compared with chance](#compared-with-chance)).

The floor trades links for safety. On the synthetic Wikithon the threshold moves from 0.18 to 0.28: 15 groups instead of 19 and 34 unique voices instead of 16, and of the pairs of proposals that share a group, 86% share the intended idea instead of 73%, while the share of pairs with a shared idea that end up together falls from 20% to 10%. On NusaX translations, where the search used to settle below the floor, grouping as shipped improves (ARI 0.79 to 0.87, [evaluation](../docs/evaluation.md#grouping)).

Copies of one proposal, a proposal flagged `duplicate` and the one it repeats, always share a group: the engine counts them as fully alike, whatever their vectors say. When 20 or more proposals are all copies of one text, centring leaves nothing but zero vectors, alike to nothing, and the floor alone would leave every copy a unique voice.

The rule is built so that the small differences between CPUs, where the 8-bit models round a little differently, change the result less often ([Results on other CPUs](#results-on-other-cpus)). The CPU moves the prior by a few ten thousandths, which no longer moves the thresholds tried, since they are fixed multiples of 0.01. When the margins were set, before the floor, it moved the silhouette of one threshold by a median of 0.005, and by less than 0.015 in 95% of the cases measured. So a looser range, which merges more, must beat the start by more than nearly all of that noise, and a stricter range, which only splits, by more than its typical size. With 0.02 both ways the machines agreed a little more often (the same threshold in 60% of the random subsets below, against 48%), but on the [stress test](../docs/evaluation.md#stress-test) of the evaluation, where three quarters of the texts have no partner, the engine then merged more than before and the ARI of `e5-small` fell from 0.46 to 0.34; with 0.005 for stricter ranges it stayed at 0.45. And the middle of a stable range is as far as the search can get from the values where the groups change.

Each group also says whether it is `borderline`. `split` is true when a threshold 0.01 higher would divide the group, `join` when a threshold 0.01 lower would bring in proposals from another group or from the unique voices. These are the groups that a rerun on another CPU, or a few more proposals, is most likely to draw differently, so they deserve a closer look.

Two more hints help curators decide where a proposal belongs, both on the similarities the grouping uses. Each group lists its members under `member_details`, with the language of each one's original words and its mean similarity to the other members (`similarity`): a member much less similar than the rest may belong elsewhere. Each unique voice the engine compared names the group it is most similar to on average, and that similarity, under `closest_group`; on equal similarities the earlier group wins. With average linkage that similarity is always below the threshold, or the engine would have put the proposal in that group, so it says how far the proposal stayed from joining. Unique voices that are empty, too short, only filler or in a script the model cannot read were not compared, and have none.

### Compared with chance

The floor bounds one pair at a time, so among many proposals some unrelated pairs still reach it by chance, and more as a Wikithon grows. So the engine also looks at the whole set ([#119](https://github.com/raulilma/benang-merah/issues/119), [`chance.py`](src/benang_merah/chance.py)). It counts the pairs of proposals it compared, leaving out pairs of copies of one proposal, that are at least as similar as the floor the grouping used, and compares that count with what different NusaX sentences give: each pair in one language counts with the share of pairs of different sentences in one language that reach the floor, and each pair in two languages with the share of those in two. For `e5-small` these are 1.98% and 1.01% on centred vectors, and 6.23% and 1.00% at the raw floor of 0.90. The registry keeps them next to the floors (`chance_shares` and `raw_chance_shares`), measured on the validation split, focus languages, as the floors were. Summed over the pairs, they say how many pairs chance alone would bring to the floor. When a Poisson count with that mean reaches as many pairs with a probability of 5% or more, the proposals look no more alike than unrelated texts would be by chance. The engine takes that probability from SciPy's regularized incomplete gamma function, in the same time for any count; the sum of one term for each pair at the floor that it used before [#210](https://github.com/raulilma/benang-merah/issues/210) took 2.8 s of CPU time when all 12.5 million pairs of 5,000 proposals reached the floor.

The evaluation measured this check, exactly as written, before it was built ([Choosing the grouping rule](../docs/evaluation.md#choosing-the-grouping-rule)): it finds structure in every NusaX sample (2,794 to 3,307 pairs at the floor, against 1,344 by chance), none among the 40 proposals on unrelated topics (9 against 15), and none in the synthetic Wikithon either (33 of its 2,209 pairs, against 31), whose proposals that share an idea are mostly no closer than unrelated sentences. With their own floors and shares, the other models' checks find no structure among the unrelated proposals either, but in the synthetic Wikithon those of `labse`, `e5-base`, `bge-m3`, the four models of [#147](https://github.com/raulilma/benang-merah/issues/147), and `gte-base`, `arctic-m-v2` and `granite-97m` of [#302](https://github.com/raulilma/benang-merah/issues/302) do ([the other models](../docs/evaluation.md#the-other-models-each-with-its-own-floor)). As a gate it would hide every synthetic group, so it is a note: the groups stay exactly as they are, and the result says how far to trust them.

The result records the check under `chance` (since schema 1.1): the pairs compared, those at the floor or above (`at_or_above_floor`), how many chance would give (`by_chance`), the probability `p`, the bar `alpha` and the verdict `unrelated`, with the shares it used in `generator.settings.chance` ([data format](../docs/data-format.md#compared-with-chance)). On the synthetic Wikithon `e5-small` counts 33 pairs where chance gives 31.03 (p = 0.39), so its result says that the proposals look no more alike than chance. A model whose shares are not in the registry, today only the `hash` baseline, records that the check is not available (`"available": false, "reason": "no_shares"`), and so does a Wikithon without two proposals to compare (`no_pairs`). The report says in plain words what the check found, above the groups; the command says so when the proposals look no more alike than chance; and the wiki shows that note above the groups ([extension](../mediawiki/README.md#4-review-the-groups)).

### Order and ids

Groups are numbered by size, largest first (`g1`), and groups of equal size by their earliest member. A group whose every member has a `personal_data`, `link` or `needs_care` flag comes after all the others, so a burst of spam is never `g1`. Members are listed earliest first: by `created` where it is given, then by position in the file. The tests check that the output does not depend on the order of the input lines when every response has a time, and that the `hash` backend gives the same file every time.

### Representatives

Each group shows up to three representatives, in their original words. The first is the medoid, the member with the highest total similarity to the others. Each further pick prefers an original language that is not shown yet, then the member that is close to the group centre but unlike the picks so far (maximal marginal relevance, with equal weight on both). A member flagged `duplicate`, `field_mismatch`, `personal_data`, `link` or `needs_care` is shown only when no other member is left, and then one without a screening flag comes first.

### Keywords and labels

Keywords come from class-based TF-IDF: each group is one document, and all unique voices together form one more, so words that every proposal uses score low. The text used for a proposal is the author's Indonesian where there is one, otherwise the dictionary rendering of a local language proposal (each known word replaced by its gloss, other words kept), otherwise the original text.

Terms are single words and pairs of adjacent words, after removing short lists of function words for Indonesian, Javanese and English (in [`textutil.py`](src/benang_merah/textutil.py)). Only terms used by at least two members count, so one long proposal cannot fill a group's keywords alone, and one person's words, such as the name of their street, never become a keyword. Proposals flagged `duplicate`, `personal_data`, `link` or `needs_care` give no words. A word written with a capital letter in the middle of a sentence, and never in lower case anywhere in the Wikithon, is taken for a name and left out, so "Andi Pratama" does not label a group about bullying even when three proposals name him. On equal scores a pair of words ranks before its single words ("ruang BK" rather than "ruang" and "BK"), and a word with the ending "-nya", "-ne" or "-e" counts as its stem when the stem is also used.

Each keyword is written with its language in `keyword_langs`: the language that most of the members using it wrote it in, where an author's own Indonesian version, or the dictionary's Indonesian rendering of a proposal in a local language, counts as Indonesian. The wiki marks each keyword with it, so that a screen reader reads a Javanese keyword as Javanese.

The label is the top three keywords, in the language that most members' keyword text is in, marked `"source": "auto"` so a curator can replace it. A keyword made only of words of the question, in any language the question is asked in, is left out of the label, though it stays among the keywords: every proposal answers the question, so its words do not tell one group from another. Words count as the question writes them, so "schools" in the question does not leave out "school". A group of two gets no label from its words (its `text` is empty) until a curator names it: in a pair, a word that two members share may still point at the two of them. Its keywords are still listed. A larger group whose members share no keyword, or only words of the question, gets no label either.

Other local languages have no list of function words yet, so for a proposal without an Indonesian version or dictionary words, its keywords can include words like "and" or "the" in that language.

### Reading aids

Every excerpt shows the author's original words first. A reading aid is added only from the author's own Indonesian version (`"source": "author"`), otherwise from the dictionary as word glosses, "headword: gloss" for each known word in order (`"source": "dictionary"`), otherwise not at all. It is never a machine translation. The report prints the aid after the original, with a label that says where it comes from.

Excerpts quote only a few proposals of each group, so with a dictionary the result also holds `glosses`: the same word glosses for every proposal that may be quoted, by response id, whether an excerpt quotes it or not. A view that shows any proposal can then show its reading aid, as the proposal reader on the demo site does. A proposal flagged `personal_data`, `link`, `needs_care`, `unscreened_script` or `too_long` gets none, as it gets no quote. The headwords repeat a proposal's words in order, so a wiki keeps none of the glosses ([data format](../docs/data-format.md#glosses-for-every-proposal)).

A quote is cut after about 1,000 characters, at a space, and ends with "…" and `"truncated": true`. The model reads only the first 512 tokens of a text, so without the cut a long proposal could carry text that no step of the engine looked at into a quote. Words that [screening](#screening) found are replaced by `[…]` in the original and in the reading aid, and the excerpt says `"masked": true`. When screening finds something only in the Latin reading of a traditional script, it cannot point to those words in the script, so the excerpt is `[…]` alone, with `"masked": true` and no reading aid. The same goes for a proposal flagged `unscreened_script`, whose script screening cannot read word by word, and for one flagged `too_long`, which screening read only in part. Direction controls are left out of every quote. The proposal's page keeps the full text.

### Flags

Flags are suggestions for a human look. Nothing is deleted.

| Reason | Rule | What happens to the proposal |
|---|---|---|
| `empty` | No text in any field. | Listed only under `flags`. |
| `too_short` | The longest text has fewer words than `--min-words` (4). | Listed under `unique`, not grouped: a few words give the model too little to place a proposal. |
| `placeholder` | The title or a text is a form default or filler: a known default such as "Judul Jawaban" or "Write your answer here", a word typed to try the form such as "tes" or "asdf", no letters at all, or one character repeated. | When every text is filler, listed under `unique` and not grouped. A real proposal under a default title is grouped as usual. |
| `duplicate` | Same original language and a word sequence similarity of at least 0.9 with an earlier proposal, named in `duplicate_of`. Two texts over 1,000 words are compared on their first 1,000 words, once their lengths are close enough. Only pairs that could be that alike are compared, and the check stops at a limit on its work (see [Screening](#screening)). | Grouped, but shown as a representative only when nothing else is left. |
| `field_mismatch` | An `id`, `jv` or `en` field clearly reads as one of the other two: at least 3 function words of that language, and at least 3 times as many as of its own. | As for `duplicate`. |
| `personal_data` | A text has what looks like a phone number, an email address, a social media handle, a long ID number or a home address. | Grouped as usual. The words are masked in quotes (or, when only the Latin reading of a traditional script shows them, none of the proposal's words are quoted), the proposal is a representative only when no other member is left, and it gives no words to keywords or labels. |
| `link` | A text has a web address, a bare domain such as `contoh.id/daftar`, or a short link. | As for `personal_data`. |
| `needs_care` | A text has a word or phrase from the needs_care list. | As for `personal_data`. |
| `unscreened_script` | A text or title has script that [screening](#screening) cannot read word by word: Lontara or Makasar, or Balinese or Javanese written without spaces between words. | As for `personal_data`, but none of the proposal's words are quoted. |
| `too_long` | A text or title is longer than 20,000 characters, so the engine read it only that far (see [Screening](#screening)). | As for `unscreened_script`: grouped and counted on what was read, and none of the proposal's words are quoted. |
| `unreadable_script` | Half or more of the letters of every text fall in tokens the model does not know, after the scripts the engine reads are written in Latin letters (see [Traditional scripts](#traditional-scripts)). Only an ONNX model can raise it. | Listed under `unique`, not grouped: the model has nothing to compare. A person reads it. |

### Screening

`personal_data`, `link`, `needs_care`, `unscreened_script` and `too_long` do not judge or score anyone: they keep words from being quoted before a person has read them. Their `detail` names what kind of thing was found ("Has what looks like a phone number, masked in quotes.") and never repeats it. They are found with plain patterns in [`screen.py`](src/benang_merah/screen.py), in the text and title fields, since a wiki shows titles in its reading box:

- phone numbers: a number starting with `0` with 9 to 13 digits, such as a mobile number or a landline with its area code, `628` with 11 to 14 digits, or `+` with 8 to 15 digits;
- ID numbers: 15 or more digits, such as a NIK or a family card number;
- either may be written in groups of digits joined by spaces, a dot or a hyphen (or the dash a word processor puts in its place), with or without spaces around it (`0812 - 0000 - 1234`), or with an area code in brackets (`(031)0000123`), and is found right after a word too (`hp0812-0000-1234`). Groups after the first have three digits or more, so a date or a time is not read as one number, and a run of years (`2019 - 2020 - 2021 - 2022`) or of amounts (`Rp 10.000.000 - 200.000.000`) is left alone;
- email addresses, and social media handles such as `@nama_akun`;
- home addresses: a marker such as `Jl.`, `Gg.`, `Jalan` or `Gang` followed by a house number, `RT 02 RW 05`, `RT/RW` or `Blok C3`, together with the capitalised name before it and the street, number and area after it;
- links: anything starting with `http://`, `https://` or `www.`, and bare domains with a common ending such as `.com`, `.id` or `.ly`.

The `needs_care` list is a plain text file the community controls, one word or phrase per line. A trailing `*` matches any word that starts with it, and case, accents and hyphens do not matter. The engine ships a [short starting list](src/benang_merah/needs_care.txt) in Indonesian and English with a few insults, threats and words about self harm, and no slurs. It is a starting point, meant to be replaced: give the community's own list with `--needs-care FILE`. The result records how many entries the list had and its SHA-256 checksum, never the words.

The rules read a text as a person sees it. They skip format characters (Unicode category Cf), which are invisible or only change the direction text is shown in, such as the direction controls U+202A to U+202E and U+2066 to U+2069, the marks U+061C, U+200E and U+200F, zero width spaces and joiners, the word joiner and the soft hyphen. One of them inside a word, a number or a link hides nothing, and the mask covers it. The digits of every script count as 0 to 9.

A text in Balinese, Javanese, Lontara or Makasar script is screened twice, as written and in the Latin reading that matching uses ([Traditional scripts](#traditional-scripts)):

- As written, a phone or ID number in Balinese or Javanese digits is found and masked like any other. Javanese writes each number between two pada pangkat (꧇), so each group of a phone number can have its own pair. These scripts are often written without spaces, so for personal data and links every other character of them counts as a space: a number, a handle or a link right after a word in script is still found.
- The Latin reading finds what is written in the script's letters: a word from the needs_care list, an address marker such as Jl. or RT, a link with script in it. The engine cannot point to those words in the script and does not try to mask them. The proposal gets the usual flag, its `detail` says the match was found only in the Latin reading, and no excerpt quotes any of its words, not even the author's own version in another language.
- Some script cannot be read word by word even in Latin letters, and a proposal with it is flagged `unscreened_script`, grouped, counted and listed as usual, and never quoted, as above. Lontara and Makasar always: their reading loses final consonants, so most words of the starting list come back changed (goblok is read gobo) and are not found. Balinese and Javanese when they are written without spaces between words, which the reading gives as one long word, in which no word of the list is found: when the words of a text's reading in that script average four syllables (vowels) or more, or one of them has ten or more. Written in script by the engine's rules with spaces, the 2,501 sentences of NusaX (test and validation) and LoraxBench in Javanese, Balinese and Indonesian average at most 3.67 syllables a word, and no word of them has more than 9; written without spaces, every one of them meets the rule ([`scripts/unspaced_check.py`](scripts/unspaced_check.py)). Format characters are skipped first, so words kept apart only by a zero width space count as written together.

Quotes leave the direction controls out, so a quote shows its characters in the order the rules read them, and a right to left override cannot show a number or a word backwards.

Each rule takes time in proportion to the length of the text, so a text twice as long takes about twice as long to screen. On the laptop of [Speed and memory](#speed-and-memory), while it was busy with other work, a megabyte of one long word took 1.5 s and a megabyte of `jl jl jl`, an address marker over and over, 8 s. A test screens such texts within a time limit. The engine reads at most 20,000 characters of each text and title anyway. A longer one is read only that far, with a warning, and the proposal is flagged `too_long`: it is grouped and counted on what was read, and none of its words are quoted, since the rest went unscreened. The longest proposal of the synthetic Wikithon has 297 characters, and the longest sentence of NusaX 539.

On the synthetic Wikithon these rules flag exactly the nine entries that [data/synthetic/README.md](../data/synthetic/README.md) lists, with the expected reasons, and nothing else; a test checks this.

The duplicate check costs the most of these rules, since it compares proposals two at a time: its cost grows with the number of pairs, not only with their length. Until [#210](https://github.com/raulilma/benang-merah/issues/210) it compared every pair of proposals in one language whose lengths were close. Long proposals that use the same words in another order cost the most, since they pass every quick test and are still not copies: 4.1 ms of CPU time a pair on the laptop of [Speed and memory](#speed-and-memory), so that 1,300 of them took about an hour, the time a round gives each of its steps by default (`TIME_LIMIT` in the [runbook](../docs/runbook.md#4-write-the-settings)). Now the check first chooses the pairs to compare ([`duplicates.py`](src/benang_merah/duplicates.py)). At a similarity of 0.9, at most a tenth of all the words of two duplicates go unmatched. Cut the earlier one into one more piece than that, and at least one piece has no unmatched word in it or between its words, so the later proposal has that piece word for word. In a proposal of 13 words or more the pieces are four or five words long. The check keeps them in an index, looks up each run of words of a proposal, and compares it only with the earlier proposals it shares a piece with, earliest first, as before. So it flags exactly what comparing every pair flags: a test runs both on every input in the repository, on NusaX and on random sets. In CPU time on the same laptop, while it was busy with other work (load average between 32 and 41):

| Input | Proposals | Before | After |
|---|---:|---:|---:|
| Synthetic Wikithon | 72 | 6 ms | 6 ms |
| Recombined, as in [Speed and memory](#speed-and-memory) | 1,000 | 0.77 s | 0.17 s |
| Long proposals of the same 1,000 words | 500 | 8.5 min | 0.7 s |
| Long proposals of the same 1,000 words | 1,300 | about 58 min | 2.1 s |
| Long proposals of the same 1,000 words | 5,000 | about 14 h | 9.7 s |

The long proposals are the first 1,000 words of the synthetic Indonesian proposals, each time in another order. Before, each pair of them took about the same time, so the times before for 1,300 and 5,000 proposals are their 844,350 and 12,497,500 pairs at the 4.1 ms a pair measured for 500; they were not run.

Proposals can still be made to share many pieces, such as long texts of two or three words over and over, each time in another order, and then many pairs need a full comparison. So the check counts its work and stops at a limit (`WORK` in [`duplicates.py`](src/benang_merah/duplicates.py)). The costliest proposals found so far, 300 of 1,000 words made of three words, reach it after 17 s of CPU time on that laptop; the 5,000 long proposals above use about a tenth of it. The proposals the check did not get to are left without a `duplicate` flag, and the result counts them (`summary.responses_unchecked_for_duplicates`, see the [data format](../docs/data-format.md#output-clustersjson)). The report and the command say so, and the wiki tells curators above the flagged proposals.

What simple rules cannot catch:

- The language check knows only Indonesian, Javanese and English, through short lists of function words. A Sundanese proposal in the Javanese field, or a Balinese field written in Indonesian, is not caught, and a text with only a few function words cannot be judged.
- Duplicates are found by their words, so a proposal repeated in another language, or reworded, is not flagged; it usually joins the same group instead.
- The filler list knows the defaults in [`flags.py`](src/benang_merah/flags.py), for forms that ask for an answer or for a proposal ("Judul Usulan", "Write your proposal here"), and the texts given with `--placeholder`. A wiki with its own form defaults should add them.
- Screening knows only the patterns above. A phone number written in words, an address without a marker, a name, or a link with an unusual ending is not caught, and amounts such as 1.500.000 or years are left alone on purpose. The needs_care list catches only the words on it, in the forms written there, and it does not read context: "anjing" about a dog is flagged too. So every proposal still needs to be read by a person.
- The Latin reading of a script is only as good as the rules that make it. Balinese and Javanese lose an h at the start of a word (hajar is read ajar). A text written mostly with spaces, with only a few words run together, is still read word by word, and a word of the list inside such a run is missed; a short text of long words written with spaces can be taken for one without spaces, and then waits for a person. An entry written in script matches only text written the same way.
- `too_short` counts words. A short but clear proposal, such as "Hapus ranking kelas", is listed as a unique voice rather than grouped. Lower `--min-words` for a Wikithon that invites short proposals.

## Speed and memory

[`scripts/benchmark.py`](scripts/benchmark.py) times one whole grouping run in a fresh Python process, from start to the written file: imports, reading the input, loading the model, embedding, grouping, keywords and writing the JSON. Each input ran three times and the table shows the median. Peak memory is the largest resident set size of the process. The 1,000 responses are sentences of the synthetic proposals recombined with a fixed seed: they read as nonsense and only serve to time a larger input. Every run is in [`benchmarks/cpu.json`](benchmarks/cpu.json).

| Input | Responses | Texts embedded | Wall time | CPU time | Peak memory |
|---|---:|---:|---:|---:|---:|
| Synthetic Wikithon | 72 | 81 | 1.0 s | 1.4 s | 626 MB |
| 1,000 recombined | 1,000 | 1,166 | 7.6 s | 13.8 s | 685 MB |

Measured with `e5-small` on an Apple M3 Pro (12 logical cores) under macOS 26.5.2 on arm64, with CPython 3.12.13 (built with Clang 22.1.3), ONNX Runtime 1.32.0, NumPy 2.5.5 and SciPy 1.18.1. ONNX Runtime used 2 threads and the linear algebra libraries were asked to use 2, so CPU time can exceed wall time. Each text was encoded on its own, as the engine ships. Loading the model took a median of 0.35 s and 0.37 s. The Mac was shared with other work (load average 9.0 at the start and 8.6 at the end), so an idle machine may be a little faster. The three runs of each input wrote byte-identical files. In batches of 32, as the engine ran before [#28](https://github.com/raulilma/benang-merah/issues/28), the same inputs took 0.9 s and 6.3 s, with peaks of 648 MB and 692 MB, at a load average of 6.8 to 8.1.

This run predates the threshold rule of [#24](https://github.com/raulilma/benang-merah/issues/24): it grouped the synthetic Wikithon at 0.2076, in 19 groups with 20 unique voices. With that rule the engine chose 0.18 there, and formed 19 groups with 16 unique voices on this Mac; since the floor of [#109](https://github.com/raulilma/benang-merah/issues/109) it chooses 0.28 and forms 15 groups with 34 unique voices, flagging the same 9 proposals. The new search adds well under 0.1 s for 1,000 proposals, so the times above still hold. Of the CPU time of the 1,000 recombined proposals, the duplicate check took 0.77 s, measured under load; since [#210](https://github.com/raulilma/benang-merah/issues/210) it takes 0.17 s, so such a run takes a little less today.

### On x86

The same script ran on GitHub's standard Linux runner, through the hand-started [benchmark workflow](../.github/workflows/benchmark.yml): 2 threads, 4 logical cores, Linux 7.0 on x86_64, CPython 3.12.16 and the same package versions as on the Mac. The runners do not all have the same CPU. Six runs turned up three: two runs got an AMD EPYC 9V45, three an EPYC 9V74 and one an EPYC 7763. One of the three 9V74 runners wrote the same results as the 7763 rather than the other two, probably because it offered no AVX-512 (see the next section), so it has a file of its own:

| CPU | Input | Wall time | CPU time | Peak memory |
|---|---|---:|---:|---:|
| AMD EPYC 7763 ([run](benchmarks/cpu-linux-x86_64-epyc-7763.json)) | Synthetic Wikithon | 1.67 s | 2.59 s | 556 MB |
| | 1,000 recombined | 10.90 s | 20.24 s | 596 MB |
| AMD EPYC 9V45 ([run](benchmarks/cpu-linux-x86_64-epyc-9v45.json)) | Synthetic Wikithon | 0.95 s | 1.45 s | 557 MB |
| | 1,000 recombined | 4.32 s | 7.74 s | 601 MB |
| AMD EPYC 9V74 ([run](benchmarks/cpu-linux-x86_64-epyc-9v74.json)) | Synthetic Wikithon | 1.32 s | 2.00 s | 556 MB |
| | 1,000 recombined | 7.30 s | 13.38 s | 600 MB |
| AMD EPYC 9V74, the runner like the 7763 ([run](benchmarks/cpu-linux-x86_64-epyc-9v74-like-7763.json)) | Synthetic Wikithon | 1.85 s | 2.88 s | 557 MB |
| | 1,000 recombined | 12.14 s | 22.68 s | 596 MB |

Each text was encoded on its own, as on the Mac. Loading the model took a median of 0.58 s to 0.87 s. A shared cloud runner is not a small dedicated server, so read these as the order of magnitude on x86, not a promise for any particular machine: the same CPU name came with 7.3 s and with 12.1 s for the 1,000 proposals. These six runs predate the threshold rule of [#24](https://github.com/raulilma/benang-merah/issues/24). Eight later runs with it, on the CPUs in the next section, took 5.1 s to 11.0 s for the 1,000 proposals, with a peak of 586 MB, and the 20 x86 runs of [#69](https://github.com/raulilma/benang-merah/issues/69) took 4.0 s to 12.5 s, with peaks of 599 to 617 MB ([The same groups on any CPU](#the-same-groups-on-any-cpu)). On every Linux machine measured so far, a whole run with `e5-small` peaked under 620 MB; macOS counts memory differently, and on Apple silicon the peaks were 626 to 826 MB.

### Results on other CPUs

Each machine repeats its own result byte for byte, but the 8-bit models round a little differently on different CPUs. What decides it is the set of vector instructions the CPU offers ONNX Runtime, not the CPU's name. On 40 runners of the benchmark workflow so far, every runner with AVX-512 VNNI (AMD EPYC 9V45 and 9V74, Intel Xeon Platinum 8573C, Xeon 6973P-C and Xeon 6975P-C) produced exactly the same vectors, the runners with AVX2 but no AVX-512 (the AMD EPYC 7763, and EPYC 9V74 runners that offered no AVX-512) another set, Apple silicon (the Apple M3 Pro, and GitHub's Apple M1 runner) a third, and GitHub's Linux runner on 64-bit Arm a fourth. The vectors match the published reference vectors equally closely everywhere (lowest cosine 0.9966). Every result made with an ONNX model now records the CPU, those instructions and the ONNX Runtime version in `generator.settings.machine`.

Centring by language takes away what the proposals share, so what is left is small and the rounding weighs more. On the synthetic Wikithon the similarity of two proposals differs between the Mac and an x86 runner by a median of 0.0065 and at most 0.058, and between the two kinds of x86 runner by a median of 0.0007 and at most 0.029. Before [#24](https://github.com/raulilma/benang-merah/issues/24) that was enough to move the threshold itself: the search tried values at fixed distances from a prior that moved with the vectors, and kept the single best silhouette, which is nearly flat on this Wikithon. The rule of #24 ([Groups and the threshold](#groups-and-the-threshold)) chose 0.18 on every machine, and with the floor of [#109](https://github.com/raulilma/benang-merah/issues/109) every machine chooses 0.28. The columns with the floor replay the grouping on the vectors each machine saved (see below), which gives exactly what the engine gives on that machine:

| Machine | Before #24 | Groups | Unique voices | Rule of #24 | Groups | Unique voices | Borderline groups | With the floor | Groups | Unique voices | Borderline groups |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Apple M3 Pro | 0.2076 | 19 | 20 | 0.18 | 19 | 16 | 1 | 0.28 | 15 | 34 | 1 |
| AVX-512 VNNI runners: EPYC 9V45, EPYC 9V74, Xeon Platinum 8573C, Xeon 6975P-C | 0.1478 | 21 | 9 | 0.18 | 20 | 14 | 2 | 0.28 | 15 | 34 | 1 |
| AMD EPYC 7763 | 0.1781 | 20 | 14 | 0.18 | 20 | 14 | 2 | 0.28 | 15 | 34 | 1 |

With the rule of #24, all eight x86 runs formed the same groups; the two kinds of runner differed only in the third decimal of a few cohesion values. The Mac formed the same groups but one. `Sintetis_056` and `Sintetis_060`, whose similarity is 0.152 on the Mac and 0.180 or 0.181 on x86, formed a group of two on x86 and stayed unique voices on the Mac. On x86 that group was marked borderline, because a threshold 0.01 higher split it. Which groups carried the mark could differ too: the Mac marked a group of three that x86 left unmarked, and x86 marked a group of two that the Mac left unmarked.

With the floor, other pairs sit at the threshold. `Sintetis_029` and `Sintetis_057` (0.285 on the Mac, 0.273 on x86) form a pair on the Mac only, and `Sintetis_054` and `Sintetis_055` (0.271 on the Mac, 0.284 on x86) on x86 only; each pair is marked borderline where it forms. `Sintetis_038` is about as close to `Sintetis_037` as to `Sintetis_063` (0.302 and 0.301 on the Mac), so the rounding picks its partner: `Sintetis_037` on the Mac and the EPYC 7763, `Sintetis_063` on the VNNI runners. Neither of those pairs is marked, since both stay above 0.29. So now the two kinds of x86 runner differ in one pair too.

The synthetic Wikithon is one sample. [`scripts/threshold_scan.py`](scripts/threshold_scan.py) replays the grouping on the vectors each machine produced, saved in [`benchmarks/cross-cpu/`](benchmarks/cross-cpu/), for 400 random subsets of 44 to 67 of its proposals:

| In 400 random subsets | Rule before #24 | Rule of #24 | With the floor |
|---|---:|---:|---:|
| Same threshold on all three machines | 0% | 48% | 64% |
| Same groups on all three machines | 6% | 10% | 6% |
| Pairs of proposals grouped differently, Mac and AVX-512 VNNI, on average | 10.7 | 5.1 | 2.6 |
| Same, Mac and EPYC 7763 | 10.4 | 5.2 | 1.5 |
| Same, AVX-512 VNNI and EPYC 7763 | 4.7 | 2.0 | 1.1 |
| Proposals placed differently that sit in a borderline group | 55% | 58% | 68% |

So the rule of #24 halved the differences, and the floor, which leaves fewer pairs to link, halves them again, but neither removes them: fewer subsets come out exactly the same on all three machines with the floor than without. As long as the vectors differ, a proposal near the threshold can land on either side, and the mark only looks 0.01 either way. On large, crowded inputs it catches even less. On the 1,000 recombined proposals, stitched from the same few sentences, every kind of CPU chooses 0.33 with the floor, but no two neighbouring thresholds give the same groups, and of the 992 proposals grouped, 467 have a different set of group mates on the Mac than on a VNNI runner, only 126 of them in a borderline group, and 183 differ between the two kinds of x86 runner. Before the floor, every machine chose 0.27 there, and 674 proposals differed between the Mac and a VNNI runner. So with the 8-bit default a wiki gets the same result every time from its own server, a rerun elsewhere can move proposals near the threshold, and `generator.settings.machine` tells two such results apart. [`scripts/compare_groupings.py`](scripts/compare_groupings.py) compares two `clusters.json` files of the same Wikithon. A wiki that needs the same result on any machine can use the full precision file of the same model (next section).

### The same groups on any CPU

The same groups on every CPU need the same vectors on every CPU, or vectors so close that no merge sits between them. [#69](https://github.com/raulilma/benang-merah/issues/69) looked for them in two runs of the benchmark workflow, each on 12 runners at once, and on the Mac: 13 runners with AVX-512 VNNI, 7 with AVX2 only, 2 Apple M1 runners and 2 Linux runners on 64-bit Arm. It compared:

- the 8-bit file of `e5-small`, as the engine ships it;
- the 16-bit file of the same model, which ONNX Runtime runs on every one of these CPUs;
- its full precision file, with 32-bit weights;
- ONNX Runtime options on the 8-bit file. Deterministic compute changed no vector on any CPU. Turning the graph optimisations off changed the vectors on every CPU, and they still differed between the kinds: on the 1,000 recombined proposals up to 400 proposals were placed differently. On the Mac, three more options left every vector of the synthetic Wikithon as it was (KleidiAI kernels off, the `safe` kernel dispatch policy, and weight prepacking off); they were not run on the other CPUs.

Within each kind of CPU every file gave the same vectors, byte for byte, on every runner. Between the four kinds (a proposal is placed differently when its group mates differ between two kinds):

| | 8-bit (default) | 16-bit | Full precision |
|---|---:|---:|---:|
| Download | 135.4 MB | 252.4 MB | 487.4 MB |
| Largest difference in one coordinate of a vector | 0.062 | 0.0008 | 0.0000004 |
| Largest difference in the similarity of two proposals | 0.15 | 0.002 | 0.0000009 |
| Synthetic Wikithon, 67 proposals grouped: most placed differently | 7 | 0 | 0 |
| 400 random subsets of it: the same groups on all four kinds | 6% | 100% | 100% |
| 1,000 recombined, 992 grouped: most placed differently | 483 | 53 | 0 |

The 16-bit file closes most of the gap, but not all of it, and it is slower than the full precision file on every runner (14 to 43 s for the 1,000 recombined proposals). The full precision file is the one that gives the same groups everywhere. Its vectors are not the same byte for byte, but they differ only in the seventh decimal. On both inputs the closest that any merge of the clustering comes to a threshold the search tries, or to the steps either side where the borderline marks look, is 0.00003 to 0.00004, about fifty times the largest difference between two CPUs, and every kind of CPU chose the same threshold (0.28 and 0.32) and formed the same groups, in all 400 subsets as well. That is measured, not guaranteed: two CPUs could still disagree on a merge within a millionth of a threshold, or on a proposal as close to two others to within a millionth. None decided a group in these runs. The 16-bit file was grouped at the floor of the other two, and it left the registry again after these runs.

What the full precision file costs, with 2 threads, each the median of three whole runs as in [Speed and memory](#speed-and-memory), the two files one after the other on one machine:

| CPU | 8-bit: 1,000 recombined | Peak memory | Full precision: 1,000 recombined | Peak memory |
|---|---:|---:|---:|---:|
| AMD EPYC 9V45, AVX-512 VNNI | 4.2 s | 603 MB | 9.0 s | 966 MB |
| Intel Xeon 6973P-C, AVX-512 VNNI | 6.1 s | 600 MB | 10.3 s | 966 MB |
| Intel Xeon 6975P-C, AVX-512 VNNI | 6.2 s | 600 MB | 11.7 s | 966 MB |
| AMD EPYC 7763, AVX2 | 11.4 s | 599 MB | 18.2 s | 966 MB |
| AMD EPYC 9V74 without AVX-512 | 12.3 s | 599 MB | 19.1 s | 966 MB |
| GitHub's Linux runner on 64-bit Arm | 12.6 s | 586 MB | 30.8 s | 956 MB |
| Apple M1, GitHub's runner | 13.0 s | 826 MB | 26.6 s | 1,162 MB |
| Apple M3 Pro, shared with other work | 9.7 s | 703 MB | 19.5 s | 1,430 MB |

The full precision file takes 1.5 to 2.4 times as long, and about 365 MB more memory at its peak on Linux (956 to 983 MB in all, over both runs), 336 to 359 MB more on the M1 runner and 727 MB more on the Mac. The 72 synthetic proposals take 1.6 to 3.8 s instead of 0.9 to 2.5 s. One run of each file on each CPU is in [`benchmarks/full-precision/`](benchmarks/full-precision/).

That is not a small cost: 3.6 times the download, about 365 MB more memory, and about twice the time. So `e5-small` stays the default, and the registry offers the full precision file as `e5-small-fp32`, for a wiki that needs the same result on any machine: one that groups on whichever server is free, say, or wants anyone to be able to check a result on their own computer. It is the same model, read the same way; only the file differs. Its floors were measured as those of `e5-small` were: the 99th percentiles are 0.2771 centred and 0.8965 raw, which round to the same 0.28 and 0.90. Its similarities sit on the same scale, so it needs no steps of its own either: the search tries the same multiples of 0.01. On NusaX it groups as well as the 8-bit file (ARI 0.87 for both as shipped, focus languages, centred vectors). On the synthetic Wikithon it forms 15 groups with 33 unique voices on every CPU; of the 23 pairs of proposals that share one of its groups, 17 share the intended idea, against 18 or 19 of 21 for the 8-bit file, depending on the CPU ([evaluation](../docs/evaluation.md#the-same-groups-on-every-cpu)). Switching files changes the groups once, as any change of model does, so it is best chosen before the first round: `--model e5-small-fp32`, or `MODEL=e5-small-fp32` with `round.sh`.

The full precision vectors of the synthetic Wikithon from each kind of CPU are in [`benchmarks/cross-cpu/e5-small-fp32/`](benchmarks/cross-cpu/e5-small-fp32/), and `scripts/threshold_scan.py compare` replays them. The vectors of the 1,000 recombined proposals, 1.4 MB a file, are not kept here; the [benchmark workflow](../.github/workflows/benchmark.yml) saves them again (`models` names the files to compare, `runners` the machines).

## Embedding models

| Name | Upstream model | Size of vector | Pooling | ONNX file | Download | Licence |
|---|---|---|---|---|---|---|
| `e5-small` | [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) | 384 | mean, prefix `query: ` | 8-bit | 135.4 MB | MIT |
| `e5-small-fp32` | [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) | 384 | mean, prefix `query: ` | 32-bit | 487.4 MB | MIT |
| `minilm-l12` | [sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) | 384 | mean | 8-bit (unsigned) | 135.1 MB | Apache-2.0 |
| `labse` | [sentence-transformers/LaBSE](https://huggingface.co/sentence-transformers/LaBSE) | 768 | first token, dense layer with tanh | 16-bit | 957.0 MB | Apache-2.0 |
| `e5-base` | [intfloat/multilingual-e5-base](https://huggingface.co/intfloat/multilingual-e5-base) | 768 | mean, prefix `query: ` | 8-bit | 295.7 MB | MIT |
| `bge-m3` | [BAAI/bge-m3](https://huggingface.co/BAAI/bge-m3) | 1024 | first token | 8-bit | 586.8 MB | MIT |
| `e5-large` | [intfloat/multilingual-e5-large](https://huggingface.co/intfloat/multilingual-e5-large) | 1024 | mean, prefix `query: ` | 8-bit | 578.9 MB | MIT |
| `e5-large-instruct` | [intfloat/multilingual-e5-large-instruct](https://huggingface.co/intfloat/multilingual-e5-large-instruct) | 1024 | mean, with the task instruction | 32-bit | 2,253.1 MB | MIT |
| `arctic-l-v2` | [Snowflake/snowflake-arctic-embed-l-v2.0](https://huggingface.co/Snowflake/snowflake-arctic-embed-l-v2.0) | 1024 | first token | 16-bit | 1,151.2 MB | Apache-2.0 |
| `qwen3-600m` | [Qwen/Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) | 1024 | last token, with the task instruction | 16-bit | 1,211.9 MB | Apache-2.0 |
| `gte-base` | [Alibaba-NLP/gte-multilingual-base](https://huggingface.co/Alibaba-NLP/gte-multilingual-base) | 768 | first token | 16-bit | 645.1 MB | Apache-2.0 |
| `arctic-m-v2` | [Snowflake/snowflake-arctic-embed-m-v2.0](https://huggingface.co/Snowflake/snowflake-arctic-embed-m-v2.0) | 768 | first token | 16-bit | 630.3 MB | Apache-2.0 |
| `granite-97m` | [ibm-granite/granite-embedding-97m-multilingual-r2](https://huggingface.co/ibm-granite/granite-embedding-97m-multilingual-r2) | 384 | first token | 32-bit | 415.3 MB | Apache-2.0 |
| `mpnet-base` | [sentence-transformers/paraphrase-multilingual-mpnet-base-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-mpnet-base-v2) | 768 | mean | 8-bit | 287.8 MB | Apache-2.0 |
| `hash` | none | 512 | not a model | none | 0 | Apache-2.0 |

The ONNX files of the first six come from the `Xenova/...` conversions of these models. Those of `e5-large`, `e5-large-instruct` and `arctic-l-v2` come from the models' own authors, and `qwen3-600m`'s from `onnx-community`, which converts models for ONNX Runtime ([#147](https://github.com/raulilma/benang-merah/issues/147)). Of the smaller models of [#302](https://github.com/raulilma/benang-merah/issues/302), `arctic-m-v2`, `granite-97m` and `mpnet-base` use their authors' files, and `gte-base`, whose authors publish none, the conversion of `onnx-community`. Every file is pinned to a commit and checked against its SHA-256 before use; the details are in [`src/benang_merah/models.py`](src/benang_merah/models.py). The licence is the one the upstream model card declares.

`e5-small` is the default. The evaluation in #2 kept it: no other model fits a server with 2 vCPUs and beats it both on finding translations in NusaX and on grouping the synthetic Wikithon ([the numbers](../docs/evaluation.md#default-model)). The registry holds no grouping threshold for any model, so the automatic search starts from the data; the evaluation explains [why the NusaX value is not used as a start](../docs/evaluation.md#why-the-engine-does-not-start-from-it). It holds, for every model, a floor that no threshold goes below ([Groups and the threshold](#groups-and-the-threshold)), on centred and on raw vectors: 0.28 and 0.90 for `e5-small` and `e5-small-fp32`, 0.41 and 0.69 for `minilm-l12`, 0.28 and 0.48 for `labse`, 0.25 and 0.89 for `e5-base`, 0.23 and 0.64 for `bge-m3`, 0.26 and 0.90 for `e5-large` and `e5-large-instruct`, 0.23 and 0.54 for `arctic-l-v2`, 0.27 and 0.59 for `qwen3-600m`, 0.29 and 0.66 for `gte-base`, 0.20 and 0.55 for `arctic-m-v2`, 0.29 and 0.88 for `granite-97m`, 0.45 and 0.76 for `mpnet-base`, and 0.13 and 0.24 for `hash`. Next to each floor it holds how often pairs of different NusaX sentences reach it, in one language and in two, for the [chance check](#compared-with-chance). With its floor, no other model meets the criteria that chose the grouping rule: `mpnet-base` alone meets the one on unrelated proposals, but groups NusaX translations far worse. `bge-m3` and `e5-large-instruct` find more of the shared ideas of the synthetic Wikithon than `e5-small`, but also pair up more unrelated proposals ([the comparison](../docs/evaluation.md#the-other-models-each-with-its-own-floor)).

`e5-small-fp32` is the same model as `e5-small`, in its full precision file. The default 8-bit file rounds a little differently on different CPUs; the full precision file gave the same groups on every CPU measured, for 3.6 times the download, about 365 MB more memory and about twice the time. It is there for a wiki that needs the same result on any machine ([The same groups on any CPU](#the-same-groups-on-any-cpu)).

### Which file for which model

Each model uses the smallest export whose output still matches the upstream model run through [sentence-transformers](https://www.sbert.net/): the cosine similarity between the two vectors must be at least 0.98 on every test sentence. For E5 small and base and BGE M3 that is the default 8-bit file, and for E5 large the one 8-bit file its authors publish, made for CPUs with AVX-512 VNNI (`model_qint8_avx512_vnni.onnx`); its match was checked only on GitHub's runner, an AMD EPYC CPU that has those instructions. `e5-small-fp32` takes the full precision file of E5 small on purpose, for the same groups on every CPU. For MiniLM, the default 8-bit file falls short and the unsigned 8-bit file passes. For LaBSE, all three 8-bit files fall far short, so the registry uses the 16-bit file. Arctic Embed L 2.0's 8-bit files reach a cosine of only 0.973 (signed) and 0.976 (unsigned), and Qwen3 Embedding's 8-bit file only 0.58, so both use their 16-bit files too; Qwen3's keeps its weights in a second file next to the graph. The authors of E5 large instruct publish only a 32-bit file, also with its weights in a second file, which is why it is the largest download here (2,253.1 MB).

For the models of [#302](https://github.com/raulilma/benang-merah/issues/302), the order in which their files were tried was fixed in the issue before any run. MPNet's own signed 8-bit file, made for CPUs with AVX-512 VNNI like E5 large's, passes (0.996), and so does each of its other 8-bit files. GTE's 8-bit files reach a cosine of only 0.950 (signed) and 0.941 (unsigned), and Arctic Embed M 2.0's 0.954, so both use their 16-bit files. Granite's 8-bit files reach only 0.960 to 0.964, and its 16-bit conversion does not load in ONNX Runtime, so it uses IBM's 32-bit file, which at 390 MB is still smaller than either 16-bit file. EmbeddingGemma 2, the fifth model of #302, is not in the registry: each of its three exports asks for audio, image and video inputs next to the text, which the engine does not give.

In our test with the x86_64 build of ONNX Runtime 1.23.2, run under Rosetta 2 on Apple silicon, LaBSE's 16-bit file failed to load with the layer fusions turned on, so the engine runs LaBSE with basic graph optimisations only, and the other 16-bit files, of `arctic-l-v2`, `qwen3-600m`, `gte-base` and `arctic-m-v2`, the same way.

`bge-m3`, `arctic-l-v2`, `gte-base` and `arctic-m-v2` accept inputs of up to 8192 tokens, and `qwen3-600m` and `granite-97m` up to 32768. The engine truncates at 512 tokens to keep memory bounded on a small server; Wikithon proposals are usually far shorter than that.

`e5-large-instruct` and `qwen3-600m` read each text after a task instruction, in each model's own format: `Instruct: Given a proposal that a young person wrote for their region, find other proposals that put forward the same idea`, a new line, and `Query: ` (`Query:` for Qwen3) before the text. The wording is fixed in [#147](https://github.com/raulilma/benang-merah/issues/147), and no other wording was tried. Proposals are compared with each other, so every text gets the same instruction.

### The `hash` backend

`hash` is not a language model. It hashes words and character n-grams into a fixed-length vector, so it needs no download and gives the same result on every machine. The tests and CI use it. It only sees shared spelling: it cannot tell that proposals in two languages mean the same thing, so never use it for real grouping.

### Embedding text directly

```python
from benang_merah.embed import load_embedder

embedder = load_embedder("e5-small", threads=2)
vectors = embedder.encode(
    [
        "Sekolah perlu ruang konseling yang nyaman.",
        "Sekolah kudu nduwe ruang konseling sing kepenak.",
    ]
)
print(embedder.name, embedder.dim, vectors.shape)  # e5-small 384 (2, 384)
print(float(vectors[0] @ vectors[1]))  # cosine similarity: rows have length 1
```

`encode(texts, batch_size=1)` returns a float32 array with one row per text. Every row has length 1, so a dot product is a cosine similarity. By default each text is encoded on its own, so no vector depends on the other texts; a larger `batch_size` is faster but gives that up (see [One vector per response](#one-vector-per-response)). `threads` sets the number of ONNX Runtime threads; leave it out to let ONNX Runtime decide.

## Model files

Model files are downloaded on first use, never at import time. A download is written to a `.part` file, resumed from where it stopped if the connection drops, checked against its SHA-256, and only then moved into place. A file that is already in place, for example copied from another machine, is checked against its SHA-256 the first time it is used; a small `.verified` file next to it remembers its size and time, so it is hashed again only when it changes. A damaged file is downloaded again. `benang-merah models --fetch NAME` always checks the hash.

| Setting | Effect |
|---|---|
| `BENANG_MERAH_CACHE` | Folder for model files. Default: `~/Library/Caches/benang-merah/models` on macOS, `$XDG_CACHE_HOME/benang-merah/models` or `~/.cache/benang-merah/models` on Linux, `%LOCALAPPDATA%\benang-merah\models` on Windows. |
| `BENANG_MERAH_OFFLINE=1` or `HF_HUB_OFFLINE=1` | Never use the network. A missing, incomplete or damaged file stops the run with a message that says which one it is and how to get a good copy. |
| `HF_ENDPOINT` | Download from a Hugging Face mirror. |

Apart from these downloads the engine uses no network, and it sends no telemetry. ONNX Runtime 1.32 starts Microsoft's telemetry as soon as it is imported: on macOS it writes a device id and queues usage events for Microsoft's collector. So the engine sets `ORT_DISABLE_TELEMETRY=1` before the runtime can start, and turns the runtime's events off again for every session it creates (#87). A value you set yourself is kept.

Two entries can share files: `e5-small` and `e5-small-fp32` come from the same commit and share the tokenizer. Removing one keeps every file that another downloaded model still uses.

To fetch a model ahead of time, for example on a server that will later run offline, or to free the space again:

```python
from benang_merah.download import ensure_model, remove_model
from benang_merah.models import get_model

ensure_model(get_model("e5-small"))
remove_model(get_model("e5-small"))  # returns the bytes freed
```

### Closest proposals in other languages

For each proposal it compared, the engine records up to three proposals whose original language is another one, closest first, under `neighbours`: the response id, the language and the similarity, never the words. They let a reader who does not know a proposal's language find proposals in a language they do read that come close to it, in a group or not. [`neighbours.py`](src/benang_merah/neighbours.py) picks them from the same centred similarities the grouping uses; on equal similarities the earlier proposal wins.

Below a floor, two proposals are no closer than different sentences often are, so the engine records nothing rather than a neighbour that misleads. Each model has its floor in the registry: the 99th percentile of the similarity of different NusaX sentences in different languages, on the validation split, centred, rounded to 0.01 (0.28 for `e5-small`). The [evaluation](../docs/evaluation.md#closest-proposals-in-other-languages) explains the choice and measures how often the neighbours hold a translation. The output records `most`, `floor` and whether neighbours were `applied` in `generator.settings.neighbours`. The floor holds for centred vectors only, so with `--no-centre`, or below 20 proposals, no neighbours are recorded and the field is left out.

A proposal flagged `duplicate` gets neighbours, but is nobody's neighbour when the proposal it repeats was compared. Empty proposals, and proposals too short, only filler or in a script the model cannot read, have no neighbours and are nobody's.

## Tests

```sh
uv run pytest              # offline, with the hash backend
uv run ruff check && uv run ruff format --check && uv run mypy
```

The tests check the output against the clusters schema and the accounting rule in [`tools/validate_json.py`](../tools/validate_json.py), which also checks that every neighbour is a proposal that was grouped or listed as unique, the flags on the synthetic Wikithon, that `meta` never reaches the output, and that the output does not depend on input order. [`tests/fixtures/synthetic.hash.clusters.json`](tests/fixtures/synthetic.hash.clusters.json) is the `hash` backend's output for the synthetic Wikithon, kept so that any change to it shows up in review. After a deliberate change, write it again and read the diff:

```sh
BENANG_MERAH_UPDATE_GOLDEN=1 uv run pytest tests/test_pipeline.py
```

The ONNX parity test is opt in. It downloads each model, embeds four test sentences and compares the vectors with reference vectors made by sentence-transformers from the upstream weights. `--remove-models` deletes each model again after its test. With the default model, a second test checks that each of those sentences gets the same vector, byte for byte, alone and among the synthetic proposals, a third that the model reads Balinese and Javanese script only after the engine has written it in Latin letters, and a fourth that the synthetic Wikithon and the 40 proposals on unrelated topics give the counts of the chance check that the evaluation measured.

```sh
uv run pytest -m onnx --remove-models
```

The reference vectors are in [`tests/fixtures/reference_vectors.json`](tests/fixtures/reference_vectors.json), with the library versions that made them. [`scripts/make_reference.py`](scripts/make_reference.py) makes them again; it needs torch, so run it in a throwaway environment as its docstring shows.

## Licence

The engine is licensed under the [Apache License 2.0](../LICENSE). Each model keeps its own licence, listed above.
