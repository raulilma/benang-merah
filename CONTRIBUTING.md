# Contributing to Benang Merah

Thank you for wanting to help. Benang Merah is small and young, so the most useful contributions right now are questions, careful reading and honest feedback, especially from people who write in or work with Indonesia's local languages.

## Ground rules

1. **Never add real answers written by young people.** Not in issues, tests, fixtures, screenshots or examples, and not paraphrased either. Use [`data/synthetic/`](data/synthetic/) or write new examples that are clearly marked as synthetic. If you find real personal data anywhere in this repository, open a private report (see [SECURITY.md](SECURITY.md)) instead of a public issue.
2. **Read the [principles](docs/principles.md) first.** A change that profiles people, hides an answer, sends text to a third-party service or presents generated text as someone's words will not be merged, however useful it looks.
3. **Be kind.** Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md).

## Writing style

- Plain, warm English or Indonesian. British spelling in English text (organisation, labelled).
- No em dashes, en dashes or other dash punctuation, and no hyphen with spaces around it used as a dash. Use commas, colons, parentheses, or "to" for ranges. Hyphens inside compound words are fine.
- Language keys follow BCP 47: `id`, `en`, `jv`, `ban`, `bjn`, `bug`, `sas`, `mak` and so on (see [docs/data-format.md](docs/data-format.md#language-codes)).

## Checks

Each part has its own workflow, which runs when a pull request touches that part:

- `engine/`: lint, type checks and tests on Python 3.11 and 3.13;
- `eval/`: lint, type checks, the offline tests and the checksums of the NusaX files;
- `mediawiki/`: the extension's checks on PHP 8.1 and 8.3, and the development wiki's smoke test.

Every pull request also runs these two checks, so run them locally before you push:

```sh
python3 tools/check_text.py
uv run --no-project --with jsonschema --with rfc3339-validator python tools/validate_json.py
```

Pull requests that touch `site/` also run the demo site check in a headless browser: axe-core for WCAG 2.2 A and AA, requests outside the site, console errors and sideways scrolling, on both pages in light and dark at 320 px and 1280 px. It needs Node.js 20 or newer and Python 3; [`site/README.md`](site/README.md#check-it) says how to run it.

Each part of the project has its own tests and instructions:

- engine: [`engine/README.md`](engine/README.md)
- evaluation: [`eval/README.md`](eval/README.md), with the findings in [`docs/evaluation.md`](docs/evaluation.md)
- MediaWiki extension and development wiki: [`mediawiki/README.md`](mediawiki/README.md)
- demo site: [`site/README.md`](site/README.md)

## Issues and pull requests

- One issue per change. Say what is wrong or missing and why it matters.
- One pull request per issue, with `Closes #N` in the description. Describe what changed, how you tested it (real commands, real numbers) and any limits.
- Keep commits small and meaningful.
- Numbers in documentation must come from a run whose script and output are in the repository.

## Licences

By contributing you agree that your contribution is released under the licence of the part you changed: Apache 2.0 for code, GPL 2.0 or later for `mediawiki/`, CC BY-SA 4.0 for documentation and data.
