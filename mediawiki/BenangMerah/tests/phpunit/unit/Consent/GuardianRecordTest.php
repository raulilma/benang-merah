<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Consent;

use MediaWiki\Extension\BenangMerah\Consent\AgeBands;
use MediaWiki\Extension\BenangMerah\Consent\ConsentDecision;
use MediaWiki\Extension\BenangMerah\Consent\ConsentLog;
use MediaWiki\Extension\BenangMerah\Consent\ConsentRule;
use MediaWiki\Extension\BenangMerah\Consent\GuardianRecord;
use PHPUnit\Framework\TestCase;

/**
 * @covers \MediaWiki\Extension\BenangMerah\Consent\GuardianRecord
 */
class GuardianRecordTest extends TestCase {

	private const AUTHOR = 1;
	private const CLASSMATE = 2;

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
			'18 or over, as a form may offer it' => [ '18 or over', true ],
			'18 ke atas, in Indonesian' => [ '18 tahun ke atas', true ],
			'18 atau lebih' => [ '18 atau lebih', true ],
			'and older' => [ '21 and older', true ],
			'17 or over is not' => [ '17 or over', false ],
			'18 or under is not' => [ '18 or under', false ],
			'under 18, as a form may offer it' => [ 'under 18', false ],
			'di bawah 18' => [ 'di bawah 18 tahun', false ],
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

	public static function provideBands(): array {
		return [
			'under 18' => [ [ '16-17' ], false ],
			'no age band counts as under 18' => [ [], false ],
			'an adult' => [ [ '18-19' ], true ],
			'one minor among two values is enough' => [ [ '18-19', '17' ], false ],
			'two adult values' => [ [ '18-19', '18+' ], true ],
		];
	}

	/**
	 * @dataProvider provideBands
	 */
	public function testBandsAreAdult( array $bands, bool $adult ): void {
		$this->assertSame( $adult, GuardianRecord::bandsAreAdult( $bands ) );
	}

	public static function provideNeeded(): array {
		return [
			'under 18 by default' => [ GuardianRecord::UNDER18, false, true ],
			'an adult needs none' => [ GuardianRecord::UNDER18, true, false ],
			'every proposal' => [ GuardianRecord::ALL, true, true ],
			'no proposal' => [ GuardianRecord::NONE, false, false ],
		];
	}

	/**
	 * @dataProvider provideNeeded
	 */
	public function testIsNeeded( string $mode, bool $adult, bool $needed ): void {
		$this->assertSame( $needed, GuardianRecord::isNeeded( $mode, $adult ) );
	}

	/**
	 * @param int ...$actors Who made each revision, oldest first; the ids are 1, 2, 3...
	 * @return array<int,array{id:int,actor:int,named:bool}>
	 */
	private static function history( int ...$actors ): array {
		$revisions = [];
		foreach ( $actors as $index => $actor ) {
			$revisions[] = [ 'id' => $index + 1, 'actor' => $actor, 'named' => true ];
		}
		return $revisions;
	}

	/**
	 * @param array<int,bool|null> $answers What each revision gave, by id: true for a band of 18
	 *  or over, false for one under 18 or none, null when it cannot be told
	 * @return callable(int):?bool
	 */
	private static function gave( array $answers ): callable {
		return static fn ( int $id ) => $answers[$id] ?? null;
	}

	public static function provideAdultByBand(): array {
		$author = self::AUTHOR;
		$other = self::CLASSMATE;
		return [
			'the author gave 18 or over' => [ [ $author ], 1, [ 1 => true ], true ],
			"the author's later edits keep it" => [ [ $author, $author ], 2, [ 1 => true, 2 => true ], true ],
			"another editor's edit that keeps the author's band" => [
				[ $author, $other ], 2, [ 1 => true, 2 => true ], true,
			],
			'the author gave a band under 18, or none' => [ [ $author ], 1, [ 1 => false ], false ],
			'another editor changes a band under 18 to 18 or over' => [
				[ $author, $other ], 2, [ 1 => false, 2 => true ], false,
			],
			'another editor adds a band the author did not give' => [
				[ $author, $other, $author ], 3, [ 1 => false, 2 => true, 3 => true ], false,
			],
			'nor does the author, once a band under 18 was given: it goes one way' => [
				[ $author, $author ], 2, [ 1 => false, 2 => true ], false,
			],
			'another editor gives a band under 18: it fails safe' => [
				[ $author, $other ], 2, [ 1 => true, 2 => false ], false,
			],
			'a band under 18 given back by the author still counts' => [
				[ $author, $other, $author ], 3, [ 1 => true, 2 => false, 3 => true ], false,
			],
			'a band under 18 in an edit that waits for review counts at once' => [
				[ $author, $other ], 1, [ 1 => true, 2 => false ], false,
			],
			'18 or over in an edit that waits for review is not needed' => [
				[ $author, $author ], 1, [ 1 => true, 2 => true ], true,
			],
			'a revision whose answer is not recorded counts as none' => [
				[ $author, $author ], 2, [ 2 => true ], false,
			],
			'the revision whose words are used must be among them' => [
				[ $author ], 7, [ 1 => true ], false,
			],
			'no revisions' => [ [], 1, [], false ],
		];
	}

	/**
	 * @dataProvider provideAdultByBand
	 */
	public function testIsAdultByBand( array $actors, int $used, array $answers, bool $adult ): void {
		$this->assertSame(
			$adult,
			GuardianRecord::isAdultByBand( self::history( ...$actors ), $used, self::gave( $answers ) )
		);
	}

	public function testOnlyANamedAuthorsBandCounts(): void {
		$revisions = [ [ 'id' => 1, 'actor' => self::AUTHOR, 'named' => false ] ];
		$this->assertFalse(
			GuardianRecord::isAdultByBand( $revisions, 1, self::gave( [ 1 => true ] ) ),
			'a band given from an IP address or a temporary account does not spare the record'
		);
		$revisions = [
			[ 'id' => 1, 'actor' => self::AUTHOR, 'named' => true ],
			[ 'id' => 2, 'actor' => self::CLASSMATE, 'named' => false ],
		];
		$this->assertTrue(
			GuardianRecord::isAdultByBand( $revisions, 2, self::gave( [ 1 => true, 2 => true ] ) ),
			"a later edit from an IP address that keeps the named author's band changes nothing"
		);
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
		$this->assertSame( $used, GuardianRecord::decide( $used, true, GuardianRecord::RECORD_ADULT ),
			'a record that the writer is 18 or over lets it be used the same way' );
		$this->assertSame( $left, GuardianRecord::decide( $left, true, GuardianRecord::RECORD_ADULT ),
			"nor does a record of 18 or over stand in for the writer's consent" );

		$decision = GuardianRecord::decide( $used, true, null );
		$this->assertFalse( $decision->used, 'without a guardian it waits' );
		$this->assertSame( GuardianRecord::LEFT_NO_GUARDIAN, $decision->reason );

		$this->assertSame( $left, GuardianRecord::decide( $left, false, GuardianRecord::RECORD_WITHDRAW ),
			'what consent alone left out keeps its reason' );
	}

	public static function provideRecords(): array {
		$used = null;
		$waits = GuardianRecord::LEFT_NO_GUARDIAN;
		$refused = GuardianRecord::LEFT_WITHDRAWN;
		return [
			'a writer under 18 waits' => [ GuardianRecord::UNDER18, false, null, $waits ],
			'until a guardian agrees' => [ GuardianRecord::UNDER18, false, GuardianRecord::RECORD, $used ],
			'and not once the agreement is withdrawn' => [
				GuardianRecord::UNDER18, false, GuardianRecord::RECORD_WITHDRAW, $refused,
			],
			'an age band of 18 or over spares the record' => [ GuardianRecord::UNDER18, true, null, $used ],
			'but not once a curator records that the writer is not 18 or over after all' => [
				GuardianRecord::UNDER18, true, GuardianRecord::RECORD_WITHDRAW, $refused,
			],
			'until a guardian agrees, whatever the band' => [
				GuardianRecord::UNDER18, true, GuardianRecord::RECORD, $used,
			],
			'every proposal waits' => [ GuardianRecord::ALL, true, null, $waits ],
			'every proposal, one whose agreement is withdrawn' => [
				GuardianRecord::ALL, true, GuardianRecord::RECORD_WITHDRAW, $refused,
			],
			'no proposal waits' => [ GuardianRecord::NONE, false, null, $used ],
			'but a guardian who takes the agreement back is heard there too' => [
				GuardianRecord::NONE, false, GuardianRecord::RECORD_WITHDRAW, $refused,
			],
			'and a later agreement as well' => [ GuardianRecord::NONE, false, GuardianRecord::RECORD, $used ],
		];
	}

	/**
	 * A recorded withdrawal is a no, which always wins: no age band on the page
	 * and no setting outweighs it, only a later record.
	 *
	 * @dataProvider provideRecords
	 */
	public function testApply( string $mode, bool $adultByBand, ?string $record, ?string $left ): void {
		$log = $this->createMock( ConsentLog::class );
		$log->method( 'getLatestGuardian' )->willReturn( $record === null ? [] : [ 7 => $record ] );
		$ageBands = $this->createMock( AgeBands::class );
		$ageBands->method( 'adultPages' )->willReturn( $adultByBand ? [ 7 => true ] : [] );
		$page = new class {
			public function getLatestRevID(): int {
				return 12;
			}
		};
		$consent = new ConsentDecision( true, ConsentRule::USED_AUTHOR );

		$decision = ( new GuardianRecord( $mode, $log, $ageBands ) )->apply( [ 7 => $consent ], [ 7 => $page ], [] )[7];

		$this->assertSame( $left === null, $decision->used );
		$this->assertSame( $left ?? ConsentRule::USED_AUTHOR, $decision->reason );
	}

	public function testSpares(): void {
		$this->assertTrue( GuardianRecord::spares( GuardianRecord::RECORD ) );
		$this->assertTrue( GuardianRecord::spares( GuardianRecord::RECORD_ADULT ) );
		$this->assertFalse( GuardianRecord::spares( GuardianRecord::RECORD_WITHDRAW ),
			'a withdrawal takes back either record' );
		$this->assertFalse( GuardianRecord::spares( null ) );
		$this->assertFalse( GuardianRecord::spares( ConsentRule::RECORD_CONSENT ),
			"the writer's own consent is not a guardian's" );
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
