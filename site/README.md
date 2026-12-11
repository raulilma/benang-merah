# Demo site

The public demo at https://raulilma.github.io/benang-merah/, in Indonesian ([`index.html`](index.html)) and English ([`en/index.html`](en/index.html)). It explains the problem, shows the engine's result on the synthetic Wikithon, simulates the curator view, lets readers explore NusaX sentences across languages, and presents the evaluation.

## What is here

| Path | What |
|---|---|
| `index.html`, `en/index.html` | The two pages. All prose is in the HTML, so the pages read without JavaScript. |
| `assets/main.js` | Loads the data and starts the interactive parts. |
| `assets/wikithon.js` | The synthetic Wikithon and the simulated curator view. |
| `assets/explorer.js` | The NusaX explorer. |
| `assets/evaluation.js` | The tables and charts of the evaluation. |
| `assets/strings.js` | Every text the scripts show, in both languages. |
| `assets/lib.js` | Small helpers the scripts share. |
| `assets/style.css` | Styles, light and dark. |
| `data/` | The data the pages read, below. |

## Where the data comes from

The interactive parts take every number they show from these files:

| File | Made by |
|---|---|
| `data/synthetic.clusters.json` | The engine on the synthetic Wikithon, with the command under [Group responses](../engine/README.md#group-responses) |
| `data/evaluation.json` | A copy of [`eval/results/summary.json`](../eval/results/summary.json) |
| `data/explorer.json` | A copy of [`eval/results/explorer.json`](../eval/results/explorer.json) |

When the engine or the evaluation changes, update these files in the same pull request, so the site never shows a number that the repository cannot reproduce. When the synthetic result changes, also take the [pictures in the READMEs](#pictures-in-the-readmes) again.

## The new design at /next/

[`next/`](next/) holds the pages of the new design, Tenun Suara (a weave of voices), in Indonesian ([`next/index.html`](next/index.html)) and English ([`next/en/index.html`](next/en/index.html)). They are built step by step under [#58](https://github.com/raulilma/benang-merah/issues/58), keep a `noindex` robots tag until they replace the pages above, and link nowhere from them yet.

Their hero is a loom drawn from the engine's synthetic result: each proposal is a thread, dyed and patterned by its original language; the red thread ties the proposals of each suggested group into a knot, with the group's label on a tag where it fits; unique voices stay single threads, each with a small knot at its end. Pointing at a thread, tapping it or reaching it with the keyboard shows the start of its author's words with the Synthetic tag, and a knot leads to its group in the current demo. Without JavaScript, or until it runs, the page shows the same loom as a static picture, and a text summary of the groups is always there.

| Path | What |
|---|---|
| `next/index.html`, `next/en/index.html` | The two pages. |
| `next/assets/tokens.css` | The design tokens: colour, type, space and motion, light and dark. |
| `next/assets/site.css` | Styles of the /next/ pages. |
| `next/assets/icons.svg` | The icons drawn for the project. Open the file in a browser to see them all. |
| `next/assets/weave.js` | Lays the loom out from the result, for the page and for the tool below. |
| `next/assets/loom.js` | Draws the live loom, weaves it once on load and answers pointer, touch and keyboard. |
| `next/assets/strings.js` | Every text of the loom, in both languages. |
| `next/assets/woven/` | The loom's end state as static pictures in one, two and three rows. Written by the tool below. |
| `next/data/synthetic.proposals.json` | The original language and first words of each synthetic proposal, for the cards. Written by the tool below. |
| `next/assets/evidence.css` | Styles of the two evidence sections, below. |
| `next/assets/evidence.js` | Starts the evidence sections: folds the results tables away and loads the explorer when the reader comes near it. |
| `next/assets/across.js` | Draws the live explorer and answers buttons, pointer, touch and keyboard. Loaded only near its section. |
| `next/assets/evidence-strings.js` | Every text of the evidence sections, in both languages. |
| `next/assets/evidence-view.js` | The explorer's sentence, result and table, built the same way for the page and for its tool. |

[`tools/site_loom.mjs`](../tools/site_loom.mjs) writes the generated files, and the question, legend and text summary between the `loom:start` and `loom:end` markers of both pages, from `data/synthetic.clusters.json` and [`data/synthetic/responses.jsonl`](../data/synthetic/responses.jsonl), with the same layout code as the page. After a change to either file, or to `weave.js`, `strings.js`, `tokens.css` or the picture's rules in `site.css`, run it from the repository root and commit what it writes:

```sh
node tools/site_loom.mjs
```

The site workflow runs it with `--check`, which fails when a file is out of date.

Two sections follow the loom. *Seberapa baik hasilnya* (How well it works) draws the evaluation as two charts, NusaX and LoraxBench, with a row per language: the share of sentences whose right match the engine's model finds first, with its interval where the evaluation gives one, and the spelling-only baseline beside it. A language that is not measured gets a row that says why, and a language that only LoraxBench measures carries a caution when spelling alone does as well. Each chart has a table with the same numbers, open when scripts do not run. *Lintas bahasa* (Across languages) is the NusaX explorer: one sentence at a time, its translations around the Indonesian original, closer the more alike the model finds them, tied to it by the red thread when the model finds the original first and broken when it finds another sentence first. Its script and data load only when the reader comes near; without them the first sentence stays as a table.

[`tools/site_evidence.mjs`](../tools/site_evidence.mjs) writes the charts, their tables, captions and notes between the `results:start` and `results:end` markers, and the explorer's first sentence between `across:start` and `across:end`, in both pages, from `data/evaluation.json` and `data/explorer.json`. Every number comes from those files, and the sentences of the captions that depend on the numbers (where spelling finds as many, where the model leads most) are decided from them. After a change to either file, to `evidence-strings.js` or `evidence-view.js`, run it from the repository root and commit what it writes:

```sh
node tools/site_evidence.mjs
```

The site workflow runs it with `--check` too. The evaluation gives no interval for NusaX yet, so that chart draws none and says so. When it does, as `interval` (or `top1_interval`) next to `top1` in `retrieval_by_language.<language>.centred.mean`, with its confidence in `bootstrap.confidence` at the top of `evaluation.json`, as LoraxBench keeps its own in `loraxbench.bootstrap`, run the tool again: the chart draws them and its caption and table say what they are. The tool stops with a message when the data no longer fits a sentence it writes.

## Preview it

The pages load their data and scripts over HTTP, so open them through a local server rather than from disk. From the repository root:

```sh
python3 -m http.server --directory site 8000
```

Then open http://localhost:8000/ for Indonesian or http://localhost:8000/en/ for English, and http://localhost:8000/next/ or http://localhost:8000/next/en/ for the new design.

## Check it

[`tools/site-check/`](../tools/site-check/) loads both pages and both /next/ pages in a headless Chromium, in light and dark, at 320 px and 1280 px, first as loaded and then with every disclosure open and a toggle pressed in each interactive part. In the curator that toggle saves a revision, so the history shows its restore button; on a /next/ page the first thread of the loom takes the focus, so its card shows. Before that second run it scrolls to each part that loads only when the reader comes near, such as the explorer (marked `data-lazy`), waits until it is drawn, and steps the explorer to a sentence with a broken thread. It fails when:

- axe-core finds a WCAG 2.0, 2.1 or 2.2 violation at level A or AA;
- text has less contrast than WCAG AA asks for: 4.5:1, or 3:1 for large text (24 px, or 18.66 px bold);
- a page logs a console error or throws an error;
- a page requests anything from outside the site;
- a page is wider than the window, so it scrolls sideways;
- a part that loads on scrolling never gets ready;
- a /next/ page has no `noindex` robots tag, or loads more than 250 KB on first load, or more than 40 KB of scripts, gzipped as GitHub Pages serves them.

[`.github/workflows/site.yml`](../.github/workflows/site.yml) runs it on every pull request that changes `site/`. To run it yourself you need Node.js 20 or newer, and Python 3 to serve the site. From the repository root:

```sh
cd tools/site-check
npm ci
npx playwright-core install --only-shell chromium
npm run check
```

The third command downloads Chromium's headless shell once. To use a Chromium you already have, skip it and set `CHROMIUM_PATH` to its executable. The check lives outside `site/`, so nothing of it is published.

axe-core leaves the contrast of text over the decorative layers, like the thread lines and dots, for review. So the check measures the contrast of all text itself: every line of text, SVG text and generated content such as counters and list markers included, against everything painted behind it, semi-transparent backgrounds and the fills of SVG shapes too. A failure names the element, both colours and the ratio. Each run also prints its lowest ratio, and the check ends with the lowest in each colour scheme, so a colour change that brings text close to the line shows before it fails. Borders, box shadows and background images are not part of the measurement; if you put text over one of those, look at its contrast yourself.

## Pictures in the READMEs

[`tools/site_screenshots.py`](../tools/site_screenshots.py) takes the pictures of this site that the top-level READMEs show, `docs/img/site-id.png` and `docs/img/site-en.png`. It serves this folder on a local port, opens each page in a headless Chromium 1280 px wide, in the light scheme and with reduced motion, and keeps the synthetic Wikithon from its question to the end of its first group, reduced to 256 colours. It stops if a page logs an error. From the repository root, with the path to a Chromium headless shell, such as the one the [check](#check-it) installs:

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

The code is under the [Apache License 2.0](../LICENSE) and the text under [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt). The NusaX sentences in `data/explorer.json` and the numbers derived from NusaX keep the CC BY-SA 4.0 licence of NusaX, with the attribution given on the pages. The LoraxBench numbers in `data/evaluation.json` are derived from LoraxBench (CC BY 4.0) and its IndoNLI sentences (CC BY-SA 4.0), and are shared under CC BY-SA 4.0, with the attribution given on the pages.
