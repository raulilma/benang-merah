#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
#
# Check the development wiki end to end: start PHP's built-in web server on a
# free localhost port, run smoke.py against it (reader views, curator actions
# with login and token, embed refresh, a merge and its undo on the engine's
# result, result pages that keep no proposal's words, withdrawal after an
# opt-out and after a deletion, exportResponses.php, consent in both modes
# with a moved proposal and a yes added by another user, the views measured at
# 72, 1,000 and 3,000 synthetic proposals with checks of their paging and of
# the page size limit, then no PHP warnings or deprecation notices from the
# extension), and stop the server again, whether the checks pass or not.
#
# Run setup.sh first, with the same BENANG_MERAH_MEDIAWIKI. On the MediaWiki
# 1.47 wiki, which has no Semantic MediaWiki, the export checks are replaced
# by a check that exportResponses.php says it needs Semantic MediaWiki, and
# Special:BenangMerah is checked to link to proposals instead of quoting them.
# Needs uv, or python3 with the jsonschema and rfc3339-validator packages.
#
# Usage: [BENANG_MERAH_MEDIAWIKI=1.47] bash mediawiki/dev/smoke.sh

set -euo pipefail

DEV="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$DEV/../.." && pwd)"
# shellcheck source=versions.sh
. "$DEV/versions.sh"
MW="$WORK/mediawiki"

if [ ! -f "$MW/LocalSettings.php" ]; then
	echo "[smoke] No MediaWiki $MEDIAWIKI wiki yet: run mediawiki/dev/setup.sh first." >&2
	exit 1
fi
mkdir -p "$WORK/logs"

port="$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')"
base="http://127.0.0.1:$port"
# opcache's JIT stays off: on PHP 8.1 it crashes this server partway through
# serving MediaWiki's ResourceLoader, a PHP bug (#162).
php -d opcache.jit=disable -S "127.0.0.1:$port" -t "$MW" >"$WORK/logs/server.log" 2>&1 &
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
    raise SystemExit("[smoke] The web server did not start.")
EOF
echo "[smoke] MediaWiki $MW_VERSION on $base"

if command -v uv >/dev/null 2>&1; then
	python=(uv run --no-project --quiet --with jsonschema --with rfc3339-validator python)
else
	python=(python3)
fi
smw=--with-smw
if [ -z "$SMW_VERSION" ]; then
	smw=--without-smw
fi
"${python[@]}" "$DEV/smoke.py" --base "$base" --mw "$MW" --root "$ROOT" --work "$WORK" "$smw"
