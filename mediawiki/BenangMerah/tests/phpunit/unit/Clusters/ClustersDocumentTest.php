<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Clusters;

use InvalidArgumentException;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Export\FieldMap;
use MediaWiki\Extension\BenangMerah\View\Slice;
use PHPUnit\Framework\TestCase;
use stdClass;

/**
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument
 */
class ClustersDocumentTest extends TestCase {

	private static function fixture(): ClustersDocument {
		return ClustersDocument::newFromJson( file_get_contents( __DIR__ . '/../../data/clusters-curation.json' ) );
	}

	public function testBasics() {
		$doc = self::fixture();
		$this->assertSame( 'Wikithon:Uji_Kurasi', $doc->getWikithonId() );
		$this->assertSame( 'synthetic', $doc->getSource() );
		$this->assertSame( 9, $doc->getCount( 'responses_total' ) );
		$this->assertSame( 0, $doc->getCount( 'no_such_count' ) );
		$this->assertSame( [ 'id' => 5, 'en' => 2, 'jv' => 1 ], $doc->getLanguageCounts() );
		$this->assertCount( 3, $doc->getGroups() );
		$this->assertNull( $doc->getGroup( 'g4' ) );
		$this->assertCount( 1, $doc->getUnique() );
		$this->assertCount( 2, $doc->getFlags() );
	}

	public function testKeywordLanguages() {
		$doc = self::fixture();
		$data = $doc->getData();
		$this->assertSame( [ [ 'ruang BK', null ], [ 'aman', null ] ],
			ClustersDocument::getKeywordLanguages( $data->groups[0] ), 'a schema 1.0 result gives no languages' );

		$data->groups[0]->keyword_langs = [ 'id', 'jv' ];
		$data->groups[2]->keyword_langs = [ 'ban', 'id' ];
		$data->groups[2]->curation = (object)[ 'status' => 'merged', 'merged_into' => 'g1' ];
		$doc = new ClustersDocument( $data );
		$this->assertSame(
			[ [ 'ruang BK', 'id' ], [ 'aman', 'jv' ], [ 'anonim', 'ban' ] ],
			$doc->getCombinedKeywordLanguages( $data->groups[0] ),
			'a merged group adds its new keywords, each with its own language'
		);
		$this->assertSame( [ 'ruang BK', 'aman', 'anonim' ], $doc->getCombinedKeywords( $data->groups[0] ) );

		$data->groups[1]->keyword_langs = [ 'id' ];
		$this->assertSame( [ [ 'teman', null ], [ 'dengar', null ] ],
			ClustersDocument::getKeywordLanguages( $data->groups[1] ), 'not one language per keyword: none' );
		$data->groups[1]->keyword_langs = [ 'id', "jv\n" ];
		$this->assertSame( [ [ 'teman', 'id' ], [ 'dengar', null ] ],
			ClustersDocument::getKeywordLanguages( $data->groups[1] ), 'a code the schema refuses is no language' );
		$data->groups[1]->keyword_langs = [ 'ban-bali', 'ban-Bali' ];
		$this->assertSame( [ [ 'teman', 'ban-bali' ], [ 'dengar', null ] ],
			ClustersDocument::getKeywordLanguages( $data->groups[1] ), 'a script as MediaWiki writes it, and only so' );
		$data->groups[1]->keywords = [ '2026', 'dengar' ];
		$this->assertSame( [ '2026', 'dengar' ], $doc->getCombinedKeywords( $data->groups[1] ),
			'a keyword made of digits stays a string' );
	}

	public function testScreened() {
		$doc = self::fixture();
		$this->assertSame( [], $doc->getScreened(), 'empty and duplicate do not hold back a quote' );
		$data = $doc->getData();
		$data->flags[] = (object)[ 'response_id' => 'WikithonResponse:Uji_08', 'reasons' => [ 'too_short', 'link' ] ];
		$data->flags[] = (object)[ 'response_id' => 'WikithonResponse:Uji_04', 'reasons' => [ 'needs_care' ] ];
		$data->flags[] = (object)[ 'response_id' => 'WikithonResponse:Uji_05', 'reasons' => [ 'personal_data' ] ];
		$data->flags[] = (object)[ 'response_id' => 'WikithonResponse:Uji_06', 'reasons' => [ 'placeholder' ] ];
		$data->flags[] = (object)[ 'response_id' => 'WikithonResponse:Uji_07', 'reasons' => [ 'unscreened_script' ] ];
		$data->flags[] = (object)[ 'response_id' => 'WikithonResponse:Uji_02', 'reasons' => [ 'read_first' ] ];
		$this->assertSame( [
			'WikithonResponse:Uji_08' => true,
			'WikithonResponse:Uji_04' => true,
			'WikithonResponse:Uji_05' => true,
			'WikithonResponse:Uji_07' => true,
			'WikithonResponse:Uji_02' => true,
		], ( new ClustersDocument( $data ) )->getScreened(), 'read_first holds back a quote as the reasons do' );
	}

	/**
	 * The fixture with flags of each kind, as the engine writes them: screening
	 * reasons with a note, alone and next to another reason, and a flag of
	 * another kind with a note; and an excerpt the engine masked.
	 */
	private static function screened(): stdClass {
		$data = self::fixture()->getData();
		$data->schema_version = '1.1';
		$data->flags[] = (object)[
			'response_id' => 'WikithonResponse:Uji_08',
			'reasons' => [ 'too_short', 'personal_data', 'link' ],
			'detail' => 'The longest text has 2 word(s), fewer than 4. Has what looks like a phone number, ' .
				'masked in quotes. Has 1 link, masked in quotes.',
		];
		$data->flags[] = (object)[
			'response_id' => 'WikithonResponse:Uji_04',
			'reasons' => [ 'needs_care', 'unscreened_script' ],
		];
		$data->flags[] = (object)[
			'response_id' => 'WikithonResponse:Uji_02',
			'reasons' => [ 'too_long' ],
			'detail' => 'The text is longer than the engine reads; only its start was screened.',
		];
		$data->flags[] = (object)[
			'response_id' => 'WikithonResponse:Uji_06',
			'reasons' => [ 'unreadable_script' ],
			'detail' => 'Written in a script the model cannot read.',
		];
		$data->unique[0]->masked = true;
		$data->groups[0]->representatives[0]->truncated = true;
		return $data;
	}

	public function testWithoutReasons() {
		$data = self::screened();
		$before = json_encode( $data );
		$copy = ClustersDocument::withoutReasons( $data );
		$this->assertSame( $before, json_encode( $data ), 'the data given is not changed' );

		$flags = array_column( array_map( 'get_object_vars', $copy->flags ), null, 'response_id' );
		$this->assertSame( [ 'response_id' => 'WikithonResponse:Uji_08', 'reasons' => [ 'too_short', 'read_first' ] ],
			$flags['WikithonResponse:Uji_08'], 'the other reasons stay, before read_first, and the note goes' );
		$this->assertSame( [ 'read_first' ], $flags['WikithonResponse:Uji_04']['reasons'],
			'two screening reasons make one read_first' );
		$this->assertSame( [ 'response_id' => 'WikithonResponse:Uji_02', 'reasons' => [ 'read_first' ] ],
			$flags['WikithonResponse:Uji_02'], 'too_long is one of them' );
		$this->assertSame( 'Written in a script the model cannot read.', $flags['WikithonResponse:Uji_06']['detail'],
			'a flag without a screening reason keeps its note' );
		$this->assertSame( [ 'empty' ], $flags['WikithonResponse:Uji_09']['reasons'] );
		$this->assertObjectNotHasProperty( 'masked', $copy->unique[0], 'no excerpt says the engine masked it' );
		$this->assertTrue( $copy->groups[0]->representatives[0]->truncated );

		$doc = new ClustersDocument( $copy );
		$this->assertSame( [], $doc->getReasonPaths() );
		$this->assertSame( [], $doc->getScreeningReasons(), 'the copy says nothing of what was found' );
		$this->assertSame( ( new ClustersDocument( $data ) )->getScreened(), $doc->getScreened(),
			'and holds back the same proposals' );
		$this->assertSame( json_encode( $copy ), json_encode( ClustersDocument::withoutReasons( $copy ) ),
			'a copy stays as it is' );
	}

	public function testScreeningReasons() {
		$doc = new ClustersDocument( self::screened() );
		$this->assertEquals( [
			'WikithonResponse:Uji_08' => (object)[
				'reasons' => [ 'too_short', 'personal_data', 'link' ],
				'detail' => 'The longest text has 2 word(s), fewer than 4. Has what looks like a phone number, ' .
					'masked in quotes. Has 1 link, masked in quotes.',
			],
			'WikithonResponse:Uji_04' => (object)[ 'reasons' => [ 'needs_care', 'unscreened_script' ] ],
			'WikithonResponse:Uji_02' => (object)[
				'reasons' => [ 'too_long' ],
				'detail' => 'The text is longer than the engine reads; only its start was screened.',
			],
		], $doc->getScreeningReasons(), 'only flags with a screening reason, with all their reasons and the note' );
		$this->assertSame( [
			'/unique/0/masked', '/flags/2/reasons', '/flags/2/detail', '/flags/3/reasons', '/flags/4/reasons',
			'/flags/4/detail',
		], $doc->getReasonPaths() );
	}

	public function testRevisions() {
		$doc = self::fixture();
		$this->assertSame( [], $doc->getRevisions(), 'a result made before revisions names none' );
		$data = $doc->getData();
		$data->revisions = (object)[
			'WikithonResponse:Uji_01' => (object)[ 'page_id' => 12, 'revision_id' => 345 ],
			'WikithonResponse:Uji_02' => (object)[ 'page_id' => 13 ],
			'WikithonResponse:Uji_03' => (object)[ 'page_id' => '14', 'revision_id' => 346 ],
			'WikithonResponse:Uji_04' => (object)[ 'page_id' => 0, 'revision_id' => 347 ],
		];
		$this->assertSame(
			[ 'WikithonResponse:Uji_01' => [ 12, 345 ] ],
			( new ClustersDocument( $data ) )->getRevisions(),
			'only a page and a revision that both are ids count'
		);
	}

	public function testMergeIndex() {
		$data = self::fixture()->getData();
		$data->groups[1]->curation = (object)[ 'status' => 'merged', 'merged_into' => 'g1' ];
		$data->groups[2]->curation = (object)[ 'status' => 'rejected' ];
		$doc = new ClustersDocument( $data );
		[ $g1, $g2, $g3 ] = $doc->getGroups();
		$ids = static fn ( array $groups ) => array_map( static fn ( $group ) => $group->id, $groups );

		$this->assertSame( [ 'g1', 'g3' ], $ids( $doc->getTopLevelGroups() ) );
		$this->assertSame( [ 'g2' ], $ids( $doc->getMergedInto( 'g1' ) ) );
		$this->assertSame( [], $doc->getMergedInto( 'g3' ) );
		$this->assertSame( [], $doc->getMergedInto( 'g9' ) );
		$this->assertSame( 5, $doc->getCombinedSize( $g1 ) );
		$this->assertCount( 5, $doc->getCombinedMembers( $g1 ) );

		$this->assertFalse( $doc->hasMergeTarget( $g1 ), 'the only other group is rejected' );
		$this->assertSame( [], $doc->getMergeTargets( $g1 ) );
		$this->assertTrue( $doc->hasMergeTarget( $g3 ), 'a rejected group can still be merged into another' );
		$this->assertSame( [ 'g1' ], $ids( $doc->getMergeTargets( $g3 ) ) );

		$this->assertSame( $g1, $doc->getShownGroup( 'g1' ) );
		$this->assertSame( $g1, $doc->getShownGroup( 'g2' ), 'a merged group is shown in the group it joined' );
		$this->assertSame( $g3, $doc->getShownGroup( 'g3' ) );
		$this->assertNull( $doc->getShownGroup( 'g9' ) );

		$this->assertSame( 'g1', $doc->getShownPlace( 'WikithonResponse:Uji_01' ) );
		$this->assertSame( 'g1', $doc->getShownPlace( 'WikithonResponse:Uji_04' ),
			'a proposal of a merged group shows in the group it joined' );
		$this->assertSame( 'g3', $doc->getShownPlace( 'WikithonResponse:Uji_06' ), 'a rejected group still shows' );
		$this->assertSame( ClustersDocument::UNIQUE, $doc->getShownPlace( 'WikithonResponse:Uji_08' ) );
		$this->assertNull( $doc->getShownPlace( 'WikithonResponse:Uji_09' ), 'not in the result' );

		$data->groups[1]->curation->merged_into = 'g9';
		$this->assertNull( ( new ClustersDocument( $data ) )->getShownPlace( 'WikithonResponse:Uji_04' ),
			'nor in a group merged into one that is gone' );
	}

	/**
	 * The index gives what a scan of every group gives, on a result with many
	 * groups merged into others.
	 */
	public function testMergeIndexMatchesAScan() {
		$groups = [];
		for ( $i = 1; $i <= 400; $i++ ) {
			$curation = [ 'status' => 'auto' ];
			if ( $i % 3 === 0 ) {
				$curation = [ 'status' => 'merged', 'merged_into' => 'g' . ( ( $i * 7 ) % 100 + 1 ) ];
			} elseif ( $i % 10 === 1 ) {
				$curation = [ 'status' => 'rejected' ];
			}
			$groups[] = (object)[
				'id' => "g$i",
				'size' => 2 + $i % 4,
				'members' => [ "R:$i-a", "R:$i-b" ],
				'curation' => (object)$curation,
			];
		}
		$doc = new ClustersDocument( (object)[ 'groups' => $groups ] );
		$open = 0;
		foreach ( $groups as $group ) {
			$open += in_array( $group->curation->status, [ 'merged', 'rejected' ], true ) ? 0 : 1;
		}
		foreach ( $groups as $group ) {
			$merged = array_values( array_filter( $groups, static fn ( $other ) => $other->curation->status === 'merged'
				&& $other->curation->merged_into === $group->id ) );
			$this->assertSame( $merged, $doc->getMergedInto( $group->id ) );
			$this->assertSame(
				$group->size + array_sum( array_map( static fn ( $other ) => $other->size, $merged ) ),
				$doc->getCombinedSize( $group )
			);
			$targets = array_values( array_filter( $groups, static fn ( $other ) => $other !== $group
				&& !in_array( $other->curation->status, [ 'merged', 'rejected' ], true ) ) );
			$this->assertSame( $targets, $doc->getMergeTargets( $group ) );
			$this->assertSame( $targets !== [], $doc->hasMergeTarget( $group ) );
		}
		$this->assertSame(
			array_values( array_filter( $groups, static fn ( $group ) => $group->curation->status !== 'merged' ) ),
			$doc->getTopLevelGroups()
		);
	}

	public function testFlaggedIds() {
		$data = self::fixture()->getData();
		$data->flags[] = (object)[
			'response_id' => 'WikithonResponse:Uji_08',
			'reasons' => [ 'duplicate' ],
			'duplicate_of' => 'WikithonResponse:Uji_01',
		];
		$ids = ( new ClustersDocument( $data ) )->getFlaggedIds();
		$this->assertSame( array_values( array_unique( $ids ) ), $ids, 'each once' );
		$this->assertContains( 'WikithonResponse:Uji_08', $ids );
		$this->assertContains( 'WikithonResponse:Uji_01', $ids );
		foreach ( $data->flags as $flag ) {
			$this->assertContains( $flag->response_id, $ids );
		}
	}

	public function testFlaggedIdsOfOnePage() {
		$data = self::fixture()->getData();
		$data->flags[] = (object)[
			'response_id' => 'WikithonResponse:Uji_08',
			'reasons' => [ 'duplicate' ],
			'duplicate_of' => 'WikithonResponse:Uji_01',
		];
		$doc = new ClustersDocument( $data );
		$flags = $doc->getFlags();
		$this->assertCount( 3, $flags );

		$page = ( new Slice( count( $flags ), 2, 2 ) )->items( $flags );
		$this->assertSame( [ 'WikithonResponse:Uji_08', 'WikithonResponse:Uji_01' ], $doc->getFlaggedIds( $page ),
			'only the proposals the page of flags names, the ones they repeat included' );
		$this->assertNotContains( $flags[0]->response_id, $doc->getFlaggedIds( $page ) );
		$this->assertSame( [], $doc->getFlaggedIds( [] ), 'an empty page names no proposal' );
		$this->assertSame( $doc->getFlaggedIds(), $doc->getFlaggedIds( $flags ), 'every flag, as without a page' );
	}

	public function testStatusAndPriority() {
		$doc = self::fixture();
		$g1 = $doc->getGroup( 'g1' );
		$this->assertSame( 'auto', ClustersDocument::getStatus( $g1 ) );
		$this->assertSame( [], $doc->getPriorityGroups() );

		$g1->curation->priority = true;
		$this->assertTrue( ClustersDocument::isPriority( $g1 ) );
		$g1->curation->status = 'rejected';
		$this->assertFalse( ClustersDocument::isPriority( $g1 ), 'a rejected group is never a priority' );

		$g1->curation->status = 'something else';
		$this->assertSame( 'auto', ClustersDocument::getStatus( $g1 ), 'an unknown status reads as auto' );
	}

	public static function provideCuratorsWork(): array {
		$id = 'WikithonResponse:Uji_08';
		$entry = (object)[ 'group' => 'g9', 'proposals' => [] ];
		return [
			'a group confirmed' => [ true, [ 'status' => 'confirmed' ] ],
			'a priority' => [ true, [ 'priority' => true ] ],
			'a note' => [ true, [ 'note' => 'Catatan sintetis.' ] ],
			'a suggestion turned down' => [ true, [ 'declined' => [ $id ] ] ],
			'a proposal moved' => [ true, [], [ 'moved' => (object)[ $id => 'unique' ] ] ],
			'decisions on the list' => [ true, [], [ 'uncarried' => [ $entry ] ] ],
			'only what an import wrote' => [ false, [ 'suggested' => [ $id ] ], [ 'new' => [ $id ] ] ],
		];
	}

	/**
	 * An import carries over the smallest thing a curator did.
	 *
	 * @dataProvider provideCuratorsWork
	 */
	public function testHasCuration( bool $expected, array $ofGroup, array $ofResult = [] ) {
		$doc = self::fixture();
		$this->assertFalse( $doc->hasCuration() );
		$doc->getGroup( 'g1' )->curation = (object)( $ofGroup + [ 'status' => 'auto' ] );
		$doc->getData()->curation = (object)$ofResult;
		$this->assertSame( $expected, $doc->hasCuration() );
	}

	public function testACuratorsLabelIsCuratorsWork() {
		$doc = self::fixture();
		$doc->getGroup( 'g1' )->label = (object)[ 'text' => (object)[ 'id' => 'Air bersih' ], 'source' => 'curator' ];
		$this->assertTrue( $doc->hasCuration() );
	}

	public static function provideBorderline(): array {
		return [
			'split only' => [ [ 'split' => true, 'join' => false ], [ 'split' ] ],
			'join only' => [ [ 'split' => false, 'join' => true ], [ 'join' ] ],
			'both, split first' => [ [ 'join' => true, 'split' => true ], [ 'split', 'join' ] ],
			'neither' => [ [ 'split' => false, 'join' => false ], [] ],
			'only true counts' => [ [ 'split' => 'true', 'join' => 1 ], [] ],
			'a mark that is not an object' => [ true, [] ],
		];
	}

	/**
	 * @dataProvider provideBorderline
	 */
	public function testBorderline( $mark, array $expected ) {
		$group = self::fixture()->getGroup( 'g1' );
		$group->borderline = is_array( $mark ) ? (object)$mark : $mark;
		$this->assertSame( $expected, ClustersDocument::getBorderline( $group ) );
	}

	public function testNoBorderlineInSchema10() {
		$doc = self::fixture();
		$this->assertSame( '1.0', $doc->getData()->schema_version, 'the fixture is a schema 1.0 result' );
		foreach ( $doc->getGroups() as $group ) {
			$this->assertSame( [], ClustersDocument::getBorderline( $group ),
				"group {$group->id} has no mark, so it shows as before" );
		}
	}

	public static function provideChance(): array {
		$unrelated = [
			'available' => true, 'pairs' => 2209, 'at_or_above_floor' => 33, 'by_chance' => 31.0312,
			'p' => 0.3854, 'alpha' => 0.05, 'unrelated' => true,
		];
		return [
			'no more alike than chance' => [
				$unrelated,
				[ 'pairs' => 2209, 'observed' => 33, 'expected' => 31.0312, 'p' => 0.3854, 'alpha' => 0.05 ],
			],
			'whole numbers where the schema allows any' => [
				[ 'by_chance' => 31, 'p' => 1, 'alpha' => 0 ] + $unrelated,
				[ 'pairs' => 2209, 'observed' => 33, 'expected' => 31.0, 'p' => 1.0, 'alpha' => 0.0 ],
			],
			'more alike than chance' => [ [ 'unrelated' => false, 'p' => 0.0 ] + $unrelated, null ],
			'not available' => [ [ 'available' => false, 'reason' => 'no_shares' ], null ],
			'a count that is not a number' => [ [ 'pairs' => '2209' ] + $unrelated, null ],
			'a probability that is not a number' => [ [ 'p' => null ] + $unrelated, null ],
			'a verdict that is not true' => [ [ 'unrelated' => 'yes' ] + $unrelated, null ],
			'not an object' => [ 'unrelated', null ],
		];
	}

	/**
	 * @dataProvider provideChance
	 */
	public function testChanceNote( $chance, ?array $expected ) {
		$data = self::fixture()->getData();
		$data->chance = is_array( $chance ) ? (object)$chance : $chance;
		$this->assertSame( $expected, ( new ClustersDocument( $data ) )->getChanceNote() );
	}

	public function testNoChanceNoteInSchema10() {
		$this->assertNull( self::fixture()->getChanceNote(), 'a result without the field shows no note' );
	}

	public function testLabels() {
		$g2 = self::fixture()->getGroup( 'g2' );
		$this->assertSame( [ 'id' => 'teman sebaya', 'en' => 'peer listeners' ], ClustersDocument::getLabels( $g2 ) );
		$this->assertFalse( ClustersDocument::isCuratorLabel( $g2 ) );
	}

	public static function provideLabelSource(): array {
		return [
			'a label the engine suggested' => [ [ 'text' => [ 'id' => 'ruang BK' ], 'source' => 'auto' ], 'auto' ],
			'one in a language the reader may not read still counts' => [
				[ 'text' => [ 'jv' => 'kanca crita' ], 'source' => 'auto' ], 'auto',
			],
			'a label a curator wrote' => [
				[ 'text' => [ 'en' => 'peer listeners' ], 'source' => 'curator' ], 'curator',
			],
			'a group of two, or a new group, before a curator names it' => [
				[ 'text' => [], 'source' => 'auto' ], null,
			],
			'a curator source with no words' => [ [ 'text' => [ 'id' => '' ], 'source' => 'curator' ], null ],
			'only spaces and direction controls' => [
				[ 'text' => [ 'id' => " \u{200F} ", 'en' => "\u{2066}\u{2069}" ], 'source' => 'auto' ], null,
			],
			'a text that is not a string' => [ [ 'text' => [ 'id' => 3 ], 'source' => 'auto' ], null ],
			'no label at all' => [ null, null ],
		];
	}

	/**
	 * The views tell who gave a label only when the group has one.
	 *
	 * @dataProvider provideLabelSource
	 */
	public function testLabelSource( ?array $label, ?string $expected ) {
		$group = (object)[ 'id' => 'g9' ];
		if ( $label !== null ) {
			$group->label = (object)[ 'text' => (object)$label['text'], 'source' => $label['source'] ];
		}
		$this->assertSame( $expected, ClustersDocument::getLabelSource( $group ) );
	}

	/**
	 * The extension takes exactly the language codes that both schemas take:
	 * with a script as MediaWiki writes it, and without a region.
	 */
	public function testLanguageCodesAreTheOnesTheSchemasTake() {
		$schema = static fn ( string $name ) => json_decode(
			file_get_contents( dirname( __DIR__, 4 ) . "/schema/$name.schema.json" ), false, 512, JSON_THROW_ON_ERROR
		);
		$patterns = [
			$schema( 'clusters' )->{'$defs'}->lang->pattern,
			$schema( 'responses' )->{'$defs'}->multitext->propertyNames->pattern,
		];
		$codes = [
			'id', 'jv', 'ace', 'ban-bali', 'ms-arab', 'bbc-latn', '', 'i', 'abcd', 'ID', 'id-ID', 'ban-Bali',
			'ban_bali', 'ban-bal', 'ban-balii', 'en-gb', 'ban-', '-bali', 'ban-bali-x', "id\n", "ban-bali\n",
		];
		foreach ( $codes as $code ) {
			$taken = preg_match( ClustersDocument::LANGUAGE_CODE, $code );
			foreach ( $patterns as $pattern ) {
				$this->assertSame( preg_match( "~$pattern~u", $code ), $taken, json_encode( $code ) );
			}
			$this->assertSame( $taken, preg_match( FieldMap::LANGUAGE_PATTERN, $code ), json_encode( $code ) );
		}
	}

	public function testPickPrefersTheGivenLanguages() {
		$texts = [ 'jv' => 'Jawa', 'id' => 'Indonesia', 'en' => '' ];
		$this->assertSame( [ 'id', 'Indonesia' ], ClustersDocument::pick( $texts, [ 'en', 'id' ] ) );
		$this->assertSame( [ 'jv', 'Jawa' ], ClustersDocument::pick( $texts, [ 'ban' ] ) );
		$this->assertNull( ClustersDocument::pick( [ 'en' => ' ' ], [ 'en' ] ) );

		// Along MediaWiki's fallbacks for a reader of Balinese script: ban-bali, ban, id.
		$chain = [ 'ban-bali', 'ban', 'id', 'en' ];
		$labels = [ 'en' => 'peer listeners', 'id' => 'teman sebaya', 'ban' => 'pangrungu', 'ban-bali' => 'ᬧᬗ᭄ᬭᬸᬗᬸ' ];
		$this->assertSame( [ 'ban-bali', 'ᬧᬗ᭄ᬭᬸᬗᬸ' ], ClustersDocument::pick( $labels, $chain ) );
		unset( $labels['ban-bali'] );
		$this->assertSame( [ 'ban', 'pangrungu' ], ClustersDocument::pick( $labels, $chain ) );
		unset( $labels['ban'] );
		$this->assertSame( [ 'id', 'teman sebaya' ], ClustersDocument::pick( $labels, $chain ) );
	}

	public function testResponseIds() {
		$doc = self::fixture();
		$this->assertSame( [
			'WikithonResponse:Uji_01', 'WikithonResponse:Uji_02', 'WikithonResponse:Uji_03',
			'WikithonResponse:Uji_04', 'WikithonResponse:Uji_05', 'WikithonResponse:Uji_06',
			'WikithonResponse:Uji_07', 'WikithonResponse:Uji_08', 'WikithonResponse:Uji_09',
		], $doc->getResponseIds(), 'members, unique voices and flags, each once' );
		$this->assertSame( [
			'WikithonResponse:Uji_01', 'WikithonResponse:Uji_04', 'WikithonResponse:Uji_06',
			'WikithonResponse:Uji_08',
		], $doc->getQuotedIds(), 'the representatives of every group, then the unique voices' );
	}

	public function testWordPaths() {
		$this->assertSame( [
			'/groups/0/representatives/0', '/groups/1/representatives/0', '/groups/2/representatives/0',
			'/unique/0',
		], self::fixture()->getWordPaths(), 'the engine writes the words of every excerpt' );

		$data = self::fixture()->getData();
		unset( $data->groups[0]->representatives[0]->text, $data->groups[1]->representatives[0]->text );
		unset( $data->groups[2]->representatives[0]->text, $data->unique[0]->text );
		$this->assertSame( [ '/groups/0/representatives/0' ], ( new ClustersDocument( $data ) )->getWordPaths(),
			'a reading aid alone still carries words' );
	}

	public function testWithoutWordsKeepsThePointersOnly() {
		$data = self::fixture()->getData();
		$before = json_encode( $data );
		$kept = ClustersDocument::withoutWords( $data );

		$this->assertSame( $before, json_encode( $data ), 'the data given is not changed' );
		$this->assertSame( [], ( new ClustersDocument( $kept ) )->getWordPaths() );
		$this->assertEquals(
			(object)[ 'response_id' => 'WikithonResponse:Uji_01', 'lang' => 'jv' ],
			$kept->groups[0]->representatives[0]
		);
		$this->assertEquals( (object)[ 'response_id' => 'WikithonResponse:Uji_08', 'lang' => 'en' ], $kept->unique[0] );

		// Everything but the words stays as it was.
		foreach ( $data->groups as $group ) {
			foreach ( $group->representatives as $excerpt ) {
				unset( $excerpt->text, $excerpt->gloss );
			}
		}
		unset( $data->unique[0]->text );
		$this->assertSame( json_encode( $data ), json_encode( $kept ) );
	}

	public function testWithoutWordsLeavesOutTheDictionaryGlosses() {
		$data = self::fixture()->getData();
		$data->glosses = (object)[
			'WikithonResponse:Uji_02' => (object)[
				'lang' => 'id', 'text' => 'pengin: ingin; kepenak: nyaman', 'source' => 'dictionary',
			],
		];
		$this->assertSame( [
			'/groups/0/representatives/0', '/groups/1/representatives/0', '/groups/2/representatives/0',
			'/unique/0', '/glosses',
		], ( new ClustersDocument( $data ) )->getWordPaths(), 'each headword repeats a proposal\'s words' );
		$kept = ClustersDocument::withoutWords( $data );
		$this->assertObjectNotHasProperty( 'glosses', $kept );
		$this->assertSame( [], ( new ClustersDocument( $kept ) )->getWordPaths() );
		$this->assertObjectHasProperty( 'glosses', $data, 'the data given is not changed' );

		// An XML import is not validated, so the field goes whatever it holds.
		$odd = json_decode( '{"glosses": "pengin: ingin"}' );
		$this->assertSame( [ '/glosses' ], ( new ClustersDocument( $odd ) )->getWordPaths() );
		$this->assertSame( '{}', json_encode( ClustersDocument::withoutWords( $odd ) ) );
	}

	public function testNeighbours() {
		$this->assertSame( [], self::fixture()->getNeighbours(), 'a result without them has none' );
		$data = self::fixture()->getData();
		$close = (object)[ 'response_id' => 'WikithonResponse:Uji_04', 'lang' => 'id', 'similarity' => 0.412 ];
		$data->neighbours = (object)[
			'WikithonResponse:Uji_01' => [ $close, 'not a pointer' ],
			'WikithonResponse:Uji_08' => [],
			'WikithonResponse:Uji_06' => 'not a list',
		];
		$this->assertSame( [
			'WikithonResponse:Uji_01' => [ $close ],
			'WikithonResponse:Uji_08' => [],
			'WikithonResponse:Uji_06' => [],
		], ( new ClustersDocument( $data ) )->getNeighbours() );
	}

	public function testReadingList() {
		$data = self::fixture()->getData();
		$pointer = static fn ( string $id, string $lang, float $similarity ): object => (object)[
			'response_id' => "WikithonResponse:$id", 'lang' => $lang, 'similarity' => $similarity,
		];
		$data->flags[] = (object)[ 'response_id' => 'WikithonResponse:Uji_05', 'reasons' => [ 'personal_data' ] ];
		$data->flags[] = (object)[ 'response_id' => 'WikithonResponse:Uji_06', 'reasons' => [ 'too_short' ] ];
		$data->flags[] = (object)[ 'response_id' => 'WikithonResponse:Uji_03', 'reasons' => [ 'read_first' ] ];
		$data->neighbours = (object)[
			'WikithonResponse:Uji_01' => [
				$pointer( 'Uji_05', 'en', 0.61 ),
				$pointer( 'Uji_02', 'jv', 0.58 ),
				$pointer( 'Uji_01', 'en', 0.57 ),
				(object)[ 'response_id' => 'WikithonResponse:Uji_07', 'similarity' => 0.56 ],
				$pointer( 'Uji_02', 'jv', 0.55 ),
				$pointer( 'Uji_06', 'en', 0.54 ),
				'not a pointer',
				$pointer( 'Uji_03', 'jv', 0.53 ),
				$pointer( 'Uji_04', 'en', 0.52 ),
			],
			'WikithonResponse:Uji_08' => [],
		];
		$doc = new ClustersDocument( $data );

		$list = $doc->getReadingList( 'WikithonResponse:Uji_01' );
		$this->assertSame(
			[ 'WikithonResponse:Uji_02', 'WikithonResponse:Uji_06', 'WikithonResponse:Uji_04' ],
			array_map( static fn ( object $p ): string => $p->response_id, $list ),
			'closest first, at most three, without the one flagged personal_data, the one with read_first,'
				. ' the proposal itself, a pointer without a language or a repeat; a flag that does not hold'
				. ' back words keeps it'
		);
		$this->assertSame( 'jv', $list[0]->lang );
		$this->assertSame( [], $doc->getReadingList( 'WikithonResponse:Uji_08' ), 'compared, but none close' );
		$this->assertNull( $doc->getReadingList( 'WikithonResponse:Uji_09' ), 'not in the result' );
		$this->assertNull( self::fixture()->getReadingList( 'WikithonResponse:Uji_01' ), 'a result without them' );
	}

	public function testWithoutWordsKeepsNeighboursAsPointers() {
		$data = self::fixture()->getData();
		$data->neighbours = (object)[
			'WikithonResponse:Uji_01' => [
				(object)[ 'response_id' => 'WikithonResponse:Uji_04', 'lang' => 'id', 'similarity' => 0.412 ],
			],
			'WikithonResponse:Uji/04' => [
				(object)[ 'response_id' => 'WikithonResponse:Uji_01', 'lang' => 'jv', 'similarity' => 0.412 ],
			],
		];
		$kept = ClustersDocument::withoutWords( $data );
		$this->assertSame( json_encode( $data->neighbours ), json_encode( $kept->neighbours ),
			'pointers to neighbours carry no words, so they stay as they are' );

		// The engine writes no words there and the schema refuses them, but an
		// XML import is not checked, so they are taken out there too.
		$data->neighbours->{'WikithonResponse:Uji/04'}[0]->text = 'Aku pengin ruang BK sing kepenak';
		$this->assertSame( [
			'/groups/0/representatives/0', '/groups/1/representatives/0', '/groups/2/representatives/0',
			'/unique/0', '/neighbours/WikithonResponse:Uji~104/0',
		], ( new ClustersDocument( $data ) )->getWordPaths() );
		$kept = ClustersDocument::withoutWords( $data );
		$this->assertEquals(
			(object)[ 'response_id' => 'WikithonResponse:Uji_01', 'lang' => 'jv', 'similarity' => 0.412 ],
			$kept->neighbours->{'WikithonResponse:Uji/04'}[0]
		);
		$this->assertSame( [], ( new ClustersDocument( $kept ) )->getWordPaths() );
	}

	public function testWithoutWordsKeepsAUrl() {
		$data = self::fixture()->getData();
		$data->unique[0]->url = 'https://wiki.example.org/wiki/WikithonResponse:Uji_08';
		$this->assertSame(
			'https://wiki.example.org/wiki/WikithonResponse:Uji_08',
			ClustersDocument::withoutWords( $data )->unique[0]->url
		);
	}

	public function testWithoutWordsToleratesDataOfAnyShape() {
		// An XML import is not validated, so the words are taken out of whatever arrives.
		$data = json_decode( '{"groups": [3, {"representatives": "none"}, {"representatives": [7, ' .
			'{"response_id": "A", "lang": "jv", "text": "Kata"}]}], "unique": {"text": "Kata"}}' );
		$this->assertSame( [ '/groups/2/representatives/1' ], ( new ClustersDocument( $data ) )->getWordPaths() );
		$kept = ClustersDocument::withoutWords( $data );
		$this->assertSame(
			'{"groups":[3,{"representatives":"none"},{"representatives":[7,{"response_id":"A","lang":"jv"}]}],' .
				'"unique":{"text":"Kata"}}',
			json_encode( $kept ),
			'only excerpts where the schema puts them are changed'
		);
		$this->assertSame( [], ( new ClustersDocument( json_decode( '{}' ) ) )->getWordPaths() );
	}

	public function testRejectsTextThatIsNotAnObject() {
		$this->expectException( InvalidArgumentException::class );
		ClustersDocument::newFromJson( '[1, 2, 3]' );
	}

	public function testRejectsInvalidJson() {
		$this->expectException( InvalidArgumentException::class );
		ClustersDocument::newFromJson( '{"groups": [' );
	}
}
