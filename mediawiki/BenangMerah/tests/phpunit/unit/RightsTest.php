<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit;

use MediaWiki\Extension\BenangMerah\Rights;
use PHPUnit\Framework\TestCase;

/**
 * @covers \MediaWiki\Extension\BenangMerah\Rights
 */
class RightsTest extends TestCase {

	/** What a wiki has after the extension's defaults are merged in, before the callback. */
	private const DEFAULTS = [
		'*' => [ 'read' => true ],
		'user' => [ 'edit' => true ],
		'sysop' => [ 'block' => true, Rights::CURATE => true ],
		'benangmerah-curator' => [ Rights::CURATE => true ],
	];

	public static function provideGranted(): array {
		$defaults = self::DEFAULTS;
		$withConsent = self::DEFAULTS;
		$withConsent['sysop'][Rights::CONSENT] = true;
		$withConsent['benangmerah-curator'][Rights::CONSENT] = true;

		$sysopOff = self::DEFAULTS;
		$sysopOff['sysop'][Rights::CURATE] = false;
		$sysopOffAfter = $sysopOff;
		$sysopOffAfter['benangmerah-curator'][Rights::CONSENT] = true;

		$curatorsGroupOnly = self::DEFAULTS;
		$curatorsGroupOnly['benangmerah-curator'][Rights::CONSENT] = false;
		$curatorsGroupOnly['consent-keeper'] = [ Rights::CONSENT => true ];
		$curatorsGroupOnlyAfter = $curatorsGroupOnly;
		$curatorsGroupOnlyAfter['sysop'][Rights::CONSENT] = true;

		$sysopKeeps = $sysopOff;
		$sysopKeeps['sysop'][Rights::CONSENT] = true;
		$sysopKeepsAfter = $sysopKeeps;
		$sysopKeepsAfter['benangmerah-curator'][Rights::CONSENT] = true;

		$ownGroup = self::DEFAULTS;
		$ownGroup['jury'] = [ Rights::CURATE => true ];
		$ownGroupAfter = $withConsent;
		$ownGroupAfter['jury'] = [ Rights::CURATE => true ];

		$noCuratorGroup = self::DEFAULTS;
		unset( $noCuratorGroup['benangmerah-curator'] );
		$noCuratorGroupAfter = $noCuratorGroup;
		$noCuratorGroupAfter['sysop'][Rights::CONSENT] = true;

		$truthy = self::DEFAULTS;
		$truthy['benangmerah-curator'][Rights::CURATE] = 1;
		$truthyAfter = $withConsent;
		$truthyAfter['benangmerah-curator'][Rights::CURATE] = 1;

		return [
			'as set up by default, both groups get the new right' => [ $defaults, $withConsent ],
			'administrators without the curator right do not get it' => [ $sysopOff, $sysopOffAfter ],
			'a group the wiki said no for stays without it' => [ $curatorsGroupOnly, $curatorsGroupOnlyAfter ],
			'a group the wiki gave it keeps it, curator right or not' => [ $sysopKeeps, $sysopKeepsAfter ],
			'a group of the wiki\'s own gets it only when given' => [ $ownGroup, $ownGroupAfter ],
			'a default group the wiki removed is not made again' => [ $noCuratorGroup, $noCuratorGroupAfter ],
			'a curator right given as 1, which MediaWiki counts' => [ $truthy, $truthyAfter ],
		];
	}

	/**
	 * @dataProvider provideGranted
	 */
	public function testGranted( array $granted, array $expected ): void {
		[ $after, $revoked ] = Rights::withDefaults( $granted, [] );
		$this->assertSame( $expected, $after );
		$this->assertSame( [], $revoked );
	}

	public static function provideRevoked(): array {
		return [
			'nothing revoked' => [ [], [] ],
			'revoking the curator right revokes the new one with it' => [
				[ 'trainee' => [ Rights::CURATE => true ] ],
				[ 'trainee' => [ Rights::CURATE => true, Rights::CONSENT => true ] ],
			],
			'unless the wiki says what to do with the new one' => [
				[ 'trainee' => [ Rights::CURATE => true, Rights::CONSENT => false ] ],
				[ 'trainee' => [ Rights::CURATE => true, Rights::CONSENT => false ] ],
			],
			'a revocation the wiki took back, or of another right, changes nothing' => [
				[ 'trainee' => [ Rights::CURATE => false ], 'user' => [ 'edit' => true ] ],
				[ 'trainee' => [ Rights::CURATE => false ], 'user' => [ 'edit' => true ] ],
			],
			'the new right revoked on its own stays so' => [
				[ 'student' => [ Rights::CONSENT => true ] ],
				[ 'student' => [ Rights::CONSENT => true ] ],
			],
		];
	}

	/**
	 * @dataProvider provideRevoked
	 */
	public function testRevoked( array $revoked, array $expected ): void {
		[ $granted, $after ] = Rights::withDefaults( self::DEFAULTS, $revoked );
		$this->assertSame( $expected, $after );
		$this->assertTrue( $granted['benangmerah-curator'][Rights::CONSENT] );
	}

	/**
	 * A bot password or an OAuth consumer holds the consent right only with a
	 * grant that gives that right alone, chosen on its own, never with the
	 * grant for editing pages that curator tools ask for.
	 */
	public function testConsentHasAGrantOfItsOwn(): void {
		$root = dirname( __DIR__, 3 );
		$extension = json_decode( (string)file_get_contents( "$root/extension.json" ), true );
		$grants = $extension['GrantPermissions'];
		$this->assertSame( [ Rights::CONSENT => true ], $grants[Rights::CONSENT] );
		foreach ( $grants as $grant => $rights ) {
			if ( $grant !== Rights::CONSENT ) {
				$this->assertArrayNotHasKey( Rights::CONSENT, $rights, "the $grant grant does not carry it" );
			}
		}
		$this->assertTrue( $grants['editpage'][Rights::CURATE], 'curator tools still work with editpage' );
		$this->assertSame( 'administration', $extension['GrantPermissionGroups'][Rights::CONSENT] );
		$this->assertSame( 'security', $extension['GrantRiskGroups'][Rights::CONSENT] );
		$messages = json_decode( (string)file_get_contents( "$root/i18n/en.json" ), true );
		$this->assertArrayHasKey( 'grant-' . Rights::CONSENT, $messages, 'the grant has a name to show' );
	}

	public function testOnRegistration(): void {
		$names = [ 'wgGroupPermissions', 'wgRevokePermissions' ];
		$saved = array_intersect_key( $GLOBALS, array_flip( $names ) );
		try {
			$GLOBALS['wgGroupPermissions'] = self::DEFAULTS;
			$GLOBALS['wgRevokePermissions'] = [ 'trainee' => [ Rights::CURATE => true ] ];
			Rights::onRegistration();
			$this->assertTrue( $GLOBALS['wgGroupPermissions']['sysop'][Rights::CONSENT] );
			$this->assertTrue( $GLOBALS['wgGroupPermissions']['benangmerah-curator'][Rights::CONSENT] );
			$this->assertTrue( $GLOBALS['wgRevokePermissions']['trainee'][Rights::CONSENT] );
		} finally {
			foreach ( $names as $name ) {
				if ( array_key_exists( $name, $saved ) ) {
					$GLOBALS[$name] = $saved[$name];
				} else {
					unset( $GLOBALS[$name] );
				}
			}
		}
	}
}
