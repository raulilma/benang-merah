<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit;

use PHPUnit\Framework\TestCase;

/**
 * Every message is in English and Indonesian, and documented in qqq.json.
 *
 * @coversNothing
 */
class I18nTest extends TestCase {

	public static function provideFolders(): array {
		return [
			'messages' => [ 'i18n' ],
			'API help' => [ 'i18n/api' ],
		];
	}

	/**
	 * @dataProvider provideFolders
	 */
	public function testSameMessagesInEveryFile( string $folder ): void {
		$keys = [];
		foreach ( [ 'en', 'id', 'qqq' ] as $language ) {
			$path = dirname( __DIR__, 3 ) . "/$folder/$language.json";
			$messages = json_decode( (string)file_get_contents( $path ), true );
			$this->assertIsArray( $messages, "$folder/$language.json is a JSON object" );
			unset( $messages['@metadata'] );
			$this->assertNotContains( '', array_map( 'trim', $messages ),
				"$folder/$language.json has no empty message" );
			$keys[$language] = array_keys( $messages );
			sort( $keys[$language] );
		}
		$this->assertSame( $keys['en'], $keys['id'], "$folder: id.json has exactly the messages of en.json" );
		$this->assertSame( $keys['en'], $keys['qqq'], "$folder: qqq.json documents exactly the messages of en.json" );
	}
}
