# Security policy

[Bahasa Indonesia](SECURITY.id.md)

Benang Merah is designed to run on servers that hold writing by young people, many of them under 18. Security problems and privacy leaks are taken seriously.

## Reporting a problem

Please **do not** open a public issue for a vulnerability or for personal data you found in this repository.

Report it privately through GitHub: open the repository's **Security** tab and choose **Report a vulnerability**. This creates a private advisory that only the maintainer can see. If you do not use GitHub, write to the maintainer through the contact details on [raulilma.com](https://raulilma.com), in Indonesian or English, and say that it is a security report.

Useful details: what you found, where (file, page or endpoint), how to reproduce it, and what an attacker could do with it. Never include real personal data in the report; describe it instead.

You can expect a first reply within seven days. Once a fix is ready, the advisory is published with credit to you, unless you prefer not to be named.

## Dependencies and releases

- Every lock file is checked against public advisories when it changes and every Monday ([`audit.yml`](.github/workflows/audit.yml)).
- Every GitHub Action is pinned by its commit SHA and kept current by Dependabot.
- From 0.2.0 on, release files are built from the tag on GitHub's runner, each with a signed build provenance attestation. [`CHANGELOG.md`](CHANGELOG.md) says how to check a file you downloaded.

## Scope

- The engine in `engine/`.
- The MediaWiki extension in `mediawiki/BenangMerah/`, including permission checks, CSRF protection on curator actions, output escaping and the export script.
- The demo site in `site/`.
- Real personal data accidentally committed anywhere in the repository.

The development wiki under `mediawiki/dev/` is for local use only and is not meant to be exposed to the internet.
