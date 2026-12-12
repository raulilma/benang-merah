#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
#
# Remove Benang Merah from the development wiki as "Removing everything" in
# docs/runbook.md says, and check that nothing it kept is left: no
# benangmerah_ table, no result page or talk page, no revision of one, deleted
# or not, with its text, no consent log entry, change tag, curator or
# watchlist entry. smoke_removal.py runs the steps and reads the wiki's
# database to check. Scripts that it runs with BENANG_MERAH_DEV_REMOVED=1 see
# the wiki as it is once the extension is out of LocalSettings.php.
#
# Run it last, after smoke.sh, as CI does: it removes what smoke.sh leaves on
# the wiki, and checks first that there is some of each. It copies the wiki's
# data folder before it starts and puts it back when it ends, whatever
# happened, so the development wiki keeps Benang Merah; the copy needs as much
# free disk as that folder takes. Needs uv, or python3 with the jsonschema and
# rfc3339-validator packages, as smoke.sh does.
#
# Usage: [BENANG_MERAH_MEDIAWIKI=1.47] bash mediawiki/dev/smoke_removal.sh

set -euo pipefail

DEV="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$DEV/../.." && pwd)"
# shellcheck source=versions.sh
. "$DEV/versions.sh"
MW="$WORK/mediawiki"

if [ ! -f "$MW/LocalSettings.php" ]; then
	echo "[smoke-removal] No MediaWiki $MEDIAWIKI wiki yet: run mediawiki/dev/setup.sh first." >&2
	exit 1
fi
echo "[smoke-removal] Removing Benang Merah from MediaWiki $MW_VERSION"

saved="$WORK/data-before-removal"
rm -rf "$saved"
cp -a "$WORK/data" "$saved"
put_back() {
	rm -rf "$WORK/data"
	mv "$saved" "$WORK/data"
	echo "[smoke-removal] The wiki's data folder is as it was before the removal."
}
trap put_back EXIT

if command -v uv >/dev/null 2>&1; then
	python=(uv run --no-project --quiet --with jsonschema --with rfc3339-validator python)
else
	python=(python3)
fi
"${python[@]}" "$DEV/smoke_removal.py" --mw "$MW" --root "$ROOT" --work "$WORK"
