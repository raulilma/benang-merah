#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
#
# One grouping round of Benang Merah for one Wikithon, as a single command.
# It runs, on the wiki server, the three steps of mediawiki/README.md
# ("Using it"), one after the other:
#
#   1. export the proposals from the wiki with exportResponses.php, together
#      with the question file the engine reads (wikithon.json), unless a
#      question file written by hand is given in the settings;
#   2. group them with the engine (benang-merah group);
#   3. save the result on the wiki with importClusters.php.
#
# Around these steps it does what a scheduled job needs:
#
# - It reads its settings from one file (round.conf.example lists them all)
#   and checks that the wiki, PHP and the engine are in place before it
#   starts anything.
# - Only one round runs at a time. A round holds the folder round.lock in the
#   work folder, with its process number inside; a second round that finds it
#   stops at once. A lock left by a round that was killed is noticed and
#   removed.
# - Every file a round writes holds proposals' words, so the files go in a
#   folder of their own that only this user can read, and are deleted when the
#   round ends, whether it succeeded or not. The wiki keeps none of the words
#   either (mediawiki/README.md, "Privacy").
# - The result is saved in one edit, and only after every step before it
#   succeeded, so the wiki shows either what it showed before or the whole
#   new result, never part of one.
# - It stops at the first step that fails, says which one and why, and exits
#   with a code other than 0.
# - It keeps a short log, round.log in the work folder: its last 1,000 lines.
#
# A round uses no network, with one exception: when the engine's model is not
# downloaded yet, the engine downloads it once (135 MB for the default model).
# --fetch-model does that ahead of time, and OFFLINE=yes rules it out.
#
# This is a POSIX shell script rather than a MediaWiki maintenance script
# because a round spans two programs, PHP for the wiki and Python for the
# engine, and a wiki admin can read it from top to bottom as the three
# commands they would otherwise type. cron and systemd run it as it is, and it
# needs nothing that a wiki server does not already have.
#
# Usage:
#   sh round.sh [--config FILE] [--wikithon ID] [--dry-run] [--force] [--quiet]
#   sh round.sh [--config FILE] --check
#   sh round.sh [--config FILE] --fetch-model
#
# Exit codes: 0 when all went well; 1 when a step failed or the round was
# interrupted (the wiki shows what it showed before); 2 when a setting,
# a file or a program is missing or wrong (nothing ran); 3 when another round
# is still running (nothing ran).

set -u
# Files and folders that this script and the programs it runs create can be
# read by this user only: they hold proposals' words.
umask 077

usage() {
	cat <<'EOF'
Usage: sh round.sh [--config FILE] [--wikithon ID] [--dry-run] [--force] [--quiet]
       sh round.sh [--config FILE] --check
       sh round.sh [--config FILE] --fetch-model

Runs one grouping round of Benang Merah: exports the proposals of a Wikithon
from the wiki, groups them with the engine, and saves the result on the wiki.

  --config FILE   the settings (default: /etc/benang-merah/round.conf)
  --wikithon ID   group this Wikithon instead of the one in the settings
  --dry-run       check the new result without saving it on the wiki
  --force         start again from the engine's result instead of carrying
                  the curators' work over; it stays in the page history
  --quiet         print nothing unless something goes wrong (for cron)
  --check         only check the settings, PHP, the wiki and the engine
  --fetch-model   download the engine's model, once, ahead of the first round

The runbook explains each setting and message: docs/runbook.md, or in
Indonesian docs/runbook.id.md.
EOF
}

# Where this script is: the default engine is in the same checkout.
here=$(cd "$(dirname "$0")" && pwd)

config=/etc/benang-merah/round.conf
mode=round
dry_run=no
force=no
quiet=no
wikithon_option=

while [ $# -gt 0 ]; do
	case $1 in
	--config | --wikithon)
		if [ $# -lt 2 ]; then
			printf 'round.sh: %s needs a value. See: sh round.sh --help\n' "$1" >&2
			exit 2
		fi
		if [ "$1" = --config ]; then config=$2; else wikithon_option=$2; fi
		shift 2
		;;
	--config=*) config=${1#*=}; shift ;;
	--wikithon=*) wikithon_option=${1#*=}; shift ;;
	--check) mode=check; shift ;;
	--fetch-model) mode=fetch; shift ;;
	--dry-run) dry_run=yes; shift ;;
	--force) force=yes; shift ;;
	--quiet) quiet=yes; shift ;;
	-h | --help) usage; exit 0 ;;
	*)
		printf 'round.sh: unknown option %s. See: sh round.sh --help\n' "$1" >&2
		exit 2
		;;
	esac
done

# --- Messages -------------------------------------------------------------

# The log, once the work folder is known to be usable.
log=

now() {
	date '+%Y-%m-%d %H:%M:%S'
}

# A line for the person running the round (not with --quiet) and for the log.
say() {
	if [ "$quiet" != yes ]; then printf '%s\n' "$*"; fi
	if [ -n "$log" ]; then printf '%s  %s\n' "$(now)" "$*" >>"$log"; fi
}

# A problem: always shown, on standard error, and kept in the log.
complain() {
	printf '%s\n' "$*" >&2
	if [ -n "$log" ]; then printf '%s  %s\n' "$(now)" "$*" >>"$log"; fi
}

# --- Settings -------------------------------------------------------------

# Every setting, with its default. The settings come from the settings file
# only, never from the environment, so a round does the same by hand, from
# cron and from systemd.
WIKI=
WIKITHON=
WORK=
PHP=php
ENGINE=$(cd "$here/../.." 2>/dev/null && pwd)/engine/.venv/bin/benang-merah
MODEL=e5-small
MODELS=
OFFLINE=no
QUESTION=
DICTIONARY=
NEEDS_CARE=
SAVE_AS=
SETTINGS='WIKI, WIKITHON, WORK, PHP, ENGINE, MODEL, MODELS, OFFLINE, QUESTION, DICTIONARY, NEEDS_CARE, SAVE_AS'

settings_problem() {
	complain "Settings: $*"
	exit 2
}

# Read NAME=value lines. The file is read, never run, so a typo cannot run a
# command. Lines that start with # are notes. A value may be in quotes.
read_settings() {
	if [ ! -f "$config" ] || [ ! -r "$config" ]; then
		settings_problem "cannot read the settings file $config. Copy round.conf.example there and fill it in, or name another file with --config."
	fi
	cr=$(printf '\r')
	number=0
	while IFS= read -r line || [ -n "$line" ]; do
		number=$((number + 1))
		# A file saved on Windows ends its lines with a carriage return.
		case $line in *"$cr") line=${line%"$cr"} ;; esac
		line=${line#"${line%%[![:blank:]]*}"}
		line=${line%"${line##*[![:blank:]]}"}
		case $line in
		'' | '#'*) continue ;;
		*=*) ;;
		*) settings_problem "line $number of $config is not a setting. Write it as NAME=value." ;;
		esac
		name=${line%%=*}
		name=${name%"${name##*[![:blank:]]}"}
		value=${line#*=}
		value=${value#"${value%%[![:blank:]]*}"}
		case $value in
		\"*\") value=${value#\"}; value=${value%\"} ;;
		\'*\') value=${value#\'}; value=${value%\'} ;;
		esac
		case $name in
		WIKI | WIKITHON | WORK | PHP | ENGINE | MODEL | MODELS | OFFLINE | QUESTION | DICTIONARY | NEEDS_CARE | SAVE_AS)
			eval "$name=\$value"
			;;
		*) settings_problem "line $number of $config sets $name, which round.sh does not know. The settings are $SETTINGS." ;;
		esac
	done <"$config"
}

check_settings() {
	if [ -n "$wikithon_option" ]; then WIKITHON=$wikithon_option; fi
	for name in WIKI WIKITHON WORK; do
		eval "value=\$$name"
		if [ -z "$value" ]; then
			settings_problem "$name is not set in $config."
		fi
	done
	for name in WIKI WORK ENGINE MODELS QUESTION DICTIONARY NEEDS_CARE; do
		eval "value=\$$name"
		case $value in
		'' | /*) ;;
		*) settings_problem "$name is $value, but it must be a full path, one that starts with /." ;;
		esac
	done
	case $OFFLINE in
	yes | no) ;;
	*) settings_problem "OFFLINE is $OFFLINE, but it must be yes or no." ;;
	esac
	if [ -z "$PHP" ] || [ -z "$MODEL" ]; then
		settings_problem "PHP and MODEL may not be empty. Leave them out of $config to use php and the default model."
	fi
	# The model goes in the work folder unless the settings name another.
	if [ -z "$MODELS" ]; then MODELS=$WORK/models; fi
}

# --- Checks ---------------------------------------------------------------

problems=0

problem() {
	complain "$*"
	problems=$((problems + 1))
}

# Can a round start? Checks everything, then says what is missing, so that
# one run of --check lists every problem at once.
check_tools() {
	if [ ! -f "$WIKI/maintenance/run.php" ]; then
		problem "There is no maintenance/run.php in $WIKI. WIKI must be the MediaWiki folder, the one that holds LocalSettings.php."
	fi
	if ! command -v "$PHP" >/dev/null 2>&1; then
		problem "PHP is not found as \"$PHP\". Install PHP for the command line, or set PHP to its full path."
	fi
	if [ ! -f "$ENGINE" ] || [ ! -x "$ENGINE" ]; then
		problem "The engine is not found at $ENGINE. Install it as the runbook says, or set ENGINE to the benang-merah program."
	elif ! "$ENGINE" --version >/dev/null 2>&1; then
		problem "The engine at $ENGINE does not start. In its folder, run \"uv sync --locked\" again."
	fi
	for name in QUESTION DICTIONARY NEEDS_CARE; do
		eval "value=\$$name"
		if [ -n "$value" ] && { [ ! -f "$value" ] || [ ! -r "$value" ]; }; then
			problem "$name is $value, but that file cannot be read."
		fi
	done
	if ! mkdir -p "$WORK" 2>/dev/null || [ ! -w "$WORK" ]; then
		problem "The work folder $WORK cannot be created or written to by this user."
	fi
}

# What `benang-merah models` says of the model: downloaded, missing or
# unknown (a name the engine does not know).
model_state() {
	"$ENGINE" models 2>/dev/null | awk -v model="$MODEL" '
		$1 == model { state = ($0 ~ /not downloaded/) ? "missing" : "downloaded" }
		END { print (state == "" ? "unknown" : state) }'
}

# --- Lock and the round's files --------------------------------------------

lock=
locked=no
run=

take_lock() {
	lock=$WORK/round.lock
	stale=
	if ! mkdir "$lock" 2>/dev/null; then
		holder=$(cat "$lock/pid" 2>/dev/null)
		if [ -z "$holder" ]; then
			# The other round may be about to write its number.
			sleep 2
			holder=$(cat "$lock/pid" 2>/dev/null)
		fi
		if [ -n "$holder" ] && kill -0 "$holder" 2>/dev/null; then
			complain "Another round is still running (process $holder), so this one did not start. If no round is running, for example after the server restarted, delete the folder $lock and try again."
			exit 3
		fi
		# The round that made the lock is gone: it was killed, or the
		# server stopped. Its lock no longer protects anything.
		rm -rf "$lock"
		if ! mkdir "$lock" 2>/dev/null; then
			complain "Another round took the lock $lock just now, so this one did not start."
			exit 3
		fi
		stale=${holder:-unknown}
	fi
	locked=yes
	printf '%s\n' "$$" >"$lock/pid"
	if [ -n "$stale" ]; then
		say "A round that stopped without cleaning up (process $stale) left its lock behind; it was removed."
	fi
}

# Keep the log short: its last 1,000 lines.
# shellcheck disable=SC2329 # Run from the traps below.
trim_log() {
	if [ ! -f "$log" ]; then return 0; fi
	lines=$(wc -l <"$log")
	if [ "$((lines + 0))" -gt 1000 ]; then
		tail -n 1000 "$log" >"$log.new" && mv "$log.new" "$log"
	fi
}

# Runs whenever the script ends, however it ends: the round's files go,
# and so does the lock.
# shellcheck disable=SC2329 # Run from the traps below.
clean_up() {
	if [ -n "$run" ] && [ -d "$run" ]; then
		rm -rf "$run"
		say "The files of this round, which held proposals' words, are deleted."
	fi
	if [ "$locked" = yes ]; then
		trim_log
		rm -rf "$lock"
		locked=no
	fi
}

# shellcheck disable=SC2329 # Run from the traps below.
interrupted() {
	complain "The round was stopped ($1) before it ended. The wiki shows what it showed before, or the new result if step 3 had saved it already."
	exit 1
}

trap clean_up EXIT
trap 'interrupted HUP' HUP
trap 'interrupted INT' INT
trap 'interrupted TERM' TERM

# Run one step. What it says goes to the log, indented, and to the screen:
# always when it failed, otherwise unless --quiet.
step() {
	"$@" >"$run/said" 2>&1
	status=$?
	if [ -s "$run/said" ]; then
		sed 's/^/    /' "$run/said" >"$run/said.indented"
		cat "$run/said.indented" >>"$log"
		if [ "$status" -ne 0 ]; then
			cat "$run/said.indented" >&2
		elif [ "$quiet" != yes ]; then
			cat "$run/said.indented"
		fi
	fi
	rm -f "$run/said" "$run/said.indented"
	return "$status"
}

stopped() {
	complain "Stopped at step $1 of 3 ($2), which ended with exit code $3. $4"
	exit 1
}

# --- The round ------------------------------------------------------------

round() {
	take_lock
	run=$WORK/round
	rm -rf "$run"
	mkdir "$run"
	say "Round for $WIKITHON started (process $$)."

	# 1. Export. The question file comes from the wiki, unless one was
	# written by hand.
	set -- "$WIKI/maintenance/run.php" BenangMerah:exportResponses \
		--wikithon "$WIKITHON" --output "$run/responses.jsonl"
	if [ -n "$QUESTION" ]; then
		question=$QUESTION
		say "Step 1 of 3: exporting the proposals of $WIKITHON. The question comes from $QUESTION, written by hand."
	else
		question=$run/wikithon.json
		set -- "$@" --question-output "$question"
		say "Step 1 of 3: exporting the proposals of $WIKITHON, and its question, from the wiki."
	fi
	if step "$PHP" "$@"; then
		:
	else
		stopped 1 export $? "Nothing was saved on the wiki: it shows what it showed before."
	fi
	if [ ! -s "$run/responses.jsonl" ]; then
		complain "Stopped after step 1 of 3 (export): there is no proposal of $WIKITHON to group. The export's report, in $log, says how many were left out, and why. Nothing was saved on the wiki: it shows what it showed before."
		exit 1
	fi

	# 2. Group.
	set -- group "$run/responses.jsonl" --wikithon "$question" --model "$MODEL" \
		-o "$run/clusters.json"
	if [ -n "$DICTIONARY" ]; then set -- "$@" --dictionary "$DICTIONARY"; fi
	if [ -n "$NEEDS_CARE" ]; then set -- "$@" --needs-care "$NEEDS_CARE"; fi
	say "Step 2 of 3: grouping them with the engine."
	if step "$ENGINE" "$@"; then
		:
	else
		code=$?
		if [ "$code" -eq 3 ]; then
			stopped 2 grouping "$code" "The engine's model files are missing or damaged, and were not downloaded. Fetch them once with: sh $here/round.sh --config $config --fetch-model. Nothing was saved on the wiki: it shows what it showed before."
		fi
		stopped 2 grouping "$code" "Nothing was saved on the wiki: it shows what it showed before."
	fi

	# 3. Save. importClusters.php checks the result first and saves it in one
	# edit, or not at all.
	set -- "$WIKI/maintenance/run.php" BenangMerah:importClusters
	if [ -n "$SAVE_AS" ]; then set -- "$@" --user "$SAVE_AS"; fi
	if [ "$force" = yes ]; then set -- "$@" --force; fi
	if [ "$dry_run" = yes ]; then
		set -- "$@" --dry-run
		say "Step 3 of 3: checking the result, without saving it (dry run)."
	else
		say "Step 3 of 3: saving the result on the wiki."
	fi
	if step "$PHP" "$@" "$run/clusters.json"; then
		:
	else
		stopped 3 saving $? "The result was not saved: the wiki shows what it showed before."
	fi

	if [ "$dry_run" = yes ]; then
		say "Done. This was a dry run, so nothing was saved on the wiki."
	else
		say "Done. The result is on the wiki, on the page BenangMerah:$WIKITHON."
	fi
}

# --- Main -----------------------------------------------------------------

read_settings
check_settings
# The engine finds its model here, and never uses the network with OFFLINE=yes.
BENANG_MERAH_CACHE=$MODELS
export BENANG_MERAH_CACHE

case $mode in
check)
	check_tools
	if [ "$problems" -gt 0 ]; then exit 2; fi
	echo "Settings: $config"
	echo "Wiki: $WIKI"
	echo "Wikithon: $WIKITHON"
	echo "PHP: $(command -v "$PHP"), version $("$PHP" -r 'echo PHP_VERSION;' 2>/dev/null)"
	echo "Engine: $ENGINE, $("$ENGINE" --version 2>/dev/null)"
	if [ -n "$QUESTION" ]; then
		echo "Question: from $QUESTION, written by hand"
	else
		echo "Question: from the wiki, written by the export"
	fi
	echo "Work folder: $WORK"
	state=$(model_state)
	case $state in
	downloaded) echo "Model: $MODEL, downloaded in $MODELS" ;;
	missing)
		if [ "$OFFLINE" = yes ]; then
			problem "The model $MODEL is not downloaded in $MODELS, and OFFLINE is yes. Fetch it once with: sh $here/round.sh --config $config --fetch-model"
		else
			echo "Model: $MODEL, not downloaded yet. The first round downloads it once; or fetch it now with --fetch-model."
		fi
		;;
	*) problem "MODEL is $MODEL, which the engine does not know. \"$ENGINE models\" lists the models." ;;
	esac
	if [ "$OFFLINE" = yes ]; then
		echo "Network: never used (OFFLINE=yes)"
	else
		echo "Network: used only to download the model, if it is missing (OFFLINE=no)"
	fi
	if [ -d "$WORK/round.lock" ]; then
		echo "A round is running now, or one stopped without cleaning up: $WORK/round.lock is there."
	fi
	if [ "$problems" -gt 0 ]; then exit 2; fi
	echo "Everything a round needs is in place."
	;;
fetch)
	check_tools
	if [ "$problems" -gt 0 ]; then exit 2; fi
	log=$WORK/round.log
	mkdir -p "$MODELS"
	say "Fetching the model $MODEL into $MODELS."
	if ! "$ENGINE" models --fetch "$MODEL"; then
		complain "The model $MODEL could not be downloaded. The message above says why; try again later, or copy the model folder from another machine into $MODELS."
		exit 1
	fi
	say "The model $MODEL is in $MODELS. Set OFFLINE=yes to make sure no round uses the network."
	;;
round)
	check_tools
	if [ "$problems" -gt 0 ]; then exit 2; fi
	log=$WORK/round.log
	if [ "$OFFLINE" = yes ]; then
		BENANG_MERAH_OFFLINE=1
		export BENANG_MERAH_OFFLINE
	fi
	round
	;;
esac
exit 0
