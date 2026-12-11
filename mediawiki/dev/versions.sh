# SPDX-License-Identifier: GPL-2.0-or-later
#
# The MediaWiki releases the development wiki can be built on, read by
# setup.sh, smoke.sh and screenshots.sh. BENANG_MERAH_MEDIAWIKI picks one:
# 1.43 (the default) or 1.47. Each has its own work folder, so both wikis can
# sit side by side, and its own Semantic MediaWiki, Page Forms and Approved
# Revs.
#
# Expects DEV, the folder of this file. Sets MEDIAWIKI, WORK, MW_VERSION,
# MW_SHA256, SMW_VERSION (empty when the wiki goes without Semantic
# MediaWiki), PAGEFORMS_VERSION and APPROVEDREVS_VERSION.

MEDIAWIKI="${BENANG_MERAH_MEDIAWIKI:-1.43}"
case "$MEDIAWIKI" in
1.43)
	WORK="$DEV/.work"
	MW_VERSION=1.43.13
	# SHA-256 of the release tarball, whose GPG signature by the MediaWiki
	# release team was checked when this version was chosen.
	MW_SHA256=510eb7eff58edb5f785818d2cff994bd8e0ea6a1df8c04e5848d6c1012323e38
	SMW_VERSION=7.4.1
	PAGEFORMS_VERSION=6.0.11
	# Approved Revs, which reviews the pages the smoke test writes to check
	# that only reviewed proposals are used. 2.4.2 asks for MediaWiki 1.42 or
	# newer; Composer checks it out from its Git repository at that tag.
	APPROVEDREVS_VERSION=2.4.2
	;;
1.47)
	WORK="$DEV/.work-1.47"
	MW_VERSION=1.47.0
	# Checked the same way, against https://www.mediawiki.org/keys/keys.txt.
	MW_SHA256=28b4b22324e3104bf066debcd59ca81c7d486644c9aa88e746936a7509722879
	# Semantic MediaWiki 7.4, its latest release, is tested with MediaWiki
	# 1.43.4 to 1.46 and does not support Parsoid, which MediaWiki 1.47 uses
	# by default (SemanticMediaWiki issue 7205). This wiki goes without it, so
	# exportResponses.php, the only part of Benang Merah that needs it, cannot
	# run here. Page Forms 6.0.11 asks for MediaWiki 1.40 or newer.
	SMW_VERSION=
	PAGEFORMS_VERSION=6.0.11
	APPROVEDREVS_VERSION=2.4.2
	;;
*)
	echo "BENANG_MERAH_MEDIAWIKI is \"$MEDIAWIKI\"; use 1.43 or 1.47." >&2
	exit 1
	;;
esac
