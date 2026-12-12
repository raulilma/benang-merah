<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Clusters;

use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersValidator;
use MediaWiki\Extension\BenangMerah\Clusters\SchemaValidator;
use PHPUnit\Framework\TestCase;
use stdClass;

/**
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\ClustersValidator
 */
class ClustersValidatorTest extends TestCase {

	private static function fixture(): stdClass {
		return json_decode(
			file_get_contents( __DIR__ . '/../../data/clusters-curation.json' ), false, 512, JSON_THROW_ON_ERROR
		);
	}

	private static function validate( $data ): array {
		$validator = new ClustersValidator(
			new SchemaValidator( dirname( __DIR__, 4 ) . '/schema/clusters.schema.json' )
		);
		return $validator->validate( $data );
	}

	public function testFixtureIsValid() {
		$this->assertSame( [], self::validate( self::fixture() ) );
	}

	public static function provideBrokenResults(): array {
		return [
			'two groups with one id' => [
				static function ( stdClass $d ) {
					$d->groups[2]->id = 'g2';
				},
				[ 'benangmerah-validation-group-id', [ 'g2' ] ],
			],
			'size that does not match the members' => [
				static function ( stdClass $d ) {
					$d->groups[0]->size = 4;
				},
				[ 'benangmerah-validation-size', [ 'g1', 4, 3 ] ],
			],
			'fewer keyword languages than keywords' => [
				static function ( stdClass $d ) {
					$d->groups[0]->keyword_langs = [ 'id' ];
				},
				[ 'benangmerah-validation-keyword-langs', [ 'g1', 2, 1 ] ],
			],
			'a response in two groups' => [
				static function ( stdClass $d ) {
					$d->groups[1]->members[] = 'WikithonResponse:Uji_01';
					$d->groups[1]->size = 3;
					$d->summary->responses_grouped = 8;
					$d->summary->responses_total = 10;
				},
				[ 'benangmerah-validation-repeated', [ 'WikithonResponse:Uji_01' ] ],
			],
			'an empty response in a group' => [
				static function ( stdClass $d ) {
					$d->groups[1]->members[] = 'WikithonResponse:Uji_09';
					$d->groups[1]->size = 3;
					$d->summary->responses_grouped = 8;
					$d->summary->responses_total = 10;
				},
				[ 'benangmerah-validation-empty-listed', [ 'WikithonResponse:Uji_09' ] ],
			],
			'a summary count that is off' => [
				static function ( stdClass $d ) {
					$d->summary->responses_total = 10;
				},
				[ 'benangmerah-validation-summary', [ 'responses_total', 10, 9 ] ],
			],
			'merged without a target' => [
				static function ( stdClass $d ) {
					$d->groups[2]->curation->status = 'merged';
				},
				[ 'benangmerah-validation-merge-missing', [ 'g3' ] ],
			],
			'a target without the merged status' => [
				static function ( stdClass $d ) {
					$d->groups[2]->curation->merged_into = 'g1';
				},
				[ 'benangmerah-validation-merge-unexpected', [ 'g3', 'auto' ] ],
			],
			'merged into a group that does not exist' => [
				static function ( stdClass $d ) {
					$d->groups[2]->curation = (object)[ 'status' => 'merged', 'merged_into' => 'g8' ];
				},
				[ 'benangmerah-validation-merge-target', [ 'g3', 'g8' ] ],
			],
			'merged into itself' => [
				static function ( stdClass $d ) {
					$d->groups[2]->curation = (object)[ 'status' => 'merged', 'merged_into' => 'g3' ];
				},
				[ 'benangmerah-validation-merge-target', [ 'g3', 'g3' ] ],
			],
			'merged into a merged group' => [
				static function ( stdClass $d ) {
					$d->groups[1]->curation = (object)[ 'status' => 'merged', 'merged_into' => 'g3' ];
					$d->groups[2]->curation = (object)[ 'status' => 'merged', 'merged_into' => 'g1' ];
				},
				[ 'benangmerah-validation-merge-target', [ 'g2', 'g3' ] ],
			],
		];
	}

	/**
	 * @dataProvider provideBrokenResults
	 */
	public function testRules( callable $break, array $expected ) {
		$data = self::fixture();
		$break( $data );
		$this->assertContains( $expected, self::validate( $data ) );
	}

	public function testBorderlineMarksFromSchemaOnePointOne() {
		$data = self::fixture();
		$data->schema_version = '1.1';
		$data->groups[0]->borderline = (object)[ 'split' => true, 'join' => false ];
		$data->groups[1]->borderline = (object)[ 'split' => false, 'join' => true ];
		$this->assertSame( [], self::validate( $data ) );
	}

	public static function provideBrokenBorderlineMarks(): array {
		return [
			'a word instead of true or false' => [ [ 'split' => 'yes', 'join' => false ] ],
			'a side left out' => [ [ 'split' => true ] ],
			'a side the schema does not know' => [ [ 'split' => true, 'join' => false, 'merge' => true ] ],
		];
	}

	/**
	 * @dataProvider provideBrokenBorderlineMarks
	 */
	public function testBrokenBorderlineMarks( array $borderline ) {
		$data = self::fixture();
		$data->schema_version = '1.1';
		$data->groups[0]->borderline = (object)$borderline;
		$errors = self::validate( $data );
		$this->assertNotEmpty( $errors );
		$this->assertSame( 'benangmerah-validation-schema', $errors[0][0] );
		$this->assertStringContainsString( 'groups[0].borderline', $errors[0][1][0] );
	}

	public static function provideChance(): array {
		$ran = [
			'available' => true, 'pairs' => 2209, 'at_or_above_floor' => 33, 'by_chance' => 31.0312,
			'p' => 0.3854, 'alpha' => 0.05, 'unrelated' => true,
		];
		return [
			'the check ran' => [ $ran, true ],
			'it found more alike than chance' => [ [ 'p' => 0, 'unrelated' => false ] + $ran, true ],
			'it did not run' => [ [ 'available' => false, 'reason' => 'no_pairs' ], true ],
			'a reason the schema does not know' => [ [ 'available' => false, 'reason' => 'tired' ], false ],
			'counts without a verdict' => [ array_diff_key( $ran, [ 'unrelated' => true ] ), false ],
			'a verdict without counts' => [ [ 'available' => true, 'unrelated' => true ], false ],
			'a probability above 1' => [ [ 'p' => 1.5 ] + $ran, false ],
			'no pair to count' => [ [ 'pairs' => 0, 'at_or_above_floor' => 0 ] + $ran, false ],
			'words in the note' => [ [ 'text' => 'Usulan ini mirip.' ] + $ran, false ],
		];
	}

	/**
	 * @dataProvider provideChance
	 */
	public function testChanceFromSchemaOnePointOne( array $chance, bool $valid ) {
		$data = self::fixture();
		$data->schema_version = '1.1';
		$data->chance = (object)$chance;
		$errors = self::validate( $data );
		if ( $valid ) {
			$this->assertSame( [], $errors );
			return;
		}
		$this->assertNotEmpty( $errors );
		$this->assertSame( 'benangmerah-validation-schema', $errors[0][0] );
		$this->assertStringContainsString( 'chance', $errors[0][1][0] );
	}

	public function testScreeningFromSchemaOnePointOne() {
		$data = self::fixture();
		$data->schema_version = '1.1';
		$data->flags[] = (object)[
			'response_id' => 'WikithonResponse:Uji_08',
			'reasons' => [ 'too_short', 'personal_data', 'link', 'needs_care' ],
			'detail' => 'Has what looks like a phone number, masked in quotes.',
		];
		$data->summary->responses_flagged = 3;
		$data->unique[0]->masked = true;
		$data->groups[0]->representatives[0]->truncated = true;
		$data->groups[1]->label->text = new stdClass();
		$this->assertSame( [], self::validate( $data ) );
	}

	public function testUnreadableScriptFromSchemaOnePointOne() {
		$data = self::fixture();
		$data->schema_version = '1.1';
		$data->flags[] = (object)[
			'response_id' => 'WikithonResponse:Uji_08',
			'reasons' => [ 'unreadable_script' ],
			'detail' => 'Written in a script the model cannot read, so it is listed on its own.',
		];
		$data->summary->responses_flagged = 3;
		$this->assertSame( [], self::validate( $data ) );
	}

	public function testUnscreenedScriptFromSchemaOnePointOne() {
		$data = self::fixture();
		$data->schema_version = '1.1';
		$data->flags[] = (object)[
			'response_id' => 'WikithonResponse:Uji_08',
			'reasons' => [ 'unscreened_script' ],
			'detail' => 'Has Buginese (Lontara) script, whose Latin reading loses final consonants, ' .
				'so screening cannot read it word by word and none of its words are quoted.',
		];
		$data->summary->responses_flagged = 3;
		$data->unique[0]->masked = true;
		$this->assertSame( [], self::validate( $data ) );
	}

	public static function provideBrokenScreening(): array {
		return [
			'a reason the schema does not know' => [
				static function ( stdClass $d ) {
					$d->flags[0]->reasons = [ 'spam' ];
				},
				'flags[0].reasons[0]',
			],
			'masked as a word' => [
				static function ( stdClass $d ) {
					$d->unique[0]->masked = 'yes';
				},
				'unique[0].masked',
			],
			'truncated as a number' => [
				static function ( stdClass $d ) {
					$d->groups[0]->representatives[0]->truncated = 1;
				},
				'groups[0].representatives[0].truncated',
			],
		];
	}

	/**
	 * @dataProvider provideBrokenScreening
	 */
	public function testBrokenScreening( callable $break, string $path ) {
		$data = self::fixture();
		$data->schema_version = '1.1';
		$break( $data );
		$errors = self::validate( $data );
		$this->assertNotEmpty( $errors );
		$this->assertSame( 'benangmerah-validation-schema', $errors[0][0] );
		$this->assertStringContainsString( $path, $errors[0][1][0] );
	}

	/**
	 * The fixture with the closest proposals in other languages, as the engine
	 * writes them since schema 1.1. Uji_08 is compared but has none close enough.
	 */
	private static function withNeighbours(): stdClass {
		$data = self::fixture();
		$data->schema_version = '1.1';
		$data->neighbours = (object)[
			'WikithonResponse:Uji_01' => [
				(object)[ 'response_id' => 'WikithonResponse:Uji_04', 'lang' => 'id', 'similarity' => 0.412 ],
				(object)[ 'response_id' => 'WikithonResponse:Uji_02', 'lang' => 'id', 'similarity' => 0.301 ],
			],
			'WikithonResponse:Uji_04' => [
				(object)[ 'response_id' => 'WikithonResponse:Uji_01', 'lang' => 'jv', 'similarity' => 0.412 ],
			],
			'WikithonResponse:Uji_08' => [],
		];
		return $data;
	}

	public function testNeighboursFromSchemaOnePointOne() {
		$this->assertSame( [], self::validate( self::withNeighbours() ) );
	}

	public static function provideBrokenNeighbours(): array {
		return [
			'a list for a proposal flagged as empty' => [
				static function ( stdClass $d ) {
					$d->neighbours->{'WikithonResponse:Uji_09'} = [];
				},
				[ 'benangmerah-validation-neighbours-unplaced', [ 'WikithonResponse:Uji_09' ] ],
			],
			'a proposal the result does not place' => [
				static function ( stdClass $d ) {
					$d->neighbours->{'WikithonResponse:Uji_04'}[0]->response_id = 'WikithonResponse:Uji_09';
				},
				[
					'benangmerah-validation-neighbours-unknown',
					[ 'WikithonResponse:Uji_04', 'WikithonResponse:Uji_09' ],
				],
			],
			'the proposal itself' => [
				static function ( stdClass $d ) {
					$d->neighbours->{'WikithonResponse:Uji_04'}[0]->response_id = 'WikithonResponse:Uji_04';
				},
				[ 'benangmerah-validation-neighbours-self', [ 'WikithonResponse:Uji_04' ] ],
			],
			'one proposal twice' => [
				static function ( stdClass $d ) {
					$d->neighbours->{'WikithonResponse:Uji_01'}[1]->response_id = 'WikithonResponse:Uji_04';
				},
				[
					'benangmerah-validation-neighbours-repeated',
					[ 'WikithonResponse:Uji_01', 'WikithonResponse:Uji_04' ],
				],
			],
		];
	}

	/**
	 * @dataProvider provideBrokenNeighbours
	 */
	public function testBrokenNeighbours( callable $break, array $expected ) {
		$data = self::withNeighbours();
		$break( $data );
		$this->assertContains( $expected, self::validate( $data ) );
	}

	private static function withDetails(): stdClass {
		$data = self::fixture();
		$data->schema_version = '1.1';
		$data->groups[1]->member_details = (object)[
			'WikithonResponse:Uji_04' => (object)[ 'lang' => 'id', 'similarity' => 0.33 ],
			'WikithonResponse:Uji_05' => (object)[ 'lang' => 'en' ],
		];
		$data->unique[0]->closest_group = (object)[ 'id' => 'g2', 'similarity' => 0.21 ];
		return $data;
	}

	public function testMemberDetailsAndClosestGroupsFromSchemaOnePointOne() {
		$this->assertSame( [], self::validate( self::withDetails() ) );
	}

	public static function provideBrokenDetails(): array {
		return [
			'details for a proposal of another group' => [
				static function ( stdClass $d ) {
					$d->groups[1]->member_details->{'WikithonResponse:Uji_01'} = (object)[ 'lang' => 'jv' ];
				},
				[ 'benangmerah-validation-member-details', [ 'g2' ] ],
			],
			'no details for a member' => [
				static function ( stdClass $d ) {
					unset( $d->groups[1]->member_details->{'WikithonResponse:Uji_05'} );
				},
				[ 'benangmerah-validation-member-details', [ 'g2' ] ],
			],
			'a closest group the result does not have' => [
				static function ( stdClass $d ) {
					$d->unique[0]->closest_group->id = 'g7';
				},
				[ 'benangmerah-validation-closest-unknown', [ 'WikithonResponse:Uji_08', 'g7' ] ],
			],
			'a record of moves that names the wrong place' => [
				static function ( stdClass $d ) {
					$d->curation = (object)[ 'moved' => (object)[
						'WikithonResponse:Uji_04' => 'g2', 'WikithonResponse:Uji_08' => 'g1',
					] ];
				},
				[ 'benangmerah-validation-moved', [ 'WikithonResponse:Uji_08', 'g1' ] ],
			],
			'a proposal marked as new that the result does not place' => [
				static function ( stdClass $d ) {
					$d->curation = (object)[ 'new' => [ 'WikithonResponse:Uji_08', 'WikithonResponse:Uji_99' ] ];
				},
				[ 'benangmerah-validation-new', [ 'WikithonResponse:Uji_99' ] ],
			],
			'a group that suggests its own proposal' => [
				static function ( stdClass $d ) {
					$d->groups[0]->curation->suggested = [ 'WikithonResponse:Uji_08', 'WikithonResponse:Uji_02' ];
				},
				[ 'benangmerah-validation-suggested', [ 'g1', 'WikithonResponse:Uji_02' ] ],
			],
			'a group that suggests a proposal the result does not place' => [
				static function ( stdClass $d ) {
					$d->groups[1]->curation->suggested = [ 'WikithonResponse:Uji_99' ];
				},
				[ 'benangmerah-validation-suggested', [ 'g2', 'WikithonResponse:Uji_99' ] ],
			],
			'a list of decisions that names a group of the result' => [
				static function ( stdClass $d ) {
					$d->curation = (object)[ 'uncarried' => [
						(object)[ 'group' => 'g9', 'note' => 'Lihat lagi', 'proposals' => [] ],
						(object)[ 'group' => 'g2', 'priority' => true, 'proposals' => [ 'WikithonResponse:Uji_04' ] ],
					] ];
				},
				[ 'benangmerah-validation-uncarried-group', [ 'g2' ] ],
			],
			'a list of decisions that names a proposal the result does not place' => [
				static function ( stdClass $d ) {
					$d->curation = (object)[ 'uncarried' => [ (object)[
						'group' => 'g9', 'status' => 'confirmed',
						'label' => (object)[ 'id' => 'Sampah' ],
						'proposals' => [ 'WikithonResponse:Uji_08', 'WikithonResponse:Uji_99' ],
					] ] ];
				},
				[ 'benangmerah-validation-uncarried-proposal', [ 'g9', 'WikithonResponse:Uji_99' ] ],
			],
			'a closest group on a quoted member' => [
				static function ( stdClass $d ) {
					$d->groups[0]->representatives[0]->closest_group = (object)[ 'id' => 'g2', 'similarity' => 0.2 ];
				},
				[ 'benangmerah-validation-closest-quoted', [ 'WikithonResponse:Uji_01', 'g1' ] ],
			],
		];
	}

	/**
	 * @dataProvider provideBrokenDetails
	 */
	public function testBrokenDetails( callable $break, array $expected ) {
		$data = self::withDetails();
		$break( $data );
		$this->assertSame( [ $expected ], self::validate( $data ) );
	}

	public function testDetailsTheSchemaRefuses() {
		$data = self::withDetails();
		$data->groups[1]->member_details->{'WikithonResponse:Uji_05'}->similarity = 1.5;
		$this->assertSame( 'benangmerah-validation-schema', self::validate( $data )[0][0] );
		$data = self::withDetails();
		unset( $data->groups[1]->member_details->{'WikithonResponse:Uji_05'}->lang );
		$this->assertSame( 'benangmerah-validation-schema', self::validate( $data )[0][0] );
		$data = self::withDetails();
		$data->unique[0]->closest_group->id = 'unique';
		$this->assertSame( 'benangmerah-validation-schema', self::validate( $data )[0][0] );
	}

	public static function provideNeighboursTheSchemaRefuses(): array {
		$pointer = static fn ( string $id, float $similarity ) => (object)[
			'response_id' => "WikithonResponse:$id", 'lang' => 'id', 'similarity' => $similarity,
		];
		return [
			'more than three' => [
				static function ( stdClass $d ) use ( $pointer ) {
					$d->neighbours->{'WikithonResponse:Uji_08'} = [
						$pointer( 'Uji_01', 0.5 ), $pointer( 'Uji_02', 0.4 ), $pointer( 'Uji_04', 0.3 ),
						$pointer( 'Uji_06', 0.29 ),
					];
				},
			],
			'a similarity above 1' => [
				static function ( stdClass $d ) {
					$d->neighbours->{'WikithonResponse:Uji_04'}[0]->similarity = 1.5;
				},
			],
			'no language' => [
				static function ( stdClass $d ) {
					unset( $d->neighbours->{'WikithonResponse:Uji_04'}[0]->lang );
				},
			],
			'the words next to the pointer' => [
				static function ( stdClass $d ) {
					$d->neighbours->{'WikithonResponse:Uji_04'}[0]->text = 'Aku pengin ruang BK sing kepenak';
				},
			],
			'one pointer instead of a list' => [
				static function ( stdClass $d ) use ( $pointer ) {
					$d->neighbours->{'WikithonResponse:Uji_08'} = $pointer( 'Uji_01', 0.5 );
				},
			],
		];
	}

	/**
	 * @dataProvider provideNeighboursTheSchemaRefuses
	 */
	public function testNeighboursTheSchemaRefuses( callable $break ) {
		$data = self::withNeighbours();
		$break( $data );
		$errors = self::validate( $data );
		$this->assertNotEmpty( $errors );
		$this->assertSame( 'benangmerah-validation-schema', $errors[0][0] );
		$this->assertStringContainsString( 'neighbours', $errors[0][1][0] );
	}

	public function testSchemaErrorsComeFirstAndStopTheRules() {
		$data = self::fixture();
		unset( $data->groups[0]->members );
		$data->groups[1]->colour = 'red';
		$errors = self::validate( $data );
		$this->assertNotEmpty( $errors );
		foreach ( $errors as [ $key, $params ] ) {
			$this->assertSame( 'benangmerah-validation-schema', $key );
			$this->assertCount( 2, $params );
		}
		$paths = implode( ' ', array_column( array_column( $errors, 1 ), 0 ) );
		$this->assertStringContainsString( 'groups[0]', $paths );
		$this->assertStringContainsString( 'groups[1]', $paths );
	}

	public function testSchemaErrorsAreCapped() {
		$data = self::fixture();
		foreach ( $data->groups as $group ) {
			$group->size = 'many';
			$group->keywords = 'none';
			$group->cohesion = 'high';
			$group->members = 'all';
		}
		$this->assertCount( ClustersValidator::MAX_SCHEMA_ERRORS, self::validate( $data ) );
	}

	public function testTheWordsAreOptional() {
		$this->assertSame( [], self::validate( ClustersDocument::withoutWords( self::fixture() ) ),
			'a result without the proposals\' words fits the schema and the rules' );
	}

	public function testWordsAreRefusedOnTheWiki() {
		$this->assertSame(
			[ [ 'benangmerah-validation-words', [ 4, '/groups/0/representatives/0' ] ] ],
			ClustersValidator::wordErrors( new ClustersDocument( self::fixture() ) )
		);
		$data = ClustersDocument::withoutWords( self::fixture() );
		$this->assertSame( [], ClustersValidator::wordErrors( new ClustersDocument( $data ) ) );

		$data->unique[0]->gloss = (object)[ 'lang' => 'id', 'text' => 'Kata', 'source' => 'dictionary' ];
		$this->assertSame( [], self::validate( $data ), 'the schema still allows a reading aid' );
		$this->assertSame(
			[ [ 'benangmerah-validation-words', [ 1, '/unique/0' ] ] ],
			ClustersValidator::wordErrors( new ClustersDocument( $data ) ),
			'but the wiki does not'
		);
	}

	/**
	 * The engine's result with a flag of each kind the wiki keeps apart:
	 * screening reasons with a note, and an excerpt it masked.
	 */
	private static function screened(): stdClass {
		$data = self::fixture();
		$data->schema_version = '1.1';
		$data->flags[] = (object)[
			'response_id' => 'WikithonResponse:Uji_08',
			'reasons' => [ 'too_short', 'personal_data', 'needs_care' ],
			'detail' => 'Has what looks like a phone number, masked in quotes.',
		];
		$data->summary->responses_flagged = 3;
		$data->unique[0]->masked = true;
		return $data;
	}

	public function testReadFirstInTheWikisCopy() {
		$data = ClustersDocument::withoutReasons( self::screened() );
		$this->assertSame( [ 'too_short', 'read_first' ], $data->flags[2]->reasons );
		$this->assertSame( [], self::validate( $data ), 'the schema and the rules take read_first' );
		$this->assertSame( [], ClustersValidator::reasonErrors( new ClustersDocument( $data ) ),
			'and the wiki keeps it' );
	}

	public static function provideBrokenReadFirst(): array {
		return [
			'with a screening reason' => [
				static function ( stdClass $d ) {
					$d->flags[2]->reasons = [ 'link', 'read_first' ];
				},
			],
			'with a note' => [
				static function ( stdClass $d ) {
					$d->flags[2]->detail = 'Has 1 link, masked in quotes.';
				},
			],
		];
	}

	/**
	 * @dataProvider provideBrokenReadFirst
	 */
	public function testBrokenReadFirst( callable $break ) {
		$data = ClustersDocument::withoutReasons( self::screened() );
		$break( $data );
		$this->assertSame(
			[ [ 'benangmerah-validation-read-first', [ 'WikithonResponse:Uji_08' ] ] ],
			self::validate( $data )
		);
	}

	public function testScreeningReasonsAreRefusedOnTheWiki() {
		$data = self::screened();
		$this->assertSame( [], self::validate( $data ), 'the engine writes them, and the schema allows them' );
		$this->assertSame(
			[ [ 'benangmerah-validation-reasons', [ 3, '/unique/0/masked' ] ] ],
			ClustersValidator::reasonErrors( new ClustersDocument( $data ) ),
			'but the wiki does not keep them: the mask, the reasons and the note'
		);
		unset( $data->unique[0]->masked );
		unset( $data->flags[2]->detail );
		foreach ( [ 'unscreened_script', 'too_long' ] as $reason ) {
			$data->flags[2]->reasons = [ $reason ];
			$this->assertSame(
				[ [ 'benangmerah-validation-reasons', [ 1, '/flags/2/reasons' ] ] ],
				ClustersValidator::reasonErrors( new ClustersDocument( $data ) ),
				"$reason on its own too"
			);
		}
		$data->flags[2]->reasons = [ 'unreadable_script' ];
		$data->flags[2]->detail = 'Written in a script the model cannot read, so it is listed on its own.';
		$this->assertSame( [], ClustersValidator::reasonErrors( new ClustersDocument( $data ) ),
			'other reasons and their notes stay' );
	}

	public function testDictionaryGlossesAreRefusedOnTheWiki() {
		$data = ClustersDocument::withoutWords( self::fixture() );
		$data->glosses = (object)[
			'WikithonResponse:Uji_02' => (object)[
				'lang' => 'id', 'text' => 'kepenak: nyaman', 'source' => 'dictionary',
			],
		];
		$this->assertSame( [], self::validate( $data ), 'the engine writes them, and the schema allows them' );
		$this->assertSame(
			[ [ 'benangmerah-validation-words', [ 1, '/glosses' ] ] ],
			ClustersValidator::wordErrors( new ClustersDocument( $data ) ),
			'but the wiki does not keep them'
		);
		$data->glosses->{'WikithonResponse:Uji_02'}->source = 'author';
		$this->assertNotEmpty( self::validate( $data ), 'they come from the dictionary only' );
	}

	public function testVersionsThisWikiReads() {
		$validator = new ClustersValidator(
			new SchemaValidator( dirname( __DIR__, 4 ) . '/schema/clusters.schema.json' )
		);
		$this->assertSame( [ '1.0', '1.1' ], $validator->getVersions() );
		$data = self::fixture();
		foreach ( [ '1.0', '1.1' ] as $version ) {
			$data->schema_version = $version;
			$this->assertSame( [], self::validate( $data ), "a result in version $version is read" );
		}
	}

	public static function provideOtherVersions(): array {
		return [ 'a newer one' => [ '2.0' ], 'a newer minor one' => [ '1.2' ], 'an older one' => [ '0.9' ] ];
	}

	/**
	 * @dataProvider provideOtherVersions
	 */
	public function testOtherVersionsAreNamed( string $version ) {
		$data = self::fixture();
		$data->schema_version = $version;
		$data->groups[0]->members = 'all of them';
		$this->assertSame(
			[ [ 'benangmerah-validation-version', [ $version, '1.0, 1.1' ] ] ],
			self::validate( $data ),
			'the version is the one problem named: the rest may follow another format'
		);
	}

	public function testAMissingVersionIsASchemaProblem() {
		$data = self::fixture();
		unset( $data->schema_version );
		$errors = self::validate( $data );
		$this->assertSame( 'benangmerah-validation-schema', $errors[0][0] );
	}

	public function testFingerprintFollowsTheSchema() {
		$path = dirname( __DIR__, 4 ) . '/schema/clusters.schema.json';
		$copy = tempnam( sys_get_temp_dir(), 'benangmerah-schema-' );
		try {
			copy( $path, $copy );
			$original = new ClustersValidator( new SchemaValidator( $path ) );
			$same = new ClustersValidator( new SchemaValidator( $copy ) );
			$this->assertSame( $original->getFingerprint(), $same->getFingerprint() );
			file_put_contents( $copy, str_replace( '"1.1"', '"1.1", "1.2"', file_get_contents( $path ) ) );
			$changed = new ClustersValidator( new SchemaValidator( $copy ) );
			$this->assertNotSame( $original->getFingerprint(), $changed->getFingerprint() );
			$this->assertSame( [ '1.0', '1.1', '1.2' ], $changed->getVersions() );
		} finally {
			unlink( $copy );
		}
	}

	public function testNotAnObject() {
		$errors = self::validate( [ 1, 2 ] );
		$this->assertNotEmpty( $errors );
		$this->assertSame( 'benangmerah-validation-schema', $errors[0][0] );
	}
}
