<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Consent;

use MediaWiki\Extension\BenangMerah\Consent\ConsentDecision;
use MediaWiki\Extension\BenangMerah\Consent\ConsentRule;
use MediaWiki\Extension\BenangMerah\Consent\GuardianRecord;
use MediaWiki\Extension\BenangMerah\Consent\WaitingList;
use MediaWiki\Extension\BenangMerah\ProposalRule;
use PHPUnit\Framework\TestCase;

/**
 * @covers \MediaWiki\Extension\BenangMerah\Consent\WaitingList
 */
class WaitingListTest extends TestCase {

	public static function provideDecisions(): array {
		$waits = new ConsentDecision( false, GuardianRecord::LEFT_NO_GUARDIAN );
		$withdrawn = new ConsentDecision( false, GuardianRecord::LEFT_WITHDRAWN );
		return [
			'consent counts and no record spares it' => [ $waits, true ],
			'a guardian took the agreement back, or 18 or over was wrong' => [ $withdrawn, true, true ],
			'used, with the writer\'s own yes' => [ new ConsentDecision( true, ConsentRule::USED_AUTHOR, 12 ), false ],
			'used, with consent a curator recorded' => [
				new ConsentDecision( true, ConsentRule::USED_RECORD, 12 ), false,
			],
			'used in opt-out mode' => [ new ConsentDecision( true, ConsentRule::USED_NOT_OPTED_OUT, 12 ), false ],
			'the writer said no' => [ new ConsentDecision( false, ConsentRule::LEFT_OPTED_OUT ), false ],
			'consent was withdrawn' => [ new ConsentDecision( false, ConsentRule::LEFT_WITHDRAWN ), false ],
			'no consent yet' => [ new ConsentDecision( false, ConsentRule::LEFT_NO_CONSENT ), false ],
			'another account said yes' => [ new ConsentDecision( false, ConsentRule::LEFT_NOT_AUTHOR ), false ],
			'a setting is not usable' => [ new ConsentDecision( false, ConsentRule::LEFT_SETTINGS ), false ],
			'not a proposal page' => [ new ConsentDecision( false, ProposalRule::LEFT_ELSEWHERE ), false ],
			'waits for review first' => [ new ConsentDecision( false, ProposalRule::LEFT_UNREVIEWED ), false ],
			'hidden from readers' => [ new ConsentDecision( false, ProposalRule::LEFT_HIDDEN ), false ],
		];
	}

	/**
	 * Only a proposal that ProposalPolicy leaves out for want of a guardian's
	 * record waits for one: not one it uses, nor one it leaves out for anything
	 * else, which a guardian's record would not let in. One whose record was
	 * withdrawn is told apart, since a guardian may have said no.
	 *
	 * @dataProvider provideDecisions
	 */
	public function testSelectsOnlyThoseThatWaitForTheRecord(
		ConsentDecision $decision, bool $waits, bool $withdrawn = false
	): void {
		$this->assertSame(
			$waits ? [ 7 => $withdrawn ] : [],
			WaitingList::select( [ 7 => 'WikithonResponse:Usulan' ], [ 7 => $decision ] )
		);
	}

	public function testSortsByTitle(): void {
		$waits = new ConsentDecision( false, GuardianRecord::LEFT_NO_GUARDIAN );
		$withdrawn = new ConsentDecision( false, GuardianRecord::LEFT_WITHDRAWN );
		$this->assertSame(
			[ 30 => false, 10 => true, 20 => false ],
			WaitingList::select(
				[
					10 => 'WikithonResponse:Usulan 2',
					20 => 'WikithonResponse:Usulan 3',
					30 => 'WikithonResponse:Usulan 10',
				],
				[ 10 => $withdrawn, 20 => $waits, 30 => $waits ]
			),
			'titles sort as text, as Special:BenangMerahConsent lists them'
		);
	}

	public function testLeavesOutPagesWithoutADecision(): void {
		$waits = new ConsentDecision( false, GuardianRecord::LEFT_NO_GUARDIAN );
		$this->assertSame(
			[ 5 => false ],
			WaitingList::select(
				[ 5 => 'WikithonResponse:A', 6 => 'WikithonResponse:B' ],
				[ 5 => $waits, 8 => $waits ]
			)
		);
		$this->assertSame( [], WaitingList::select( [], [] ) );
	}
}
