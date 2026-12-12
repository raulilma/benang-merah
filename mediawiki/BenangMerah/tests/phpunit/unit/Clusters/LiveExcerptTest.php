<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Clusters;

use MediaWiki\Extension\BenangMerah\Clusters\DirectionControls;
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

	public function testLongWordsAreCutLikeTheEnginesQuotes() {
		$topic = str_repeat( 'Sekolah perlu ruang konseling yang nyaman dan guru yang mau mendengarkan. ', 20 );
		$excerpt = LiveExcerpt::fromTexts( 'jv', [ 'jv' => 'Aku pengin ruang BK sing kepenak.', 'id' => $topic ] );
		$this->assertNotNull( $excerpt );
		$this->assertSame( 'Aku pengin ruang BK sing kepenak.', $excerpt->text );
		$this->assertTrue( $excerpt->truncated, 'a cut reading aid counts too' );
		$this->assertLessThanOrEqual( LiveExcerpt::MAX_CHARS + 1, mb_strlen( $excerpt->gloss ) );
		$this->assertStringEndsWith( " konseling yang\u{2026}", $excerpt->gloss, 'cut at a space' );
		$this->assertStringStartsWith( mb_substr( $excerpt->gloss, 0, -1 ), $topic );

		$short = LiveExcerpt::fromTexts( 'id', [ 'id' => mb_substr( $topic, 0, LiveExcerpt::MAX_CHARS ) ] );
		$this->assertFalse( $short->truncated );
	}

	public static function provideCaps(): array {
		$words = str_repeat( 'kata ', 300 );
		return [
			'short text stays' => [ 'Ruang BK.', [ 'Ruang BK.', false ] ],
			'cut at the last space' => [ $words, [ rtrim( mb_substr( $words, 0, 999 ) ) . "\u{2026}", true ] ],
			'one long word is cut where it is' => [
				str_repeat( 'a', 1200 ), [ str_repeat( 'a', 1000 ) . "\u{2026}", true ],
			],
			'characters, not bytes' => [
				str_repeat( 'é', 1000 ), [ str_repeat( 'é', 1000 ), false ],
			],
		];
	}

	/**
	 * @dataProvider provideCaps
	 */
	public function testCap( string $text, array $expected ) {
		$this->assertSame( $expected, LiveExcerpt::cap( $text ) );
	}

	public function testCapTakesALength() {
		$title = 'Ruang curhat yang aman untuk siswa yang takut bercerita';
		$this->assertSame( [ $title, false ], LiveExcerpt::cap( $title, 60 ) );
		$this->assertSame( [ "Ruang curhat yang aman untuk\u{2026}", true ], LiveExcerpt::cap( $title, 30 ),
			'cut at the last space past half of the length' );
		$this->assertSame( [ "Ruangcurha\u{2026}", true ], LiveExcerpt::cap( 'Ruangcurhatyangaman', 10 ),
			'cut at the length when there is no space to cut at' );
	}

	public static function provideControls(): array {
		$cases = [];
		foreach ( DirectionControls::CHARACTERS as $control ) {
			$cases[sprintf( 'U+%04X', mb_ord( $control ) )] = [ $control ];
		}
		return $cases;
	}

	/**
	 * A right to left override could show a word or a number backwards. The
	 * quote and its reading aid leave the controls out, as the engine's quotes do.
	 *
	 * @dataProvider provideControls
	 */
	public function testDirectionControlsAreLeftOut( string $control ) {
		$excerpt = LiveExcerpt::fromTexts( 'jv', [
			'id' => "Saya ingin ru{$control}ang BK, kelas 1{$control}2.",
			'jv' => "{$control}Aku pengin ru{$control}ang BK, kelas 1{$control}2.{$control}",
		] );
		$this->assertNotNull( $excerpt );
		$this->assertSame(
			[ 'jv', 'Aku pengin ruang BK, kelas 12.', 'Saya ingin ruang BK, kelas 12.', false ],
			[ $excerpt->lang, $excerpt->text, $excerpt->gloss, $excerpt->truncated ]
		);
	}

	public function testControlsAreLeftOutBeforeTheTextIsCut() {
		$text = str_repeat( 'a', LiveExcerpt::MAX_CHARS );
		$excerpt = LiveExcerpt::fromTexts( 'id', [ 'id' => implode( '', DirectionControls::CHARACTERS ) . $text ] );
		$this->assertNotNull( $excerpt );
		$this->assertSame( [ $text, false ], [ $excerpt->text, $excerpt->truncated ],
			'the controls count for nothing, so all of the text is shown' );

		$this->assertSame( 'id', LiveExcerpt::fromTexts( 'jv', [
			'jv' => " \u{202E}\u{2069} ",
			'id' => 'Kata.',
		] )->lang, 'a text of nothing but controls is no text' );
	}

	public function testNoWordsLeft() {
		$this->assertNull( LiveExcerpt::fromTexts( 'jv', [] ) );
		$this->assertNull( LiveExcerpt::fromTexts( 'jv', [ 'jv' => " \n ", 'id' => '' ] ),
			'text that is only white space does not count' );
	}
}
