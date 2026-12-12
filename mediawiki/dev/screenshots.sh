#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
#
# Take the screenshots in docs/img from the development wiki, with a headless
# Chromium in a throwaway profile. Run setup.sh and smoke.sh first, so the
# list shows a priority decision on the example result.
#
# Usage: bash mediawiki/dev/screenshots.sh /path/to/chrome-headless-shell

set -euo pipefail

DEV="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$DEV/../.." && pwd)"
# The pictures come from the default MediaWiki 1.43 wiki unless
# BENANG_MERAH_MEDIAWIKI says otherwise.
# shellcheck source=versions.sh
. "$DEV/versions.sh"
MW="$WORK/mediawiki"
browser="${1:?Give the path to chrome-headless-shell}"

port="$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')"
base="http://127.0.0.1:$port"
mkdir -p "$WORK/logs"
# opcache's JIT stays off: on PHP 8.1 it crashes this server partway through
# serving MediaWiki's ResourceLoader, a PHP bug (#162).
php -d opcache.jit=disable -S "127.0.0.1:$port" -t "$MW" >"$WORK/logs/screenshots-server.log" 2>&1 &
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
    raise SystemExit("[screenshots] The web server did not start.")
EOF

# Playwright 1.64 drives the chromium_headless_shell-1248 build it installs.
uv run --no-project --quiet --with playwright==1.64.1 --with pillow==12.3.0 \
	python "$DEV/screenshots.py" --base "$base" --work "$WORK" --out "$ROOT/docs/img" --browser "$browser"
