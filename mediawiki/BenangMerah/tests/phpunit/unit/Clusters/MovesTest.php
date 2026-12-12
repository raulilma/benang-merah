<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Clusters;

use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersValidator;
use MediaWiki\Extension\BenangMerah\Clusters\Curation;
use MediaWiki\Extension\BenangMerah\Clusters\CurationChange;
use MediaWiki\Extension\BenangMerah\Clusters\CurationException;
use MediaWiki\Extension\BenangMerah\Clusters\SchemaValidator;
use PHPUnit\Framework\TestCase;
use stdClass;

/**
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\Moves
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\Curation
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\CurationChange
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument
 */
class MovesTest extends TestCase {

	private const P = 'WikithonResponse:Uji_';

	/**
	 * The test result, as the engine writes it since schema 1.1: with each
	 * member's language and similarity, and the closest group of the unique voice.
	 */
	private static function fixture(): stdClass {
		$data = json_decode(
			file_get_contents( __DIR__ . '/../../data/clusters-curation.json' ), false, 512, JSON_THROW_ON_ERROR
		);
		$data->schema_version = '1.1';
		$data->generator->settings = (object)[ 'threshold' => (object)[ 'mode' => 'auto', 'value' => 0.28 ] ];
		$details = [
			'g1' => [ '01' => [ 'jv', 0.61 ], '02' => [ 'id', 0.55 ], '03' => [ 'id', 0.4 ] ],
			'g2' => [ '04' => [ 'id', 0.33 ], '05' => [ 'en', 0.33 ] ],
			'g3' => [ '06' => [ 'id', 0.5 ], '07' => [ 'id', 0.5 ] ],
		];
		foreach ( $data->groups as $group ) {
			$group->member_details = new stdClass();
			foreach ( $details[$group->id] as $number => [ $lang, $similarity ] ) {
				$group->member_details->{self::P . $number} = (object)[ 'lang' => $lang, 'similarity' => $similarity ];
			}
		}
		$data->groups[0]->borderline = (object)[ 'split' => true, 'join' => false ];
		$data->unique[0]->closest_group = (object)[ 'id' => 'g2', 'similarity' => 0.21 ];
		return $data;
	}

	private static function assertStillValid( CurationChange $change ): void {
		$validator = new ClustersValidator(
			new SchemaValidator( dirname( __DIR__, 4 ) . '/schema/clusters.schema.json' )
		);
		self::assertSame( [], $validator->validate( $change->data ), 'the result stays valid' );
	}

	private static function assertFails( string $key, array $params, callable $action ): void {
		try {
			$action();
		} catch ( CurationException $e ) {
			self::assertSame( $key, $e->getMessageKey() );
			self::assertSame( $params, $e->getParams() );
			return;
		}
		self::fail( "Expected $key" );
	}

	/**
	 * @param string ...$numbers
	 * @return string[] Response ids
	 */
	private static function ids( string ...$numbers ): array {
		return array_map( static fn ( string $number ) => self::P . $number, $numbers );
	}

	private static function move( stdClass $data, string $from, array $numbers, string $into ): CurationChange {
		return Curation::apply( $data, 'move', $from, [ 'proposals' => self::ids( ...$numbers ), 'into' => $into ] );
	}

	public function testTheResultSaysWhereEachProposalIsAndHowCloseItIs() {
		$doc = new ClustersDocument( self::fixture() );
		$this->assertSame( 'g1', $doc->getPlace( self::P . '02' ) );
		$this->assertSame( ClustersDocument::UNIQUE, $doc->getPlace( self::P . '08' ) );
		$this->assertNull( $doc->getPlace( self::P . '09' ), 'an empty proposal is in no place' );
		$this->assertSame( 0.55, $doc->getSimilarity( self::P . '02' ) );
		$this->assertSame( 0.21, $doc->getSimilarity( self::P . '08' ) );
		$this->assertSame( [ 'g2', 0.21 ], $doc->getClosestGroup( self::P . '08' ) );
		$this->assertNull( $doc->getClosestGroup( self::P . '02' ) );
		$this->assertSame( 0.28, $doc->getThreshold() );
		$this->assertSame( [ self::P . '04', self::P . '05' ],
			array_keys( ClustersDocument::getMemberDetails( $doc->getGroup( 'g2' ) ) ) );

		$old = new ClustersDocument( json_decode(
			file_get_contents( __DIR__ . '/../../data/clusters-curation.json' ), false, 512, JSON_THROW_ON_ERROR
		) );
		$this->assertNull( $old->getSimilarity( self::P . '02' ), 'a 1.0 result has no similarities' );
		$this->assertNull( $old->getClosestGroup( self::P . '08' ) );
		$this->assertNull( $old->getThreshold() );
	}

	public function testMoveFromOneGroupToAnother() {
		$change = self::move( self::fixture(), 'g1', [ '02' ], 'g2' );
		$this->assertTrue( $change->changed );
		$this->assertSame( 'benangmerah-editsummary-move', $change->summaryKey );
		$this->assertSame( [ 1, 'g1', 'g2' ], $change->summaryParams );
		$this->assertSame( [], $change->more );
		self::assertStillValid( $change );

		[ $g1, $g2 ] = $change->data->groups;
		$this->assertSame( self::ids( '01', '03' ), $g1->members );
		$this->assertSame( 2, $g1->size );
		$this->assertEquals( (object)[ 'jv' => 1, 'id' => 1 ], $g1->languages );
		$this->assertSame( self::ids( '04', '05', '02' ), $g2->members );
		$this->assertSame( [ 'id' => 2, 'en' => 1 ], (array)$g2->languages, 'largest first' );
		$this->assertEquals( (object)[ 'lang' => 'id' ], $g2->member_details->{self::P . '02'},
			'a moved proposal has no similarity: the engine never measured it against this group' );
		$this->assertSame( 0.33, $g2->member_details->{self::P . '04'}->similarity, 'the others keep theirs' );
		$this->assertFalse( isset( $g1->cohesion ) || isset( $g1->borderline ),
			'the marks that described the group as the engine drew it go' );
		$this->assertSame( 7, $change->data->summary->responses_grouped );
		$this->assertSame( 1, $change->data->summary->responses_unique );
		$this->assertEquals( self::fixture()->groups[2], $change->data->groups[2], 'other groups stay as they were' );
		$this->assertEquals( (object)[ 'moved' => (object)[ self::P . '02' => 'g2' ] ], $change->data->curation,
			'the result records where a curator moved it' );
		$this->assertSame( [ self::P . '02' => 'g2' ], ( new ClustersDocument( $change->data ) )->getMoved() );
	}

	public function testMoveOutOfEveryGroupAndBackIn() {
		$out = self::move( self::fixture(), 'g2', [ '04' ], 'unique' );
		$this->assertSame( 'benangmerah-editsummary-move-out', $out->summaryKey );
		$this->assertSame( [ 1, 'g2' ], $out->summaryParams );
		$this->assertSame( [ [ 'benangmerah-editsummary-removed', [ 'g2' ] ] ], $out->more,
			'a group left with one proposal is removed, and says so' );
		self::assertStillValid( $out );
		$this->assertSame( [ 'g1', 'g3' ], array_column( $out->data->groups, 'id' ) );
		$this->assertEquals( [
			(object)[
				'response_id' => self::P . '08', 'lang' => 'en', 'text' => 'A synthetic answer that stands alone.',
			],
			(object)[ 'response_id' => self::P . '04', 'lang' => 'id' ],
			(object)[ 'response_id' => self::P . '05', 'lang' => 'en' ],
		], $out->data->unique, 'its last proposal joins the unique voices, and no closest group points at it' );
		$this->assertSame( 5, $out->data->summary->responses_grouped );
		$this->assertSame( 3, $out->data->summary->responses_unique );
		$this->assertEquals( (object)[ self::P . '04' => 'unique' ], $out->data->curation->moved,
			'no curator chose where the proposal left alone went' );

		$in = self::move( $out->data, 'unique', [ '08', '05' ], 'g1' );
		$this->assertSame( 'benangmerah-editsummary-move-in', $in->summaryKey );
		$this->assertSame( [ 2, 'g1' ], $in->summaryParams );
		self::assertStillValid( $in );
		$this->assertSame( self::ids( '01', '02', '03', '08', '05' ), $in->data->groups[0]->members );
		$this->assertSame( [ 'id' => 2, 'en' => 2, 'jv' => 1 ], (array)$in->data->groups[0]->languages );
		$this->assertSame( self::ids( '04' ), array_column( $in->data->unique, 'response_id' ) );
		$this->assertEquals( (object)[ self::P . '04' => 'unique', self::P . '08' => 'g1', self::P . '05' => 'g1' ],
			$in->data->curation->moved );
	}

	public function testMoveSeveralAtOnce() {
		$change = self::move( self::fixture(), 'g1', [ '02', '03', '02' ], 'g3' );
		$this->assertSame( [ 2, 'g1', 'g3' ], $change->summaryParams, 'each proposal counts once' );
		$this->assertSame( [ [ 'benangmerah-editsummary-removed', [ 'g1' ] ] ], $change->more );
		self::assertStillValid( $change );
		$this->assertSame( self::ids( '06', '07', '02', '03' ), $change->data->groups[1]->members );

		$all = self::move( self::fixture(), 'g3', [ '06', '07' ], 'g1' );
		$this->assertSame( [ [ 'benangmerah-editsummary-removed-empty', [ 'g3' ] ] ], $all->more );
		self::assertStillValid( $all );
		$this->assertSame( [ 'g1', 'g2' ], array_column( $all->data->groups, 'id' ) );
	}

	public function testAGroupThatLosesItsQuotedProposalQuotesAnother() {
		$change = self::move( self::fixture(), 'g1', [ '01' ], 'g2' );
		self::assertStillValid( $change );
		$this->assertEquals( [ (object)[ 'response_id' => self::P . '02', 'lang' => 'id' ] ],
			$change->data->groups[0]->representatives,
			'the first proposal the engine did not flag: 03 repeats 02' );
		$this->assertSame( [ self::P . '04' ], array_column( $change->data->groups[1]->representatives, 'response_id' ),
			'the group it joins quotes what the engine chose' );
	}

	public function testMoveFromAGroupMergedIntoTheOneShown() {
		$merged = Curation::apply( self::fixture(), 'merge', 'g3', [ 'into' => 'g1' ] )->data;
		$change = self::move( $merged, 'g1', [ '06' ], 'g2' );
		$this->assertSame( [ [ 'benangmerah-editsummary-removed-merged', [ 'g3', 'g1' ] ] ], $change->more,
			'the proposal g3 had left joins the group it was merged into' );
		self::assertStillValid( $change );
		$this->assertSame( [ 'g1', 'g2' ], array_column( $change->data->groups, 'id' ) );
		$this->assertSame( self::ids( '01', '02', '03', '07' ), $change->data->groups[0]->members );
		$this->assertSame( self::ids( '04', '05', '06' ), $change->data->groups[1]->members );
	}

	public function testSplitAGroup() {
		$four = self::move( self::fixture(), 'unique', [ '08' ], 'g1' )->data;
		$change = Curation::apply( $four, 'split', 'g1', [ 'proposals' => self::ids( '08', '02' ) ] );
		$this->assertSame( 'benangmerah-editsummary-split', $change->summaryKey );
		$this->assertSame( [ 2, 'g1', 'g4' ], $change->summaryParams );
		self::assertStillValid( $change );
		$this->assertSame( [ 'g1', 'g4', 'g2', 'g3' ], array_column( $change->data->groups, 'id' ),
			'the new group comes right after the one it was split from' );
		$new = $change->data->groups[1];
		$this->assertSame( self::ids( '08', '02' ), $new->members );
		$this->assertSame( [ 'en' => 1, 'id' => 1 ], (array)$new->languages );
		$this->assertEquals( (object)[ 'text' => new stdClass(), 'source' => 'auto' ], $new->label );
		$this->assertEquals( (object)[ 'status' => 'auto' ], $new->curation );
		$this->assertEquals( [ (object)[ 'response_id' => self::P . '08', 'lang' => 'en' ] ], $new->representatives );
		$this->assertEquals( (object)[ 'lang' => 'id' ], $new->member_details->{self::P . '02'} );
		$this->assertSame( self::ids( '01', '03' ), $change->data->groups[0]->members );
		$this->assertEquals( (object)[ self::P . '08' => 'g4', self::P . '02' => 'g4' ], $change->data->curation->moved,
			'a proposal moved again has its latest place' );

		$quoted = Curation::apply( $four, 'split', 'g1', [ 'proposals' => self::ids( '01', '02' ) ] );
		$this->assertSame( [ self::P . '01' ], array_column( $quoted->data->groups[1]->representatives, 'response_id' ),
			'a quoted proposal stays quoted in the new group' );
		self::assertStillValid( $quoted );
	}

	public function testANewGroupFromUniqueVoices() {
		$out = self::move( self::fixture(), 'g2', [ '04' ], 'unique' )->data;
		$change = Curation::apply( $out, 'split', 'unique', [ 'proposals' => self::ids( '04', '08' ) ] );
		$this->assertSame( 'benangmerah-editsummary-split-unique', $change->summaryKey );
		$this->assertSame( [ 2, 'g4' ], $change->summaryParams, 'the next id after the highest, never one reused' );
		self::assertStillValid( $change );
		$this->assertSame( [ 'g1', 'g3', 'g4' ], array_column( $change->data->groups, 'id' ) );
		$this->assertSame( self::ids( '05' ), array_column( $change->data->unique, 'response_id' ) );
		$this->assertSame( 7, $change->data->summary->responses_grouped );
	}

	public function testANewGroupTakesNoIdOnTheListOfDecisions() {
		$data = self::fixture();
		$data->curation = (object)[ 'uncarried' => [
			(object)[ 'group' => 'g7', 'note' => 'Catatan', 'proposals' => self::ids( '01' ) ],
		] ];
		$change = Curation::apply( $data, 'split', 'g1', [ 'proposals' => self::ids( '01', '02' ) ] );
		$this->assertSame( [ 2, 'g1', 'g8' ], $change->summaryParams );
		self::assertStillValid( $change );
	}

	public function testMoveRules() {
		$data = self::fixture();
		self::assertFails( 'benangmerah-error-move-choose', [], static fn () => self::move( $data, 'g1', [], 'g2' ) );
		self::assertFails( 'benangmerah-error-move-choose', [],
			static fn () => Curation::apply( $data, 'move', 'g1', [ 'proposals' => 'x', 'into' => 'g2' ] ) );
		self::assertFails( 'benangmerah-error-move-into', [], static fn () => self::move( $data, 'g1', [ '01' ], '' ) );
		self::assertFails( 'benangmerah-error-move-into', [],
			static fn () => Curation::apply( $data, 'move', 'g1', [ 'proposals' => self::ids( '01' ) ] ) );
		self::assertFails( 'benangmerah-error-move-same', [ 'g1' ],
			static fn () => self::move( $data, 'g1', [ '01' ], 'g1' ) );
		self::assertFails( 'benangmerah-error-move-same-unique', [],
			static fn () => self::move( $data, 'unique', [ '08' ], 'unique' ) );
		self::assertFails( 'benangmerah-error-nogroup', [ 'g9' ],
			static fn () => self::move( $data, 'g9', [ '01' ], 'g2' ) );
		self::assertFails( 'benangmerah-error-nogroup', [ 'g9' ],
			static fn () => self::move( $data, 'g1', [ '01' ], 'g9' ) );
		self::assertFails( 'benangmerah-error-move-notin', [ self::P . '04', 'g1' ],
			static fn () => self::move( $data, 'g1', [ '01', '04' ], 'g3' ) );
		self::assertFails( 'benangmerah-error-move-notin', [ self::P . '09', 'g1' ],
			static fn () => self::move( $data, 'g1', [ '09' ], 'g3' ) );
		self::assertFails( 'benangmerah-error-move-notunique', [ self::P . '01' ],
			static fn () => self::move( $data, 'unique', [ '01' ], 'g3' ) );
		$many = array_map( static fn ( $n ) => self::P . "x$n", range( 1, Curation::MAX_PROPOSALS + 1 ) );
		self::assertFails( 'benangmerah-error-move-many', [ Curation::MAX_PROPOSALS ],
			static fn () => Curation::apply( $data, 'move', 'g1', [ 'proposals' => $many, 'into' => 'g2' ] ) );

		$merged = Curation::apply( $data, 'merge', 'g3', [ 'into' => 'g1' ] )->data;
		self::assertFails( 'benangmerah-error-move-into-merged', [ 'g3', 'g1' ],
			static fn () => self::move( $merged, 'g2', [ '04' ], 'g3' ) );
		self::assertFails( 'benangmerah-error-move-keeps-merged', [ 'g1', 1, 'g3' ],
			static fn () => self::move( $merged, 'g1', [ '02', '03' ], 'g2' ) );
		$rejected = Curation::apply( $data, 'reject', 'g2' )->data;
		self::assertFails( 'benangmerah-error-move-into-rejected', [ 'g2' ],
			static fn () => self::move( $rejected, 'g1', [ '01' ], 'g2' ) );
		$this->assertTrue( self::move( $rejected, 'g2', [ '04' ], 'g1' )->changed,
			'proposals can leave a rejected group' );
	}

	public function testTheRecordOfMovesKeepsTheLatestPlace() {
		$out = self::move( self::fixture(), 'g1', [ '02' ], 'unique' );
		$back = self::move( $out->data, 'unique', [ '02' ], 'g1' );
		$this->assertEquals( (object)[ self::P . '02' => 'g1' ], $back->data->curation->moved,
			'a move back is a curator\'s decision too' );
		$this->assertFalse( isset( self::fixture()->curation ), 'the engine records no moves' );
		$pair = self::move( self::fixture(), 'g1', [ '02' ], 'g2' );
		$gone = self::move( $pair->data, 'g2', [ '04', '05' ], 'g3' );
		$this->assertSame( [ self::P . '04' => 'g3', self::P . '05' => 'g3' ],
			( new ClustersDocument( $gone->data ) )->getMoved(),
			'the proposal left alone in g2 loses its record, as no curator chose where it went' );
		self::assertStillValid( $gone );
	}

	public function testAProposalMovedInIsSuggestedNoLonger() {
		$data = self::fixture();
		$data->groups[0]->curation->suggested = self::ids( '08', '04' );
		$in = self::move( $data, 'unique', [ '08' ], 'g1' );
		$this->assertSame( self::ids( '04' ), $in->data->groups[0]->curation->suggested );
		self::assertStillValid( $in );
		$both = self::move( $in->data, 'g2', [ '04', '05' ], 'g1' );
		$this->assertFalse( isset( $both->data->groups[0]->curation->suggested ) );
		self::assertStillValid( $both );
	}

	public function testAMoveNeedsTheProposalsLanguage() {
		$old = json_decode(
			file_get_contents( __DIR__ . '/../../data/clusters-curation.json' ), false, 512, JSON_THROW_ON_ERROR
		);
		self::assertFails( 'benangmerah-error-move-nolang', [ self::P . '02' ],
			static fn () => self::move( $old, 'g1', [ '02' ], 'g2' ) );
		$change = self::move( $old, 'unique', [ '08' ], 'g2' );
		$this->assertFalse( isset( $change->data->groups[1]->member_details ),
			'a group without member details gets none' );
		$this->assertSame( [ 'en' => 2, 'id' => 1 ], (array)$change->data->groups[1]->languages,
			'the language of a unique voice is known' );
		self::assertStillValid( $change );
		// g1 would need another proposal to quote, and the result gives the language of none.
		self::assertFails( 'benangmerah-error-move-nolang', [ self::P . '02' ],
			static fn () => self::move( $old, 'g1', [ '01' ], 'g2' ) );
	}

	public function testSplitRules() {
		$data = self::fixture();
		self::assertFails( 'benangmerah-error-split-few', [],
			static fn () => Curation::apply( $data, 'split', 'g1', [ 'proposals' => self::ids( '01' ) ] ) );
		self::assertFails( 'benangmerah-error-split-all', [ 'g2' ],
			static fn () => Curation::apply( $data, 'split', 'g2', [ 'proposals' => self::ids( '04', '05' ) ] ) );
		self::assertFails( 'benangmerah-error-nogroup', [ 'g8' ],
			static fn () => Curation::apply( $data, 'split', 'g8', [ 'proposals' => self::ids( '04', '05' ) ] ) );
	}

	public static function provideChangesInBetween(): array {
		$move = [ 'move', 'g1', [ 'proposals' => [ self::P . '02' ], 'into' => 'g2' ] ];
		return [
			'another group renamed' => [
				[ 'rename', 'g3', [ 'lang' => 'en', 'label' => 'x' ] ], $move, [],
			],
			'the group they come from confirmed' => [
				[ 'confirm', 'g1' ], $move, [ 'g1' ],
			],
			'the group they go to confirmed' => [
				[ 'confirm', 'g2' ], $move, [ 'g2' ],
			],
			'the proposal moved elsewhere already' => [
				[ 'move', 'g1', [ 'proposals' => [ self::P . '02' ], 'into' => 'g3' ] ], $move, [ 'g1', 'g3' ],
			],
			'a group merged into the one they come from' => [
				[ 'merge', 'g3', [ 'into' => 'g1' ] ], $move, [ 'g3' ],
			],
			'a unique voice moved into a group' => [
				[ 'move', 'unique', [ 'proposals' => [ self::P . '08' ], 'into' => 'g3' ] ],
				[ 'move', 'unique', [ 'proposals' => [ self::P . '08' ], 'into' => 'g1' ] ], [ 'g3' ],
			],
			'another unique voice moved' => [
				[ 'move', 'g2', [ 'proposals' => [ self::P . '04' ], 'into' => 'unique' ] ],
				[ 'split', 'g1', [ 'proposals' => [ self::P . '02', self::P . '03' ] ] ], [],
			],
		];
	}

	/**
	 * @dataProvider provideChangesInBetween
	 */
	public function testOnlyChangesToTheSameGroupsConflict( array $before, array $action, array $expected ) {
		$seen = self::fixture();
		$now = Curation::apply( self::fixture(), ...$before )->data;
		$this->assertSame( $expected, Curation::changedGroups(
			new ClustersDocument( $seen ), new ClustersDocument( $now ), ...$action
		) );
		if ( !$expected ) {
			self::assertStillValid( Curation::apply( $now, ...$action ) );
		}
	}
}
