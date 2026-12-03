<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Clusters;

use LogicException;
use MediaWiki\Extension\BenangMerah\Clusters\SchemaValidator;
use PHPUnit\Framework\TestCase;
use RuntimeException;

/**
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\SchemaValidator
 */
class SchemaValidatorTest extends TestCase {

	private static function schemaPath( string $name ): string {
		return dirname( __DIR__, 4 ) . "/schema/$name.schema.json";
	}

	private static function json( string $text ) {
		return json_decode( $text, false, 512, JSON_THROW_ON_ERROR );
	}

	public function testConstBecomesASingleValueEnum() {
		$rewritten = SchemaValidator::rewrite( self::json( '{"const": "1.0"}' ), '(root)' );
		$this->assertEquals( self::json( '{"enum": ["1.0"]}' ), $rewritten );
	}

	public function testPropertyNamesBecomePatternProperties() {
		$rewritten = SchemaValidator::rewrite( self::json(
			'{"type": "object", "propertyNames": {"pattern": "^[a-z]{2,3}$"},' .
				' "additionalProperties": {"type": "string"}}'
		), '(root)' );
		$this->assertEquals( self::json(
			'{"type": "object", "patternProperties": {"^[a-z]{2,3}$": {"type": "string"}},' .
				' "additionalProperties": false}'
		), $rewritten );
	}

	public function testUnsupportedKeywordsAreRefused() {
		$this->expectException( LogicException::class );
		SchemaValidator::rewrite( self::json( '{"oneOf": [{"type": "string"}, {"type": "number"}]}' ), '(root)' );
	}

	public function testResponsesSchema() {
		$validator = new SchemaValidator( self::schemaPath( 'responses' ) );
		$good = self::json( '{"id": "WikithonResponse:A", "wikithon": "Wikithon:B", ' .
			'"title": {"jv": "Judul"}, "text": {"jv": "Teks", "id": ""}, "created": "2026-11-16T00:11:00Z"}' );
		$this->assertSame( [], $validator->validate( $good ) );

		$badLanguage = self::json( '{"id": "A", "wikithon": "B", "text": {"JV": "Teks"}}' );
		$this->assertNotSame( [], $validator->validate( $badLanguage ) );

		$noText = self::json( '{"id": "A", "wikithon": "B"}' );
		$this->assertNotSame( [], $validator->validate( $noText ) );

		$extraField = self::json( '{"id": "A", "wikithon": "B", "text": {}, "author": "someone"}' );
		$this->assertNotSame( [], $validator->validate( $extraField ) );
	}

	public function testClustersSchemaConst() {
		$validator = new SchemaValidator( self::schemaPath( 'clusters' ) );
		$data = json_decode(
			file_get_contents( __DIR__ . '/../../data/clusters-curation.json' ), false, 512, JSON_THROW_ON_ERROR
		);
		$this->assertSame( [], $validator->validate( $data ) );
		$data->schema_version = '2.0';
		$errors = $validator->validate( $data );
		$this->assertSame( 'schema_version', $errors[0][0] );
	}

	public function testMissingSchemaFile() {
		$validator = new SchemaValidator( __DIR__ . '/no-such.schema.json' );
		$this->expectException( RuntimeException::class );
		$validator->validate( self::json( '{}' ) );
	}
}
