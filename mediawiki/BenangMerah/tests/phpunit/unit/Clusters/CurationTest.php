<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Clusters;

use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersValidator;
use MediaWiki\Extension\BenangMerah\Clusters\Curation;
use MediaWiki\Extension\BenangMerah\Clusters\CurationChange;
use MediaWiki\Extension\BenangMerah\Clusters\CurationException;
use MediaWiki\Extension\BenangMerah\Clusters\DirectionControls;
use MediaWiki\Extension\BenangMerah\Clusters\SchemaValidator;
use MediaWiki\Extension\BenangMerah\Clusters\TextList;
use PHPUnit\Framework\TestCase;
use stdClass;

/**
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\Curation
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\CurationChange
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\CurationException
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\TextList
 */
class CurationTest extends TestCase {

	private static function fixture(): stdClass {
		return json_decode(
			file_get_contents( __DIR__ . '/../../data/clusters-curation.json' ), false, 512, JSON_THROW_ON_ERROR
		);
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

	public function testConfirmChangesOnlyTheCopy() {
		$data = self::fixture();
		$before = json_encode( $data );
		$change = Curation::apply( $data, 'confirm', 'g1' );

		$this->assertTrue( $change->changed );
		$this->assertSame( 'benangmerah-editsummary-confirm', $change->summaryKey );
		$this->assertSame( [ 'g1' ], $change->summaryParams );
		$this->assertSame( 'confirmed', $change->data->groups[0]->curation->status );
		$this->assertSame( $before, json_encode( $data ), 'the input is not modified' );
		self::assertStillValid( $change );
	}

	public function testConfirmTwiceChangesNothing() {
		$once = Curation::apply( self::fixture(), 'confirm', 'g1' );
		$twice = Curation::apply( $once->data, 'confirm', 'g1' );
		$this->assertFalse( $twice->changed );
		$this->assertSame( 'benangmerah-nochange', $twice->summaryKey );
	}

	public function testRejectedGroupCannotBePriority() {
		$rejected = Curation::apply( self::fixture(), 'reject', 'g2' );
		$this->assertSame( 'rejected', $rejected->data->groups[1]->curation->status );
		self::assertStillValid( $rejected );
		self::assertFails( 'benangmerah-error-priority-rejected', [ 'g2' ],
			static fn () => Curation::apply( $rejected->data, 'setpriority', 'g2' ) );
	}

	public function testPriority() {
		$set = Curation::apply( self::fixture(), 'setpriority', 'g3' );
		$this->assertTrue( $set->data->groups[2]->curation->priority );
		$this->assertSame( 'benangmerah-editsummary-setpriority', $set->summaryKey );
		self::assertStillValid( $set );

		$doc = new ClustersDocument( $set->data );
		$this->assertSame( [ 'g3' ], array_column( $doc->getPriorityGroups(), 'id' ) );

		$cleared = Curation::apply( $set->data, 'clearpriority', 'g3' );
		$this->assertFalse( isset( $cleared->data->groups[2]->curation->priority ) );
		$this->assertSame( 'benangmerah-editsummary-clearpriority', $cleared->summaryKey );

		$again = Curation::apply( $cleared->data, 'clearpriority', 'g3' );
		$this->assertFalse( $again->changed );
	}

	public function testRename() {
		$change = Curation::apply( self::fixture(), 'rename', 'g2', [
			'labels' => [ 'id' => "  teman  sebaya\n yang mendengar ", 'en' => '', 'jv' => 'kanca sing ngrungokake' ],
		] );
		$label = $change->data->groups[1]->label;
		$this->assertSame( 'curator', $label->source );
		$this->assertSame(
			[ 'id' => 'teman sebaya yang mendengar', 'jv' => 'kanca sing ngrungokake' ],
			(array)$label->text,
			'whitespace is tidied and an empty language is removed'
		);
		$this->assertSame( 'benangmerah-editsummary-rename', $change->summaryKey );
		$this->assertEquals(
			[ 'g2', new TextList( TextList::SEMICOLON, [ 'teman sebaya yang mendengar', 'kanca sing ngrungokake' ] ) ],
			$change->summaryParams,
			'the labels go to the edit summary as a list, which the wiki\'s language joins its own way'
		);
		self::assertStillValid( $change );

		$same = Curation::apply( $change->data, 'rename', 'g2', [ 'labels' => (array)$label->text ] );
		$this->assertFalse( $same->changed );
	}

	public function testRenameOneLanguageKeepsTheOthers() {
		$change = Curation::apply( self::fixture(), 'rename', 'g2', [ 'lang' => 'jv', 'label' => 'kanca' ] );
		$this->assertSame(
			[ 'id' => 'teman sebaya', 'en' => 'peer listeners', 'jv' => 'kanca' ],
			(array)$change->data->groups[1]->label->text
		);
		self::assertStillValid( $change );

		// Another curator saved an Indonesian label in the meantime: it stays.
		$other = Curation::apply( self::fixture(), 'rename', 'g2', [ 'lang' => 'id', 'label' => 'pendengar sebaya' ] );
		$change = Curation::apply( $other->data, 'rename', 'g2', [ 'lang' => 'en', 'label' => 'peer support' ] );
		$this->assertSame(
			[ 'id' => 'pendengar sebaya', 'en' => 'peer support' ],
			(array)$change->data->groups[1]->label->text
		);

		$removed = Curation::apply( self::fixture(), 'rename', 'g2', [ 'lang' => 'en', 'label' => '' ] );
		$this->assertSame( [ 'id' => 'teman sebaya' ], (array)$removed->data->groups[1]->label->text,
			'an empty label removes that language' );
		self::assertFails( 'benangmerah-error-label-lang', [ '' ],
			static fn () => Curation::apply( self::fixture(), 'rename', 'g2', [ 'label' => 'x' ] ) );
	}

	public function testALabelCanBeInAScriptAsMediaWikiCodesIt() {
		// Synthetic: "pangrungu" in Balinese script, ban-bali for MediaWiki, next to Latin Balinese.
		$change = Curation::apply( self::fixture(), 'rename', 'g2', [ 'lang' => 'ban-bali', 'label' => 'ᬧᬗ᭄ᬭᬸᬗᬸ' ] );
		$change = Curation::apply( $change->data, 'rename', 'g2', [ 'lang' => 'ban', 'label' => 'pangrungu' ] );
		$this->assertSame(
			[ 'id' => 'teman sebaya', 'en' => 'peer listeners', 'ban-bali' => 'ᬧᬗ᭄ᬭᬸᬗᬸ', 'ban' => 'pangrungu' ],
			(array)$change->data->groups[1]->label->text
		);
		self::assertStillValid( $change );
	}

	public function testAcceptingTheSuggestedLabelMarksItAsTheCurators() {
		$change = Curation::apply( self::fixture(), 'rename', 'g1', [ 'labels' => [ 'id' => 'ruang BK yang aman' ] ] );
		$this->assertTrue( $change->changed );
		$this->assertSame( 'curator', $change->data->groups[0]->label->source );
	}

	public function testRenameRejectsBadLabels() {
		self::assertFails( 'benangmerah-error-label-lang', [ 'JV' ],
			static fn () => Curation::apply( self::fixture(), 'rename', 'g1', [ 'labels' => [ 'JV' => 'x' ] ] ) );
		self::assertFails( 'benangmerah-error-label-lang', [ "jv\n" ],
			static fn () => Curation::apply( self::fixture(), 'rename', 'g1', [ 'labels' => [ "jv\n" => 'x' ] ] ) );
		// A script as BCP 47 writes it, a script cut short, and a region.
		foreach ( [ 'ban-Bali', 'ban-bal', 'en-gb', "ban-bali\n" ] as $code ) {
			self::assertFails( 'benangmerah-error-label-lang', [ $code ],
				static fn () => Curation::apply( self::fixture(), 'rename', 'g1', [ 'labels' => [ $code => 'x' ] ] ) );
		}
		self::assertFails( 'benangmerah-error-label-long', [ Curation::MAX_LABEL_LENGTH ],
			static fn () => Curation::apply( self::fixture(), 'rename', 'g1', [
				'labels' => [ 'id' => str_repeat( 'a', Curation::MAX_LABEL_LENGTH + 1 ) ],
			] ) );
		self::assertFails( 'benangmerah-error-label-empty', [],
			static fn () => Curation::apply( self::fixture(), 'rename', 'g1', [ 'labels' => [ 'id' => ' ' ] ] ) );
	}

	public function testNotes() {
		$added = Curation::apply( self::fixture(), 'note', 'g1', [ 'note' => "Line one\r\nLine two " ] );
		$this->assertSame( "Line one\nLine two", $added->data->groups[0]->curation->note );
		$this->assertSame( 'benangmerah-editsummary-note-add', $added->summaryKey );
		self::assertStillValid( $added );

		$changed = Curation::apply( $added->data, 'note', 'g1', [ 'note' => 'Another note' ] );
		$this->assertSame( 'benangmerah-editsummary-note-change', $changed->summaryKey );

		$removed = Curation::apply( $changed->data, 'note', 'g1', [ 'note' => '' ] );
		$this->assertSame( 'benangmerah-editsummary-note-remove', $removed->summaryKey );
		$this->assertFalse( isset( $removed->data->groups[0]->curation->note ) );

		self::assertFails( 'benangmerah-error-note-long', [ Curation::MAX_NOTE_LENGTH ],
			static fn () => Curation::apply( self::fixture(), 'note', 'g1', [
				'note' => str_repeat( 'a', Curation::MAX_NOTE_LENGTH + 1 ),
			] ) );
	}

	public function testANoteMustBeGiven() {
		$noted = Curation::apply( self::fixture(), 'note', 'g1', [ 'note' => 'Keep' ] );
		foreach ( [ [], [ 'note' => null ] ] as $args ) {
			self::assertFails( 'benangmerah-error-note-missing', [ 'g1' ],
				static fn () => Curation::apply( $noted->data, 'note', 'g1', $args ) );
		}
		$removed = Curation::apply( $noted->data, 'note', 'g1', [ 'note' => '' ] );
		$this->assertSame( 'benangmerah-editsummary-note-remove', $removed->summaryKey,
			'only an empty note removes one' );
	}

	public function testLabelsAndNotesAreSavedWithoutDirectionControls() {
		$controls = implode( '', DirectionControls::CHARACTERS );
		$renamed = Curation::apply( self::fixture(), 'rename', 'g2', [
			'labels' => [ 'id' => "teman \u{202E}sebaya\u{202C} 24 jam", 'jv' => $controls ],
		] );
		$this->assertSame( [ 'id' => 'teman sebaya 24 jam' ], (array)$renamed->data->groups[1]->label->text,
			'a label of nothing but controls is no label' );
		$this->assertEquals( [ 'g2', new TextList( TextList::SEMICOLON, [ 'teman sebaya 24 jam' ] ) ],
			$renamed->summaryParams, 'the edit summary has none either' );

		$noted = Curation::apply( self::fixture(), 'note', 'g1', [
			'note' => "Baca \u{2067}lagi\u{2069}, kelas 1\u{202E}2",
		] );
		$this->assertSame( 'Baca lagi, kelas 12', $noted->data->groups[0]->curation->note );
		self::assertFails( 'benangmerah-error-label-empty', [],
			static fn () => Curation::apply( self::fixture(), 'rename', 'g1', [ 'labels' => [ 'id' => $controls ] ] ) );
	}

	public function testMergeKeepsEveryResponse() {
		$change = Curation::apply( self::fixture(), 'merge', 'g3', [ 'into' => 'g1' ] );
		$this->assertSame( 'benangmerah-editsummary-merge', $change->summaryKey );
		$this->assertSame( [ 'g3', 'g1' ], $change->summaryParams );
		$this->assertSame( 'merged', $change->data->groups[2]->curation->status );
		$this->assertSame( 'g1', $change->data->groups[2]->curation->merged_into );
		$this->assertCount( 2, $change->data->groups[2]->members, 'the merged group keeps its members' );
		self::assertStillValid( $change );

		$doc = new ClustersDocument( $change->data );
		$this->assertSame( [ 'g1', 'g2' ], array_column( $doc->getTopLevelGroups(), 'id' ) );
		$g1 = $doc->getGroup( 'g1' );
		$this->assertSame( 5, $doc->getCombinedSize( $g1 ) );
		$this->assertSame( [
			'WikithonResponse:Uji_01', 'WikithonResponse:Uji_02', 'WikithonResponse:Uji_03',
			'WikithonResponse:Uji_06', 'WikithonResponse:Uji_07',
		], $doc->getCombinedMembers( $g1 ) );
		$this->assertSame( [ 'id' => 4, 'jv' => 1 ], $doc->getCombinedLanguages( $g1 ) );
		$this->assertSame( [ 'ruang BK', 'aman', 'anonim' ], $doc->getCombinedKeywords( $g1 ) );
	}

	public function testMergeCarriesEarlierMergesAlong() {
		$first = Curation::apply( self::fixture(), 'merge', 'g2', [ 'into' => 'g3' ] );
		$second = Curation::apply( $first->data, 'merge', 'g3', [ 'into' => 'g1' ] );
		$this->assertSame( 'benangmerah-editsummary-merge-with', $second->summaryKey );
		$this->assertEquals( [ 'g3', 'g1', 1, new TextList( TextList::COMMA, [ 'g2' ] ) ], $second->summaryParams,
			'the count is a number and the groups that moved along are a list' );
		$this->assertSame( 'g1', $second->data->groups[1]->curation->merged_into, 'no chains of merges' );
		self::assertStillValid( $second );
		$this->assertSame( 7, ( new ClustersDocument( $second->data ) )->getCombinedSize( $second->data->groups[0] ) );
	}

	public function testMergeRules() {
		self::assertFails( 'benangmerah-error-merge-self', [ 'g1' ],
			static fn () => Curation::apply( self::fixture(), 'merge', 'g1', [ 'into' => 'g1' ] ) );
		self::assertFails( 'benangmerah-error-nogroup', [ 'g9' ],
			static fn () => Curation::apply( self::fixture(), 'merge', 'g1', [ 'into' => 'g9' ] ) );
		self::assertFails( 'benangmerah-error-merge-choose', [ 'g1' ],
			static fn () => Curation::apply( self::fixture(), 'merge', 'g1', [ 'into' => '' ] ) );
		self::assertFails( 'benangmerah-error-merge-choose', [ 'g1' ],
			static fn () => Curation::apply( self::fixture(), 'merge', 'g1' ) );

		$merged = Curation::apply( self::fixture(), 'merge', 'g3', [ 'into' => 'g1' ] )->data;
		self::assertFails( 'benangmerah-error-merge-target-merged', [ 'g3', 'g1' ],
			static fn () => Curation::apply( $merged, 'merge', 'g2', [ 'into' => 'g3' ] ) );
		self::assertFails( 'benangmerah-error-merged', [ 'g3', 'g1' ],
			static fn () => Curation::apply( $merged, 'merge', 'g3', [ 'into' => 'g2' ] ) );
		self::assertFails( 'benangmerah-error-merged', [ 'g3', 'g1' ],
			static fn () => Curation::apply( $merged, 'confirm', 'g3' ) );

		$rejected = Curation::apply( self::fixture(), 'reject', 'g1' )->data;
		self::assertFails( 'benangmerah-error-merge-target-rejected', [ 'g1' ],
			static fn () => Curation::apply( $rejected, 'merge', 'g2', [ 'into' => 'g1' ] ) );
	}

	public function testUnmerge() {
		$merged = Curation::apply( self::fixture(), 'merge', 'g3', [ 'into' => 'g1' ] )->data;
		$change = Curation::apply( $merged, 'unmerge', 'g3' );
		$this->assertSame( 'benangmerah-editsummary-unmerge', $change->summaryKey );
		$this->assertSame( [ 'g3', 'g1' ], $change->summaryParams );
		$this->assertSame( 'auto', $change->data->groups[2]->curation->status );
		$this->assertFalse( isset( $change->data->groups[2]->curation->merged_into ) );
		self::assertStillValid( $change );

		self::assertFails( 'benangmerah-error-not-merged', [ 'g2' ],
			static fn () => Curation::apply( self::fixture(), 'unmerge', 'g2' ) );
	}

	public static function provideChangesInBetween(): array {
		return [
			'another group confirmed' => [
				[ 'confirm', 'g2' ], [ 'setpriority', 'g1' ], [],
			],
			'the same group confirmed' => [
				[ 'confirm', 'g1' ], [ 'setpriority', 'g1' ], [ 'g1' ],
			],
			'a note on the same group, then a label' => [
				[ 'note', 'g1', [ 'note' => 'Lihat lagi' ] ], [ 'rename', 'g1', [ 'lang' => 'en', 'label' => 'x' ] ],
				[ 'g1' ],
			],
			'another group renamed in another language' => [
				[ 'rename', 'g2', [ 'lang' => 'en', 'label' => 'peer support' ] ],
				[ 'rename', 'g1', [ 'lang' => 'id', 'label' => 'ruang BK' ] ], [],
			],
			'another group merged into the same target' => [
				[ 'merge', 'g3', [ 'into' => 'g1' ] ], [ 'merge', 'g2', [ 'into' => 'g1' ] ], [],
			],
			'the target of a merge rejected' => [
				[ 'reject', 'g1' ], [ 'merge', 'g2', [ 'into' => 'g1' ] ], [ 'g1' ],
			],
			'a group merged into the one being merged, which would move along' => [
				[ 'merge', 'g3', [ 'into' => 'g2' ] ], [ 'merge', 'g2', [ 'into' => 'g1' ] ], [ 'g3' ],
			],
			'the group merged elsewhere' => [
				[ 'merge', 'g3', [ 'into' => 'g1' ] ], [ 'reject', 'g3' ], [ 'g3' ],
			],
		];
	}

	/**
	 * @dataProvider provideChangesInBetween
	 */
	public function testOnlyChangesToTheSameGroupsConflict( array $before, array $action, array $expected ) {
		$seen = self::fixture();
		$now = Curation::apply( self::fixture(), $before[0], $before[1], $before[2] ?? [] )->data;
		[ $op, $groupId, $args ] = $action + [ 2 => [] ];
		$this->assertSame( $expected, Curation::changedGroups(
			new ClustersDocument( $seen ), new ClustersDocument( $now ), $op, $groupId, $args
		) );
		if ( !$expected ) {
			// Then the action is applied to the result as it is now, and keeps the other change.
			$change = Curation::apply( $now, $op, $groupId, $args );
			$this->assertTrue( $change->changed );
			$this->assertNotEquals( json_encode( $seen ), json_encode( $change->data ) );
			self::assertStillValid( $change );
			$other = ( new ClustersDocument( $now ) )->getGroup( $before[1] );
			$this->assertEquals( $other, ( new ClustersDocument( $change->data ) )->getGroup( $before[1] ),
				'the other curator\'s change is kept' );
		}
	}

	public function testAGroupMissingOnOneSideConflicts() {
		$seen = self::fixture();
		$now = self::fixture();
		array_pop( $now->groups );
		$this->assertSame( [ 'g3' ], Curation::changedGroups(
			new ClustersDocument( $seen ), new ClustersDocument( $now ), 'confirm', 'g3'
		) );
		$this->assertSame( [], Curation::changedGroups(
			new ClustersDocument( $seen ), new ClustersDocument( $now ), 'confirm', 'g9'
		), 'a group neither has is for the action itself to refuse' );
	}

	public function testUnknownOperationAndGroup() {
		self::assertFails( 'benangmerah-error-op', [ 'delete' ],
			static fn () => Curation::apply( self::fixture(), 'delete', 'g1' ) );
		self::assertFails( 'benangmerah-error-nogroup', [ 'g7' ],
			static fn () => Curation::apply( self::fixture(), 'confirm', 'g7' ) );
	}

	public function testGroupWithoutCurationBlockStartsAsAuto() {
		$data = self::fixture();
		unset( $data->groups[0]->curation );
		$change = Curation::apply( $data, 'setpriority', 'g1' );
		$this->assertSame( 'auto', $change->data->groups[0]->curation->status );
		$this->assertTrue( $change->data->groups[0]->curation->priority );
	}
}
