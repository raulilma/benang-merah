#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
#
# Check the accessibility of Benang Merah's views on the development wiki:
# start PHP's built-in web server on a free localhost port, have a11y.py write
# a synthetic Wikithon and check each of the extension's views in a headless
# Chromium with tools/site-check/wiki.mjs (axe-core for WCAG 2.0, 2.1 and 2.2
# at levels A and AA, the contrast of all text, and the width of every part,
# in Vector 2022 and MinervaNeue at 320 and 1280 px), and stop the server
# again, whether the checks pass or not. a11y.py says what it checks.
#
# Run setup.sh first, with the same BENANG_MERAH_MEDIAWIKI. Needs uv, or
# python3 with the jsonschema and rfc3339-validator packages, as smoke.sh
# does, and Node.js 20 or newer with, in tools/site-check, npm ci, then
# npx playwright-core install --only-shell chromium (or CHROMIUM_PATH set to a
# Chromium or Chromium headless shell).
#
# Usage: [BENANG_MERAH_MEDIAWIKI=1.47] bash mediawiki/dev/a11y.sh

set -euo pipefail

DEV="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$DEV/../.." && pwd)"
# shellcheck source=versions.sh
. "$DEV/versions.sh"
MW="$WORK/mediawiki"

if [ ! -f "$MW/LocalSettings.php" ]; then
	echo "[a11y] No MediaWiki $MEDIAWIKI wiki yet: run mediawiki/dev/setup.sh first." >&2
	exit 1
fi
if [ ! -d "$ROOT/tools/site-check/node_modules/axe-core" ]; then
	echo "[a11y] No axe-core yet: run npm ci in tools/site-check first." >&2
	exit 1
fi
mkdir -p "$WORK/logs"

port="$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')"
base="http://127.0.0.1:$port"
php -S "127.0.0.1:$port" -t "$MW" >"$WORK/logs/a11y-server.log" 2>&1 &
server=$!
stop() {
	kill "$server" 2>/dev/null || true
	wait "$server" 2>/dev/null || true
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
    raise SystemExit("[a11y] The web server did not start.")
EOF

echo "[a11y] MediaWiki $MW_VERSION on $base"
if command -v uv >/dev/null 2>&1; then
	python=(uv run --no-project --quiet --with jsonschema --with rfc3339-validator python)
else
	python=(python3)
fi
"${python[@]}" "$DEV/a11y.py" --base "$base" --mw "$MW" --root "$ROOT" --work "$WORK"
