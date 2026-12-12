#!/bin/sh
# Installs the Chromium headless shell and the system packages it needs, in CI.
#
# The runner image adds package sources these jobs do not need, and one of
# them, packages.microsoft.com, sometimes answers 403, which stops apt-get
# update and with it the whole install (#175). Chromium's packages come from
# Ubuntu's own archive. So a failed try sets the Microsoft source aside and
# tries again, up to three times, and the job's output says when it had to.
set -u

tries=3
try=1
while :; do
	if npx playwright-core install --with-deps --only-shell chromium; then
		if [ "$try" -gt 1 ]; then
			echo "::warning title=Chromium install::installed on try $try of $tries (#175)"
		fi
		exit 0
	fi
	if [ "$try" -ge "$tries" ]; then
		echo "::error title=Chromium install::failed $tries times"
		exit 1
	fi
	echo "::warning title=Chromium install::try $try of $tries failed; setting the Microsoft package source aside and trying again (#175)"
	for source in /etc/apt/sources.list.d/microsoft-prod.*; do
		[ -e "$source" ] || continue
		case "$source" in *.off) continue ;; esac
		sudo mv "$source" "$source.off"
		echo "set aside $source"
	done
	try=$((try + 1))
	sleep 15
done
