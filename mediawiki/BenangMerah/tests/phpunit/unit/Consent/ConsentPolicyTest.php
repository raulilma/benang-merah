<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Consent;

use MediaWiki\Extension\BenangMerah\Consent\CategorySetting;
use MediaWiki\Extension\BenangMerah\Consent\ConsentHistory;
use MediaWiki\Extension\BenangMerah\Consent\ConsentLog;
use MediaWiki\Extension\BenangMerah\Consent\ConsentPolicy;
use MediaWiki\Extension\BenangMerah\Consent\ConsentRule;
use PHPUnit\Framework\TestCase;

/**
 * ConsentPolicy reads the wiki through CategorySetting, ConsentLog and
 * ConsentHistory. Here they stand in for one proposal page, each of whose
 * revisions answered, when it was saved, that it was in neither category.
 *
 * @covers \MediaWiki\Extension\BenangMerah\Consent\ConsentPolicy
 */
class ConsentPolicyTest extends TestCase {

	private const PAGE = 7;

	private const ACCEPTED = 11;

	private const LATEST = 12;

	public static function provideLinkedNo(): array {
		return [
			'an edit waits for review, opt-out mode' => [
				ConsentRule::OPT_OUT, true, null, true, false, ConsentRule::LEFT_OPTED_OUT,
			],
			'an edit waits for review, a curator recorded consent' => [
				ConsentRule::OPT_IN, true, ConsentRule::RECORD_CONSENT, true, false, ConsentRule::LEFT_OPTED_OUT,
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
		string $mode, bool $pending, ?string $record, bool $linkedNo, bool $used, string $reason
	): void {
		$consent = $this->createMock( CategorySetting::class );
		$consent->method( 'getMembersAmong' )->willReturn( [] );
		$optOut = $this->createMock( CategorySetting::class );
		$optOut->method( 'getMembersAmong' )->willReturnCallback(
			static fn ( array $pageIds ) => $linkedNo && in_array( self::PAGE, $pageIds, true )
				? [ self::PAGE => true ]
				: []
		);
		$log = $this->createMock( ConsentLog::class );
		$log->method( 'getLatest' )->willReturn( $record === null ? [] : [ self::PAGE => $record ] );
		$history = $this->createMock( ConsentHistory::class );
		// Every revision recorded, when it was saved, that it was in neither category.
		$history->method( 'isInCategory' )->willReturn( false );
		$history->method( 'latestInCategory' )->willReturnCallback(
			static fn ( array $latest ) => array_fill_keys( array_keys( $latest ), false )
		);
		$history->method( 'getRevisions' )->willReturn( [] );
		$page = new class( self::PAGE, self::LATEST ) {
			public function __construct( private int $id, private int $latest ) {
			}

			public function getArticleID(): int {
				return $this->id;
			}

			public function getLatestRevID(): int {
				return $this->latest;
			}
		};

		$policy = new ConsentPolicy( $mode, $consent, $optOut, $log, $history );
		$decisions = $policy->decide( [ $page ], $pending ? [ self::PAGE => self::ACCEPTED ] : [] );

		$this->assertSame( [ self::PAGE ], array_keys( $decisions ) );
		$this->assertSame( $used, $decisions[self::PAGE]->used );
		$this->assertSame( $reason, $decisions[self::PAGE]->reason );
	}
}
