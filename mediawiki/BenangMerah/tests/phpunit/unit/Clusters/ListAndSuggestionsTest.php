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
 * What curators do with what an import left them: the decisions on the list
 * of those it could not carry over, which they give to a group or take off
 * the list, and the proposals it suggested for a group, which they move in or
 * turn down, and later take the decline back.
 *
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\Curation
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\Moves
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\ClustersValidator
 */
class ListAndSuggestionsTest extends TestCase {

	private const P = 'WikithonResponse:Uji_';

	/**
	 * The test result after an import that kept g1, which curators confirmed:
	 * it suggests the unique voice 08 and 04 of g2 for g1, and lists the
	 * decisions on two groups it could not carry over, g5 and g4.
	 */
	private static function fixture(): stdClass {
		$data = json_decode(
			file_get_contents( __DIR__ . '/../../data/clusters-curation.json' ), false, 512, JSON_THROW_ON_ERROR
		);
		$data->schema_version = '1.1';
		$data->generator->settings = (object)[ 'threshold' => (object)[ 'mode' => 'auto', 'value' => 0.28 ] ];
		$langs = [ '01' => 'jv', '02' => 'id', '03' => 'id', '04' => 'id', '05' => 'en', '06' => 'id', '07' => 'id' ];
		foreach ( $data->groups as $group ) {
			$group->member_details = new stdClass();
			foreach ( $group->members as $member ) {
				$group->member_details->$member = (object)[
					'lang' => $langs[substr( $member, strlen( self::P ) )],
					'similarity' => 0.5,
				];
			}
		}
		$data->groups[0]->curation = (object)[
			'status' => 'confirmed',
			'suggested' => self::ids( '08', '04' ),
		];
		$data->curation = (object)[
			'uncarried' => [
				(object)[
					'group' => 'g5',
					'status' => 'confirmed',
					'label' => (object)[ 'id' => 'Kantin sehat (sintetis)' ],
					'note' => 'Catatan sintetis yang tidak terbawa.',
					'priority' => true,
					'proposals' => self::ids( '06', '07' ),
				],
				(object)[
					'group' => 'g4',
					'note' => 'Catatan sintetis kedua.',
					'proposals' => [],
				],
			],
		];
		return $data;
	}

	/**
	 * @param string ...$numbers
	 * @return string[] Response ids
	 */
	private static function ids( string ...$numbers ): array {
		return array_map( static fn ( string $number ) => self::P . $number, $numbers );
	}

	private static function validator(): ClustersValidator {
		return new ClustersValidator(
			new SchemaValidator( dirname( __DIR__, 4 ) . '/schema/clusters.schema.json' )
		);
	}

	private static function assertStillValid( CurationChange $change ): void {
		self::assertSame( [], self::validator()->validate( $change->data ), 'the result stays valid' );
	}

	private static function assertFails( string $key, array $params, callable $action, string $why = '' ): void {
		try {
			$action();
		} catch ( CurationException $e ) {
			self::assertSame( $key, $e->getMessageKey(), $why );
			self::assertSame( $params, $e->getParams(), $why );
			return;
		}
		self::fail( trim( "Expected $key. $why" ) );
	}

	private static function group( CurationChange $change, string $id ): stdClass {
		return ( new ClustersDocument( $change->data ) )->getGroup( $id );
	}

	/**
	 * @param CurationChange $change
	 * @return string[] The group ids the list of decisions names
	 */
	private static function listed( CurationChange $change ): array {
		return array_column( ( new ClustersDocument( $change->data ) )->getUncarried(), 'group' );
	}

	public function testThePageFixtureIsValid() {
		$this->assertSame( [], self::validator()->validate( self::fixture() ) );
	}

	public function testGiveHandsEveryDecisionOfAnEntryToAGroup() {
		$data = self::fixture();
		$before = json_encode( $data );
		$change = Curation::apply( $data, 'give', 'g5', [ 'into' => 'g3' ] );

		$this->assertTrue( $change->changed );
		$this->assertSame( 'benangmerah-editsummary-give', $change->summaryKey );
		$this->assertSame( [ 'g5', 'g3' ], $change->summaryParams );
		$group = self::group( $change, 'g3' );
		$this->assertEquals(
			(object)[ 'text' => (object)[ 'id' => 'Kantin sehat (sintetis)' ], 'source' => 'curator' ],
			$group->label
		);
		$this->assertEquals( (object)[
			'status' => 'confirmed',
			'note' => 'Catatan sintetis yang tidak terbawa.',
			'priority' => true,
		], $group->curation );
		$this->assertSame( [ 'g4' ], self::listed( $change ), 'the entry leaves the list' );
		$this->assertSame( $before, json_encode( $data ), 'the input is not modified' );
		self::assertStillValid( $change );
	}

	public function testGiveReplacesOnlyWhatTheEntryGives() {
		$data = self::fixture();
		$data->groups[1]->label = (object)[ 'text' => (object)[ 'en' => 'Own label' ], 'source' => 'curator' ];
		$data->groups[1]->curation = (object)[ 'status' => 'confirmed', 'note' => 'Own note.' ];
		$change = Curation::apply( $data, 'give', 'g4', [ 'into' => 'g2' ] );

		$group = self::group( $change, 'g2' );
		$this->assertSame( 'Catatan sintetis kedua.', $group->curation->note, 'the note is replaced' );
		$this->assertSame( 'confirmed', $group->curation->status, 'the status stays' );
		$this->assertEquals( (object)[ 'en' => 'Own label' ], $group->label->text, 'the label stays' );
		$this->assertSame( [ 'g5' ], self::listed( $change ) );
		self::assertStillValid( $change );
	}

	public function testARejectedEntryMayGiveItsPriorityWithItsStatus() {
		$data = self::fixture();
		$data->curation->uncarried[0]->status = 'rejected';
		$change = Curation::apply( $data, 'give', 'g5', [ 'into' => 'g2' ] );
		$group = self::group( $change, 'g2' );
		$this->assertSame( 'rejected', $group->curation->status );
		$this->assertTrue( $group->curation->priority, 'as the group it was decided on had both' );
		self::assertStillValid( $change );
	}

	public function testDismissTakesAnEntryOffTheListAndChangesNoGroup() {
		$data = self::fixture();
		$change = Curation::apply( $data, 'dismiss', 'g4' );
		$this->assertTrue( $change->changed );
		$this->assertSame( 'benangmerah-editsummary-dismiss', $change->summaryKey );
		$this->assertSame( [ 'g4' ], $change->summaryParams );
		$this->assertSame( [ 'g5' ], self::listed( $change ) );
		$this->assertEquals( $data->groups, $change->data->groups );
		self::assertStillValid( $change );

		$empty = Curation::apply( $change->data, 'give', 'g5', [ 'into' => 'g2' ] );
		$this->assertFalse( isset( $empty->data->curation ), 'an empty list leaves no curation behind' );
		self::assertStillValid( $empty );

		$data->curation->moved = (object)[ self::P . '08' => 'unique' ];
		$kept = Curation::apply( Curation::apply( $data, 'dismiss', 'g4' )->data, 'dismiss', 'g5' );
		$this->assertEquals( (object)[ 'moved' => $data->curation->moved ], $kept->data->curation,
			'the rest of the curation of the result stays' );
		self::assertStillValid( $kept );
	}

	public function testListRules() {
		$data = self::fixture();
		self::assertFails( 'benangmerah-error-noentry', [ 'g9' ],
			static fn () => Curation::apply( $data, 'dismiss', 'g9' ) );
		self::assertFails( 'benangmerah-error-noentry', [ 'g1' ],
			static fn () => Curation::apply( $data, 'give', 'g1', [ 'into' => 'g2' ] ) );
		self::assertFails( 'benangmerah-error-give-into', [ 'g5' ],
			static fn () => Curation::apply( $data, 'give', 'g5' ) );
		self::assertFails( 'benangmerah-error-nogroup', [ 'g7' ],
			static fn () => Curation::apply( $data, 'give', 'g5', [ 'into' => 'g7' ] ) );
		$merged = Curation::apply( $data, 'merge', 'g2', [ 'into' => 'g3' ] )->data;
		self::assertFails( 'benangmerah-error-merged', [ 'g2', 'g3' ],
			static fn () => Curation::apply( $merged, 'give', 'g4', [ 'into' => 'g2' ] ) );
		$rejected = Curation::apply( $data, 'reject', 'g3' )->data;
		self::assertFails( 'benangmerah-error-priority-rejected', [ 'g3' ],
			static fn () => Curation::apply( $rejected, 'give', 'g5', [ 'into' => 'g3' ] ) );
		self::assertStillValid( Curation::apply( $rejected, 'give', 'g4', [ 'into' => 'g3' ] ) );
	}

	public function testTakeMovesSuggestedProposalsInFromWhereEachIs() {
		$data = self::fixture();
		$change = Curation::apply( $data, 'take', 'g1', [ 'proposals' => self::ids( '08', '04' ) ] );

		$this->assertSame( 'benangmerah-editsummary-take', $change->summaryKey );
		$this->assertSame( [ 2, 'g1' ], $change->summaryParams );
		$this->assertSame( [ [ 'benangmerah-editsummary-removed', [ 'g2' ] ] ], $change->more,
			'g2, left with one proposal, is removed' );
		$doc = new ClustersDocument( $change->data );
		$this->assertSame( self::ids( '01', '02', '03', '08', '04' ), $doc->getGroup( 'g1' )->members );
		$this->assertFalse( isset( $doc->getGroup( 'g1' )->curation->suggested ) );
		$this->assertSame( [ self::P . '08' => 'g1', self::P . '04' => 'g1' ], $doc->getMoved(),
			'an import keeps them where the curator took them' );
		$this->assertSame( 'unique', $doc->getPlace( self::P . '05' ) );
		self::assertStillValid( $change );
	}

	public function testTakeRules() {
		$data = self::fixture();
		self::assertFails( 'benangmerah-error-notsuggested', [ self::P . '05', 'g1' ],
			static fn () => Curation::apply( $data, 'take', 'g1', [ 'proposals' => self::ids( '08', '05' ) ] ) );
		self::assertFails( 'benangmerah-error-notsuggested', [ self::P . '08', 'g3' ],
			static fn () => Curation::apply( $data, 'take', 'g3', [ 'proposals' => self::ids( '08' ) ] ) );
		self::assertFails( 'benangmerah-error-suggested-choose', [],
			static fn () => Curation::apply( $data, 'take', 'g1', [ 'proposals' => [ '' ] ] ) );
		self::assertFails( 'benangmerah-error-nogroup', [ 'g7' ],
			static fn () => Curation::apply( $data, 'take', 'g7', [ 'proposals' => self::ids( '08' ) ] ) );
		$rejected = Curation::apply( $data, 'reject', 'g1' )->data;
		self::assertFails( 'benangmerah-error-move-into-rejected', [ 'g1' ],
			static fn () => Curation::apply( $rejected, 'take', 'g1', [ 'proposals' => self::ids( '08' ) ] ) );
		// Once 04 is in g1 another way, it is no longer an open suggestion.
		$moved = Curation::apply( $data, 'move', 'g2', [ 'proposals' => self::ids( '04' ), 'into' => 'g1' ] )->data;
		self::assertFails( 'benangmerah-error-notsuggested', [ self::P . '04', 'g1' ],
			static fn () => Curation::apply( $moved, 'take', 'g1', [ 'proposals' => self::ids( '04' ) ] ) );
	}

	public function testDeclineKeepsTheProposalWhereItIsAndRecordsIt() {
		$data = self::fixture();
		$change = Curation::apply( $data, 'decline', 'g1', [ 'proposals' => self::ids( '08' ) ] );

		$this->assertSame( 'benangmerah-editsummary-decline', $change->summaryKey );
		$this->assertSame( [ 1, 'g1' ], $change->summaryParams );
		$group = self::group( $change, 'g1' );
		$this->assertSame( self::ids( '04' ), $group->curation->suggested );
		$this->assertSame( self::ids( '08' ), $group->curation->declined );
		$this->assertSame( 'unique', ( new ClustersDocument( $change->data ) )->getPlace( self::P . '08' ) );
		self::assertStillValid( $change );

		$both = Curation::apply( $change->data, 'decline', 'g1', [ 'proposals' => self::ids( '04' ) ] );
		$group = self::group( $both, 'g1' );
		$this->assertFalse( isset( $group->curation->suggested ) );
		$this->assertSame( self::ids( '08', '04' ), $group->curation->declined );
		self::assertStillValid( $both );
	}

	public function testDeclineRules() {
		$data = self::fixture();
		self::assertFails( 'benangmerah-error-notsuggested', [ self::P . '05', 'g1' ],
			static fn () => Curation::apply( $data, 'decline', 'g1', [ 'proposals' => self::ids( '05' ) ] ) );
		self::assertFails( 'benangmerah-error-suggested-choose', [],
			static fn () => Curation::apply( $data, 'decline', 'g1', [ 'proposals' => [] ] ) );
		self::assertFails( 'benangmerah-error-nogroup', [ 'g7' ],
			static fn () => Curation::apply( $data, 'decline', 'g7', [ 'proposals' => self::ids( '08' ) ] ) );
		$declined = Curation::apply( $data, 'decline', 'g1', [ 'proposals' => self::ids( '08' ) ] )->data;
		self::assertFails( 'benangmerah-error-notsuggested', [ self::P . '08', 'g1' ],
			static fn () => Curation::apply( $declined, 'decline', 'g1', [ 'proposals' => self::ids( '08' ) ] ) );
	}

	public function testMovingATurnedDownProposalInByHandTakesItOffTheRecord() {
		$data = self::fixture();
		$declined = Curation::apply( $data, 'decline', 'g1', [ 'proposals' => self::ids( '08', '04' ) ] )->data;
		$in = Curation::apply( $declined, 'move', 'unique', [ 'proposals' => self::ids( '08' ), 'into' => 'g1' ] );
		$this->assertSame( self::ids( '04' ), self::group( $in, 'g1' )->curation->declined );
		self::assertStillValid( $in );
	}

	public function testWhatWasTurnedDownForAGroupThatAMoveRemovesStaysTurnedDownForTheGroupItWasMergedInto() {
		$declined = Curation::apply( self::fixture(), 'decline', 'g1', [ 'proposals' => self::ids( '08' ) ] )->data;
		$merged = Curation::apply( $declined, 'merge', 'g1', [ 'into' => 'g3' ] )->data;
		( new ClustersDocument( $merged ) )->getGroup( 'g3' )->curation->suggested = self::ids( '08', '04' );
		// One proposal left in g1, which joins g3, or none.
		foreach ( [ [ '01', '02' ], [ '01', '02', '03' ] ] as $numbers ) {
			$change = Curation::apply( $merged, 'move', 'g3',
				[ 'proposals' => self::ids( ...$numbers ), 'into' => 'g2' ] );
			$this->assertNull( ( new ClustersDocument( $change->data ) )->getGroup( 'g1' ) );
			$group = self::group( $change, 'g3' );
			$this->assertSame( self::ids( '08' ), $group->curation->declined );
			$this->assertSame( self::ids( '04' ), $group->curation->suggested, 'a proposal is never both' );
			self::assertStillValid( $change );
		}
	}

	public function testUndeclineTakesTheRecordBackAndLeavesTheProposalWhereItIs() {
		$declined = Curation::apply( self::fixture(), 'decline', 'g1', [ 'proposals' => self::ids( '08', '04' ) ] )
			->data;
		$doc = new ClustersDocument( $declined );
		$this->assertSame( self::ids( '08', '04' ), $doc->getOpenDeclined( $doc->getGroup( 'g1' ) ) );

		$change = Curation::apply( $declined, 'undecline', 'g1', [ 'proposals' => self::ids( '08' ) ] );
		$this->assertTrue( $change->changed );
		$this->assertSame( 'benangmerah-editsummary-undecline', $change->summaryKey );
		$this->assertSame( [ 1, 'g1' ], $change->summaryParams );
		$group = self::group( $change, 'g1' );
		$this->assertSame( self::ids( '04' ), $group->curation->declined );
		$this->assertFalse( isset( $group->curation->suggested ), 'an import may suggest it again; this does not' );
		$this->assertSame( 'unique', ( new ClustersDocument( $change->data ) )->getPlace( self::P . '08' ) );
		self::assertStillValid( $change );

		$all = Curation::apply( $change->data, 'undecline', 'g1', [ 'proposals' => self::ids( '04' ) ] );
		$this->assertFalse( isset( self::group( $all, 'g1' )->curation->declined ), 'an empty record goes' );
		$this->assertSame( 'confirmed', self::group( $all, 'g1' )->curation->status, 'the rest of it stays' );
		self::assertStillValid( $all );
	}

	public function testUndeclineReachesTheGroupsMergedIntoIt() {
		$declined = Curation::apply( self::fixture(), 'decline', 'g1', [ 'proposals' => self::ids( '08' ) ] )->data;
		$merged = Curation::apply( $declined, 'merge', 'g1', [ 'into' => 'g3' ] )->data;
		$doc = new ClustersDocument( $merged );
		$this->assertSame( [ self::P . '08' => 'g1' ], $doc->getCombinedDeclined( $doc->getGroup( 'g3' ) ) );
		$this->assertSame( self::ids( '08' ), $doc->getOpenDeclined( $doc->getGroup( 'g3' ) ) );

		$change = Curation::apply( $merged, 'undecline', 'g3', [ 'proposals' => self::ids( '08' ) ] );
		$this->assertFalse( isset( self::group( $change, 'g1' )->curation->declined ),
			'the group merged in that turned it down no longer records it' );
		$this->assertSame( [ 1, 'g3' ], $change->summaryParams );
		self::assertStillValid( $change );

		self::assertFails( 'benangmerah-error-merged', [ 'g1', 'g3' ],
			static fn () => Curation::apply( $merged, 'undecline', 'g1', [ 'proposals' => self::ids( '08' ) ] ) );
	}

	public function testUndeclineRules() {
		$data = Curation::apply( self::fixture(), 'decline', 'g1', [ 'proposals' => self::ids( '08' ) ] )->data;
		self::assertFails( 'benangmerah-error-declined-choose', [],
			static fn () => Curation::apply( $data, 'undecline', 'g1', [ 'proposals' => [ '' ] ] ) );
		self::assertFails( 'benangmerah-error-notdeclined', [ self::P . '04', 'g1' ],
			static fn () => Curation::apply( $data, 'undecline', 'g1', [ 'proposals' => self::ids( '04' ) ] ),
			'04 is suggested, not turned down' );
		self::assertFails( 'benangmerah-error-notdeclined', [ self::P . '08', 'g2' ],
			static fn () => Curation::apply( $data, 'undecline', 'g2', [ 'proposals' => self::ids( '08' ) ] ) );
		self::assertFails( 'benangmerah-error-nogroup', [ 'g7' ],
			static fn () => Curation::apply( $data, 'undecline', 'g7', [ 'proposals' => self::ids( '08' ) ] ) );
		$many = array_map( static fn ( $n ) => self::P . "x$n", range( 1, Curation::MAX_PROPOSALS + 1 ) );
		self::assertFails( 'benangmerah-error-undecline-many', [ Curation::MAX_PROPOSALS ],
			static fn () => Curation::apply( $data, 'undecline', 'g1', [ 'proposals' => $many ] ) );
		$back = Curation::apply( $data, 'undecline', 'g1', [ 'proposals' => self::ids( '08' ) ] )->data;
		self::assertFails( 'benangmerah-error-notdeclined', [ self::P . '08', 'g1' ],
			static fn () => Curation::apply( $back, 'undecline', 'g1', [ 'proposals' => self::ids( '08' ) ] ),
			'a decline is taken back once' );
	}

	public function testTakingADeclineBackConflictsOnlyWithChangesToItsGroups() {
		$seen = Curation::apply( self::fixture(), 'decline', 'g1', [ 'proposals' => self::ids( '08', '04' ) ] )->data;
		$undecline = [ 'undecline', 'g1', [ 'proposals' => self::ids( '08' ) ] ];
		$changed = static fn ( stdClass $now, string $groupId ) => Curation::changedGroups(
			new ClustersDocument( $seen ), new ClustersDocument( $now ), $undecline[0], $groupId, $undecline[2]
		);

		$other = Curation::apply( $seen, 'undecline', 'g1', [ 'proposals' => self::ids( '04' ) ] )->data;
		$this->assertSame( [ 'g1' ], $changed( $other, 'g1' ), 'another decline of the group taken back first' );
		$renamed = Curation::apply( $seen, 'rename', 'g2', [ 'lang' => 'en', 'label' => 'x' ] )->data;
		$this->assertSame( [], $changed( $renamed, 'g1' ), 'another group named first' );
		self::assertStillValid( Curation::apply( $renamed, ...$undecline ) );

		// The group merged in that holds the decline is one of the groups the action acts on.
		$seen = Curation::apply( $seen, 'merge', 'g1', [ 'into' => 'g3' ] )->data;
		$other = Curation::apply( $seen, 'undecline', 'g3', [ 'proposals' => self::ids( '04' ) ] )->data;
		$this->assertSame( [ 'g1' ], $changed( $other, 'g3' ) );
	}

	public static function provideChangesInBetween(): array {
		$give = [ 'give', 'g5', [ 'into' => 'g3' ] ];
		$take = [ 'take', 'g1', [ 'proposals' => [ self::P . '04' ] ] ];
		$decline = [ 'decline', 'g1', [ 'proposals' => [ self::P . '08' ] ] ];
		return [
			'another entry given to another group' => [
				[ 'give', 'g4', [ 'into' => 'g2' ] ], $give, [],
			],
			'the entry taken off the list' => [
				[ 'dismiss', 'g5' ], $give, [ 'g5' ],
			],
			'the group that takes the decisions confirmed' => [
				[ 'confirm', 'g3' ], $give, [ 'g3' ],
			],
			'the entry given already, before it is taken off' => [
				$give, [ 'dismiss', 'g5' ], [ 'g5' ],
			],
			'another entry taken off, before this one is' => [
				[ 'dismiss', 'g4' ], [ 'dismiss', 'g5' ], [],
			],
			'the group the suggestion is for named' => [
				[ 'rename', 'g1', [ 'lang' => 'en', 'label' => 'x' ] ], $take, [ 'g1' ],
			],
			'the group the suggested proposal is in confirmed' => [
				[ 'confirm', 'g2' ], $take, [ 'g2' ],
			],
			'another group named, before a suggestion is taken in' => [
				[ 'rename', 'g3', [ 'lang' => 'en', 'label' => 'x' ] ], $take, [],
			],
			'another suggestion turned down, before this one is' => [
				[ 'decline', 'g1', [ 'proposals' => [ self::P . '04' ] ] ], $decline, [ 'g1' ],
			],
			'another group named, before a suggestion is turned down' => [
				[ 'rename', 'g2', [ 'lang' => 'en', 'label' => 'x' ] ], $decline, [],
			],
		];
	}

	/**
	 * @dataProvider provideChangesInBetween
	 */
	public function testOnlyChangesToWhatAnActionActsOnConflict( array $before, array $action, array $expected ) {
		$seen = self::fixture();
		$now = Curation::apply( self::fixture(), ...$before )->data;
		$this->assertSame( $expected, Curation::changedGroups(
			new ClustersDocument( $seen ), new ClustersDocument( $now ), ...$action
		) );
		if ( !$expected ) {
			self::assertStillValid( Curation::apply( $now, ...$action ) );
		}
	}

	public static function provideBrokenRecords(): array {
		return [
			'a group turns down its own proposal' => [
				static function ( stdClass $data ) {
					$data->groups[0]->curation->declined = self::ids( '02' );
				},
				[ 'benangmerah-validation-declined', [ 'g1', self::P . '02' ] ],
			],
			'a group turns down a proposal it suggests' => [
				static function ( stdClass $data ) {
					$data->groups[0]->curation->declined = self::ids( '08' );
				},
				[ 'benangmerah-validation-declined', [ 'g1', self::P . '08' ] ],
			],
			'a group turns down a proposal the result does not place' => [
				static function ( stdClass $data ) {
					$data->groups[0]->curation->declined = self::ids( '99' );
				},
				[ 'benangmerah-validation-declined', [ 'g1', self::P . '99' ] ],
			],
			'the list names a group twice' => [
				static function ( stdClass $data ) {
					$data->curation->uncarried[1]->group = 'g5';
				},
				[ 'benangmerah-validation-uncarried-repeated', [ 'g5' ] ],
			],
		];
	}

	/**
	 * @dataProvider provideBrokenRecords
	 */
	public function testABrokenRecordIsRefused( callable $break, array $expected ) {
		$data = self::fixture();
		$break( $data );
		$this->assertSame( [ $expected ], self::validator()->validate( $data ) );
	}
}
