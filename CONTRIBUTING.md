# Contributing to Benang Merah

[Bahasa Indonesia](CONTRIBUTING.id.md)

Thank you for wanting to help. Benang Merah is small and young, so the most useful contributions right now are questions, careful reading and honest feedback, especially from people who write in or work with Indonesia's local languages. You do not need GitHub or English: see [Without GitHub](#without-github).

## Ground rules

1. **Never add real policy proposals written by young people.** Not in issues, tests, fixtures, screenshots or examples, and not paraphrased either. Use [`data/synthetic/`](data/synthetic/) or write new examples that are clearly marked as synthetic. If you find real personal data anywhere in this repository, report it privately (see [SECURITY.md](SECURITY.md), or write to the maintainer as [Without GitHub](#without-github) describes) instead of opening a public issue.
2. **Read the [principles](docs/principles.md) first.** Their safety floor stays fixed. The rest is a draft that the youth panel and the host wiki can change, but until they do, a change that profiles people, hides a proposal, sends text to a third-party service or presents generated text as someone's words will not be merged, however useful it looks. [GOVERNANCE.md](GOVERNANCE.md) says who decides what.
3. **Be kind.** Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md).

## Without GitHub

You do not need GitHub, or English, to help. Language experts and the people who run Wikithons know things this repository cannot learn any other way, and what they give is credited just like code.

What helps most:

- **Your language.** Synthetic proposals written the way young people in your region write, invented rather than copied from a real Wikithon; a short list of everyday function words the engine should skip in your language (it has lists only for Indonesian, Javanese and English, see [keywords and labels](engine/README.md#keywords-and-labels)); words with Indonesian glosses, like the [Javanese list](data/synthetic/dictionary.tsv) of the synthetic Wikithon.
- **How Wikithons really work.** Corrections to what the [README assumes](README.md#why): which languages proposals come in, how many there are, and how they are read and turned into a policy brief.
- **Reading.** Where a group label or keyword makes no sense in your language, or where the Indonesian documents are unclear or stiff.

How it works:

1. Write to the maintainer through the contact details on [raulilma.com](https://raulilma.com), in Indonesian, English or your own language. A message or a document is fine, whichever is easier for you.
2. The maintainer turns what you send into a pull request, shows you what will be published before it is, and asks you to agree to the [licence](#licences).
3. You are credited by name, or by the name you choose, in the pull request, in the commit and next to what you made, such as the README of a dataset or a word list. If you would rather not be named, say so.

For a bigger piece of work that the project asks you for, such as a set of synthetic proposals in your language, what you will do, how you are credited and any payment are agreed in writing before you start.

If you are under 18, please talk to a parent or guardian before you write, and copy them in: the maintainer replies to both of you. Whatever your age, never send a real proposal, yours or anyone else's.

## Writing style

- Plain, warm English or Indonesian. British spelling in English text (organisation, labelled).
- No em dashes, en dashes or other dash punctuation, and no hyphen with spaces around it used as a dash. Use commas, colons, parentheses, or "to" for ranges. Hyphens inside compound words are fine.
- Language keys follow BCP 47: `id`, `en`, `jv`, `ban`, `bjn`, `bug`, `sas`, `mak` and so on (see [docs/data-format.md](docs/data-format.md#language-codes)).

## What each folder holds

| Path | What |
|---|---|
| [`engine/`](engine/) | Grouping engine and command line tool (Python, ONNX Runtime on CPU) |
| [`eval/`](eval/) | Cross-language evaluation on NusaX and LoraxBench, and CPU timings ([findings](docs/evaluation.md)) |
| [`mediawiki/`](mediawiki/) | MediaWiki extension and a development wiki |
| [`site/`](site/) | Public demo site |
| [`data/synthetic/`](data/synthetic/) | Synthetic Wikithon for tests and the demo |
| [`schema/`](schema/) | JSON Schemas for the input and the result |
| [`docs/`](docs/) | [Data format](docs/data-format.md), [principles](docs/principles.md), [roadmap](docs/roadmap.md), [decision records](docs/decisions/README.md), [evaluation](docs/evaluation.md), [related work](docs/related-work.md), [checklist for a host wiki](docs/compatibility.md), [runbook for the wiki's team](docs/runbook.md), [guide for curators](docs/curator-guide.md) |
| [`tools/`](tools/) | Repository checks, the [site check](tools/site-check/) and the script that takes the picture of the demo in the [README](README.md) |

## Checks

Each part has its own workflow, which runs when a pull request touches that part:

- `engine/`: lint, type checks and tests on Python 3.11 and 3.13;
- `eval/`: lint, type checks, the offline tests and the checksums of the NusaX files;
- `mediawiki/`: the extension's checks on PHP 8.1 and 8.3, lint of the development wiki's scripts, and on the development wiki the smoke test and a check of the extension's views in Vector 2022 and MinervaNeue at 320 px and 1280 px, with axe-core for WCAG 2.2 A and AA and a contrast measurement of their text;
- `site/`: both pages in a headless browser, with axe-core for WCAG 2.2 A and AA, a contrast measurement of all text, and no console errors, requests outside the site or sideways scrolling; [`site/README.md`](site/README.md#check-it) says how to run it yourself.

A separate workflow, [`audit.yml`](.github/workflows/audit.yml), checks every lock file against public advisories (pip-audit for `engine/uv.lock` and `eval/uv.lock`, `composer audit` for the extension's development tools, `npm audit` for the site check) when a lock file changes and every Monday.

Every pull request also runs these four checks, so run them locally before you push:

```sh
python3 tools/check_text.py
python3 tools/check_links.py
uv run --no-project --with jsonschema --with rfc3339-validator python tools/validate_json.py
python3 tools/check_versions.py
```

Each part of the project has its own tests and instructions:

- engine: [`engine/README.md`](engine/README.md)
- evaluation: [`eval/README.md`](eval/README.md), with the findings in [`docs/evaluation.md`](docs/evaluation.md)
- MediaWiki extension and development wiki: [`mediawiki/README.md`](mediawiki/README.md)
- demo site: [`site/README.md`](site/README.md)

## Issues and pull requests

- One issue per change. Say what is wrong or missing and why it matters.
- One pull request per issue, with `Closes #N` in the description. Describe what changed, how you tested it (real commands, real numbers) and any limits.
- Once the youth panel exists, a pull request that changes the principles or what contributors see waits for its review ([how](GOVERNANCE.md#how-it-can-block-a-change)).
- Keep commits small and meaningful.
- Numbers in documentation must come from a run whose script and output are in the repository.

## Releases

A release takes one pull request and one tag:

1. In a pull request, set the new version in `engine/src/benang_merah/__init__.py`, `eval/pyproject.toml`, `mediawiki/BenangMerah/extension.json` and `CITATION.cff` (with `date-released`), and add its notes to [`CHANGELOG.md`](CHANGELOG.md) under `## 1.2.3 (2026-12-31)`. `python3 tools/check_versions.py` checks that the four agree, and `python3 tools/build_release.py dist` builds what the release would hold.
2. Once it is merged, tag the merge commit `v1.2.3` and push the tag. The [release workflow](.github/workflows/release.yml) checks that the versions match the tag, builds the files on GitHub's runner, attests them and makes a draft release with the notes.
3. Read the draft, then publish it.

## Licences

By contributing you agree that your contribution is released under the licence of the part you changed: Apache 2.0 for code, GPL 2.0 or later for `mediawiki/`, CC BY-SA 4.0 for documentation and data. This holds for contributions sent without GitHub too, and the maintainer checks it with you before publishing anything.
