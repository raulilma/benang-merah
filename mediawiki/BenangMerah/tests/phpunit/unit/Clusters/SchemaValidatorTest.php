<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Clusters;

use JsonSchema\Validator;
use LogicException;
use MediaWiki\Extension\BenangMerah\Clusters\SchemaValidator;
use PHPUnit\Framework\TestCase;
use RuntimeException;
use stdClass;

/**
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\SchemaValidator
 */
class SchemaValidatorTest extends TestCase {

	/** Each pattern in the schemas, with values it must accept. */
	private const ACCEPT = [
		'^[a-z]{2,3}(-[a-z]{4})?$(?![\s\S])' => [ 'id', 'jv', 'ace', 'ban-bali', 'ms-arab' ],
		'^g[0-9]+$(?![\s\S])' => [ 'g1', 'g12' ],
		'^(g[0-9]+|unique)$(?![\s\S])' => [ 'g3', 'unique' ],
	];

	/** Characters that some regex engine takes for the end of a line. */
	private const LINE_ENDS = [ "\n", "\n\n", "\r\n", "\r", "\v", "\f", "\u{0085}", "\u{2028}", "\u{2029}", "\0" ];

	private static function schemaPath( string $name ): string {
		return dirname( __DIR__, 4 ) . "/schema/$name.schema.json";
	}

	private static function json( string $text ) {
		return json_decode( $text, false, 512, JSON_THROW_ON_ERROR );
	}

	/**
	 * @param mixed $node A schema, or part of one
	 * @return string[] Every pattern in it
	 */
	private static function patterns( $node ): array {
		$found = [];
		if ( $node instanceof stdClass ) {
			foreach ( get_object_vars( $node ) as $key => $value ) {
				if ( $key === 'pattern' && is_string( $value ) ) {
					$found[] = $value;
				} elseif ( $key === 'patternProperties' ) {
					$found = array_merge( $found, array_keys( get_object_vars( $value ) ) );
				} else {
					$found = array_merge( $found, self::patterns( $value ) );
				}
			}
		} elseif ( is_array( $node ) ) {
			foreach ( $node as $value ) {
				$found = array_merge( $found, self::patterns( $value ) );
			}
		}
		return $found;
	}

	/**
	 * @param mixed $value
	 * @param stdClass $schema A schema as SchemaValidator::rewrite() leaves it
	 * @return bool Whether the library finds the value valid
	 */
	private static function fits( $value, stdClass $schema ): bool {
		$validator = new Validator();
		$validator->validate( $value, $schema );
		return $validator->isValid();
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

	/**
	 * In PCRE a bare $ also matches just before a final line feed, so each
	 * pattern ends in $(?![\s\S]). Read by the library as a value's pattern,
	 * and as the patternProperties that a propertyNames pattern becomes, each
	 * one refuses a line end after the value or before it.
	 */
	public function testEveryPatternEndsWhereTheValueEnds() {
		$found = array_unique( array_merge(
			self::patterns( self::json( file_get_contents( self::schemaPath( 'clusters' ) ) ) ),
			self::patterns( self::json( file_get_contents( self::schemaPath( 'responses' ) ) ) )
		) );
		$this->assertEqualsCanonicalizing( array_keys( self::ACCEPT ), $found, 'values to test each pattern with' );
		foreach ( self::ACCEPT as $pattern => $values ) {
			$asValue = SchemaValidator::rewrite( (object)[ 'type' => 'string', 'pattern' => $pattern ], '(root)' );
			$asKey = SchemaValidator::rewrite( (object)[
				'type' => 'object',
				'propertyNames' => (object)[ 'pattern' => $pattern ],
				'additionalProperties' => new stdClass(),
			], '(root)' );
			foreach ( $values as $good ) {
				$this->assertTrue( self::fits( $good, $asValue ), $good );
				$this->assertTrue( self::fits( (object)[ $good => 1 ], $asKey ), $good );
				foreach ( self::LINE_ENDS as $end ) {
					$this->assertFalse( self::fits( $good . $end, $asValue ), json_encode( $good . $end ) );
					$this->assertFalse( self::fits( $end . $good, $asValue ), json_encode( $end . $good ) );
					$this->assertFalse(
						self::fits( (object)[ $good . $end => 1 ], $asKey ), json_encode( $good . $end )
					);
				}
			}
		}
	}

	/**
	 * PCRE can be built to end lines at a carriage return, at either, or at any
	 * line break, and a bare $ then matches before those too. The patterns hold
	 * under each convention, set here at the start of the pattern.
	 */
	public function testEveryPatternHoldsUnderEachNewlineConvention() {
		foreach ( self::ACCEPT as $pattern => $values ) {
			foreach ( [ 'LF', 'CR', 'CRLF', 'ANYCRLF', 'ANY', 'NUL' ] as $newline ) {
				$regex = "~(*$newline)" . str_replace( '~', '\~', $pattern ) . '~u';
				foreach ( $values as $good ) {
					$this->assertSame( 1, preg_match( $regex, $good ), "$newline: $good" );
					foreach ( self::LINE_ENDS as $end ) {
						$this->assertSame(
							0, preg_match( $regex, $good . $end ), "$newline: " . json_encode( $good . $end )
						);
					}
				}
			}
		}
	}

	public function testResponsesSchemaTakesAPageAndARevisionTogether() {
		$validator = new SchemaValidator( self::schemaPath( 'responses' ) );
		$record = self::json( '{"id": "A", "wikithon": "B", "text": {"jv": "Teks"}, ' .
			'"page_id": 12, "revision_id": 345}' );
		$this->assertSame( [], $validator->validate( $record ) );
		unset( $record->revision_id );
		$this->assertNotSame( [], $validator->validate( $record ), 'a page without its revision' );
		$record = self::json( '{"id": "A", "wikithon": "B", "text": {"jv": "Teks"}, "revision_id": 345}' );
		$this->assertNotSame( [], $validator->validate( $record ), 'a revision without its page' );
		$record = self::json( '{"id": "A", "wikithon": "B", "text": {"jv": "Teks"}, ' .
			'"page_id": 0, "revision_id": 345}' );
		$this->assertNotSame( [], $validator->validate( $record ), 'no page has id 0' );
	}

	public function testResponsesSchemaRefusesALineFeedAfterALanguageKey() {
		$validator = new SchemaValidator( self::schemaPath( 'responses' ) );
		foreach ( [ 'title', 'text' ] as $field ) {
			$record = self::json( '{"id": "A", "wikithon": "B", "title": {"jv": "Judul"}, "text": {"jv": "Teks"}}' );
			$this->assertSame( [], $validator->validate( $record ) );
			$record->$field = (object)[ "jv\n" => 'Teks' ];
			$errors = $validator->validate( $record );
			$this->assertNotSame( [], $errors, $field );
			$this->assertSame( $field, $errors[0][0] );
		}
	}

	public static function provideLineFeedsAfterKeysAndIds(): array {
		$rename = static function ( stdClass $map, string $key ): void {
			$map->{"$key\n"} = $map->$key;
			unset( $map->$key );
		};
		return [
			'a language key in the question' => [
				static fn ( stdClass $d ) => $rename( $d->wikithon->question, 'id' ),
				'wikithon.question',
			],
			'a language key in the summary' => [
				static fn ( stdClass $d ) => $rename( $d->summary->languages, 'jv' ),
				'summary.languages',
			],
			'a language key in a label' => [
				static fn ( stdClass $d ) => $rename( $d->groups[0]->label->text, 'id' ),
				'groups[0].label.text',
			],
			'a language key in a group\'s counts' => [
				static fn ( stdClass $d ) => $rename( $d->groups[0]->languages, 'jv' ),
				'groups[0].languages',
			],
			'the language of a quote' => [
				static function ( stdClass $d ) {
					$d->groups[0]->representatives[0]->lang = "jv\n";
				},
				'groups[0].representatives[0].lang',
			],
			'the language of a unique voice' => [
				static function ( stdClass $d ) {
					$d->unique[0]->lang = "en\n";
				},
				'unique[0].lang',
			],
			'a group id' => [
				static function ( stdClass $d ) {
					$d->groups[0]->id = "g1\n";
				},
				'groups[0].id',
			],
			'the group a group was merged into' => [
				static function ( stdClass $d ) {
					$d->groups[0]->curation->merged_into = "g2\n";
				},
				'groups[0].curation.merged_into',
			],
		];
	}

	/**
	 * @dataProvider provideLineFeedsAfterKeysAndIds
	 */
	public function testClustersSchemaRefusesALineFeedAfterAKeyOrAnId( callable $break, string $path ) {
		$validator = new SchemaValidator( self::schemaPath( 'clusters' ) );
		$data = json_decode(
			file_get_contents( __DIR__ . '/../../data/clusters-curation.json' ), false, 512, JSON_THROW_ON_ERROR
		);
		$break( $data );
		$errors = $validator->validate( $data );
		$this->assertNotSame( [], $errors );
		$this->assertSame( $path, $errors[0][0] );
	}

	public function testMissingSchemaFile() {
		$validator = new SchemaValidator( __DIR__ . '/no-such.schema.json' );
		$this->expectException( RuntimeException::class );
		$validator->validate( self::json( '{}' ) );
	}
}
