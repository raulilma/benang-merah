<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit;

use MediaWiki\Extension\BenangMerah\DecisionCache;
use PHPUnit\Framework\TestCase;

/**
 * What the views keep to count goes as soon as anything it was decided from
 * changes, and only web requests keep it.
 *
 * @covers \MediaWiki\Extension\BenangMerah\DecisionCache
 */
class DecisionCacheTest extends TestCase {

	/**
	 * A purge that touchCheckKey() does not make, as when the object cache's database
	 * is busy, is reported, so that it is logged and made again from a job, and is not
	 * counted as made: the next change purges again instead of leaning on a hold-off
	 * that never began.
	 */
	public function testAFailedPurgeIsReportedAndNotCounted() {
		$purged = [];
		$touched = [];
		$touch = static function ( int $id ) use ( &$touched ): bool {
			$touched[] = $id;
			// The object cache takes every purge but the one of result 2.
			return $id !== 2;
		};
		$this->assertSame( [ 2 ], DecisionCache::touchEach( [ 1, 2, 3 ], $purged, 100.0, $touch ) );
		$this->assertSame( [ 1, 2, 3 ], $touched );
		$this->assertSame( [ 1 => 100.0, 3 => 100.0 ], $purged, 'only the purges that were made count' );

		// Half a second later, the same process changes all three again. The hold-off
		// of the purges of 1 and 3 covers this change too; 2 is purged again.
		$touched = [];
		$this->assertSame( [ 2 ], DecisionCache::touchEach( [ 1, 2, 3 ], $purged, 100.5, $touch ) );
		$this->assertSame( [ 2 ], $touched, 'a result whose purge failed is purged at its next change' );

		// A second after their purge, 1 and 3 are purged again.
		$touched = [];
		DecisionCache::touchEach( [ 3, 1 ], $purged, 101.0, $touch );
		$this->assertSame( [ 3, 1 ], $touched );
	}

	public function testPurgeEachResultOnce() {
		$purged = [];
		$touched = [];
		$touch = static function ( int $id ) use ( &$touched ): bool {
			$touched[] = $id;
			return true;
		};
		$this->assertSame( [], DecisionCache::touchEach( [ 4, '4', 0, -1, 7, 4 ], $purged, 10.0, $touch ) );
		$this->assertSame( [ 4, 7 ], $touched, 'each result once, and no page below 1' );
	}

	public static function provideKept(): array {
		return [
			'kept, with most of its hour left' => [ [ 'WikithonResponse:A' ], 3599.5, true ],
			'kept, and no proposal is used' => [ [], 3600.0, true ],
			'kept with no end' => [ [ 'WikithonResponse:A' ], INF, true ],
			// WANObjectCache::get() gives a negative time to live for a value that a
			// purge holds off, however new the value is: here it was kept 40 ms ago, and
			// a purge came after it in the same second, which began 0.44 s ago.
			'kept just before a purge in the same second' => [ [ 'WikithonResponse:A' ], -0.44, false ],
			'just purged' => [ [ 'WikithonResponse:A' ], -0.000001, false ],
			'at its end' => [ [ 'WikithonResponse:A' ], 0.0, false ],
			'nothing kept' => [ false, null, false ],
			'something else under the key' => [ 'WikithonResponse:A', 60.0, false ],
		];
	}

	/**
	 * A view uses what is kept only while no purge holds it off, so that a view a
	 * moment after another never counts with what that one kept before a change.
	 *
	 * @dataProvider provideKept
	 */
	public function testAViewUsesOnlyWhatNoPurgeHoldsOff( $value, ?float $curTTL, bool $fresh ) {
		$this->assertSame( $fresh, DecisionCache::isFresh( $value, $curTTL ) );
	}

	public static function provideProcesses(): array {
		return [
			'a page view' => [ 'index', false, 'fpm-fcgi', true ],
			'the API' => [ 'api', false, 'apache2handler', true ],
			'the REST API' => [ 'rest', false, 'fpm-fcgi', true ],
			"PHP's own web server" => [ 'index', false, 'cli-server', true ],
			'a maintenance script' => [ 'cli', false, 'cli', false ],
			'runJobs.php' => [ 'cli', true, 'cli', false ],
			'a job runner over HTTP' => [ 'rpc', true, 'fpm-fcgi', false ],
			'a script with an entry point of its own' => [ 'unknown', false, 'cli', false ],
			'a script under phpdbg' => [ 'unknown', false, 'phpdbg', false ],
		];
	}

	/**
	 * Only a web request keeps what it decides; a job runner or a maintenance script
	 * decides each time, and what it decides is uncacheable.
	 *
	 * @dataProvider provideProcesses
	 */
	public function testOnlyWebRequestsKeepWhatTheyDecide(
		string $entryPoint, bool $jobRunner, string $sapi, bool $keeps
	) {
		$this->assertSame( $keeps, DecisionCache::mayKeep( $entryPoint, $jobRunner, $sapi ) );
	}

	public static function provideAges(): array {
		return [
			'a view, a moment after the request began' => [ 0.3, true ],
			'a job at the end of a request, in its first seconds' => [ 2.5, true ],
			'just under 9 seconds in' => [ 8.999, true ],
			// A purge holds off for 11 seconds, from the whole second it came in, and a
			// change can follow the purge that covers it by up to a second.
			'9 seconds in' => [ 9.0, false ],
			'a slow view' => [ 12.0, false ],
			'a job 25 seconds into Special:RunJobs' => [ 25.0, false ],
		];
	}

	/**
	 * A web request keeps what it decides only in its first 9 seconds, so that what it
	 * read before a change is kept, if at all, while the purge for that change holds
	 * it off, whether a view or a job decided it.
	 *
	 * @dataProvider provideAges
	 */
	public function testAWebRequestKeepsOnlyWhileItIsYoung( float $age, bool $keeps ) {
		$started = 1765530000.25;
		$this->assertSame( $keeps, DecisionCache::isYoung( $started, $started + $age ) );
	}

	/**
	 * @param array $changes Settings that differ from those of a wiki with defaults
	 * @param array $globals Globals that differ
	 * @return string The settings hash of such a wiki
	 */
	private static function hash( array $changes = [], array $globals = [] ): string {
		$settings = $changes + [
			'BenangMerahProposalNamespaces' => [ 0 ],
			'BenangMerahConsentMode' => 'opt-in',
			'LanguageCode' => 'id',
			'ExtraNamespaces' => [ 3002 => 'WikithonResponse' ],
			'NamespaceAliases' => [],
			'AutoCreateTempUser' => [ 'enabled' => true, 'known' => false ],
			'CacheEpoch' => '20261201000000',
			// Neither of these decides.
			'Sitename' => 'Wiki',
			'MainCacheType' => 0,
		];
		return DecisionCache::settingsHash(
			static fn ( string $name ) => $settings[$name] ?? null,
			static fn ( string $name ) => $globals[$name] ?? null,
			'0.1.0',
			[ 'Approved Revs' ]
		);
	}

	public static function provideSettings(): array {
		return [
			'temporary accounts turned off, in a file that LocalSettings.php includes' => [
				[ 'AutoCreateTempUser' => [ 'enabled' => false, 'known' => false ] ], [], true,
			],
			'temporary accounts still known after that' => [
				[ 'AutoCreateTempUser' => [ 'enabled' => false, 'known' => true ] ], [], true,
			],
			'a new name for a namespace' => [
				[ 'NamespaceAliases' => [ 'Usulan' => 3002 ] ], [], true,
			],
			'another content language, which names the namespaces' => [ [ 'LanguageCode' => 'jv' ], [], true ],
			'a new namespace' => [
				[ 'ExtraNamespaces' => [ 3002 => 'WikithonResponse', 3004 => 'Usulan' ] ], [], true,
			],
			"one of Benang Merah's settings" => [ [ 'BenangMerahConsentMode' => 'opt-out' ], [], true ],
			'LocalSettings.php changed' => [ [ 'CacheEpoch' => '20261212000000' ], [], true ],
			'the namespaces Approved Revs reviews' => [
				[], [ 'egApprovedRevsEnabledNamespaces' => [ 3002 => true ] ], true,
			],
			'the name of the wiki' => [ [ 'Sitename' => 'Benang Merah dev' ], [], false ],
			'the main cache' => [ [ 'MainCacheType' => 3 ], [], false ],
		];
	}

	/**
	 * What was decided under other settings is never used: each setting that decides
	 * is part of the key, and one that does not leaves it as it was.
	 *
	 * @dataProvider provideSettings
	 */
	public function testSettingsHash( array $changes, array $globals, bool $differs ) {
		$this->assertSame( $differs, self::hash( $changes, $globals ) !== self::hash() );
	}

	public function testSettingsHashFollowsTheExtensions() {
		$hash = static fn ( string $version, array $loaded ) => DecisionCache::settingsHash(
			static fn () => null, static fn () => null, $version, $loaded
		);
		$this->assertNotSame( $hash( '0.1.0', [] ), $hash( '0.2.0', [] ), 'another version of Benang Merah' );
		$this->assertNotSame( $hash( '0.1.0', [] ), $hash( '0.1.0', [ 'FlaggedRevs' ] ), 'a review extension added' );
	}

	public static function providePageIds(): array {
		return [
			'MediaWiki 1.43 and 1.47: [ page id => true ]' => [ [ 41 => true, 7 => true ], [ 41, 7 ] ],
			"the hook's documentation: a list" => [ [ 41, 7 ], [ 41, 7 ] ],
			'one page restored' => [ [ 41 => true ], [ 41 ] ],
			'ids as strings' => [ [ '41' => true, 0 => '7' ], [ 41, 7 ] ],
			'none' => [ [], [] ],
			'no id below 1, and each once' => [ [ 0, -3, 7, 7 ], [ 7 ] ],
		];
	}

	/**
	 * An undelete purges the pages it restored, which MediaWiki gives as keys, not
	 * page 1 for each of them.
	 *
	 * @dataProvider providePageIds
	 */
	public function testPageIds( array $given, array $expected ) {
		$this->assertSame( $expected, DecisionCache::pageIds( $given ) );
	}
}
