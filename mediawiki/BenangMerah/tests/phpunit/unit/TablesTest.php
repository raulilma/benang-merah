<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit;

use MediaWiki\Extension\BenangMerah\Consent\RevisionAnswers;
use MediaWiki\Extension\BenangMerah\Tables;
use PHPUnit\Framework\TestCase;

/**
 * Every table in sql/tables.json is one that update.php makes, on a new wiki
 * and on one made before it, and one that sql/drop-tables.sql drops when the
 * extension is removed: Tables::ALL, which SchemaHooks registers and
 * removeData.php counts, names them all, and the SQL files agree.
 *
 * @covers \MediaWiki\Extension\BenangMerah\Tables
 */
class TablesTest extends TestCase {

	private const TYPES = [ 'mysql', 'sqlite', 'postgres' ];

	private static function sql(): string {
		return dirname( __DIR__, 3 ) . '/sql';
	}

	/**
	 * @param string $path
	 * @return array
	 */
	private static function json( string $path ): array {
		$data = json_decode( (string)file_get_contents( $path ), true );
		self::assertIsArray( $data, "$path is JSON" );
		return $data;
	}

	/**
	 * @param string $path
	 * @param string $table
	 */
	private static function assertCreates( string $path, string $table ): void {
		self::assertFileExists( $path );
		self::assertMatchesRegularExpression(
			'/^CREATE TABLE (\/\*_\*\/)?' . preg_quote( $table, '/' ) . ' \(/m',
			(string)file_get_contents( $path ),
			"$path makes $table"
		);
	}

	public function testTheListNamesEveryTableInOrder(): void {
		$names = array_column( self::json( self::sql() . '/tables.json' ), 'name' );
		$this->assertSame( Tables::ALL, $names, 'Tables::ALL names the tables of sql/tables.json, in order' );
	}

	public function testANewWikiGetsEveryTable(): void {
		foreach ( self::TYPES as $type ) {
			foreach ( Tables::ALL as $table ) {
				self::assertCreates( self::sql() . "/$type/tables-generated.sql", $table );
			}
		}
	}

	public function testAWikiMadeBeforeGetsEachLaterTable(): void {
		$defined = [];
		foreach ( self::json( self::sql() . '/tables.json' ) as $table ) {
			$defined[$table['name']] = $table;
		}
		foreach ( array_slice( Tables::ALL, 1 ) as $table ) {
			$this->assertSame(
				[ $defined[$table] ],
				self::json( self::sql() . "/abstractSchemaChanges/patch-$table.json" ),
				"patch-$table.json defines $table as sql/tables.json does"
			);
			foreach ( self::TYPES as $type ) {
				self::assertCreates( self::sql() . "/$type/patch-$table.sql", $table );
			}
		}
	}

	public function testAWikiMadeBeforeAgeBandsGetsTheirColumn(): void {
		$defined = [];
		foreach ( self::json( self::sql() . '/tables.json' ) as $table ) {
			$defined[$table['name']] = $table;
		}
		$patch = self::json( self::sql() . '/abstractSchemaChanges/patch-benangmerah_answer-bma_adult.json' );
		$this->assertSame(
			$defined[RevisionAnswers::TABLE],
			$patch['after'],
			'the column patch ends with benangmerah_answer as sql/tables.json defines it'
		);
		$this->assertSame(
			[ 'bma_adult' ],
			array_values( array_diff(
				array_column( $patch['after']['columns'], 'name' ),
				array_column( $patch['before']['columns'], 'name' )
			) ),
			'and adds only bma_adult'
		);
		foreach ( self::TYPES as $type ) {
			$this->assertMatchesRegularExpression(
				'/^ALTER TABLE (\/\*_\*\/)?benangmerah_answer\s+ADD (COLUMN )?bma_adult /m',
				(string)file_get_contents( self::sql() . "/$type/patch-benangmerah_answer-bma_adult.sql" ),
				"the $type patch adds the column"
			);
		}
	}

	public function testTheRemovalDropsEveryTableAndTheNote(): void {
		$statements = [];
		foreach ( file( self::sql() . '/drop-tables.sql', FILE_IGNORE_NEW_LINES ) as $line ) {
			$line = trim( $line );
			if ( $line !== '' && !str_starts_with( $line, '--' ) ) {
				$statements[] = $line;
			}
		}
		$expected = array_map(
			static fn ( string $table ): string => "DROP TABLE IF EXISTS /*_*/$table;",
			Tables::ALL
		);
		$expected[] = "DELETE FROM /*_*/updatelog WHERE ul_key = '" . RevisionAnswers::START_KEY . "';";
		$this->assertSame( $expected, $statements );
	}
}
