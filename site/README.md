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
| `data/layout.json` | [`eval/src/benang_merah_eval/layout.py`](../eval/src/benang_merah_eval/layout.py): positions on a flat picture before and after centring by language, for the language lens ([fields](../eval/README.md#layoutjson)) |

When the engine or the evaluation changes, update these files in the same pull request, so the site never shows a number that the repository cannot reproduce. When the synthetic result changes, also take the [pictures in the READMEs](#pictures-in-the-readmes) again.

## Preview it

The pages load their data and scripts over HTTP, so open them through a local server rather than from disk. From the repository root:

```sh
python3 -m http.server --directory site 8000
```

Then open http://localhost:8000/ for Indonesian or http://localhost:8000/en/ for English.

## Check it

[`tools/site-check/`](../tools/site-check/) loads both pages in a headless Chromium, in light and dark, at 320 px and 1280 px, first as loaded and then with every disclosure open and a toggle pressed in each interactive part. In the curator that toggle saves a revision, so the history shows its restore button. It fails when:

- axe-core finds a WCAG 2.0, 2.1 or 2.2 violation at level A or AA;
- text has less contrast than WCAG AA asks for: 4.5:1, or 3:1 for large text (24 px, or 18.66 px bold);
- a page logs a console error or throws an error;
- a page requests anything from outside the site;
- a page is wider than the window, so it scrolls sideways.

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

The code is under the [Apache License 2.0](../LICENSE) and the text under [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt). The NusaX sentences in `data/explorer.json` and `data/layout.json` and the numbers derived from NusaX keep the CC BY-SA 4.0 licence of NusaX, with the attribution given on the pages. The LoraxBench numbers in `data/evaluation.json` are derived from LoraxBench (CC BY 4.0) and its IndoNLI sentences (CC BY-SA 4.0), and are shared under CC BY-SA 4.0, with the attribution given on the pages.
