<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Clusters;

use InvalidArgumentException;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use PHPUnit\Framework\TestCase;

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

	public function testLabels() {
		$g2 = self::fixture()->getGroup( 'g2' );
		$this->assertSame( [ 'id' => 'teman sebaya', 'en' => 'peer listeners' ], ClustersDocument::getLabels( $g2 ) );
		$this->assertFalse( ClustersDocument::isCuratorLabel( $g2 ) );
	}

	public function testPickPrefersTheGivenLanguages() {
		$texts = [ 'jv' => 'Jawa', 'id' => 'Indonesia', 'en' => '' ];
		$this->assertSame( [ 'id', 'Indonesia' ], ClustersDocument::pick( $texts, [ 'en', 'id' ] ) );
		$this->assertSame( [ 'jv', 'Jawa' ], ClustersDocument::pick( $texts, [ 'ban' ] ) );
		$this->assertNull( ClustersDocument::pick( [ 'en' => ' ' ], [ 'en' ] ) );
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
