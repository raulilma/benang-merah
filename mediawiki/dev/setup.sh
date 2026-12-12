#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
#
# Build the Benang Merah development wiki: MediaWiki on SQLite with Semantic
# MediaWiki, Page Forms, Approved Revs and ParserFunctions, the skins Vector
# and MinervaNeue, the BenangMerah extension linked in, the synthetic
# Wikithon from data/synthetic as
# WikithonResponse pages, and two grouping results: the example from
# docs/examples, and the synthetic Wikithon as the engine in engine/ groups it
# on this machine.
#
# MediaWiki 1.43 LTS is the default. BENANG_MERAH_MEDIAWIKI=1.47 builds on
# MediaWiki 1.47 LTS instead, without Semantic MediaWiki, which does not
# support 1.47 yet; versions.sh has the details.
#
# Everything is written under mediawiki/dev/.work (.work-1.47 for 1.47),
# which git ignores. Run it again at any time: steps that are done are
# skipped. Delete the folder to start over.
#
# Needs PHP 8.1 or newer for 1.43 and 8.3 or newer for 1.47 (with intl,
# mbstring, xml, pdo_sqlite), Composer 2, curl, tar, python3 and uv. The
# engine's first run downloads its default model (135 MB) into its cache
# folder, $BENANG_MERAH_CACHE when that is set.
#
# Usage: [BENANG_MERAH_MEDIAWIKI=1.47] bash mediawiki/dev/setup.sh

set -euo pipefail

DEV="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$DEV/../.." && pwd)"
# shellcheck source=versions.sh
. "$DEV/versions.sh"
MW="$WORK/mediawiki"
STATE="$WORK/state"
MW_URL="https://releases.wikimedia.org/mediawiki/${MW_VERSION%.*}/mediawiki-$MW_VERSION.tar.gz"

log() {
	printf '[setup] %s\n' "$*"
}

# Run a maintenance script; keep its output in a log and show the end of it
# only when it fails.
run() {
	local name="$1"
	shift
	if ! (cd "$MW" && php maintenance/run.php "$@") >"$WORK/logs/$name.log" 2>&1; then
		echo "[setup] $name failed; the end of $WORK/logs/$name.log:" >&2
		tail -n 30 "$WORK/logs/$name.log" >&2
		exit 1
	fi
}

sha256() {
	if command -v sha256sum >/dev/null 2>&1; then
		sha256sum "$1" | cut -d' ' -f1
	else
		shasum -a 256 "$1" | cut -d' ' -f1
	fi
}

# The MediaWiki release tarball, downloaded when it is not here yet, and
# checked against its SHA-256 either way.
tarball="$WORK/downloads/mediawiki-$MW_VERSION.tar.gz"
fetch_mediawiki() {
	mkdir -p "$WORK/downloads"
	if [ ! -f "$tarball" ] || [ "$(sha256 "$tarball")" != "$MW_SHA256" ]; then
		log "Downloading MediaWiki $MW_VERSION"
		curl -fsSL --retry 3 -o "$tarball" "$MW_URL"
	fi
	if [ "$(sha256 "$tarball")" != "$MW_SHA256" ]; then
		echo "[setup] $tarball does not match the expected SHA-256; stopping." >&2
		exit 1
	fi
}

mkdir -p "$STATE" "$WORK/data" "$WORK/cache" "$WORK/logs"
# smoke.sh fails on PHP warnings and deprecation notices from the extension
# that MediaWiki logged since this build started; LocalSettings.dev.php sends
# them here.
rm -f "$WORK/logs/error.log"
# Other consent settings that an interrupted smoke test left behind.
rm -f "$WORK/consent-settings.json"

# 1. MediaWiki, without what the dev wiki does not use.
if [ ! -f "$STATE/mediawiki-$MW_VERSION" ]; then
	fetch_mediawiki
	log "Unpacking MediaWiki $MW_VERSION"
	rm -rf "$MW" "$WORK/mediawiki-$MW_VERSION"
	tar -xzf "$tarball" -C "$WORK"
	mv "$WORK/mediawiki-$MW_VERSION" "$MW"
	rm -rf "$WORK/downloads"
	# Keep the wiki small: no tests, no bundled extensions or skins besides
	# ParserFunctions, Vector and MinervaNeue, and interface languages
	# English and Indonesian only.
	rm -rf "$MW/tests"
	find "$MW/extensions" -mindepth 1 -maxdepth 1 ! -name ParserFunctions -exec rm -rf {} +
	find "$MW/skins" -mindepth 1 -maxdepth 1 -type d ! -name Vector ! -name MinervaNeue -exec rm -rf {} +
	find "$MW/languages/i18n" -type f -name '*.json' ! -name en.json ! -name id.json ! -name qqq.json -delete
	touch "$STATE/mediawiki-$MW_VERSION"
fi

# MinervaNeue, the skin of Wikimedia's mobile sites, which ships with
# MediaWiki: a11y.sh checks every view in it as well as in Vector 2022. A wiki
# built before the dev wiki kept it gets it from the same tarball.
if [ ! -f "$MW/skins/MinervaNeue/skin.json" ]; then
	fetch_mediawiki
	log "Adding the MinervaNeue skin from MediaWiki $MW_VERSION"
	rm -rf "$WORK/mediawiki-$MW_VERSION" "$MW/skins/MinervaNeue"
	tar -xzf "$tarball" -C "$WORK" "mediawiki-$MW_VERSION/skins/MinervaNeue"
	mv "$WORK/mediawiki-$MW_VERSION/skins/MinervaNeue" "$MW/skins/MinervaNeue"
	rm -rf "$WORK/mediawiki-$MW_VERSION" "$WORK/downloads"
fi

# 2. Semantic MediaWiki, where this MediaWiki has it, Page Forms and Approved
# Revs, through Composer as their installation guides say.
composer_state="$STATE/composer-${SMW_VERSION:-none}-$PAGEFORMS_VERSION-$APPROVEDREVS_VERSION"
if [ ! -f "$composer_state" ]; then
	if [ -n "$SMW_VERSION" ]; then
		log "Installing Semantic MediaWiki $SMW_VERSION, Page Forms $PAGEFORMS_VERSION and Approved Revs $APPROVEDREVS_VERSION with Composer"
	else
		log "Installing Page Forms $PAGEFORMS_VERSION and Approved Revs $APPROVEDREVS_VERSION with Composer"
	fi
	{
		printf '{\n\t"require": {\n'
		if [ -n "$SMW_VERSION" ]; then
			printf '\t\t"mediawiki/semantic-media-wiki": "%s",\n' "$SMW_VERSION"
		fi
		printf '\t\t"mediawiki/page-forms": "%s",\n' "$PAGEFORMS_VERSION"
		printf '\t\t"mediawiki/approved-revs": "%s"\n\t}\n}\n' "$APPROVEDREVS_VERSION"
	} >"$MW/composer.local.json"
	if ! (cd "$MW" && COMPOSER_CACHE_DIR="$WORK/composer-cache" composer update --no-dev \
		--no-interaction --no-progress --prefer-dist) >"$WORK/logs/composer.log" 2>&1; then
		echo "[setup] composer failed; the end of $WORK/logs/composer.log:" >&2
		tail -n 30 "$WORK/logs/composer.log" >&2
		exit 1
	fi
	rm -rf "$WORK/composer-cache"
	touch "$composer_state"
fi

# 3. Accounts: an administrator, a curator, and two writers without any
# special right (the smoke test writes a proposal as Writer and edits it as
# Classmate), with random passwords kept in credentials.env in the work
# folder. A work folder from before gets the accounts it lacks.
if [ ! -f "$WORK/credentials.env" ]; then
	(umask 077 && : >"$WORK/credentials.env")
fi
for account in ADMIN:Admin CURATOR:Curator WRITER:Writer CLASSMATE:Classmate; do
	key="${account%%:*}"
	if ! grep -q "^${key}_USER=" "$WORK/credentials.env"; then
		{
			echo "${key}_USER=${account#*:}"
			echo "${key}_PASS=$(php -r 'echo bin2hex(random_bytes(12));')"
		} >>"$WORK/credentials.env"
	fi
done
# shellcheck source=/dev/null
. "$WORK/credentials.env"

# 4. Install on SQLite, then add the dev settings.
ln -sfn "$ROOT/mediawiki/BenangMerah" "$MW/extensions/BenangMerah"
if [ ! -f "$MW/LocalSettings.php" ]; then
	log "Installing the wiki on SQLite"
	rm -f "$WORK/data/"*.sqlite
	run install install \
		--dbtype sqlite --dbpath "$WORK/data" --dbname benangmerah_dev \
		--server http://localhost --scriptpath "" \
		--lang en --pass "$ADMIN_PASS" --skins Vector \
		"Benang Merah dev" "$ADMIN_USER"
fi
if ! grep -qF "LocalSettings.dev.php" "$MW/LocalSettings.php"; then
	printf "\nrequire_once '%s';\n" "$DEV/LocalSettings.dev.php" >>"$MW/LocalSettings.php"
fi

log "Updating the database${SMW_VERSION:+ (Semantic MediaWiki tables included)}"
run update update --quick
run curator createAndPromote --force --custom-groups benangmerah-curator "$CURATOR_USER" "$CURATOR_PASS"
run writer createAndPromote --force "$WRITER_USER" "$WRITER_PASS"
run classmate createAndPromote --force "$CLASSMATE_USER" "$CLASSMATE_PASS"

# 5. Pages: properties (only with Semantic MediaWiki), template, form,
# Wikithons and responses.
if [ -n "$SMW_VERSION" ]; then
	python3 "$DEV/make_seed.py" "$WORK/seed.xml" >/dev/null
else
	python3 "$DEV/make_seed.py" --without-smw "$WORK/seed.xml" >/dev/null
fi
seed_hash="$(sha256 "$WORK/seed.xml")"
if [ ! -f "$STATE/seed-$seed_hash" ]; then
	log "Importing $(grep -c '<page>' "$WORK/seed.xml") synthetic pages"
	run import importDump --username-prefix=seed "$WORK/seed.xml"
	run jobs-import runJobs
	if [ -n "$SMW_VERSION" ]; then
		log "Rebuilding Semantic MediaWiki data"
		run rebuild SemanticMediaWiki:rebuildData
		run jobs-rebuild runJobs
	fi
	touch "$STATE/seed-$seed_hash"
fi

# The installer made the main page, so an imported revision would only go
# into its history; save it as an edit instead (nothing happens when it is
# already up to date).
run mainpage edit --user "$ADMIN_USER" --summary "Development wiki main page" "Main Page" \
	<"$DEV/pages/Main_Page.wikitext"

# 6. The example grouping result from docs/examples.
if [ ! -f "$STATE/clusters-example" ]; then
	log "Importing docs/examples/clusters.json"
	run clusters BenangMerah:importClusters "$ROOT/docs/examples/clusters.json"
	run jobs-clusters runJobs
	touch "$STATE/clusters-example"
fi

# 7. The synthetic Wikithon, grouped by the engine with its default model and
# settings and imported as its result. Groups near the threshold can come out
# differently on another CPU (see engine/README.md), so the smoke test checks
# this result by its structure, not by its numbers.
if [ ! -f "$STATE/clusters-synthetic" ]; then
	log "Grouping data/synthetic with the engine"
	if ! uv run --directory "$ROOT/engine" benang-merah group "$ROOT/data/synthetic/responses.jsonl" \
		--wikithon "$ROOT/data/synthetic/wikithon.json" \
		--dictionary "$ROOT/data/synthetic/dictionary.tsv" \
		-o "$WORK/synthetic.clusters.json" >"$WORK/logs/engine.log" 2>&1; then
		echo "[setup] the engine failed; the end of $WORK/logs/engine.log:" >&2
		tail -n 30 "$WORK/logs/engine.log" >&2
		exit 1
	fi
	run clusters-synthetic BenangMerah:importClusters "$WORK/synthetic.clusters.json"
	log "$(tail -n 1 "$WORK/logs/clusters-synthetic.log")"
	run jobs-clusters-synthetic runJobs
	touch "$STATE/clusters-synthetic"
fi

# 8. A wiki built before results had a reading index fills it from the result
# pages it holds; each save of a result keeps it up to date since.
if [ ! -f "$STATE/reading-index" ]; then
	log "Filling the reading index from the result pages"
	run reading-index refreshLinks --namespace 2440
	touch "$STATE/reading-index"
fi

log "Done. The wiki is in $MW, its accounts in $WORK/credentials.env."
log "Serve it with: php -d opcache.jit=disable -S 127.0.0.1:8080 -t $MW"
