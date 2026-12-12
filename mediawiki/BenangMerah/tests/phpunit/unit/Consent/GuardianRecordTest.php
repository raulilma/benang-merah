<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Consent;

use MediaWiki\Extension\BenangMerah\Consent\ConsentDecision;
use MediaWiki\Extension\BenangMerah\Consent\ConsentRule;
use MediaWiki\Extension\BenangMerah\Consent\GuardianRecord;
use PHPUnit\Framework\TestCase;

/**
 * @covers \MediaWiki\Extension\BenangMerah\Consent\GuardianRecord
 */
class GuardianRecordTest extends TestCase {

	public static function provideAgeBands(): array {
		return [
			'an adult age' => [ '18', true ],
			'an older age' => [ '21', true ],
			'and over' => [ '18+', true ],
			'a range of adults' => [ '18-19', true ],
			'a range with spaces' => [ ' 20 - 21 ', true ],
			"a range with an en dash, as a form's text may have it" => [ "18\u{2013}21", true ],
			'a range in words' => [ '20 to 21', true ],
			'a range in Indonesian' => [ '18 sampai 21 tahun', true ],
			'an Indonesian abbreviation' => [ '18 s.d. 21', true ],
			'with years' => [ '19 years', true ],
			'a range that starts under 18' => [ '16-18', false ],
			'a minor' => [ '17', false ],
			'a range of minors' => [ '16-17', false ],
			'a range the wrong way round' => [ '19-17', false ],
			'a word, not an age' => [ 'dewasa', false ],
			'under 18 in words' => [ 'under 18', false ],
			'empty' => [ '', false ],
			'a range of three numbers' => [ '18-19-20', false ],
		];
	}

	/**
	 * @dataProvider provideAgeBands
	 */
	public function testIsAdult( string $band, bool $adult ): void {
		$this->assertSame( $adult, GuardianRecord::isAdult( $band ) );
	}

	public static function provideNeeded(): array {
		return [
			'under 18 by default' => [ GuardianRecord::UNDER18, [ '16-17' ], true ],
			'no age band counts as under 18' => [ GuardianRecord::UNDER18, [], true ],
			'an adult needs none' => [ GuardianRecord::UNDER18, [ '18-19' ], false ],
			'one minor among two values is enough' => [ GuardianRecord::UNDER18, [ '18-19', '17' ], true ],
			'every proposal' => [ GuardianRecord::ALL, [ '20-21' ], true ],
			'no proposal' => [ GuardianRecord::NONE, [ '16-17' ], false ],
			'no proposal, without an age band either' => [ GuardianRecord::NONE, [], false ],
		];
	}

	/**
	 * @dataProvider provideNeeded
	 */
	public function testIsNeeded( string $mode, array $bands, bool $needed ): void {
		$this->assertSame( $needed, GuardianRecord::isNeeded( $mode, $bands ) );
	}

	public function testDecide(): void {
		$used = new ConsentDecision( true, ConsentRule::USED_AUTHOR );
		$left = new ConsentDecision( false, ConsentRule::LEFT_NO_CONSENT );

		$this->assertSame( $used, GuardianRecord::decide( $used, false, null ),
			'a proposal that needs no guardian keeps its consent' );
		$this->assertSame( $used, GuardianRecord::decide( $used, true, GuardianRecord::RECORD ),
			"a guardian's record lets it be used" );
		$this->assertSame( $left, GuardianRecord::decide( $left, true, GuardianRecord::RECORD ),
			"a guardian's record does not stand in for the writer's consent" );

		foreach ( [ null, GuardianRecord::RECORD_WITHDRAW ] as $record ) {
			$decision = GuardianRecord::decide( $used, true, $record );
			$this->assertFalse( $decision->used, 'without a guardian it waits' );
			$this->assertSame( GuardianRecord::LEFT_NO_GUARDIAN, $decision->reason );
		}
	}

	public function testMode(): void {
		$this->assertSame( GuardianRecord::UNDER18, GuardianRecord::mode( 'under18' ) );
		$this->assertSame( GuardianRecord::ALL, GuardianRecord::mode( 'all' ) );
		$this->assertSame( GuardianRecord::NONE, GuardianRecord::mode( 'none' ) );
		$this->assertNull( GuardianRecord::mode( 'sometimes' ) );
		$this->assertNull( GuardianRecord::mode( true ) );
		$this->assertNull( GuardianRecord::mode( null ) );
	}
}
