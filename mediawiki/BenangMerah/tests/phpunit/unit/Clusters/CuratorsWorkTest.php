<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Clusters;

use MediaWiki\Extension\BenangMerah\Clusters\ClustersValidator;
use MediaWiki\Extension\BenangMerah\Clusters\Curation;
use MediaWiki\Extension\BenangMerah\Clusters\SchemaValidator;
use MediaWiki\Extension\BenangMerah\Tests\CuratorsWork\BrokenPromise;
use MediaWiki\Extension\BenangMerah\Tests\CuratorsWork\Sequence;
use PHPUnit\Framework\TestCase;
use stdClass;

/**
 * The front page promises that when the engine runs again, the curators' work
 * stays, and new matches come only as suggestions. CarryTest and the tests next
 * to it give an example of each rule. This test looks for the orders of events
 * that nobody thought of: it plays random sequences of imports and curators'
 * actions, and checks every promise of mediawiki/README.md after each step (see
 * Promises).
 *
 * The seeds are fixed, so each run plays the same sequences. To play more of
 * them, or one of them again:
 *
 *   BENANG_MERAH_SEQUENCES=20000 vendor/bin/phpunit --filter CuratorsWorkTest
 *   BENANG_MERAH_SEQUENCES=1 BENANG_MERAH_SEED=4 vendor/bin/phpunit --filter CuratorsWorkTest
 *
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\Carry
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\Carried
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\Curation
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\Moves
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument
 */
class CuratorsWorkTest extends TestCase {

	/** About 12 seconds in CI */
	private const SEQUENCES = 500;

	/** Enough for a few rounds of the engine with curators at work between them */
	private const STEPS = 25;

	private static function validator(): ClustersValidator {
		return new ClustersValidator(
			new SchemaValidator( dirname( __DIR__, 4 ) . '/schema/clusters.schema.json' )
		);
	}

	public function testThePromisesHoldInEveryOrderOfEvents() {
		$validator = self::validator();
		$first = (int)( getenv( 'BENANG_MERAH_SEED' ) ?: 1 );
		$last = $first - 1 + (int)( getenv( 'BENANG_MERAH_SEQUENCES' ) ?: self::SEQUENCES );
		$made = [];
		for ( $seed = $first; $seed <= $last; $seed++ ) {
			$sequence = new Sequence( $validator );
			try {
				$sequence->random( $seed, self::STEPS );
			} catch ( BrokenPromise $e ) {
				self::fail( $sequence->shortened( $e, $seed ) );
			}
			$made += $sequence->made;
		}
		if ( $last - $first + 1 >= self::SEQUENCES ) {
			// Each action was made, and was refused where another curator or an import came in between.
			foreach ( [ 'import', 'import that replaces the page', ...Curation::OPERATIONS ] as $what ) {
				$this->assertArrayHasKey( $what, $made );
			}
			foreach ( Curation::OPERATIONS as $op ) {
				$this->assertArrayHasKey( "$op refused: what it acts on changed", $made );
			}
		}
		$this->addToAssertionCount( 1 );
	}

	/**
	 * The test above can fail: once imports forget notes, it says so, in the few
	 * steps that show it.
	 */
	public function testABrokenPromiseIsFoundAndTheStepsToItAreShort() {
		$forget = static function ( stdClass $data ) {
			foreach ( $data->groups as $group ) {
				unset( $group->curation->note );
			}
		};
		$seed = 0;
		$said = '';
		while ( $said === '' ) {
			$sequence = new Sequence( self::validator(), $forget );
			try {
				$sequence->random( ++$seed, self::STEPS );
			} catch ( BrokenPromise $e ) {
				$said = $sequence->shortened( $e, $seed );
			}
		}
		$this->assertMatchesRegularExpression( '/^What happened: the note of (g\d+): expected (Note \d+), found ""\.$' .
			'.*^1\. An import\..*^\d\. A curator: note \1, note "\2"$.*^\d\. An import\./ms', $said );
		$this->assertStringNotContainsString( "\n6. ", $said );
		$this->assertStringContainsString( "BENANG_MERAH_SEED=$seed", $said );
	}
}
