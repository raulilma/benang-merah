#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
#
# Check the one command for a grouping round, mediawiki/round/round.sh, on
# the development wiki: smoke_round.py runs it as a wiki admin would and
# checks what each round did. On the MediaWiki 1.43 wiki, rounds export,
# group and save the synthetic Wikithon; on the 1.47 wiki, which has no
# Semantic MediaWiki, a round stops at the export and saves nothing.
#
# Run setup.sh first, with the same BENANG_MERAH_MEDIAWIKI. The rounds use
# the engine that setup.sh installed and the model it downloaded, with no
# network. Needs uv, or python3 with the jsonschema and rfc3339-validator
# packages, as smoke.sh does.
#
# Usage: [BENANG_MERAH_MEDIAWIKI=1.47] bash mediawiki/dev/smoke_round.sh

set -euo pipefail

DEV="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$DEV/../.." && pwd)"
# shellcheck source=versions.sh
. "$DEV/versions.sh"
MW="$WORK/mediawiki"

if [ ! -f "$MW/LocalSettings.php" ]; then
	echo "[smoke-round] No MediaWiki $MEDIAWIKI wiki yet: run mediawiki/dev/setup.sh first." >&2
	exit 1
fi
echo "[smoke-round] round.sh on MediaWiki $MW_VERSION"

if command -v uv >/dev/null 2>&1; then
	python=(uv run --no-project --quiet --with jsonschema --with rfc3339-validator python)
else
	python=(python3)
fi
smw=--with-smw
if [ -z "$SMW_VERSION" ]; then
	smw=--without-smw
fi
"${python[@]}" "$DEV/smoke_round.py" --mw "$MW" --root "$ROOT" --work "$WORK" "$smw"
