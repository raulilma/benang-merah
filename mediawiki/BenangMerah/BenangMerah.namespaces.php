<?php
// SPDX-License-Identifier: GPL-2.0-or-later
/**
 * Namespace names for the BenangMerah namespace pair.
 *
 * @file
 * @ingroup Extensions
 */

$namespaceNames = [];

// So that this file can be loaded where the extension itself is not.
if ( !defined( 'NS_BENANGMERAH' ) ) {
	define( 'NS_BENANGMERAH', 2440 );
	define( 'NS_BENANGMERAH_TALK', 2441 );
}

/** English (English) */
$namespaceNames['en'] = [
	NS_BENANGMERAH => 'BenangMerah',
	NS_BENANGMERAH_TALK => 'BenangMerah_talk',
];

/** Indonesian (Bahasa Indonesia) */
$namespaceNames['id'] = [
	NS_BENANGMERAH => 'BenangMerah',
	NS_BENANGMERAH_TALK => 'Pembicaraan_BenangMerah',
];
