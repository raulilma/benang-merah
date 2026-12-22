<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

/**
 * The two rights of Benang Merah. CURATE is for grouping: every curator
 * action on Special:BenangMerah and through the API, and editing a result
 * page. CONSENT is for what says something about the writers: recording
 * consent and a parent's or guardian's agreement on
 * Special:BenangMerahConsent, reading the consent log, and seeing which
 * proposals were held back from quotes and why. The host decides who holds
 * which, so that, for example, young volunteers can group proposals without
 * seeing the consent records of writers under 18. CURATE comes with the
 * editpage grant, and CONSENT with a grant of its own (extension.json), so a
 * bot password or an OAuth consumer holds CONSENT only when it was given that
 * grant.
 *
 * Before CONSENT existed, CURATE covered both. So that a wiki set up before
 * then works as it did, the groups that get CURATE by default (DEFAULT_GROUPS)
 * also get CONSENT as long as they hold CURATE and the wiki says nothing
 * about CONSENT for them, and a wiki that revokes CURATE from a group in
 * $wgRevokePermissions revokes CONSENT with it. Any other group holds
 * CONSENT only when the wiki gives it.
 *
 * This class has no MediaWiki dependencies, so it can be unit tested on its own.
 */
class Rights {

	/** Right needed for grouping. */
	public const CURATE = 'benangmerah-curate';

	/** Right needed for consent records, the consent log and the flagged proposals. */
	public const CONSENT = 'benangmerah-consent';

	/** The groups extension.json gives CURATE, which get CONSENT with it by default. */
	public const DEFAULT_GROUPS = [ 'sysop', 'benangmerah-curator' ];

	/**
	 * The extension's registration callback: it runs after MediaWiki has put
	 * the wiki's settings and the extension's defaults together, before any
	 * right is checked.
	 */
	public static function onRegistration(): void {
		[ $GLOBALS['wgGroupPermissions'], $GLOBALS['wgRevokePermissions'] ] = self::withDefaults(
			$GLOBALS['wgGroupPermissions'] ?? [],
			$GLOBALS['wgRevokePermissions'] ?? []
		);
	}

	/**
	 * Who holds CONSENT by default, given who holds CURATE.
	 *
	 * @param array<string,array<string,bool>> $granted $wgGroupPermissions, with
	 *  the extension's defaults merged in
	 * @param array<string,array<string,bool>> $revoked $wgRevokePermissions
	 * @return array{0:array<string,array<string,bool>>,1:array<string,array<string,bool>>}
	 *  Both, with CONSENT added where it is given or revoked by default
	 */
	public static function withDefaults( array $granted, array $revoked ): array {
		foreach ( self::DEFAULT_GROUPS as $group ) {
			if ( isset( $granted[$group] ) && is_array( $granted[$group] )
				&& !array_key_exists( self::CONSENT, $granted[$group] )
				&& !empty( $granted[$group][self::CURATE] )
			) {
				$granted[$group][self::CONSENT] = true;
			}
		}
		foreach ( $revoked as $group => $rights ) {
			if ( is_array( $rights ) && !array_key_exists( self::CONSENT, $rights )
				&& !empty( $rights[self::CURATE] )
			) {
				$revoked[$group][self::CONSENT] = true;
			}
		}
		return [ $granted, $revoked ];
	}
}
