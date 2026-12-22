<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Consent;

use MediaWiki\Extension\BenangMerah\Consent\CategorySetting;
use MediaWiki\Extension\BenangMerah\Consent\ConsentDecision;
use MediaWiki\Extension\BenangMerah\Consent\ConsentHistory;
use MediaWiki\Extension\BenangMerah\Consent\ConsentLog;
use MediaWiki\Extension\BenangMerah\Consent\ConsentPolicy;
use MediaWiki\Extension\BenangMerah\Consent\ConsentRule;
use MediaWiki\Title\Title;
use PHPUnit\Framework\TestCase;

/**
 * ConsentPolicy reads the wiki through CategorySetting, ConsentLog and
 * ConsentHistory. Here they stand in for one proposal page, whose revisions
 * answered, when each was saved, whether they were in the consent category
 * (a yes) and in the opt-out category (a no).
 *
 * @covers \MediaWiki\Extension\BenangMerah\Consent\ConsentPolicy
 */
class ConsentPolicyTest extends TestCase {

	private const PAGE = 7;

	/** The page's first revision has this id, the next one the id after it */
	private const FIRST = 11;

	private const AUTHOR = 1;
	private const CLASSMATE = 2;

	/** What a revision answered: a yes, a no, both or neither */
	private const YES = [ 'Consent' => true, 'Opt-out' => false ];
	private const NO = [ 'Consent' => false, 'Opt-out' => true ];
	private const BOTH = [ 'Consent' => true, 'Opt-out' => true ];
	private const NEITHER = [ 'Consent' => false, 'Opt-out' => false ];

	/**
	 * @param string $mode
	 * @param array<int,array{0:int,1:array<string,bool>|null}> $revisions The page's
	 *  revisions, oldest first: who made each one, and what it answered, or null when
	 *  that cannot be told
	 * @param int|null $accepted Which of them a reviewer accepted, counted from 0, when
	 *  later edits wait for review
	 * @param array{0:string,1:int}|null $record The latest of the curators' records about
	 *  consent, and after which of the revisions it was made, counted from 0
	 * @param bool $linkedNo Whether the page's category links say no now
	 * @return ConsentDecision
	 */
	private function decide(
		string $mode, array $revisions, ?int $accepted = null, ?array $record = null, bool $linkedNo = false
	): ConsentDecision {
		$answers = [];
		$history = [];
		foreach ( $revisions as $index => [ $actor, $answer ] ) {
			$answers[self::FIRST + $index] = $answer;
			$history[] = [
				'id' => self::FIRST + $index, 'actor' => $actor, 'named' => true, 'time' => self::time( 2 * $index ),
			];
		}
		$said = static fn ( int $revId, string $category ): ?bool => $answers[$revId][$category] ?? null;

		$consentCategory = $this->category( 'Consent', [] );
		$optOutCategory = $this->category( 'Opt-out', $linkedNo ? [ self::PAGE => true ] : [] );
		$log = $this->createMock( ConsentLog::class );
		$log->method( 'getLatest' )->willReturn(
			$record === null ? [] : [ self::PAGE => [ $record[0], self::time( 2 * $record[1] + 1 ) ] ]
		);
		$consentHistory = $this->createMock( ConsentHistory::class );
		$consentHistory->method( 'isInCategory' )->willReturnCallback( $said );
		$consentHistory->method( 'latestInCategory' )->willReturnCallback(
			static fn ( array $latest, string $category ) => array_map(
				static fn ( int $revId ) => $said( $revId, $category ), $latest
			)
		);
		$consentHistory->method( 'getRevisions' )->willReturn( [ self::PAGE => $history ] );
		$page = new class( self::PAGE, (int)array_key_last( $answers ) ) {
			public function __construct( private int $id, private int $latest ) {
			}

			public function getArticleID(): int {
				return $this->id;
			}

			public function getLatestRevID(): int {
				return $this->latest;
			}
		};

		$policy = new ConsentPolicy( $mode, $consentCategory, $optOutCategory, $log, $consentHistory );
		$decisions = $policy->decide(
			[ $page ], $accepted === null ? [] : [ self::PAGE => self::FIRST + $accepted ]
		);
		$this->assertSame( [ self::PAGE ], array_keys( $decisions ) );
		return $decisions[self::PAGE];
	}

	/**
	 * @param int $second
	 * @return string That second of a day, in 14 digits
	 */
	private static function time( int $second ): string {
		return sprintf( '202601020304%02d', $second );
	}

	/**
	 * @param string $key
	 * @param array<int,true> $members The pages its category links put in it now
	 * @return CategorySetting
	 */
	private function category( string $key, array $members ): CategorySetting {
		if ( !class_exists( Title::class ) ) {
			// These tests run without MediaWiki, whose Title a setting gives its category as.
			class_alias( get_class( new class( '' ) {
				public function __construct( private string $key ) {
				}

				public function getDBkey(): string {
					return $this->key;
				}
			} ), Title::class );
		}
		$title = new Title( $key );
		$category = $this->createMock( CategorySetting::class );
		$category->method( 'getTitle' )->willReturnCallback( static fn () => $title );
		$category->method( 'getMembersAmong' )->willReturnCallback(
			static fn ( array $pageIds ) => array_intersect_key( $members, array_flip( $pageIds ) )
		);
		return $category;
	}

	public static function provideLinkedNo(): array {
		return [
			'an edit waits for review, opt-out mode' => [
				ConsentRule::OPT_OUT, true, null, true, false, ConsentRule::LEFT_OPTED_OUT,
			],
			'an edit waits for review, a curator recorded consent' => [
				ConsentRule::OPT_IN, true, [ ConsentRule::RECORD_CONSENT, 1 ], true, false,
				ConsentRule::LEFT_OPTED_OUT,
			],
			'no edit waits for review' => [
				ConsentRule::OPT_OUT, false, null, true, false, ConsentRule::LEFT_OPTED_OUT,
			],
			'an edit waits for review, the links say nothing' => [
				ConsentRule::OPT_OUT, true, null, false, true, ConsentRule::USED_NOT_OPTED_OUT,
			],
		];
	}

	/**
	 * The page's category links say no now, as after a template change, though
	 * no revision recorded a no when it was saved: a no always wins, also while
	 * an edit waits for review.
	 *
	 * @dataProvider provideLinkedNo
	 */
	public function testLinkedNo(
		string $mode, bool $pending, ?array $record, bool $linkedNo, bool $used, string $reason
	): void {
		$decision = $this->decide(
			$mode,
			[ [ self::AUTHOR, self::NEITHER ], [ self::AUTHOR, self::NEITHER ] ],
			$pending ? 0 : null,
			$record,
			$linkedNo
		);
		$this->assertSame( $used, $decision->used );
		$this->assertSame( $reason, $decision->reason );
	}

	public static function provideTakenBack(): array {
		$author = self::AUTHOR;
		$other = self::CLASSMATE;
		return [
			'the author said yes' => [ [ [ $author, self::YES ] ], true ],
			"another editor's typo fix keeps the author's yes" => [
				[ [ $author, self::YES ], [ $other, self::YES ] ], true,
			],
			'the author takes the yes away' => [ [ [ $author, self::YES ], [ $author, self::NEITHER ] ], false ],
			'the author says no' => [ [ [ $author, self::YES ], [ $author, self::NO ] ], false ],
			'the author takes the yes away and another editor puts it back' => [
				[ [ $author, self::YES ], [ $author, self::NEITHER ], [ $other, self::YES ] ], false,
			],
			'the author says no and another editor makes it a yes again' => [
				[ [ $author, self::YES ], [ $author, self::NO ], [ $other, self::YES ] ], false,
			],
			'the author adds a no next to the yes and another editor takes the no off' => [
				[ [ $author, self::YES ], [ $author, self::BOTH ], [ $other, self::YES ] ], false,
			],
			'the author says no, then yes again' => [
				[ [ $author, self::YES ], [ $author, self::NO ], [ $author, self::YES ] ], true,
			],
			'the author says no and yes again, with a typo fix by another editor between them' => [
				[ [ $author, self::YES ], [ $author, self::NO ], [ $other, self::NO ], [ $author, self::YES ] ], true,
			],
			'an answer that cannot be told, before another editor\'s yes' => [
				[ [ $author, self::YES ], [ $author, null ], [ $other, self::YES ] ], false,
			],
		];
	}

	/**
	 * Only the author gives the yes back once they took it away or said no.
	 *
	 * @dataProvider provideTakenBack
	 */
	public function testOnlyTheAuthorGivesTheYesBack( array $revisions, bool $used ): void {
		$this->assertSame( $used, $this->decide( ConsentRule::OPT_IN, $revisions )->used );
	}

	/**
	 * The same holds while the edits after the first one wait for review: they
	 * give no yes, but what the author took back in one of them stays taken
	 * back, whoever edits next.
	 *
	 * @dataProvider provideTakenBack
	 */
	public function testNorInEditsThatWaitForReview( array $revisions, bool $used ): void {
		if ( count( $revisions ) < 2 ) {
			$revisions[] = $revisions[0];
		}
		$this->assertSame( $used, $this->decide( ConsentRule::OPT_IN, $revisions, 0 )->used );
	}

	public static function provideAfterARecord(): array {
		$author = self::AUTHOR;
		$other = self::CLASSMATE;
		$first = [ $author, self::NEITHER ];
		return [
			'consent recorded, nothing since' => [ [ $first ], 0, true ],
			'an edit that says nothing' => [ [ $first, [ $other, self::NEITHER ] ], 0, true ],
			'the author says no' => [ [ $first, [ $author, self::NO ] ], 0, false ],
			'the author says no and another editor takes the no off' => [
				[ $first, [ $author, self::NO ], [ $other, self::NEITHER ] ], 0, false,
			],
			'the author says no and another editor makes it a yes' => [
				[ $first, [ $author, self::NO ], [ $other, self::YES ] ], 0, false,
			],
			'the no taken off by another editor, then an edit by the author' => [
				[ $first, [ $author, self::NO ], [ $other, self::NEITHER ], [ $author, self::NEITHER ] ], 0, false,
			],
			'the author says no and takes it off again' => [
				[ $first, [ $author, self::NO ], [ $author, self::NEITHER ] ], 0, true,
			],
			'the no taken off by another editor, then a yes by the author' => [
				[ $first, [ $author, self::NO ], [ $other, self::NEITHER ], [ $author, self::YES ] ], 0, true,
			],
			'a curator records consent again after all that' => [
				[ $first, [ $author, self::NO ], [ $other, self::NEITHER ] ], 2, true,
			],
			'a no said before the record, taken off after it' => [
				[ [ $author, self::NO ], [ $other, self::NEITHER ] ], 0, true,
			],
			'an answer that cannot be told' => [ [ $first, [ $other, null ], [ $other, self::NEITHER ] ], 0, false ],
		];
	}

	/**
	 * A curator recorded consent given outside the wiki. A no that the page says
	 * later ends that record: only the author, or a newer record, gives the
	 * consent again.
	 *
	 * @dataProvider provideAfterARecord
	 */
	public function testANoEndsAnOlderRecord( array $revisions, int $recordedAfter, bool $used ): void {
		$record = [ ConsentRule::RECORD_CONSENT, $recordedAfter ];
		$this->assertSame( $used, $this->decide( ConsentRule::OPT_IN, $revisions, null, $record )->used );
	}

	public function testANoInAnEditThatWaitsEndsAnOlderRecord(): void {
		$revisions = [
			[ self::AUTHOR, self::NEITHER ], [ self::AUTHOR, self::NO ], [ self::CLASSMATE, self::NEITHER ],
		];
		$record = [ ConsentRule::RECORD_CONSENT, 0 ];
		$this->assertFalse( $this->decide( ConsentRule::OPT_IN, $revisions, 0, $record )->used );
	}

	public function testARecordedWithdrawalLasts(): void {
		$record = [ ConsentRule::RECORD_WITHDRAW, 0 ];
		$revisions = [ [ self::AUTHOR, self::YES ], [ self::AUTHOR, self::YES ] ];
		foreach ( [ ConsentRule::OPT_IN, ConsentRule::OPT_OUT ] as $mode ) {
			$decision = $this->decide( $mode, $revisions, null, $record );
			$this->assertFalse( $decision->used, "in $mode mode" );
			$this->assertSame( ConsentRule::LEFT_WITHDRAWN, $decision->reason );
		}
	}
}
