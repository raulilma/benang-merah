<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Consent;

use MediaWiki\Extension\BenangMerah\Consent\RevisionAnswers;
use PHPUnit\Framework\TestCase;

/**
 * @covers \MediaWiki\Extension\BenangMerah\Consent\RevisionAnswers
 */
class RevisionAnswersTest extends TestCase {

	public static function provideMembership(): array {
		$both = [ 'Benang_Merah_consent', 'Benang_Merah_opt-out' ];
		return [
			'in the consent category' => [
				[ 'WikithonResponse', 'Benang_Merah_consent' ], $both,
				[ 'Benang_Merah_consent' => true, 'Benang_Merah_opt-out' => false ],
			],
			'in the opt-out category' => [
				[ 'Benang_Merah_opt-out' ], $both,
				[ 'Benang_Merah_consent' => false, 'Benang_Merah_opt-out' => true ],
			],
			'in neither: both answers are recorded as no' => [
				[ 'WikithonResponse' ], $both,
				[ 'Benang_Merah_consent' => false, 'Benang_Merah_opt-out' => false ],
			],
			'no categories at all' => [
				[], $both,
				[ 'Benang_Merah_consent' => false, 'Benang_Merah_opt-out' => false ],
			],
			'a category named with digits, as MediaWiki gives it' => [
				[ 2026 ], [ '2026' ],
				[ '2026' => true ],
			],
			'the name must match exactly' => [
				[ 'Benang_merah_consent' ], [ 'Benang_Merah_consent' ],
				[ 'Benang_Merah_consent' => false ],
			],
			'a setting that names no category is skipped' => [
				[ 'Benang_Merah_consent' ], [ 'Benang_Merah_consent', '' ],
				[ 'Benang_Merah_consent' => true ],
			],
		];
	}

	/**
	 * @dataProvider provideMembership
	 */
	public function testMembership( array $names, array $categories, array $expected ): void {
		$this->assertSame( $expected, RevisionAnswers::membership( $names, $categories ) );
	}

	public static function provideToRead(): array {
		$nothing = [ 'answers' => true, 'adult' => true, 'rows' => false ];
		$noBand = [ 'answers' => false, 'adult' => true, 'rows' => true ];
		$newCategory = [ 'answers' => true, 'adult' => false, 'rows' => true ];
		$newCategoryNoBand = [ 'answers' => true, 'adult' => true, 'rows' => true ];
		$read = static fn ( bool $answers, bool $adult, bool $skipped = false ) =>
			[ 'answers' => $answers, 'adult' => $adult, 'skipped' => $skipped ];
		return [
			'saved before answers were recorded: read it all' => [
				$nothing, true, false, false, false, $read( true, true ),
			],
			'recorded before age bands were: read the age band' => [
				$noBand, true, false, false, false, $read( false, true ),
			],
			'saved since, with no answer: skipped, nothing read' => [
				$nothing, false, false, false, false, $read( false, false, true ),
			],
			'saved since, with no answer, but named: read it all' => [
				$nothing, false, true, false, false, $read( true, true ),
			],
			'saved since, holding what the revision before held: nothing to read' => [
				$nothing, false, false, true, true, $read( false, false ),
			],
			'saved since, its answers copied but not its age band: skipped' => [
				$nothing, false, false, true, false, $read( false, false, true ),
			],
			'saved since, recorded before age bands were: read the age band' => [
				$noBand, false, false, false, false, $read( false, true ),
			],
			'saved since, without an answer for a category named since: skipped' => [
				$newCategory, false, false, false, true, $read( false, false, true ),
			],
			'and without its age band too: only the age band is read' => [
				$newCategoryNoBand, false, false, false, false, $read( false, true, true ),
			],
			'without an answer for a category named since, but named: read the answers' => [
				$newCategory, false, true, false, true, $read( true, false ),
			],
		];
	}

	/**
	 * @dataProvider provideToRead
	 */
	public function testToRead(
		array $missing, bool $savedBefore, bool $named, bool $hasAnswers, bool $hasAdult, array $expected
	): void {
		$this->assertSame(
			$expected,
			RevisionAnswers::toRead( $missing, $savedBefore, $named, $hasAnswers, $hasAdult )
		);
	}
}
