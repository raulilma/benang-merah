<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit;

use PHPUnit\Framework\TestCase;

/**
 * Every message is in English and Indonesian, and documented in qqq.json.
 * A control whose accessible name differs from its text gets a name that
 * begins with that text. Every language the engine names has a name here too.
 *
 * @coversNothing
 */
class I18nTest extends TestCase {

	/** The text a control shows, and the accessible name that screen readers get instead. */
	private const NAMED_BY_TEXT = [
		'benangmerah-unmerge-button' => 'benangmerah-unmerge-label',
	];

	/** Where the engine names languages, from the root of the repository. */
	private const ENGINE_NAMES = 'engine/src/benang_merah/report.py';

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

	/**
	 * A person who uses speech input says the text they see to press a
	 * button; the name a screen reader gets must begin with it (WCAG 2.5.3,
	 * Label in Name).
	 */
	public function testAccessibleNamesBeginWithTheVisibleText(): void {
		foreach ( [ 'en', 'id' ] as $language ) {
			$path = dirname( __DIR__, 3 ) . "/i18n/$language.json";
			$messages = json_decode( (string)file_get_contents( $path ), true );
			foreach ( self::NAMED_BY_TEXT as $text => $name ) {
				$this->assertStringStartsWith( $messages[$text] . ' ', $messages[$name],
					"$language.json: $name begins with the text of $text" );
			}
		}
	}

	/**
	 * The views name a proposal's language with benangmerah-lang-<code>, and
	 * fall back to MediaWiki's own names, which lack some languages of the
	 * Wikithons (MediaWiki 1.43 has no name for Sasak or Makassarese), and then
	 * to the code itself. So every language that the engine names in its
	 * report (the LANGUAGES table of report.py) has a message, and a language
	 * added there fails here until it has one.
	 */
	public function testEveryLanguageTheEngineNamesHasAMessage(): void {
		$root = dirname( __DIR__, 5 );
		if ( !is_dir( "$root/engine" ) ) {
			$this->markTestSkipped( 'The engine is not next to the extension, as in a release of the extension' );
		}
		$path = "$root/" . self::ENGINE_NAMES;
		$this->assertFileExists( $path );
		$source = (string)file_get_contents( $path );
		$this->assertSame( 1, preg_match( '/^LANGUAGES\b[^=\n]*=\s*\{\n(.*?)^\}/ms', $source, $table ),
			self::ENGINE_NAMES . ' has its LANGUAGES table' );
		// The names of one language of the report each, one per line: "jv": "Jawa",
		preg_match_all( '/^\s+"([a-z]{2,3})":\s*"/m', $table[1], $found );
		$codes = array_values( array_unique( $found[1] ) );
		$this->assertContains( 'id', $codes, 'The LANGUAGES table of ' . self::ENGINE_NAMES . ' is read' );
		foreach ( [ 'en', 'id', 'qqq' ] as $language ) {
			$messages = json_decode(
				(string)file_get_contents( dirname( __DIR__, 3 ) . "/i18n/$language.json" ), true
			);
			foreach ( $codes as $code ) {
				$this->assertArrayHasKey( "benangmerah-lang-$code", $messages,
					"$language.json names $code, which the engine names in " . self::ENGINE_NAMES );
			}
		}
	}
}
