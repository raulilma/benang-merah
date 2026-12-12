<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Clusters;

use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\Curation;
use MediaWiki\Extension\BenangMerah\Clusters\ShownCounts;
use PHPUnit\Framework\TestCase;
use stdClass;

/**
 * The counts the views give leave out the proposals a reader may not see.
 *
 * The test result has nine proposals: g1 holds 01 (jv), 02 and 03, g2 holds
 * 04 and 05 (en), g3 holds 06 and 07, 08 (en) is a unique voice and 09 is
 * flagged empty; 03 is flagged as a duplicate of 02 too. The result gives the
 * language of 01, 04, 06 and 08 only, in the excerpts that quote them.
 *
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\ShownCounts
 */
class ShownCountsTest extends TestCase {

	private const P = 'WikithonResponse:Uji_';

	private static function fixture(): stdClass {
		return json_decode(
			file_get_contents( __DIR__ . '/../../data/clusters-curation.json' ), false, 512, JSON_THROW_ON_ERROR
		);
	}

	/**
	 * @param string ...$numbers
	 * @return string[] Response ids
	 */
	private static function ids( string ...$numbers ): array {
		return array_map( static fn ( string $number ) => self::P . $number, $numbers );
	}

	/**
	 * @param stdClass $data
	 * @param string ...$hidden The proposals the reader may not see
	 * @return ShownCounts
	 */
	private static function counts( stdClass $data, string ...$hidden ): ShownCounts {
		$doc = new ClustersDocument( $data );
		return new ShownCounts( $doc, array_diff( $doc->getResponseIds(), self::ids( ...$hidden ) ) );
	}

	public function testWhileEveryProposalIsShownTheCountsAreThoseOfTheResult() {
		$data = self::fixture();
		$doc = new ClustersDocument( $data );
		$counts = self::counts( $data );

		$this->assertSame( [ 'total' => 9, 'grouped' => 7, 'unique' => 1, 'flagged' => 2 ], $counts->summary() );
		$this->assertSame( $doc->getLanguageCounts(), $counts->languages() );
		foreach ( $doc->getGroups() as $group ) {
			$this->assertSame( $doc->getCombinedSize( $group ), $counts->size( $group ) );
			$this->assertSame( $doc->getCombinedLanguages( $group ), $counts->groupLanguages( $group ) );
			$this->assertSame( $doc->getCombinedMembers( $group ), $counts->members( $group ) );
		}
		$this->assertEquals( $doc->getUnique(), $counts->unique() );
		$this->assertEquals( $doc->getFlags(), $counts->flags() );
	}

	public function testAProposalLeftOutIsInNoCount() {
		$data = self::fixture();
		$doc = new ClustersDocument( $data );
		// 02 withdrawn, 08 used without consent, 09 deleted.
		$counts = self::counts( $data, '02', '08', '09' );

		$this->assertSame( [ 'total' => 6, 'grouped' => 6, 'unique' => 0, 'flagged' => 1 ], $counts->summary(),
			'02 leaves its group, 08 the unique voices, 09 the empty ones; only the flag of 03 is left' );
		$g1 = $doc->getGroup( 'g1' );
		$this->assertSame( 2, $counts->size( $g1 ) );
		$this->assertSame( 2, $counts->ownSize( $g1 ) );
		$this->assertSame( self::ids( '01', '03' ), $counts->members( $g1 ) );
		$this->assertSame( [], $counts->unique() );
		$this->assertSame( [ self::P . '03' ], array_column( $counts->flags(), 'response_id' ) );
		$this->assertTrue( $counts->isShown( self::P . '03' ) );
		$this->assertFalse( $counts->isShown( self::P . '02' ) );
		$this->assertSame( self::ids( '07', '01' ), $counts->filter( self::ids( '07', '02', '01', '08' ) ) );
	}

	public function testAProposalDecidedAgainCountsAsDecided() {
		$data = self::fixture();
		$counts = self::counts( $data, '02', '08' );

		$this->assertSame( $counts, $counts->withDecided( self::ids( '01', '02' ), self::ids( '01' ) ),
			'the same decisions change nothing' );
		$again = $counts->withDecided( self::ids( '01', '02', '03' ), self::ids( '02', '03' ) );
		$this->assertSame( [ 'total' => 7, 'grouped' => 6, 'unique' => 0, 'flagged' => 2 ], $again->summary(),
			'01 leaves the counts, 02 comes back, and the rest stay as they were' );
		$this->assertFalse( $again->isShown( self::P . '01' ) );
		$this->assertTrue( $again->isShown( self::P . '02' ) );
		$this->assertFalse( $again->isShown( self::P . '08' ) );
		$this->assertSame( [ 'total' => 7, 'grouped' => 6, 'unique' => 0, 'flagged' => 2 ], self::counts(
			$data, '01', '08'
		)->summary(), 'as if decided so from the start' );
	}

	public function testTheLanguageOfAProposalLeftOutIsWorkedOutFromItsGroup() {
		$data = self::fixture();
		$doc = new ClustersDocument( $data );
		// g1 has two in Indonesian and one in Javanese, and the result says 01 is the Javanese one.
		$counts = self::counts( $data, '02', '08' );

		$this->assertSame( [ 'id' => 1, 'jv' => 1 ], $counts->groupLanguages( $doc->getGroup( 'g1' ) ) );
		$this->assertSame( [ 'id' => 4, 'en' => 1, 'jv' => 1 ], $counts->languages(),
			'ties keep the order of the result' );
		$this->assertSame( [ 'id' => 1 ], self::counts( $data, '05' )->groupLanguages( $doc->getGroup( 'g2' ) ),
			'04 is the Indonesian one of g2, so 05 is the one in English' );
	}

	public function testThereIsNoMixWhenTheLanguageOfOneLeftOutCannotBeTold() {
		$data = self::fixture();
		// Without the language of 04, g2 has one in Indonesian and one in English, and 05 could be either.
		unset( $data->groups[1]->representatives[0]->lang );
		$doc = new ClustersDocument( $data );
		$counts = self::counts( $data, '05' );

		$this->assertNull( $counts->languages() );
		$this->assertNull( $counts->groupLanguages( $doc->getGroup( 'g2' ) ) );
		$this->assertSame( 1, $counts->size( $doc->getGroup( 'g2' ) ), 'the size can still be told' );
		$this->assertSame( [ 'total' => 8, 'grouped' => 6, 'unique' => 1, 'flagged' => 2 ], $counts->summary() );
		$this->assertSame( [ 'id' => 2, 'jv' => 1 ], $counts->groupLanguages( $doc->getGroup( 'g1' ) ),
			'every other group keeps its mix' );

		// Since schema 1.1, the result gives the language of every member of a group.
		$data->groups[1]->member_details = (object)[
			self::P . '04' => (object)[ 'lang' => 'id', 'similarity' => 0.5 ],
			self::P . '05' => (object)[ 'lang' => 'en', 'similarity' => 0.5 ],
		];
		$this->assertSame( [ 'id' => 5, 'en' => 1, 'jv' => 1 ], self::counts( $data, '05' )->languages() );
	}

	public function testAGroupCountsTheGroupsMergedIntoIt() {
		$data = Curation::apply( self::fixture(), 'merge', 'g2', [ 'into' => 'g1' ] )->data;
		$doc = new ClustersDocument( $data );
		$counts = self::counts( $data, '04' );
		$g1 = $doc->getGroup( 'g1' );

		$this->assertSame( 4, $counts->size( $g1 ) );
		$this->assertSame( 3, $counts->ownSize( $g1 ) );
		$this->assertSame( 1, $counts->ownSize( $doc->getGroup( 'g2' ) ) );
		$this->assertSame( self::ids( '01', '02', '03', '05' ), $counts->members( $g1 ) );
		$this->assertSame( [ 'id' => 2, 'jv' => 1, 'en' => 1 ], $counts->groupLanguages( $g1 ) );
	}

	public function testWithNothingShownEveryCountIsNothing() {
		$doc = new ClustersDocument( self::fixture() );
		$counts = new ShownCounts( $doc, [] );

		$this->assertSame( [ 'total' => 0, 'grouped' => 0, 'unique' => 0, 'flagged' => 0 ], $counts->summary() );
		$this->assertSame( [], $counts->languages() );
		$this->assertSame( 0, $counts->size( $doc->getGroup( 'g1' ) ) );
		$this->assertSame( [], $counts->groupLanguages( $doc->getGroup( 'g1' ) ) );
	}
}
