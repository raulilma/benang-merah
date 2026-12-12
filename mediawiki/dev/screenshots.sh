#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
#
# Take the screenshots in docs/img from the development wiki, with a headless
# Chromium in a throwaway profile. screenshots.py says what each one shows.
#
# Run setup.sh first. For the pictures, a curator marks the example's group as
# a priority and moves Vector's Tools and Appearance menus into the header,
# which the wiki remembers; at the end the wiki gets back the database it had
# before, so a11y.sh and smoke.sh can run on it next. CI takes the pictures in
# the accessibility job on MediaWiki 1.43 and keeps them as an artifact.
#
# Playwright drives the Chromium headless shell that npx playwright-core
# install --only-shell chromium puts in Playwright's cache, from
# tools/site-check, whose playwright-core has the same version; set
# CHROMIUM_PATH to use another Chromium headless shell.
#
# Usage: bash mediawiki/dev/screenshots.sh [folder for the pictures, docs/img by default]

set -euo pipefail

DEV="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$DEV/../.." && pwd)"
# The pictures come from the default MediaWiki 1.43 wiki unless
# BENANG_MERAH_MEDIAWIKI says otherwise.
# shellcheck source=versions.sh
. "$DEV/versions.sh"
MW="$WORK/mediawiki"
out="${1:-$ROOT/docs/img}"

if [ ! -f "$MW/LocalSettings.php" ]; then
	echo "[screenshots] No MediaWiki $MEDIAWIKI wiki yet: run mediawiki/dev/setup.sh first." >&2
	exit 1
fi
before="$WORK/data.before-screenshots"
if [ -e "$before" ]; then
	echo "[screenshots] $before is left from a run that did not finish: move it back to $WORK/data, or delete it." >&2
	exit 1
fi
mkdir -p "$WORK/logs"
# The wiki's database as it is now, to put back at the end.
cp -a "$WORK/data" "$before"

port="$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')"
base="http://127.0.0.1:$port"
# opcache's JIT stays off: on PHP 8.1 it crashes this server partway through
# serving MediaWiki's ResourceLoader, a PHP bug (#162).
php -d opcache.jit=disable -S "127.0.0.1:$port" -t "$MW" >"$WORK/logs/screenshots-server.log" 2>&1 &
server=$!
stop() {
	kill "$server" 2>/dev/null || true
	wait "$server" 2>/dev/null || true
	rm -rf "$WORK/data"
	mv "$before" "$WORK/data"
}
trap stop EXIT

python3 - "$base" <<'EOF'
import sys, time, urllib.request
for _ in range(100):
    try:
        urllib.request.urlopen(sys.argv[1] + "/api.php?action=query&format=json", timeout=5)
        break
    except Exception:
        time.sleep(0.2)
else:
    raise SystemExit("[screenshots] The web server did not start.")
EOF

echo "[screenshots] MediaWiki $MW_VERSION on $base"
uv run --no-project --quiet --with playwright==1.65.2 --with pillow==12.3.0 \
	python "$DEV/screenshots.py" --base "$base" --work "$WORK" --out "$out" --browser "${CHROMIUM_PATH:-}"
