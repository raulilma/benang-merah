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

When the engine or the evaluation changes, update these files in the same pull request, so the site never shows a number that the repository cannot reproduce.

## Preview it

The pages load their data and scripts over HTTP, so open them through a local server rather than from disk. From the repository root:

```sh
python3 -m http.server --directory site 8000
```

Then open http://localhost:8000/ for Indonesian or http://localhost:8000/en/ for English.

## Rules the site keeps

- **No build step and no dependencies.** Plain HTML, CSS and ES modules, with system fonts.
- **Every request stays on the site.** The Content Security Policy in both pages allows only the site's own scripts, styles, images and data: no web fonts, analytics, trackers or CDNs.
- **The same claims in both languages.** A change to the text goes into both pages, and into both halves of `strings.js`.
- **Synthetic answers are labelled.** Every answer from the synthetic Wikithon carries a Synthetic tag, and the author's words come before any reading aid.
- **Accessible.** The pages aim at WCAG 2.2 AA. Before a pull request that changes the layout, check both pages in light and dark, at 320 px and 1280 px, with an accessibility checker such as axe, and with the keyboard alone.

## Publishing

[`.github/workflows/pages.yml`](../.github/workflows/pages.yml) publishes this folder to GitHub Pages on every push to `main` that changes `site/` or the workflow, and can also be started by hand.

## Licence

The code is under the [Apache License 2.0](../LICENSE) and the text under [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt). The NusaX sentences in `data/explorer.json` and the numbers derived from NusaX keep the CC BY-SA 4.0 licence of NusaX, with the attribution given on the pages.
