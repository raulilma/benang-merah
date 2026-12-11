<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Clusters;

use MediaWiki\Extension\BenangMerah\Clusters\LiveExcerpt;
use PHPUnit\Framework\TestCase;

/**
 * @covers \MediaWiki\Extension\BenangMerah\Clusters\LiveExcerpt
 */
class LiveExcerptTest extends TestCase {

	/** Synthetic texts of one proposal, in the order of the default field map plus Javanese. */
	private const TEXTS = [
		'id' => 'Saya ingin ruang BK yang nyaman.',
		'ban' => '',
		'en' => 'I want a comfortable counselling room.',
		'jv' => 'Aku pengin ruang BK sing kepenak.',
	];

	public static function provideExcerpts(): array {
		return [
			'the language the result names, with the author\'s Indonesian after it' => [
				'jv', self::TEXTS, [ 'jv', 'Aku pengin ruang BK sing kepenak.', 'Saya ingin ruang BK yang nyaman.' ],
			],
			'Indonesian needs no reading aid' => [
				'id', self::TEXTS, [ 'id', 'Saya ingin ruang BK yang nyaman.', null ],
			],
			'English gets the Indonesian version' => [
				'en',
				self::TEXTS,
				[ 'en', 'I want a comfortable counselling room.', 'Saya ingin ruang BK yang nyaman.' ],
			],
			'a language without text now falls back to the first local language' => [
				'ban', self::TEXTS, [ 'jv', 'Aku pengin ruang BK sing kepenak.', 'Saya ingin ruang BK yang nyaman.' ],
			],
			'then to Indonesian' => [
				'jv', [ 'en' => 'English words.', 'id' => 'Kata Indonesia.' ], [ 'id', 'Kata Indonesia.', null ],
			],
			'then to English, which has no Indonesian beside it' => [
				'jv', [ 'en' => ' English words. ' ], [ 'en', 'English words.', null ],
			],
			'the local language that comes first in the field map' => [
				'', [ 'id' => 'Kata.', 'ban' => 'Kruna.', 'jv' => 'Tembung.' ], [ 'ban', 'Kruna.', 'Kata.' ],
			],
		];
	}

	/**
	 * @dataProvider provideExcerpts
	 */
	public function testFromTexts( string $lang, array $texts, array $expected ) {
		$excerpt = LiveExcerpt::fromTexts( $lang, $texts );
		$this->assertNotNull( $excerpt );
		$this->assertSame( $expected, [ $excerpt->lang, $excerpt->text, $excerpt->gloss ] );
	}

	public function testNoWordsLeft() {
		$this->assertNull( LiveExcerpt::fromTexts( 'jv', [] ) );
		$this->assertNull( LiveExcerpt::fromTexts( 'jv', [ 'jv' => " \n ", 'id' => '' ] ),
			'text that is only white space does not count' );
	}
}
