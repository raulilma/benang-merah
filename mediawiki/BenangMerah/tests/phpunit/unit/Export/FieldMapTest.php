<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Export;

use InvalidArgumentException;
use MediaWiki\Extension\BenangMerah\Export\FieldMap;
use PHPUnit\Framework\TestCase;

/**
 * @covers \MediaWiki\Extension\BenangMerah\Export\FieldMap
 */
class FieldMapTest extends TestCase {

	/**
	 * The default from extension.json.
	 */
	private static function defaults(): array {
		$manifest = json_decode(
			file_get_contents( dirname( __DIR__, 4 ) . '/extension.json' ), true, 512, JSON_THROW_ON_ERROR
		);
		return $manifest['config']['BenangMerahFieldMap']['value'];
	}

	public function testDefaults() {
		$map = new FieldMap( self::defaults() );
		$this->assertSame( 'Response wikithon', $map->getWikithonProperty() );
		$this->assertSame( 'Creation date', $map->getCreatedProperty() );
		$this->assertSame( [
			'id' => 'Response title id', 'ban' => 'Response title ban', 'en' => 'Response title en',
		], $map->getTitleProperties() );
		$this->assertSame( [
			'id' => 'Response text id', 'ban' => 'Response text ban', 'en' => 'Response text en',
		], $map->getTextProperties() );
		$this->assertSame( [], $map->getMetaProperties(), 'no personal context by default' );
	}

	public function testAWikiCanAddAndDrop() {
		// What array_replace_recursive makes of a wiki's setting.
		$config = array_replace_recursive( self::defaults(), [
			'created' => null,
			'title' => [ 'jv' => 'Response title jv', 'ban' => null ],
			'text' => [ 'jv' => 'Response text jv', 'ban' => null ],
			'meta' => [ 'school_type' => 'School type' ],
		] );
		$map = new FieldMap( $config );
		$this->assertNull( $map->getCreatedProperty() );
		$this->assertSame( [ 'id', 'en', 'jv' ], array_keys( $map->getTitleProperties() ) );
		$this->assertSame( 'Response text jv', $map->getTextProperties()['jv'] );
		$this->assertSame( [ 'school_type' => 'School type' ], $map->getMetaProperties() );
	}

	public static function provideBadMaps(): array {
		return [
			'unknown key' => [ [ 'wikithon' => 'W', 'text' => [ 'id' => 'T' ], 'texts' => [] ], 'texts' ],
			'no wikithon' => [ [ 'text' => [ 'id' => 'T' ] ], 'wikithon' ],
			'empty property name' => [ [ 'wikithon' => ' ', 'text' => [ 'id' => 'T' ] ], 'wikithon' ],
			'no text at all' => [ [ 'wikithon' => 'W', 'text' => [ 'id' => null ] ], 'text' ],
			'language code with capitals' => [ [ 'wikithon' => 'W', 'text' => [ 'JV' => 'T' ] ], 'JV' ],
			'language name instead of code' => [ [ 'wikithon' => 'W', 'text' => [ 'javanese' => 'T' ] ], 'javanese' ],
			'map that is not an array' => [ [ 'wikithon' => 'W', 'text' => 'T' ], 'text' ],
		];
	}

	/**
	 * @dataProvider provideBadMaps
	 */
	public function testBadMaps( array $config, string $named ) {
		$this->expectException( InvalidArgumentException::class );
		$this->expectExceptionMessage( $named );
		new FieldMap( $config );
	}
}
