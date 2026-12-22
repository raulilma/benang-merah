#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
#
# Check the accessibility of Benang Merah's views on the development wiki:
# start PHP's built-in web server on a free localhost port, have a11y.py write
# a synthetic Wikithon and check each of the extension's views in a headless
# Chromium with tools/site-check/wiki.mjs (axe-core for WCAG 2.0, 2.1 and 2.2
# at levels A and AA, the contrast of all text, and the width of every part,
# in Vector 2022 and MinervaNeue at 320 and 1280 px), and stop the server
# again, whether the checks pass or not. If the server stops during the check,
# it is started again, and the output says how it stopped. a11y.py says what
# it checks.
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
server_log="$WORK/logs/a11y-server.log"
: >"$server_log"

port="$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')"
base="http://127.0.0.1:$port"

# PHP's built-in web server, with opcache's JIT off. opcache counts this
# server as a web server, so it runs the JIT wherever php.ini turns it on, as
# setup-php does in CI for PHP 8, and on PHP 8.1 code that the JIT compiled
# crashed the server partway through the check (#162). Should the server stop
# all the same, serve says how, in the output and in its log, and starts it
# again, up to ten times; wiki.mjs loads again a view that got no answer.
serve() {
	# shellcheck disable=SC2046 # jobs -p gives process ids, one word each
	trap 'kill $(jobs -p) 2>/dev/null || true; wait; exit 0' TERM
	local php status how starts=1
	while :; do
		php -d opcache.jit=disable -S "127.0.0.1:$port" -t "$MW" >>"$server_log" 2>&1 &
		php=$!
		status=0
		wait "$php" || status=$?
		if [ "$status" -gt 128 ]; then
			how="process $php was killed by signal $(kill -l "$status") ($((status - 128)))"
		else
			how="process $php exited with status $status"
		fi
		if [ "$starts" -gt 10 ]; then
			echo "[a11y] PHP's web server stopped: $how; not starting it again after ten restarts." | tee -a "$server_log" >&2
			return 1
		fi
		echo "[a11y] PHP's web server stopped: $how; starting it again." | tee -a "$server_log" >&2
		starts=$((starts + 1))
		sleep 1
	done
}
serve &
server=$!
stop() {
	kill "$server" 2>/dev/null || true
	wait "$server" 2>/dev/null || true
	local stops
	stops="$(grep -c "^\[a11y\] PHP's web server stopped:" "$server_log" || true)"
	if [ "$stops" -eq 1 ]; then
		echo "[a11y] PHP's web server stopped once during the check; its log is $server_log." >&2
	elif [ "$stops" -gt 1 ]; then
		echo "[a11y] PHP's web server stopped $stops times during the check; its log is $server_log." >&2
	fi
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
smw=--with-smw
if [ -z "$SMW_VERSION" ]; then
	smw=--without-smw
fi
"${python[@]}" "$DEV/a11y.py" --base "$base" --mw "$MW" --root "$ROOT" --work "$WORK" "$smw"
