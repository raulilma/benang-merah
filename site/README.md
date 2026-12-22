# Demo site

The public demo at https://raulilma.github.io/benang-merah/, in Indonesian ([`index.html`](index.html)) and English ([`en/index.html`](en/index.html)), in a design called Tenun Suara (a weave of voices). It weaves the engine's result on the synthetic Wikithon into a loom, shows how the engine centres each language, lets a reader read proposals across languages, follows one proposal from the wiki and back, presents the evaluation and a NusaX explorer, and ends with the tool's limits and how to use it.

## What is here

| Path | What |
|---|---|
| `index.html`, `en/index.html` | The two pages. All prose is in the HTML, so the pages read without JavaScript; the files under `assets/` are listed under [The pages](#the-pages). |
| `assets/favicon.svg` | The tab icon. |
| `data/` | The data the pages read, below. |
| `share/` | The link preview cards (see [Link previews](#link-previews)). |
| `next/index.html`, `next/en/index.html` | Where the pages were built. They send a visitor on to the pages, with no script, and stay out of search engines. |

## Where the data comes from

The interactive parts take every number they show from these files:

| File | Made by |
|---|---|
| `data/synthetic.clusters.json` | The engine on the synthetic Wikithon, with the command under [Group proposals](../engine/README.md#group-proposals) |
| `data/evaluation.json` | A copy of [`eval/results/summary.json`](../eval/results/summary.json) |
| `data/explorer.json` | A copy of [`eval/results/explorer.json`](../eval/results/explorer.json) |
| `data/synthetic.proposals.json` | [`tools/site_loom.mjs`](../tools/site_loom.mjs), from the result and the synthetic proposals (below) |
| `data/layout.json` | [`eval/src/benang_merah_eval/layout.py`](../eval/src/benang_merah_eval/layout.py): positions on a flat picture before and after centring by language, for the language lens ([fields](../eval/README.md#layoutjson)) |

When the engine or the evaluation changes, update these files in the same pull request, so the site never shows a number that the repository cannot reproduce. When the synthetic result changes, also take the [pictures in the READMEs](#pictures-in-the-readmes) again.

## The pages

The pages were built at /next/ under [#58](https://github.com/raulilma/benang-merah/issues/58) and then took the place of the first design at the same addresses. Every address of a section of that first design still leads to the matching part of these pages, through an id on the element or an empty anchor just before it:

| First design | Indonesian | English |
|---|---|---|
| About the problem | `#tentang`, the opening | `#about`, the opening |
| The synthetic Wikithon, and each of its groups | `#wikithon`, the loom; `#grp-g1` and so on, the group's line in the summary | the same |
| The curator view | `#kurator`, the proposal reader | `#curator`, the proposal reader |
| The explorer | `#lintas-bahasa` | `#explorer`, Across languages |
| The evaluation, how it works, the limitations | `#evaluasi`, `#cara-kerja`, `#batasan` | `#evaluation`, `#how-it-works`, `#limitations` |
| The principles | `#prinsip`, how it works | `#principles`, how it works |
| The footer's data, licences and privacy | `#kaki-data`, `#kaki-lisensi`, `#kaki-privasi` | `#foot-data`, `#foot-licences`, `#foot-privacy` |

/next/ and /next/en/ now hold only a short page each that sends the visitor on to the page with a meta refresh, names it as the canonical address and keeps a `noindex` robots tag. A meta refresh cannot carry the part of an address after `#`, so a link to a section of a /next/ page lands at the top of its new page.

Their opening says what Benang Merah does, then what curators can do in the wiki today, with a link to the screenshot of the curator view in *How it works*; then that every proposal on them is synthetic, and what the engine does today, with a link to how often its groups are right. A paragraph on consent follows: by default, a real proposal is used only with its writer's yes, and a writer under 18 also needs a curator's record that a parent or guardian agreed, with a link to [the checklist before real proposals](../docs/before-real-data.md) in the page's language. The opening also has a button to try it and one to the source code, and lists the page's sections in reading order, each with its own address: the loom, the language lens, the proposal reader, how it works, the evaluation, the explorer across languages, the limitations, the design questions and how to use it.

Then comes the question the synthetic Wikithon asked. When the result says that its proposals look no more alike than chance, a note under the question says to read the suggested groups as weak hints. One more sentence says how groups that are mostly right can still be weak hints: the pair precision and recall of the evaluation's synthetic check, and how many close pairs the set holds against what chance would give. The numbers of the chance check are in a fold.

Under them is a loom drawn from the engine's synthetic result: each proposal is a thread, dyed and patterned by its original language; the red thread ties the proposals of each suggested group into a knot, with the group's name on a tag where it fits: its label, or, for a group the engine left without one, its plain name, such as "Group g3", as the extension shows it until a curator names it; a group that the engine marked as borderline carries the extension's mark, with its words for what to check, on its line in the summary below and on the cards of its knot and its threads, and where its tag hangs, the tag is outlined in dashes, as the extension draws the mark, with a line in the legend under the loom to say so, all as a hint about the grouping only; unique voices stay single threads, each with a small knot at its end. The tags of borderline groups are hung before any other, so on the synthetic result the dashed tag shows at every width. Under the legend, a note says why Balinese, Banjar, Buginese and Madurese have no proposals in the loom yet, and links to the roadmap and to the evaluation, which measures them.

Pointing at a thread, tapping it or reaching it with the keyboard shows the start of its author's words with the Synthetic tag, or a short note under the proposal's id when it [may not be quoted](#what-may-be-quoted), and a knot leads to its group's line in the summary under the loom, which opens first; the line links to each of the group's proposals in the proposal reader. A card opened from the keyboard stays on screen: where it opens under its row, on a narrow or zoomed screen, the page scrolls just enough to show it with its thread or knot, or, on a screen too short for both, the end of the thread and the top of the card. A pointer never scrolls the page. Without JavaScript, or until it runs, the page shows the same loom as a static picture, and a text summary of the groups is always there. The summary also says how the groups compare with the idea each synthetic proposal was written to carry: the pair precision and recall of the evaluation's synthetic check in `data/evaluation.json`, which must count the same groups and unique voices as the result.

Below it, the language lens shows the step that lets proposals gather by idea rather than by language. Every synthetic proposal the engine embeds is a mark, in its thread's dye and with a shape for its language, on a flat picture of the engine's vectors before and after it subtracts each language's mean vector, from `data/layout.json`; the red thread ties the proposals of each suggested group, so a reader can see where its members sat before the step. A switch moves the marks from one state to the other, at once when the reader asks for less motion, and pointing at a mark, tapping it or reaching it with the keyboard shows the start of its proposal with the Synthetic tag, or the same note as the loom when it may not be quoted, and lights up its group. Beside the picture are the shares of nearest neighbours in the same language before and after, and what chance would give; below it, the same two states for NusaX translations, a caution that a flat picture only approximates the engine's distances, and a table of each picture. Without JavaScript, both states are there as two pictures with all their text.

Below the lens, the proposal reader helps someone read a proposal written in a language they do not read, without putting words in anyone's mouth. It shows one synthetic proposal at a time: the author's words first, with the language named; the author's own versions in other languages, marked as the author's; the engine's dictionary glosses, labelled as a reading aid and never as a translation; then the proposals in other languages that the engine found closest to it (`neighbours`), each in its own author's words, with the similarity and one sentence on what the floor means. Above it, a note says where each of these appears in the wiki today: on `Special:BenangMerah`, the author's own Indonesian version for every reader, and the closest proposals for curators only, under each proposal of a group or of the unique voices; for every reader, the closest proposals only in the reading box on proposal pages, which is off by default; the glosses, only in the engine's report and on this site. Following one makes it the proposal being read. Each proposal has its own link, Back returns to the one read before, and in the list of every proposal the arrow keys, Home and End move between them. A proposal with no close neighbour says so, and one the engine did not compare says why. A proposal that [may not be quoted](#what-may-be-quoted) is quoted nowhere, as on the wiki: a note and its id stand in. Each page opens on a proposal written in another language than the page's, flagged for nothing, whose closest proposals include the most in the page's language, so its reader can read them. Without JavaScript, that proposal is there in full and every other one follows it in the list, read the same way.

After the reader, *How it works* follows one synthetic proposal from the wiki and back: written on the wiki, exported with only the proposals whose authors said yes, with a guardian's record as well for writers under 18, grouped on the organisation's own server, returned as a result page that points to proposals instead of copying them, and reviewed by curators, whoever the host wiki gives the right to curate, with the youth panel, once it forms, holding back changes to what contributors see. The curators' step shows the extension as a curator sees it, in a screenshot that loads only when the reader comes near it, so the first load stays light. Each step has an original drawing on the proposal's thread, names the code that does it and links to its docs, and its words say everything the drawing shows. Further down, after the limitations, *Design questions* shows two views that are not built, one for contributors and one for juries, as pencil sketches on squared paper under a "Sketch, not built" label, drawn from the synthetic result with every proposal tagged Synthetic. Beside each sketch are the questions young people would answer before anything is built, and what is not known yet. Neither section needs JavaScript.

Then *Evaluasi* (The evaluation) shows how often the engine's model matches a sentence to its translation, in two charts, NusaX and LoraxBench, with a row per language: the share it matches first among all the candidates, with its interval where the evaluation gives one, and the spelling-only baseline beside it. A language that is not measured gets a row that says why, and a language that only LoraxBench measures carries a caution when spelling alone does as well. Each chart has a table with the same numbers, open when scripts do not run. After the charts, the synthetic Wikithon shows how the engine as shipped groups proposals that share an idea in different words: its pair precision and recall side by side, its pair F1 with its interval, how many pairs it forms among proposals on unrelated topics, and how many close pairs the synthetic set holds against what chance gives. Then *Lintas bahasa* (Across languages) is the NusaX explorer: one sentence at a time, its translations around the Indonesian original, closer the more alike the model finds them, tied to it by the red thread when the model finds the original first and broken when it finds another sentence first. The values of its rings read along a slot of the circle that no language takes, so they never sit among the dots. Each language's name takes the nearest place to its dot that covers no dot, value or other name and keeps 1.5 px clear of the other names; it crosses a thread only when nothing else fits, and then a paper edge round its letters keeps the thread under them. Its script and data load only when the reader comes within two screens of it, and until then the page keeps the room the live explorer takes, so nothing moves when it comes; without them the first sentence stays as a table.

*Batasan* (Limitations) then lists what the tool itself cannot do yet, from the prototype that has not met a real Wikithon to the flags that are only guesses; the limits of the numbers stay beside the numbers. After the design questions, *Memakainya* (Using it) gives the four ways in: the checklist for a host wiki, the engine on a laptop, the guide to running it on a wiki, and how to contribute. Both sections, the opening and the footer are written by hand in each page, with no number a tool would have to keep in step.

| Path | What |
|---|---|
| `assets/tokens.css` | The design tokens: colour, type, space and motion, light and dark. |
| `assets/site.css` | Styles of both pages. |
| `assets/icons.svg` | The icons drawn for the project. Open the file in a browser to see them all. |
| `assets/weave.js` | Lays the loom out from the result, for the page and for the tool below. |
| `assets/quoting.js` | Decides whether a proposal may be quoted, for the loom, the lens and the tools below. |
| `assets/loom.js` | Draws the live loom, weaves it once on load and answers pointer, touch and keyboard. |
| `assets/strings.js` | Every text of the loom, in both languages. |
| `assets/result.js` | Reads the engine's result and the proposals' first words once, for the loom and the lens. |
| `assets/woven/` | The loom's end state as static pictures in one, two and three rows. Written by the tool below. |
| `data/synthetic.proposals.json` | The original language and first words of each synthetic proposal that may be quoted, for the cards. Written by the tool below. |
| `assets/lens.css` | Styles of the language lens. |
| `assets/lens.js` | Makes the lens live: the switch, the move between the two states, and the cards. |
| `assets/lens-strings.js` | Every text of the lens, in both languages. |
| `assets/reader.css` | Styles of the proposal reader. |
| `assets/reader.js` | Shows one proposal of the reader at a time and moves between them. |
| `assets/reader-strings.js` | Every text of the reader, in both languages. Only the tool below reads it: the page shows what the tool wrote. |
| `assets/how.css` | Styles of *How it works* and the design sketches. |
| `assets/how-strings.js` | Every text of both sections, in both languages. No page script loads it; the tool below does. |
| `assets/mediawiki-curate-id.png`, `assets/mediawiki-curate-en.png` | The extension as a curator sees it, for *How it works*: copies of the screenshots the extension's CI takes into `docs/img`, made by the tool below, since Pages publishes only this folder. |
| `assets/evidence.css` | Styles of the evaluation and the explorer. |
| `assets/evidence.js` | Starts the evaluation and the explorer: folds the charts' tables away and loads the explorer when the reader comes near it. |
| `assets/across.js` | Draws the live explorer and answers buttons, pointer, touch and keyboard. Loaded only near its section. |
| `assets/evidence-strings.js` | Every text of the evaluation and the explorer, in both languages. |
| `assets/evidence-view.js` | The explorer's sentence, result and table, built the same way for the page and for its tool. |

[`tools/site_loom.mjs`](../tools/site_loom.mjs) writes the generated files, and the question, the engine's note when the result says that its proposals look no more alike than chance ([`chance`](../docs/data-format.md#compared-with-chance), with the sentence on groups that are mostly right and still weak hints, and its numbers in a fold), the legend with its note on the languages that have no proposals yet, and the text summary between the `loom:start` and `loom:end` markers of both pages, from `data/synthetic.clusters.json` and [`data/synthetic/responses.jsonl`](../data/synthetic/responses.jsonl), with the same layout code as the page, and the pair precision and recall from `data/evaluation.json`. After a change to any of these files, or to `weave.js`, `strings.js`, `tokens.css` or the picture's rules in `site.css`, run it from the repository root and commit what it writes:

```sh
node tools/site_loom.mjs
```

The site workflow runs it with `--check`, which fails when a file is out of date.

[`tools/site_lens.mjs`](../tools/site_lens.mjs) writes the language lens between the `lens:start` and `lens:end` markers of both pages, from `data/layout.json` and `data/synthetic.clusters.json`: both pictures as inline SVG, the NusaX pictures, the numbers, the legends and the tables. The shares of nearest neighbours by the engine's own distances come from `layout.json`; what chance would give, and the shares on the picture, are computed from the points, and the tool stops if they disagree with what `layout.json` says. After a change to either file, or to `lens-strings.js`, run it the same way and commit what it writes:

```sh
node tools/site_lens.mjs
```

The site workflow runs it with `--check` too.

[`tools/site_reader.mjs`](../tools/site_reader.mjs) writes the proposal reader between the `reader:start` and `reader:end` markers of both pages: the words from [`data/synthetic/responses.jsonl`](../data/synthetic/responses.jsonl), and the dictionary glosses of every proposal that may be quoted (`glosses`) and the closest proposals (`neighbours`) from `data/synthetic.clusters.json`. It stops when the two disagree, for example on a proposal's language, on a proposal with text that the result does not place, or on a neighbour in the proposal's own language or below the floor. After a change to either file, or to `reader-strings.js`, run it the same way and commit what it writes:

```sh
node tools/site_reader.mjs
```

The site workflow runs it with `--check` like the others.

[`tools/site_how.mjs`](../tools/site_how.mjs) writes *How it works* between the `how:start` and `how:end` markers of both pages, and the design sketches between `probes:start` and `probes:end`, from `data/synthetic.clusters.json`. The proposal that the diagram follows and the contributor sketch shows is one of the largest group, written in a local language, with its author's own Indonesian version where there is one; the jury sketch shows the three largest groups, each with one proposal in its original words first. Only proposals that may be quoted are shown. It also copies the curator screenshots from `docs/img` into `assets/`, and with `--check` fails when a copy differs from its source. After a change to that file, to `how-strings.js` or to those screenshots, run it the same way and commit what it writes:

```sh
node tools/site_how.mjs
```

The site workflow runs it with `--check` as well.

[`tools/site_evidence.mjs`](../tools/site_evidence.mjs) writes the charts, their tables, captions and notes between the `results:start` and `results:end` markers, and the explorer's first sentence between `across:start` and `across:end`, in both pages, from `data/evaluation.json` and `data/explorer.json`. The synthetic Wikithon's scores come from the evaluation's choice of grouping rule, [`eval/results/rules.json`](../eval/results/rules.json) (the shipped rule is its `floor`), which no page loads; the tool stops when its precision, recall or groups differ from the synthetic check in `data/evaluation.json`, or when its chance check counts other close pairs, about another number by chance or another verdict than the engine's own in `data/synthetic.clusters.json`. When the engine's says the proposals look no more alike than chance, the sentence on it links to the note above the loom. Every number comes from those files, and the sentences of the captions that depend on the numbers (where spelling finds as many, where the model leads most) are decided from them. After a change to any of these files, to `evidence-strings.js` or `evidence-view.js`, run it from the repository root and commit what it writes:

```sh
node tools/site_evidence.mjs
```

The site workflow runs it with `--check` too. Both charts draw the model's interval for each language, and the tables give the baseline's as well: for NusaX, `top1_interval` next to `top1` in each model's `retrieval_by_language.<language>.centred.mean`, with its confidence in `bootstrap.confidence` at the top of `evaluation.json`; for LoraxBench, `interval` next to `top1`, with its confidence in `loraxbench.bootstrap`. A chart whose data has no intervals draws none and its caption says so. The tool stops with a message when the data no longer fits a sentence it writes, for example when only some languages have an interval.

### What may be quoted

One function, `mayQuote` in [`assets/quoting.js`](assets/quoting.js), decides whether a proposal's words may be shown, and everything on the pages that shows them asks it: the loom's and the lens's cards in the page, and the proposal reader, the design sketches and the loom's data file that the tools below write. A proposal may be quoted when the engine's result places it, in a group or among the unique voices, and holds nothing back: no flag that waits for a person to read the proposal first (`personal_data`, `link`, `needs_care`, `unscreened_script` or `too_long`, see [docs/data-format.md](../docs/data-format.md#flags)) and no masked quote. Otherwise none of its words are shown, not even masked ones: a short note and the proposal's id stand in. The rule reads only the result, so it holds for any result the pages are pointed at. On the cards, the words come only from the proposals' own data, never from the result's quotes, so a proposal whose author opted out after the result was made shows its id and a note that its words are not in the page's data; the reader's tool refuses such a pair of files.

### Link previews

A link to either page, shared in a chat app, an email or a social post, shows a card: a picture of 1200 by 630 pixels, the page's title and its description. The picture is drawn from the loom: every thread of the engine's synthetic result, dyed and patterned by its original language, the red thread with the knot of each suggested group, and the unique voices with their small knots, under the project's name and one line about what it does. A "Synthetic data" label sits beside the name, and the counts of synthetic proposals, groups and unique voices run along the foot. Each page has its own card, in its own language.

| Path | What |
|---|---|
| `share/benang-merah-id.png`, `share/benang-merah-en.png` | The cards: indexed PNGs of at most 256 colours, about 48 KB each. |

[`tools/site_share.mjs`](../tools/site_share.mjs) draws each card as an HTML page, with the loom's own layout code, from `data/synthetic.clusters.json` and `data/synthetic.proposals.json`, the colours of `assets/tokens.css`, the woven picture's rules in `assets/site.css` and the knot of `assets/icons.svg`. It renders that page in Google Chrome headless, one pixel per CSS pixel and in sRGB, and stores it as an indexed PNG that carries the SHA-256 of the HTML in a text chunk. It also writes the Open Graph and Twitter card tags between the `share:start` and `share:end` markers in the head of both pages: the title and description repeat the page's own, and the picture's alternative text describes the loom with the same counts as the page. After a change to any of these files, to a page's title or description, or to `weave.js` or `strings.js`, run it from the repository root and commit what it writes. It needs Google Chrome or Chromium, and looks in the usual places unless `CHROME_PATH` names one:

```sh
node tools/site_share.mjs
```

The site workflow runs it with `--check`, which needs no browser. The check fails when the tags are out of date; when a card was drawn from other data than its page shows now, which the digest in the card tells; when a tag points to a file that does not exist, that is not the 1200 by 630 pixels the tags say, or that is larger than 100 KB; or when `og:url` is not the page's own address. The browser never reads these tags, only the apps that show link previews do, so the pages still request nothing outside the site.

**Why these addresses.** A link preview needs absolute addresses, and a chat app keeps showing a card for a link long after it was shared. The cards live in `share/`, at https://raulilma.github.io/benang-merah/share/benang-merah-id.png and https://raulilma.github.io/benang-merah/share/benang-merah-en.png, and `og:url` names each page's own address, https://raulilma.github.io/benang-merah/ and https://raulilma.github.io/benang-merah/en/. These addresses did not change when the pages moved from /next/, so a card shared while they were built still shows. The titles and descriptions follow whatever the pages say.

## Preview it

The pages load their data and scripts over HTTP, so open them through a local server rather than from disk. From the repository root:

```sh
python3 -m http.server --directory site 8000
```

Then open http://localhost:8000/ for Indonesian or http://localhost:8000/en/ for English.

## Check it

[`tools/site-check/`](../tools/site-check/) loads both pages in a headless Chromium, in light and dark, at 320 px and 1280 px, first as loaded and then with every disclosure open: the language lens shows its picture after centring with its first proposal lit, the proposal reader moves to the closest proposal to the one it shows first, and the first thread of the loom takes the focus, so both cards show. Before that second run it scrolls to each part that loads only when the reader comes near, such as the explorer (marked `data-lazy`), waits until it is drawn, and steps the explorer to a sentence with a broken thread. It fails when:

- axe-core finds a WCAG 2.0, 2.1 or 2.2 violation at level A or AA;
- text has less contrast than WCAG AA asks for: 4.5:1, or 3:1 for large text (24 px, or 18.66 px bold);
- a page logs a console error or throws an error;
- a page requests anything from outside the site;
- a page is wider than the window, so it scrolls sideways, also at 320 px with the browser's text size at 150%, as a reader with low vision may set it;
- a part that loads on scrolling never gets ready;
- a page has a `noindex` robots tag, or loads more than 250 KB on first load, or more than 40 KB of scripts, gzipped as GitHub Pages serves them;
- /next/ or /next/en/ no longer sends a visitor on to its page with a meta refresh, names that page as canonical and keeps out of search engines;
- in the explorer's picture, at any of its sentences, a language's name comes closer than 1 px to another name, a dot, the centre or a value of the scale, as drawn or with every name in bold as when chosen, at 320, 360, 375, 390, 414, 768 or 1280 px wide.

[`.github/workflows/site.yml`](../.github/workflows/site.yml) runs it on every pull request that changes `site/`. To run it yourself you need Node.js 20 or newer, and Python 3 to serve the site. From the repository root:

```sh
cd tools/site-check
npm ci
npx playwright-core install --only-shell chromium
npm run check
```

The third command downloads Chromium's headless shell once. To use a Chromium you already have, skip it and set `CHROMIUM_PATH` to its executable. The check lives outside `site/`, so nothing of it is published.

`npm run quoting` checks [what may be quoted](#what-may-be-quoted) on a changed copy of the synthetic data, made in a temporary folder and deleted at the end, so nothing of it is committed. It takes seven proposals that the result quotes freely and keeps each back one way: flagged `personal_data`, `link`, `needs_care`, `unscreened_script` or `too_long`, quoted masked, or opted out after the result was made. The first six also get a dictionary gloss. The tools then write the loom's data, the lens, the reader and the sketches into the copy, and the check fails if a word or gloss of those six appears in what they wrote, if the reader does not show each with its id and a note, or if the tools accept proposals without the opted out one. Then, in a headless Chromium and with the loom's data from before the change, it fails if a card of the loom or the lens shows the words of any of the seven instead of its id and a note. A proposal that may be quoted must still show its words on both cards and its gloss in the reader. The site workflow runs it after the check above.

axe-core leaves the contrast of text over the decorative layers, like the thread lines and dots, for review. So the check measures the contrast of all text itself: every line of text, SVG text and generated content such as counters and list markers included, against everything painted behind it, semi-transparent backgrounds and the fills of SVG shapes too. A failure names the element, both colours and the ratio. Each run also prints its lowest ratio, and the check ends with the lowest in each colour scheme, so a colour change that brings text close to the line shows before it fails. Borders, box shadows and background images are not part of the measurement; if you put text over one of those, look at its contrast yourself.

## Pictures in the READMEs

[`tools/site_screenshots.py`](../tools/site_screenshots.py) takes the pictures of this site that the top-level READMEs show, `docs/img/site-id.png` and `docs/img/site-en.png`. It serves this folder on a local port, opens each page in a headless Chromium 1280 px wide, in the light scheme and with reduced motion, and keeps its opening, from the top of the title and the box beside it to the end of the loom once the live loom is drawn, reduced to 256 colours. It stops if a page logs an error. From the repository root, with the path to a Chromium headless shell, such as the one the [check](#check-it) installs:

```sh
uv run --no-project --with playwright==1.64.1 --with pillow==12.3.0 \
    python tools/site_screenshots.py --browser PATH/TO/chrome-headless-shell
```

## Rules the site keeps

- **No build step and no dependencies.** Plain HTML, CSS and ES modules, with system fonts.
- **Every request stays on the site.** The Content Security Policy in both pages allows only the site's own scripts, styles, images and data: no web fonts, analytics, trackers or CDNs.
- **The same claims in both languages.** A change to the text goes into both pages, and into both halves of `strings.js`.
- **Synthetic proposals are labelled.** Every proposal from the synthetic Wikithon carries a Synthetic tag, and the author's words come before any reading aid.
- **Accessible.** The pages aim at WCAG 2.2 AA. The [check](#check-it) runs axe and measures the contrast of all text on both pages in light and dark, at 320 px and 1280 px, on every pull request that changes the site. Before one that changes the layout, also use both pages with the keyboard alone.

## Publishing

[`.github/workflows/pages.yml`](../.github/workflows/pages.yml) publishes this folder to GitHub Pages on every push to `main` that changes `site/` or the workflow, and can also be started by hand.

## Licence

The code is under the [Apache License 2.0](../LICENSE) and the text under [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt). The NusaX sentences in `data/explorer.json` and `data/layout.json` and the numbers derived from NusaX keep the CC BY-SA 4.0 licence of NusaX, with the attribution given on the pages. The LoraxBench numbers in `data/evaluation.json` are derived from LoraxBench (CC BY 4.0) and its IndoNLI sentences (CC BY-SA 4.0), and are shared under CC BY-SA 4.0, with the attribution given on the pages.
