<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Clusters;

use MediaWiki\Extension\BenangMerah\Clusters\Carried;
use MediaWiki\Extension\BenangMerah\Clusters\Carry;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersValidator;
use MediaWiki\Extension\BenangMerah\Clusters\Curation;
use MediaWiki\Extension\BenangMerah\Clusters\SchemaValidator;
use PHPUnit\Framework\TestCase;
use stdClass;

/**
 * Each rule of mediawiki/README.md, "When the engine runs again". Proposals are
 * letters here: A stands for WikithonResponse:Uji_A.
 *
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\Carry
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\Carried
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument
 */
class CarryTest extends TestCase {

	private const P = 'WikithonResponse:Uji_';

	/**
	 * A result without words, as the wiki keeps it.
	 *
	 * @param array<string,array> $groups By id: the members as letters, then
	 *  the group's curation, then a curator's label in Indonesian
	 * @param string $unique The unique voices as letters
	 * @param array $curation The curation of the result as a whole
	 * @return stdClass
	 */
	private static function result( array $groups, string $unique, array $curation = [] ): stdClass {
		$data = (object)[
			'schema_version' => '1.1',
			'generated_at' => '2026-12-01T00:00:00Z',
			'generator' => (object)[
				'name' => 'benang-merah',
				'version' => '0.1.0',
				'embedding' => 'hash',
				'settings' => (object)[ 'threshold' => (object)[ 'mode' => 'auto', 'value' => 0.28 ] ],
			],
			'wikithon' => (object)[
				'id' => 'Wikithon:Uji_Kurasi',
				'question' => (object)[ 'id' => 'Pertanyaan sintetis untuk tes unit.' ],
				'source' => 'synthetic',
			],
			'summary' => null,
			'groups' => [],
			'unique' => [],
			'flags' => [],
		];
		$grouped = 0;
		foreach ( $groups as $id => $spec ) {
			$members = self::ids( $spec[0] );
			$details = new stdClass();
			foreach ( $members as $member ) {
				$details->$member = (object)[ 'lang' => 'id', 'similarity' => 0.5 ];
			}
			$data->groups[] = (object)[
				'id' => $id,
				'label' => (object)[
					'text' => isset( $spec[2] ) ? (object)[ 'id' => $spec[2] ] : new stdClass(),
					'source' => isset( $spec[2] ) ? 'curator' : 'auto',
				],
				'keywords' => [],
				'size' => count( $members ),
				'languages' => (object)[ 'id' => count( $members ) ],
				'cohesion' => 0.5,
				'representatives' => [ (object)[ 'response_id' => $members[0], 'lang' => 'id' ] ],
				'members' => $members,
				'member_details' => $details,
				'curation' => (object)( ( $spec[1] ?? [] ) + [ 'status' => 'auto' ] ),
			];
			$grouped += count( $members );
		}
		foreach ( self::ids( $unique ) as $member ) {
			$data->unique[] = (object)[ 'response_id' => $member, 'lang' => 'id' ];
		}
		$total = $grouped + count( $data->unique );
		$data->summary = (object)[
			'responses_total' => $total,
			'responses_grouped' => $grouped,
			'responses_unique' => count( $data->unique ),
			'responses_flagged' => 0,
			'languages' => (object)[ 'id' => $total ],
		];
		if ( $curation ) {
			$data->curation = json_decode( json_encode( $curation ) );
		}
		return $data;
	}

	/**
	 * @param string $letters
	 * @return string[] Response ids
	 */
	private static function ids( string $letters ): array {
		$split = $letters === '' ? [] : str_split( $letters );
		return array_map( static fn ( string $letter ) => self::P . $letter, $split );
	}

	private static function letters( array $responseIds ): string {
		return implode( '', array_map( static fn ( string $id ) => substr( $id, strlen( self::P ) ), $responseIds ) );
	}

	/**
	 * @param Carried $carried
	 * @return array<string,string> The members of each group as letters, by id, in order
	 */
	private static function groups( Carried $carried ): array {
		$out = [];
		foreach ( $carried->data->groups as $group ) {
			$out[$group->id] = self::letters( $group->members );
		}
		return $out;
	}

	private static function group( Carried $carried, string $id ): stdClass {
		return ( new ClustersDocument( $carried->data ) )->getGroup( $id );
	}

	/**
	 * Give a group of a result the words the engine takes from its proposals: its
	 * keywords, their languages and, unless a curator named the group, its label.
	 */
	private static function setWords( stdClass $data, string $id, string ...$keywords ): void {
		$group = ( new ClustersDocument( $data ) )->getGroup( $id );
		$group->keywords = $keywords;
		$group->keyword_langs = array_fill( 0, count( $keywords ), 'id' );
		if ( !ClustersDocument::isCuratorLabel( $group ) ) {
			$group->label->text = (object)[ 'id' => implode( ', ', $keywords ) ];
		}
	}

	private static function unique( Carried $carried ): string {
		return self::letters( array_column( $carried->data->unique, 'response_id' ) );
	}

	private static function assertValid( Carried $carried ): void {
		$validator = new ClustersValidator(
			new SchemaValidator( dirname( __DIR__, 4 ) . '/schema/clusters.schema.json' )
		);
		self::assertSame( [], $validator->validate( $carried->data ), 'the carried result is valid' );
	}

	/**
	 * Carrying the result over again, from the same new result, changes
	 * nothing but the marks of new proposals.
	 */
	private static function assertSameAgain( Carried $carried, stdClass $next ): void {
		$again = Carry::carry( $carried->data, $next );
		$expected = json_decode( json_encode( $carried->data ) );
		if ( isset( $expected->curation ) ) {
			unset( $expected->curation->new );
			if ( !get_object_vars( $expected->curation ) ) {
				unset( $expected->curation );
			}
		}
		self::assertEquals( $expected, $again->data, 'a second import changes nothing' );
	}

	/** The result curators worked on in the README's example. */
	private static function worked(): stdClass {
		return self::result( [
			'g1' => [ 'ABCK', [ 'status' => 'confirmed' ] ],
			'g2' => [ 'DEF', [ 'note' => 'Lihat juga usulan soal sumur.' ], 'Air bersih' ],
			'g3' => [ 'GH' ],
			'g4' => [ 'IJ', [ 'status' => 'rejected' ] ],
			'g5' => [ 'OPQR', [ 'priority' => true ] ],
		], 'L', [ 'moved' => [ self::P . 'K' => 'g1' ] ] );
	}

	/** The engine's new result in the README's example: B withdrawn, M and N new. */
	private static function next(): stdClass {
		return self::result( [
			'g1' => [ 'ACM' ],
			'g2' => [ 'DE' ],
			'g3' => [ 'FGH' ],
			'g4' => [ 'IJL' ],
			'g5' => [ 'OP' ],
			'g6' => [ 'QR' ],
		], 'KN' );
	}

	public function testTheReadmeExample() {
		$carried = Carry::carry( self::worked(), self::next() );
		$this->assertSame(
			[ 'g1' => 'ACK', 'g2' => 'DE', 'g3' => 'FGH', 'g4' => 'IJ', 'g6' => 'OP', 'g7' => 'QR' ],
			self::groups( $carried )
		);
		$this->assertSame( 'NML', self::unique( $carried ) );

		$g1 = self::group( $carried, 'g1' );
		$this->assertSame( 'confirmed', ClustersDocument::getStatus( $g1 ) );
		$this->assertSame( self::ids( 'M' ), ClustersDocument::getSuggested( $g1 ) );
		$this->assertFalse( isset( $g1->cohesion ), 'B left, so g1 is no longer the group the engine measured' );
		$g2 = self::group( $carried, 'g2' );
		$this->assertSame( [ 'id' => 'Air bersih' ], ClustersDocument::getLabels( $g2 ) );
		$this->assertTrue( ClustersDocument::isCuratorLabel( $g2 ) );
		$this->assertSame( 'Lihat juga usulan soal sumur.', ClustersDocument::getNote( $g2 ) );
		$this->assertSame( 'rejected', ClustersDocument::getStatus( self::group( $carried, 'g4' ) ) );
		$this->assertSame( [], ClustersDocument::getSuggested( self::group( $carried, 'g4' ) ),
			'a rejected group gets no suggestions' );
		$this->assertFalse( ClustersDocument::isPriority( self::group( $carried, 'g6' ) ) );

		$doc = new ClustersDocument( $carried->data );
		$this->assertSame( [ self::P . 'K' => 'g1' ], $doc->getMoved() );
		$this->assertEqualsCanonicalizing( self::ids( 'MN' ), $doc->getNew() );
		$this->assertEquals( [ (object)[ 'group' => 'g5', 'priority' => true, 'proposals' => self::ids( 'OPQR' ) ] ],
			$doc->getUncarried() );

		$this->assertSame( [ 'g1', 'g4' ], $carried->kept );
		$this->assertSame( 1, $carried->moves );
		$this->assertSame( [ 'g2' ], $carried->carried );
		$this->assertSame( [ 'g5' ], $carried->listed );
		$this->assertSame( 1, $carried->suggestions );
		$this->assertSame( 2, $carried->new );
		$this->assertSame( 1, $carried->withdrawn );
		$this->assertSame( 14, $carried->data->summary->responses_grouped );
		$this->assertSame( 3, $carried->data->summary->responses_unique );
		self::assertValid( $carried );
	}

	public function testMovedProposalsStayWhereCuratorsPutThem() {
		$worked = self::result( [ 'g1' => [ 'ABC' ], 'g2' => [ 'DE' ] ], 'F', [ 'moved' => [
			self::P . 'C' => 'g1', self::P . 'F' => 'unique',
		] ] );
		// The engine now puts C with D and E, and F with A and B.
		$carried = Carry::carry( $worked, self::result( [ 'g1' => [ 'ABF' ], 'g2' => [ 'CDE' ] ], '' ) );
		$this->assertSame( [ 'g1' => 'ABC', 'g2' => 'DE' ], self::groups( $carried ),
			'a group a curator moved a proposal into keeps its proposals' );
		$this->assertSame( 'F', self::unique( $carried ) );
		$this->assertSame( [ self::P . 'C' => 'g1', self::P . 'F' => 'unique' ],
			( new ClustersDocument( $carried->data ) )->getMoved() );
		$this->assertSame( [ 'g1' ], $carried->kept );
		$this->assertSame( 2, $carried->moves );
		$this->assertSame( self::ids( 'DE' ), ClustersDocument::getSuggested( self::group( $carried, 'g1' ) ),
			'the engine put D and E with C, and F stays where a curator put it, so it is no suggestion' );
		self::assertValid( $carried );
	}

	public function testMergedGroupsKeepTheirProposalsAndGetSuggestions() {
		$worked = self::result( [
			'g1' => [ 'ABC', [ 'status' => 'confirmed' ] ],
			'g2' => [ 'DE', [ 'status' => 'merged', 'merged_into' => 'g1' ] ],
			'g3' => [ 'FG' ],
		], 'H' );
		// The engine now puts H with D and E, which are merged into g1, and F with A.
		$carried = Carry::carry( $worked, self::result( [
			'g1' => [ 'ABG' ], 'g2' => [ 'DEH' ], 'g3' => [ 'CF' ],
		], '' ) );
		$this->assertSame( [ 'g1' => 'ABC', 'g2' => 'DE' ], array_slice( self::groups( $carried ), 0, 2 ) );
		$this->assertSame( 'g1', self::group( $carried, 'g2' )->curation->merged_into );
		$this->assertSame( self::ids( 'GHF' ), ClustersDocument::getSuggested( self::group( $carried, 'g1' ) ),
			'suggestions go to the group a group is merged into' );
		$this->assertSame( [], ClustersDocument::getSuggested( self::group( $carried, 'g2' ) ) );
		$this->assertSame( 'GHF', self::unique( $carried ),
			'what is left of the engine groups once kept proposals stay is no group' );
		$this->assertSame( 3, $carried->suggestions );
		self::assertValid( $carried );
	}

	public function testTurnedDownProposalsAreNotSuggestedAgain() {
		$worked = self::result( [
			'g1' => [ 'ABC', [ 'status' => 'confirmed', 'declined' => self::ids( 'DX' ) ] ],
			'g2' => [ 'FG', [ 'status' => 'merged', 'merged_into' => 'g1', 'declined' => self::ids( 'E' ) ] ],
		], 'DEHX' );
		// The engine now puts D, E and H with the proposals of g1; X is withdrawn.
		$next = self::result( [ 'g1' => [ 'ABCDEH' ], 'g2' => [ 'FG' ] ], '' );
		$carried = Carry::carry( $worked, $next );
		$this->assertSame( [ 'g1' => 'ABC', 'g2' => 'FG', 'g3' => 'DEH' ], self::groups( $carried ) );
		$this->assertSame( self::ids( 'H' ), ClustersDocument::getSuggested( self::group( $carried, 'g1' ) ),
			'neither what curators turned down for g1, nor for the group merged into it, is suggested' );
		$this->assertSame( 1, $carried->suggestions );
		$this->assertSame( self::ids( 'D' ), ClustersDocument::getDeclined( self::group( $carried, 'g1' ) ),
			'the record keeps what the result still places' );
		$this->assertSame( self::ids( 'E' ), ClustersDocument::getDeclined( self::group( $carried, 'g2' ) ) );
		self::assertValid( $carried );
		self::assertSameAgain( $carried, $next );

		// A turned down proposal that the import puts in the kept group leaves the record:
		// E is withdrawn, so D, left alone in g2, joins g1 as g2 is removed.
		$back = Carry::carry( self::result( [
			'g1' => [ 'ABC', [ 'status' => 'confirmed', 'declined' => self::ids( 'D' ) ] ],
			'g2' => [ 'DE', [ 'status' => 'merged', 'merged_into' => 'g1' ] ],
		], 'H' ), self::result( [ 'g1' => [ 'ABCH' ] ], 'D' ) );
		$this->assertSame( 'ABCD', self::groups( $back )['g1'] );
		$this->assertSame( [], ClustersDocument::getDeclined( self::group( $back, 'g1' ) ) );
		self::assertValid( $back );
	}

	public function testWhatWasTurnedDownFollowsAGroupThatIsKeptNoLonger() {
		// g1 was kept only because g2 was merged into it, until a curator undid the merge.
		$worked = Curation::apply( self::result( [
			'g1' => [ 'AB', [ 'declined' => self::ids( 'C' ) ] ],
			'g2' => [ 'DE', [ 'status' => 'merged', 'merged_into' => 'g1' ] ],
		], 'C' ), 'unmerge', 'g2' )->data;
		$next = self::result( [ 'g1' => [ 'DE' ], 'g2' => [ 'AB' ] ], 'C' );
		$carried = Carry::carry( $worked, $next );
		$this->assertSame( [], $carried->kept );
		$this->assertSame( [ 'g1' => 'AB', 'g2' => 'DE' ], self::groups( $carried ) );
		$this->assertSame( self::ids( 'C' ), ClustersDocument::getDeclined( self::group( $carried, 'g1' ) ) );
		self::assertValid( $carried );
		self::assertSameAgain( $carried, $next );

		// So once a curator confirms g1 and the engine puts C with its proposals, nobody is asked again.
		$confirmed = Curation::apply( $carried->data, 'confirm', 'g1' )->data;
		$later = Carry::carry( $confirmed, self::result( [ 'g1' => [ 'ABC' ], 'g2' => [ 'DE' ] ], '' ) );
		$this->assertSame( [], ClustersDocument::getSuggested( self::group( $later, 'g1' ) ) );
		self::assertValid( $later );
	}

	public function testWhatWasTurnedDownForARemovedGroupStaysTurnedDownForTheGroupItWasMergedInto() {
		$worked = self::result( [
			'g1' => [ 'AB', [ 'status' => 'confirmed' ] ],
			'g2' => [ 'CD', [ 'status' => 'merged', 'merged_into' => 'g1', 'declined' => self::ids( 'E' ) ] ],
		], 'E' );
		// D is withdrawn, so g2 is removed and C joins g1. The engine still puts E with C.
		$next = self::result( [ 'g1' => [ 'AB' ], 'g2' => [ 'CE' ] ], '' );
		$carried = Carry::carry( $worked, $next );
		$this->assertSame( [ 'g1' => 'ABC' ], self::groups( $carried ) );
		$this->assertSame( [], ClustersDocument::getSuggested( self::group( $carried, 'g1' ) ) );
		$this->assertSame( self::ids( 'E' ), ClustersDocument::getDeclined( self::group( $carried, 'g1' ) ) );
		self::assertValid( $carried );
		self::assertSameAgain( $carried, $next );
	}

	public function testRejectedGroupsStayRejected() {
		$worked = self::result( [ 'g1' => [ 'ABC', [ 'status' => 'rejected' ] ] ], 'D' );
		$carried = Carry::carry( $worked, self::result( [ 'g1' => [ 'ABCD' ] ], '' ) );
		$this->assertSame( [ 'g1' => 'ABC' ], self::groups( $carried ) );
		$this->assertSame( 'rejected', ClustersDocument::getStatus( self::group( $carried, 'g1' ) ) );
		$this->assertSame( [], ClustersDocument::getSuggested( self::group( $carried, 'g1' ) ) );
		$this->assertSame( 'D', self::unique( $carried ) );
		self::assertValid( $carried );
	}

	public function testDecisionsFollowTheGroupThatHoldsMoreThanHalf() {
		$worked = self::result( [
			'g1' => [ 'ABC', [ 'priority' => true, 'note' => 'Catatan' ], 'Sampah' ],
			'g2' => [ 'DE' ],
		], 'F' );
		$carried = Carry::carry( $worked, self::result( [ 'g1' => [ 'DEF' ], 'g2' => [ 'AB' ] ], 'C' ) );
		$this->assertSame( [ 'g1' => 'AB', 'g2' => 'DEF' ], self::groups( $carried ),
			'the engine\'s g2 holds two of the three proposals of g1, so it takes the id, and g2 its own' );
		$g1 = self::group( $carried, 'g1' );
		$this->assertTrue( ClustersDocument::isPriority( $g1 ) );
		$this->assertSame( 'Catatan', ClustersDocument::getNote( $g1 ) );
		$this->assertSame( [ 'id' => 'Sampah' ], ClustersDocument::getLabels( $g1 ) );
		$this->assertSame( [ 'g1' ], $carried->carried );
		$this->assertSame( [], $carried->kept );
		$this->assertSame( 0.5, self::group( $carried, 'g2' )->cohesion,
			'a group of the new result that keeps all its proposals keeps what the engine measured' );
		self::assertValid( $carried );
	}

	public function testDecisionsWithoutAClearGroupGoOnTheList() {
		$worked = self::result( [
			'g1' => [ 'ABCD', [ 'note' => 'Dua ide' ] ],
			'g2' => [ 'EF', [], 'Jalan' ],
			'g3' => [ 'GH', [ 'priority' => true ] ],
			'g4' => [ 'IJ' ],
		], '' );
		// g1 splits in halves; the engine puts g2 and g3 together, with g4.
		$carried = Carry::carry( $worked, self::result( [
			'g1' => [ 'AB' ], 'g2' => [ 'CD' ], 'g3' => [ 'EFGHIJ' ],
		], '' ) );
		$this->assertSame( [ 'g4' => 'EFGHIJ', 'g5' => 'AB', 'g6' => 'CD' ], self::groups( $carried ),
			'the group that holds g2, g3 and g4 takes the id of the one without decisions; the others get new ids' );
		$listed = ( new ClustersDocument( $carried->data ) )->getUncarried();
		$this->assertEquals( [
			(object)[ 'group' => 'g1', 'note' => 'Dua ide', 'proposals' => self::ids( 'ABCD' ) ],
			(object)[ 'group' => 'g2', 'label' => (object)[ 'id' => 'Jalan' ], 'proposals' => self::ids( 'EF' ) ],
			(object)[ 'group' => 'g3', 'priority' => true, 'proposals' => self::ids( 'GH' ) ],
		], $listed );
		$this->assertSame( [ 'g1', 'g2', 'g3' ], $carried->listed );
		$this->assertFalse( ClustersDocument::isPriority( self::group( $carried, 'g4' ) ), 'nothing is guessed' );
		self::assertValid( $carried );
	}

	public function testNewProposalsAreMarkedUntilTheNextImport() {
		$worked = self::result( [ 'g1' => [ 'AB', [ 'status' => 'confirmed' ] ] ], 'C' );
		$first = Carry::carry( $worked, self::result( [ 'g1' => [ 'AB' ], 'g2' => [ 'CD' ] ], 'E' ) );
		$this->assertSame( self::ids( 'DE' ), ( new ClustersDocument( $first->data ) )->getNew() );
		$this->assertSame( 2, $first->new );
		$second = Carry::carry( $first->data, self::result( [ 'g1' => [ 'AB' ], 'g2' => [ 'CD' ] ], 'EF' ) );
		$this->assertSame( self::ids( 'F' ), ( new ClustersDocument( $second->data ) )->getNew() );
		self::assertValid( $second );
	}

	public function testWithdrawnProposalsLeaveEveryGroup() {
		$worked = self::result( [
			'g1' => [ 'ABC', [ 'status' => 'confirmed', 'note' => 'Bagus' ] ],
			'g2' => [ 'DE', [ 'status' => 'rejected' ] ],
			'g3' => [ 'FG', [ 'status' => 'merged', 'merged_into' => 'g4' ] ],
			'g4' => [ 'HI', [ 'status' => 'confirmed' ] ],
		], 'J', [ 'moved' => [ self::P . 'J' => 'unique' ] ] );
		// B, C, D, F, H and J are gone: consent withdrawn, pages deleted, text emptied.
		$carried = Carry::carry( $worked, self::result( [ 'g1' => [ 'AG' ] ], 'EI' ) );
		$this->assertSame( [ 'g4' => 'IG' ], self::groups( $carried ),
			'the last proposal of g3 joins the group it was merged into' );
		$this->assertSame( 'confirmed', ClustersDocument::getStatus( self::group( $carried, 'g4' ) ) );
		$this->assertSame( 'EA', self::unique( $carried ),
			'the last proposals of g1 and g2 go where the engine puts them, which is no group once G stays' );
		$this->assertSame( self::ids( 'A' ), ClustersDocument::getSuggested( self::group( $carried, 'g4' ) ) );
		$doc = new ClustersDocument( $carried->data );
		$this->assertSame( [ self::P . 'G' => 'g4' ], $doc->getMoved(), 'and stays there at the next import' );
		$this->assertEquals( [
			(object)[ 'group' => 'g1', 'status' => 'confirmed', 'note' => 'Bagus', 'proposals' => self::ids( 'A' ) ],
			(object)[ 'group' => 'g2', 'status' => 'rejected', 'proposals' => self::ids( 'E' ) ],
		], $doc->getUncarried() );
		$this->assertSame( [ 'g3', 'g1', 'g2' ], $carried->removed );
		$this->assertSame( 6, $carried->withdrawn );
		self::assertValid( $carried );
	}

	public function testAWithdrawnProposalTakesTheWordsOfItsKeptGroupAlong() {
		$worked = self::result( [
			'g1' => [ 'ABCD', [ 'status' => 'confirmed' ] ],
			'g2' => [ 'EFGH', [ 'status' => 'confirmed' ], 'Air bersih' ],
			'g3' => [ 'IJKL', [ 'status' => 'confirmed' ] ],
			'g4' => [ 'MNO', [ 'status' => 'confirmed' ] ],
		], 'P' );
		foreach ( [ 'g1', 'g2', 'g3', 'g4' ] as $id ) {
			self::setWords( $worked, $id, "lama $id" );
		}
		// B, F and J are gone. The engine now puts P with what is left of g3.
		$next = self::result( [
			'g1' => [ 'ACD' ], 'g2' => [ 'EGH' ], 'g3' => [ 'IKLP' ], 'g4' => [ 'MNO' ],
		], '' );
		foreach ( [ 'g1', 'g2', 'g3', 'g4' ] as $id ) {
			self::setWords( $next, $id, "baru $id" );
		}
		$carried = Carry::carry( $worked, $next );
		$this->assertSame( [ 'g1' => 'ACD', 'g2' => 'EGH', 'g3' => 'IKL', 'g4' => 'MNO' ], self::groups( $carried ) );

		$g1 = self::group( $carried, 'g1' );
		$this->assertSame( [ [ 'baru g1', 'id' ] ], ClustersDocument::getKeywordLanguages( $g1 ),
			'the engine drew the same group without B, so its words are not B\'s' );
		$this->assertSame( [ 'id' => 'baru g1' ], ClustersDocument::getLabels( $g1 ) );
		$this->assertFalse( ClustersDocument::isCuratorLabel( $g1 ) );
		$g2 = self::group( $carried, 'g2' );
		$this->assertSame( [ [ 'baru g2', 'id' ] ], ClustersDocument::getKeywordLanguages( $g2 ) );
		$this->assertSame( [ 'id' => 'Air bersih' ], ClustersDocument::getLabels( $g2 ),
			'a curator chose these words' );
		$g3 = self::group( $carried, 'g3' );
		$this->assertSame( [], ClustersDocument::getKeywordLanguages( $g3 ),
			'the engine drew no group of just I, K and L, so nothing says which words are not J\'s' );
		$this->assertSame( [], ClustersDocument::getLabels( $g3 ) );
		$g4 = self::group( $carried, 'g4' );
		$this->assertSame( [ [ 'lama g4', 'id' ] ], ClustersDocument::getKeywordLanguages( $g4 ),
			'a kept group that lost no proposal keeps its words' );
		$this->assertSame( [ 'id' => 'lama g4' ], ClustersDocument::getLabels( $g4 ) );
		self::assertValid( $carried );
		self::assertSameAgain( $carried, $next );
	}

	public function testAGroupThatTakesInTheLastOfAnotherTakesTheWordsOfTheSameNewGroup() {
		$worked = self::result( [
			'g1' => [ 'ABC', [ 'status' => 'confirmed' ] ],
			'g2' => [ 'DE', [ 'status' => 'merged', 'merged_into' => 'g1' ] ],
		], '' );
		self::setWords( $worked, 'g1', 'lama' );
		// C and E are withdrawn, so D joins A and B, which the engine now groups with it too.
		$next = self::result( [ 'g1' => [ 'ABD' ] ], '' );
		self::setWords( $next, 'g1', 'baru' );
		$carried = Carry::carry( $worked, $next );
		$this->assertSame( [ 'g1' => 'ABD' ], self::groups( $carried ) );
		$g1 = self::group( $carried, 'g1' );
		$this->assertSame( [ [ 'baru', 'id' ] ], ClustersDocument::getKeywordLanguages( $g1 ) );
		$this->assertSame( [ 'id' => 'baru' ], ClustersDocument::getLabels( $g1 ) );
		self::assertValid( $carried );
		self::assertSameAgain( $carried, $next );
	}

	public function testKeptProposalsCountInTheLanguageTheirAuthorsCorrected() {
		$worked = self::result( [ 'g1' => [ 'ABC', [ 'status' => 'confirmed' ] ] ], 'D', [
			'moved' => [ self::P . 'D' => 'unique' ],
		] );
		// A and D are in Javanese: their authors had chosen Indonesian by mistake.
		$next = self::result( [ 'g1' => [ 'BACD' ] ], '' );
		foreach ( self::ids( 'AD' ) as $member ) {
			$next->groups[0]->member_details->$member->lang = 'jv';
		}
		$next->groups[0]->languages = $next->summary->languages = (object)[ 'id' => 2, 'jv' => 2 ];
		$carried = Carry::carry( $worked, $next );
		$g1 = self::group( $carried, 'g1' );
		$this->assertEquals( (object)[ 'id' => 2, 'jv' => 1 ], $g1->languages );
		$this->assertSame( 'jv', $g1->member_details->{self::P . 'A'}->lang );
		$this->assertSame( 'jv', $g1->representatives[0]->lang );
		$this->assertSame( 0.5, $g1->cohesion, 'its proposals are the same' );
		$this->assertSame( 'D', self::unique( $carried ) );
		$this->assertSame( 'jv', $carried->data->unique[0]->lang );
		self::assertValid( $carried );
		self::assertSameAgain( $carried, $next );
	}

	public function testTheNeutralMarkerHoldsBackAQuoteAsTheReasonsDid() {
		$worked = self::result( [ 'g1' => [ 'ABC', [ 'status' => 'confirmed' ] ], 'g2' => [ 'DE' ] ], 'F' );
		// A is withdrawn, so g1 needs another proposal to quote, and the engine
		// flagged both that are left. The import gives read_first in place of
		// what its screening found in B, before the curators' work is carried over.
		$next = self::result( [ 'g1' => [ 'BC' ], 'g2' => [ 'DE' ] ], 'F' );
		$next->flags = [
			(object)[
				'response_id' => self::P . 'B',
				'reasons' => [ 'personal_data' ],
				'detail' => 'Has what looks like a phone number, masked in quotes.',
			],
			(object)[ 'response_id' => self::P . 'C', 'reasons' => [ 'too_short' ] ],
		];
		$next->summary->responses_flagged = 2;
		$next = ClustersDocument::withoutReasons( $next );
		$carried = Carry::carry( $worked, $next );
		$this->assertSame( [ 'g1' => 'BC', 'g2' => 'DE' ], self::groups( $carried ) );
		$this->assertSame( self::ids( 'C' ),
			array_column( self::group( $carried, 'g1' )->representatives, 'response_id' ),
			'the proposal a person has to read first is not quoted' );
		$this->assertEquals( (object)[ 'response_id' => self::P . 'B', 'reasons' => [ 'read_first' ] ],
			$carried->data->flags[0] );
		self::assertValid( $carried );
		self::assertSameAgain( $carried, $next );
	}

	public function testGroupsMergedIntoARemovedGroupAreLetGo() {
		$worked = self::result( [
			'g1' => [ 'AB', [ 'status' => 'confirmed' ] ],
			'g2' => [ 'CD', [ 'status' => 'merged', 'merged_into' => 'g1', 'note' => 'Catatan' ] ],
		], '' );
		$next = self::result( [ 'g1' => [ 'ACDE' ] ], '' );
		$carried = Carry::carry( $worked, $next );
		// g1 kept one proposal, so it went; g2 has no reason left to be kept,
		// and its note follows its proposals.
		$this->assertSame( [ 'g2' => 'ACDE' ], self::groups( $carried ) );
		$this->assertSame( 'auto', ClustersDocument::getStatus( self::group( $carried, 'g2' ) ) );
		$this->assertSame( 'Catatan', ClustersDocument::getNote( self::group( $carried, 'g2' ) ) );
		$this->assertSame( [], $carried->kept );
		$this->assertSame( [ 'g1' ], $carried->removed );
		$this->assertSame( [ 'g2' ], $carried->carried );
		self::assertValid( $carried );
		self::assertSameAgain( $carried, $next );
	}

	public function testTheLastProposalOfAMergedGroupStaysInTheGroupItWasMergedInto() {
		$worked = self::result( [
			'g1' => [ 'AB' ],
			'g2' => [ 'CD', [ 'status' => 'merged', 'merged_into' => 'g1' ] ],
		], 'E' );
		$next = self::result( [ 'g1' => [ 'ABE' ] ], 'D' );
		$carried = Carry::carry( $worked, $next );
		$this->assertSame( [ 'g1' => 'ABD' ], self::groups( $carried ) );
		$this->assertSame( self::ids( 'E' ), self::group( $carried, 'g1' )->curation->suggested );
		$this->assertSame( [ self::P . 'D' => 'g1' ], ( new ClustersDocument( $carried->data ) )->getMoved() );
		$this->assertSame( [ 'g2' ], $carried->removed );
		self::assertValid( $carried );
		self::assertSameAgain( $carried, $next );
	}

	public function testAGroupKeptForAMoveIsLetGoWhenTheMovedProposalIsGone() {
		$worked = self::result( [ 'g1' => [ 'ABK' ], 'g2' => [ 'CD' ] ], 'E', [
			'moved' => [ self::ids( 'K' )[0] => 'g1' ],
		] );
		$next = self::result( [ 'g1' => [ 'ABE' ], 'g2' => [ 'CD' ] ], '' );
		$carried = Carry::carry( $worked, $next );
		$this->assertSame( [ 'g1' => 'ABE', 'g2' => 'CD' ], self::groups( $carried ) );
		$this->assertSame( [], $carried->kept );
		$this->assertSame( 0, $carried->moves );
		$this->assertSame( 1, $carried->withdrawn );
		self::assertValid( $carried );
		self::assertSameAgain( $carried, $next );
	}

	public function testAGroupLeftWithoutTheGroupsMergedIntoItIsLetGo() {
		$worked = self::result( [
			'g1' => [ 'AB', [ 'priority' => true ] ],
			'g2' => [ 'CD', [ 'status' => 'merged', 'merged_into' => 'g1' ] ],
		], '' );
		$next = self::result( [ 'g1' => [ 'ABE' ] ], '' );
		$carried = Carry::carry( $worked, $next );
		$this->assertSame( [ 'g1' => 'ABE' ], self::groups( $carried ) );
		$this->assertTrue( self::group( $carried, 'g1' )->curation->priority );
		$this->assertSame( [ 'g2' ], $carried->removed );
		$this->assertSame( [ 'g1' ], $carried->carried );
		self::assertValid( $carried );
		self::assertSameAgain( $carried, $next );
	}

	public function testTheListStaysAcrossImports() {
		$worked = self::result( [ 'g2' => [ 'AB', [ 'status' => 'confirmed' ] ] ], 'C', [ 'uncarried' => [
			[ 'group' => 'g1', 'note' => 'Lama', 'proposals' => self::ids( 'AC' ) ],
		] ] );
		$carried = Carry::carry( $worked, self::result( [ 'g1' => [ 'AB' ] ], '' ) );
		$this->assertEquals( [ (object)[ 'group' => 'g1', 'note' => 'Lama', 'proposals' => self::ids( 'A' ) ] ],
			( new ClustersDocument( $carried->data ) )->getUncarried(), 'C is no longer in the result' );
		$this->assertSame( [], $carried->listed );
		self::assertValid( $carried );
	}

	public function testImportingTheSameResultAgainChangesOnlyTheNewMarks() {
		$first = Carry::carry( self::worked(), self::next() );
		$again = Carry::carry( $first->data, self::next() );
		$expected = json_decode( json_encode( $first->data ) );
		unset( $expected->curation->new );
		$this->assertEquals( $expected, $again->data );
		$this->assertSame( [ 'g1', 'g4' ], $again->kept );
		$this->assertSame( [ 'g2' ], $again->carried );
		$this->assertSame( [], $again->listed );
	}

	public function testClosestGroupsFollowTheNewIds() {
		$worked = self::result( [ 'g1' => [ 'AB', [ 'status' => 'confirmed' ] ], 'g2' => [ 'CD' ] ], 'E' );
		$next = self::result( [ 'g1' => [ 'CD' ], 'g2' => [ 'AFG' ] ], 'EHB' );
		$next->unique[0]->closest_group = (object)[ 'id' => 'g1', 'similarity' => 0.2 ];
		$next->unique[1]->closest_group = (object)[ 'id' => 'g2', 'similarity' => 0.1 ];
		$carried = Carry::carry( $worked, $next );
		$this->assertSame( [ 'g1' => 'AB', 'g2' => 'CD', 'g3' => 'FG' ], self::groups( $carried ) );
		$this->assertSame( 'g2', $carried->data->unique[0]->closest_group->id,
			'the engine\'s g1 holds the proposals of g2, so it takes that id' );
		$this->assertSame( 'g3', $carried->data->unique[1]->closest_group->id );
		$this->assertSame( self::ids( 'FG' ), ClustersDocument::getSuggested( self::group( $carried, 'g1' ) ) );
		self::assertValid( $carried );
	}
}
