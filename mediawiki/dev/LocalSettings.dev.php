<?php
// SPDX-License-Identifier: GPL-2.0-or-later
//
// Settings for the Benang Merah development wiki. setup.sh includes this file
// at the end of the LocalSettings.php that the installer writes. The wiki
// holds synthetic data only and is meant for localhost.

// The work folder this wiki was built in (.work, or .work-1.47 for MediaWiki
// 1.47): setup.sh keeps MediaWiki in its mediawiki folder.
$benangMerahDevWork = dirname( $IP );

// The development server picks a free port when it starts, so web requests
// take the server from the request. Command line scripts use a fixed one.
$wgServer = PHP_SAPI === 'cli'
	? 'http://localhost'
	: \MediaWiki\Request\WebRequest::detectServer();
$wgCanonicalServer = $wgServer;

$wgSitename = 'Benang Merah dev';
$wgDefaultSkin = 'vector-2022';
$wgShowExceptionDetails = true;
$wgEnableUploads = false;
$wgUseInstantCommons = false;
$wgCookieSecure = false;
$wgCacheDirectory = "$benangMerahDevWork/cache";
// PHP warnings and deprecation notices go to a log file, where smoke.sh looks
// for any that the extension caused: what this release deprecates, a later
// one removes.
$wgDebugLogGroups['error'] = "$benangMerahDevWork/logs/error.log";
// Exceptions, with their traces, go to a log of their own, which CI prints
// when a check fails.
$wgDebugLogGroups['exception'] = "$benangMerahDevWork/logs/exception.log";
// The extension's warnings, such as a purge of what the views keep that the
// object cache refused, go to a log of their own, where smoke.py looks for it.
$wgDebugLogGroups['BenangMerah'] = [
	'destination' => "$benangMerahDevWork/logs/benangmerah.log",
	'level' => 'warning',
];

// Jobs run only when smoke.sh or a person runs runJobs.php, so every check
// sees a known state.
$wgJobRunRate = 0;

// The smoke test puts the wiki in read-only mode for a moment by writing a
// reason to this file, and removes it again.
$wgReadOnlyFile = "$benangMerahDevWork/read-only.txt";

// Nobody but the test accounts writes to this wiki.
$wgGroupPermissions['*']['createaccount'] = false;
$wgGroupPermissions['*']['edit'] = false;

// The namespaces of a Wikithon wiki. Numbers 3000 to 3003 come from the range
// that https://www.mediawiki.org/wiki/Extension_default_namespaces keeps for
// local use; a real wiki keeps the numbers it already has.
define( 'NS_WIKITHON', 3000 );
define( 'NS_WIKITHON_TALK', 3001 );
define( 'NS_WIKITHONRESPONSE', 3002 );
define( 'NS_WIKITHONRESPONSE_TALK', 3003 );
$wgExtraNamespaces[NS_WIKITHON] = 'Wikithon';
$wgExtraNamespaces[NS_WIKITHON_TALK] = 'Wikithon_talk';
$wgExtraNamespaces[NS_WIKITHONRESPONSE] = 'WikithonResponse';
$wgExtraNamespaces[NS_WIKITHONRESPONSE_TALK] = 'WikithonResponse_talk';

// MinervaNeue, the skin of Wikimedia's mobile sites, which ships with
// MediaWiki: a11y.sh checks every view in it as well as in Vector 2022. Pick
// it with ?useskin=minerva.
if ( is_dir( "$IP/skins/MinervaNeue" ) ) {
	wfLoadSkin( 'MinervaNeue' );
}
// Vector 2022 fits a narrow screen, as on a wiki that turns this on, so that
// a11y.sh checks the views at 320 px wide and not the skin's minimum width.
$wgVectorResponsive = true;
wfLoadExtension( 'ParserFunctions' );

// Semantic MediaWiki, where setup.sh installed it. The MediaWiki 1.47 wiki
// goes without it, because it does not support 1.47 yet (see versions.sh).
if ( is_dir( "$IP/extensions/SemanticMediaWiki" ) ) {
	wfLoadExtension( 'SemanticMediaWiki' );
	$smwgConfigFileDir = "$benangMerahDevWork/data";
	$smwgNamespacesWithSemanticLinks[NS_WIKITHON] = true;
	$smwgNamespacesWithSemanticLinks[NS_WIKITHONRESPONSE] = true;
	// "Creation date", the default date in $wgBenangMerahFieldMap, is a special
	// property that Semantic MediaWiki only records when asked to.
	$smwgPageSpecialProperties = [ '_MDAT', '_CDAT' ];
}

wfLoadExtension( 'PageForms' );

// Approved Revs, so that the smoke test can check that Benang Merah uses only
// what a reviewer accepted on a wiki that reviews its pages. It reviews only
// the proposals the smoke test writes for that check; every other page, the
// templates included, works as it would without it.
if ( is_dir( "$IP/extensions/ApprovedRevs" ) ) {
	wfLoadExtension( 'ApprovedRevs' );
	$wgHooks['ApprovedRevsPageIsApprovable'][] = static function ( $title, &$isApprovable ) {
		$isApprovable = str_starts_with( $title->getPrefixedDBkey(), 'WikithonResponse:Smoke_test_reviewed' );
		return false;
	};
}

// smoke_removal.sh runs some scripts with BENANG_MERAH_DEV_REMOVED=1, to see
// the wiki as it is once Benang Merah is out of LocalSettings.php, as the
// runbook's removal says. The settings below do nothing without it.
if ( getenv( 'BENANG_MERAH_DEV_REMOVED' ) !== '1' ) {
	wfLoadExtension( 'BenangMerah' );
}
// Proposals are the pages in the WikithonResponse namespace.
$wgBenangMerahProposalNamespaces = [ NS_WIKITHONRESPONSE ];
// The synthetic answers, and the question of the synthetic Wikithon, include
// Javanese, which the defaults do not map.
$wgBenangMerahFieldMap = [
	'title' => [ 'jv' => 'Response title jv' ],
	'text' => [ 'jv' => 'Response text jv' ],
	'question' => [ 'jv' => 'Wikithon question jv' ],
];
// Every proposal here is synthetic, written by test accounts, so none needs a
// parent's or guardian's agreement. The smoke test turns the default on for
// its own check.
$wgBenangMerahGuardianRecord = 'none';
// The form here asks for an age band, and the smoke test reads it. A band on a
// page is public, so the extension reads none unless a wiki names its property.
$wgBenangMerahAgeBandProperty = 'Response age band';

// The smoke test tries other settings, such as opt-out mode, a category that
// has no page or the reading box, by writing them to this file, and removes it
// again. Only those eight settings are read from it, and seven more: TemporaryAccounts,
// which lets a logged-out visitor edit with a temporary account, as on a wiki that
// turns them on; BenangMerahDevGroupPermissions, rights a wiki gives or takes
// from groups, as $wgGroupPermissions would, such as the curator right without
// the consent right; BenangMerahDevHidden, the pages that only curators may read,
// as a wiki can keep pages from some readers with an extension such as Lockdown;
// BenangMerahDevLocked, the pages that only administrators may read, not
// even curators; BenangMerahDevConsentLimit, how many pages an account may
// record on Special:BenangMerahConsent in how many seconds, in place of the
// extension's 1,000 an hour; BenangMerahDevJobRunRate, how many jobs MediaWiki
// runs at the end of each web request ($wgJobRunRate); and
// BenangMerahDevRequestDelay, how many seconds each web request waits before
// MediaWiki starts on it, so that a job at its end runs that long after it began.
$benangMerahDevConsent = "$benangMerahDevWork/consent-settings.json";
if ( is_file( $benangMerahDevConsent ) ) {
	$benangMerahDevSettings = json_decode( (string)file_get_contents( $benangMerahDevConsent ), true );
	foreach ( [
		'BenangMerahProposalNamespaces',
		'BenangMerahProposalCategory',
		'BenangMerahConsentMode',
		'BenangMerahConsentCategory',
		'BenangMerahOptOutCategory',
		'BenangMerahReadingBox',
		'BenangMerahGuardianRecord',
		'BenangMerahAgeBandProperty',
	] as $name ) {
		if ( is_array( $benangMerahDevSettings ) && array_key_exists( $name, $benangMerahDevSettings ) ) {
			$GLOBALS["wg$name"] = $benangMerahDevSettings[$name];
		}
	}
	// Set here as in LocalSettings.php, before the extension adds its defaults.
	$benangMerahDevGroups = $benangMerahDevSettings['BenangMerahDevGroupPermissions'] ?? null;
	if ( is_array( $benangMerahDevGroups ) ) {
		foreach ( $benangMerahDevGroups as $benangMerahDevGroup => $benangMerahDevRights ) {
			foreach ( (array)$benangMerahDevRights as $benangMerahDevRight => $benangMerahDevValue ) {
				$wgGroupPermissions[$benangMerahDevGroup][$benangMerahDevRight] = (bool)$benangMerahDevValue;
			}
		}
	}
	// MediaWiki gives a temporary account only to a visitor who may create an account.
	if ( is_array( $benangMerahDevSettings ) && ( $benangMerahDevSettings['TemporaryAccounts'] ?? false ) === true ) {
		$wgAutoCreateTempUser['enabled'] = true;
		$wgGroupPermissions['*']['edit'] = true;
		$wgGroupPermissions['*']['createaccount'] = true;
	}
	// The limit of every logged-in account, curators included: MediaWiki takes a
	// limit set for a group, such as the curators', only where it allows more.
	$benangMerahDevConsentLimit = $benangMerahDevSettings['BenangMerahDevConsentLimit'] ?? null;
	if ( is_array( $benangMerahDevConsentLimit ) ) {
		$wgRateLimits['benangmerah-consent']['user'] = $benangMerahDevConsentLimit;
	}
	if ( is_array( $benangMerahDevSettings ) && PHP_SAPI !== 'cli' ) {
		$wgJobRunRate = (int)( $benangMerahDevSettings['BenangMerahDevJobRunRate'] ?? $wgJobRunRate );
		sleep( (int)( $benangMerahDevSettings['BenangMerahDevRequestDelay'] ?? 0 ) );
	}
	$benangMerahDevHidden = $benangMerahDevSettings['BenangMerahDevHidden'] ?? [];
	$benangMerahDevLocked = $benangMerahDevSettings['BenangMerahDevLocked'] ?? [];
	if ( is_array( $benangMerahDevHidden ) && is_array( $benangMerahDevLocked )
		&& ( $benangMerahDevHidden || $benangMerahDevLocked )
	) {
		$wgHooks['getUserPermissionsErrors'][] = static function (
			$title, $user, $action, &$result
		) use ( $benangMerahDevHidden, $benangMerahDevLocked ) {
			$page = $title->getPrefixedDBkey();
			if ( $action !== 'read' || $user->isAllowed( 'editinterface' ) || !(
				in_array( $page, $benangMerahDevLocked, true )
				|| ( in_array( $page, $benangMerahDevHidden, true ) && !$user->isAllowed( 'benangmerah-curate' ) )
			) ) {
				return true;
			}
			$result = [ 'badaccess-group0' ];
			return false;
		};
	}
}

// The smoke test holds a script up on its way to saving a result page and has a
// curator save a decision meanwhile, to see that the script does not overwrite
// it. BENANG_MERAH_DEV_HOLD says where: at "summary", when it words its edit
// summary, the script has read the page, and Benang Merah has yet to check that
// what it read is still the latest revision; at "save" that check is done, and
// MediaWiki has yet to make its own. The script writes a file when it gets
// there, and goes on once the smoke test has removed it, or after a minute.
$benangMerahDevHold = getenv( 'BENANG_MERAH_DEV_HOLD' );
if ( $benangMerahDevHold ) {
	$wgHooks[$benangMerahDevHold === 'save' ? 'MultiContentSave' : 'MessageCache::get'][] =
		static function ( $first ) use ( $benangMerahDevWork ) {
			static $held = false;
			// MessageCache::get gives the key of each message, MultiContentSave the revision to save.
			if ( $held || ( is_string( $first ) && !str_starts_with( $first, 'benangmerah-editsummary-' ) ) ) {
				return;
			}
			$held = true;
			$file = "$benangMerahDevWork/held.txt";
			touch( $file );
			for ( $waited = 0; is_file( $file ) && $waited < 600; $waited++ ) {
				usleep( 100000 );
				clearstatcache();
			}
		};
}
