<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Clusters;

use MediaWiki\Extension\BenangMerah\Clusters\DirectionControls;
use PHPUnit\Framework\TestCase;

/**
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\DirectionControls
 */
class DirectionControlsTest extends TestCase {

	public function testTheTwelveControlsTheEngineLeavesOut() {
		$this->assertSame(
			[ 0x061C, 0x200E, 0x200F, 0x202A, 0x202B, 0x202C, 0x202D, 0x202E, 0x2066, 0x2067, 0x2068, 0x2069 ],
			array_map( 'mb_ord', DirectionControls::CHARACTERS ),
			'the same characters as DIRECTION_CONTROLS in engine/src/benang_merah/textutil.py'
		);
	}

	public static function provideControls(): array {
		$cases = [];
		foreach ( DirectionControls::CHARACTERS as $control ) {
			$cases[sprintf( 'U+%04X', mb_ord( $control ) )] = [ $control ];
		}
		return $cases;
	}

	/**
	 * @dataProvider provideControls
	 */
	public function testInsideAWordAndANumber( string $control ) {
		$this->assertSame(
			'Sekolah perlu ruang BK, telepon 0812 0000.',
			DirectionControls::strip( "Sekolah perlu ru{$control}ang BK, telepon 08{$control}12 0000.$control" )
		);
		$this->assertSame( '', DirectionControls::strip( str_repeat( $control, 3 ) ) );
	}

	public function testEveryOtherCharacterStays() {
		// A zero width space, a zero width non-joiner and joiner, the word joiner and a soft
		// hyphen change no order. The engine leaves them in its quotes too.
		$text = "ruang\u{200B}BK \u{200C}\u{200D}\u{2060}kon\u{00AD}seling ꦫꦸꦮꦁ ᬭᬸᬯᬂ 12";
		$this->assertSame( $text, DirectionControls::strip( $text ) );
	}

	public function testStripAllKeepsTheLanguages() {
		$this->assertSame(
			[ 'id' => 'ruang BK', 'jv' => 'ruang BK' ],
			DirectionControls::stripAll( [ 'id' => "ruang \u{202E}BK\u{202C}", 'jv' => "ruang \u{2067}BK\u{2069}" ] )
		);
	}
}
