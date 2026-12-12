<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Clusters;

use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\ReadingKeys;
use PHPUnit\Framework\TestCase;

/**
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\ReadingKeys
 */
class ReadingKeysTest extends TestCase {

	/**
	 * The test fixture with close proposals: Uji_01 is pinned to page 11, Uji_02
	 * is not pinned, Uji_08 has none close enough, and the only proposal close
	 * to Uji_04 is held back from quotes, so the box would list nothing for it.
	 */
	private static function doc(): ClustersDocument {
		$data = json_decode(
			file_get_contents( __DIR__ . '/../../data/clusters-curation.json' ), false, 512, JSON_THROW_ON_ERROR
		);
		$data->schema_version = '1.1';
		$pointer = static fn ( string $id, string $lang ): object => (object)[
			'response_id' => "WikithonResponse:$id", 'lang' => $lang, 'similarity' => 0.6,
		];
		$data->neighbours = (object)[
			'WikithonResponse:Uji_01' => [ $pointer( 'Uji_02', 'jv' ) ],
			'WikithonResponse:Uji_02' => [ $pointer( 'Uji_01', 'id' ) ],
			'WikithonResponse:Uji_08' => [],
			'WikithonResponse:Uji_04' => [ $pointer( 'Uji_05', 'en' ) ],
		];
		$data->flags[] = (object)[ 'response_id' => 'WikithonResponse:Uji_05', 'reasons' => [ 'read_first' ] ];
		$data->summary->responses_flagged = 3;
		$data->revisions = (object)[
			'WikithonResponse:Uji_01' => (object)[ 'page_id' => 11, 'revision_id' => 101 ],
		];
		return new ClustersDocument( $data );
	}

	public function testForResult() {
		$this->assertSame(
			[ 'p11', 't' . sha1( 'WikithonResponse:Uji_02' ) ],
			ReadingKeys::forResult( self::doc() ),
			'a pinned proposal by its page, another by its id, and none for a proposal the box lists nothing for'
		);
		$plain = json_decode(
			file_get_contents( __DIR__ . '/../../data/clusters-curation.json' ), false, 512, JSON_THROW_ON_ERROR
		);
		$this->assertSame( [], ReadingKeys::forResult( new ClustersDocument( $plain ) ), 'a result without them' );
	}

	/**
	 * @param array<string,int> $pages The page each proposal is pinned to, by its number
	 * @return ClustersDocument The test fixture, which names Uji_01 to Uji_09, pinned so
	 */
	private static function pinned( array $pages ): ClustersDocument {
		$data = json_decode(
			file_get_contents( __DIR__ . '/../../data/clusters-curation.json' ), false, 512, JSON_THROW_ON_ERROR
		);
		$data->schema_version = '1.1';
		$data->revisions = (object)[];
		foreach ( $pages as $number => $pageId ) {
			$data->revisions->{"WikithonResponse:Uji_$number"} = (object)[
				'page_id' => $pageId, 'revision_id' => $pageId * 10,
			];
		}
		return new ClustersDocument( $data );
	}

	public function testForNamed() {
		$all = [];
		foreach ( range( 1, 9 ) as $number ) {
			$all[sprintf( '%02d', $number )] = 20 + $number;
		}
		$doc = self::pinned( $all );
		$keys = ReadingKeys::forNamed( $doc );
		$marker = ReadingKeys::marker( $doc );
		$this->assertSame(
			[ 'n21', 'n22', 'n23', 'n24', 'n25', 'n26', 'n27', 'n28', 'n29', $marker ],
			$keys,
			'the page of every proposal the result names, then the marker'
		);
		$this->assertMatchesRegularExpression( '/^m[0-9a-f]{40}$/', $marker, 'fits in 41 bytes' );
		$this->assertSame( 'n21', ReadingKeys::named( 21 ) );

		$this->assertSame( [], ReadingKeys::forNamed( self::pinned( array_slice( $all, 1, null, true ) ) ),
			'none for a result that does not pin every proposal it names' );
		$this->assertNull( ReadingKeys::marker( self::pinned( array_slice( $all, 1, null, true ) ) ) );
		$this->assertNull( ReadingKeys::marker( self::doc() ) );
	}

	public function testTheMarkerFollowsTheProposalsAndTheirPages() {
		$all = [];
		foreach ( range( 1, 9 ) as $number ) {
			$all[sprintf( '%02d', $number )] = 20 + $number;
		}
		$marker = ReadingKeys::marker( self::pinned( $all ) );
		$this->assertSame( $marker, ReadingKeys::marker( self::pinned( array_reverse( $all, true ) ) ),
			'the same proposals on the same pages, in another order' );
		$moved = $all;
		$moved['05'] = 99;
		$this->assertNotSame( $marker, ReadingKeys::marker( self::pinned( $moved ) ),
			'a proposal pinned to another page' );
		$extra = $all + [ '10' => 30 ];
		$this->assertSame( $marker, ReadingKeys::marker( self::pinned( $extra ) ),
			'a page pinned for a proposal the result does not name changes nothing' );
	}

	public function testForPage() {
		$this->assertSame(
			[ 'p11', 't' . sha1( 'WikithonResponse:Uji_01' ), 't' . sha1( 'WikithonResponse:Lama' ) ],
			ReadingKeys::forPage( 11, [ 'WikithonResponse:Uji_01', 'WikithonResponse:Lama' ] )
		);
		$this->assertSame( [ 't' . sha1( 'Usulan' ) ], ReadingKeys::forPage( 0, [ 'Usulan', 'Usulan' ] ) );
	}

	public function testIds() {
		$doc = self::doc();
		$this->assertSame(
			[ 'WikithonResponse:Uji_01', 'WikithonResponse:Baru' ],
			ReadingKeys::ids( $doc, 11, [ 'WikithonResponse:Baru', 'WikithonResponse:Uji_01' ] ),
			'the proposal pinned to the page, then its titles the result pins to no page'
		);
		$this->assertSame(
			[ 'WikithonResponse:Uji_02' ],
			ReadingKeys::ids( $doc, 12, [ 'WikithonResponse:Uji_02', 'WikithonResponse:Uji_01' ] ),
			'a title the result pins to another page is not this page'
		);
	}
}
