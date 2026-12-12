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
}
