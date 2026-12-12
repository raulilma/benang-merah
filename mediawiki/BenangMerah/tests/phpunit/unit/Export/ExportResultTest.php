<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Export;

use MediaWiki\Extension\BenangMerah\Export\ExportResult;
use PHPUnit\Framework\TestCase;

/**
 * @covers \MediaWiki\Extension\BenangMerah\Export\ExportResult
 */
class ExportResultTest extends TestCase {

	public function testMatchesNothing() {
		$this->assertTrue( ( new ExportResult( [], [], [], [] ) )->matchesNothing(),
			'no record and no page left out: no page names the Wikithon' );
		$this->assertTrue( ( new ExportResult( [], [ 'opted-out' => [] ], [], [] ) )->matchesNothing() );
		$this->assertFalse(
			( new ExportResult( [ (object)[ 'id' => 'WikithonResponse:Uji_01' ] ], [], [], [] ) )->matchesNothing()
		);
		$this->assertFalse(
			( new ExportResult( [], [ 'no-consent' => [ 'WikithonResponse:Uji_01' ] ], [], [] ) )->matchesNothing(),
			'every proposal left out: the Wikithon is there, and the report says why'
		);
		$this->assertFalse(
			( new ExportResult( [], [ 'elsewhere' => [ 'User:Writer/Draft' ] ], [], [] ) )->matchesNothing(),
			'a page outside the proposal namespaces names it too'
		);
	}

	public function testPending() {
		$this->assertSame( 0, ( new ExportResult( [], [], [], [] ) )->pending,
			'no record read from an older accepted revision unless the export says so' );
		$record = (object)[ 'id' => 'WikithonResponse:Uji_01' ];
		$this->assertSame( 1, ( new ExportResult( [ $record ], [], [], [], 1 ) )->pending );
	}
}
