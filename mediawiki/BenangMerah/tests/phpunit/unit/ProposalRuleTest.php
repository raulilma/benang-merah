<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit;

use LogicException;
use MediaWiki\Extension\BenangMerah\Consent\ConsentDecision;
use MediaWiki\Extension\BenangMerah\Consent\ConsentRule;
use MediaWiki\Extension\BenangMerah\ProposalRule;
use PHPUnit\Framework\TestCase;

/**
 * @covers \MediaWiki\Extension\BenangMerah\ProposalRule
 */
class ProposalRuleTest extends TestCase {

	/** Namespaces of a wiki like the development wiki, by number and by name. */
	private const NUMBERS = [ 0, 2, 3002 ];
	private const NAMES = [ '' => 0, 'User' => 2, 'Pengguna' => 2, 'WikithonResponse' => 3002 ];

	/**
	 * @param int|string $entry
	 * @return int|null
	 */
	public static function index( $entry ): ?int {
		if ( is_int( $entry ) ) {
			return in_array( $entry, self::NUMBERS, true ) ? $entry : null;
		}
		return self::NAMES[$entry] ?? null;
	}

	public static function provideNamespaces(): array {
		return [
			'the default, the main namespace' => [ [ 0 ], [ [ 0 ], [] ] ],
			'numbers' => [ [ 3002, 2 ], [ [ 3002, 2 ], [] ] ],
			'names, in English or the wiki\'s language' => [
				[ 'WikithonResponse', 'Pengguna' ], [ [ 3002, 2 ], [] ] ],
			'the main namespace by its empty name' => [ [ '' ], [ [ 0 ], [] ] ],
			'each namespace once, however it is named' => [
				[ 3002, 'WikithonResponse', 2, 'User' ], [ [ 3002, 2 ], [] ] ],
			'a name this wiki does not have' => [ [ 3002, 'Usulan' ], [ [ 3002 ], [ 'Usulan' ] ] ],
			'a number this wiki does not have' => [ [ 3004 ], [ [], [ '3004' ] ] ],
			'Special, which holds no pages' => [ [ -1 ], [ [], [ '-1' ] ] ],
			'a number written as text is a name' => [ [ '3002' ], [ [], [ '3002' ] ] ],
			'entries that are neither numbers nor names' => [
				[ true, null, 1.5, [ 0 ] ], [ [], [ 'boolean', 'NULL', 'double', 'array' ] ] ],
			'keys do not count, only values' => [
				[ 'User' => 3002, 2 => 'WikithonResponse' ], [ [ 3002 ], [] ] ],
			'an empty list' => [ [], null ],
			'one number, not in a list' => [ 3002, null ],
			'one name, not in a list' => [ 'WikithonResponse', null ],
			'null' => [ null, null ],
			'false' => [ false, null ],
		];
	}

	/**
	 * @dataProvider provideNamespaces
	 * @param mixed $setting
	 * @param array|null $expected
	 */
	public function testNamespaces( $setting, ?array $expected ): void {
		$this->assertSame( $expected, ProposalRule::namespaces( $setting, [ self::class, 'index' ] ) );
	}

	public static function provideReviews(): array {
		return [
			// reviewed revision, latest revision, same text => reason, text compared
			'the wiki does not review the page' => [ null, 12, false, null, false ],
			'no revision was accepted yet' => [ 0, 12, true, ProposalRule::LEFT_UNREVIEWED, false ],
			'a revision id that cannot be one' => [ -3, 12, true, ProposalRule::LEFT_UNREVIEWED, false ],
			'the latest revision was accepted' => [ 12, 12, false, null, false ],
			'an older revision was accepted and the page changed since' => [
				10, 12, false, ProposalRule::LEFT_CHANGED, true ],
			'an older revision was accepted, and the change was undone' => [ 10, 12, true, null, true ],
		];
	}

	/**
	 * @dataProvider provideReviews
	 */
	public function testReview(
		?int $reviewed,
		int $latest,
		bool $sameText,
		?string $expected,
		bool $compared
	): void {
		$asked = false;
		$reason = ProposalRule::review( $reviewed, $latest, static function () use ( &$asked, $sameText ) {
			$asked = true;
			return $sameText;
		} );
		$this->assertSame( $expected, $reason );
		$this->assertSame( $compared, $asked, 'whether the texts of two revisions were compared' );
	}

	public static function provideDecisions(): array {
		$author = new ConsentDecision( true, ConsentRule::USED_AUTHOR );
		$noConsent = new ConsentDecision( false, ConsentRule::LEFT_NO_CONSENT );
		$optedOut = new ConsentDecision( false, ConsentRule::LEFT_OPTED_OUT );
		$unreviewed = ProposalRule::LEFT_UNREVIEWED;
		$changed = ProposalRule::LEFT_CHANGED;
		return [
			// proposal page, consent, review => used, reason
			'a proposal its author said yes to, on a page nobody reviews' => [
				true, $author, null, true, ConsentRule::USED_AUTHOR ],
			'a user page that says yes' => [ false, $author, null, false, ProposalRule::LEFT_ELSEWHERE ],
			'a user page, whatever else holds' => [
				false, $optedOut, $unreviewed, false, ProposalRule::LEFT_ELSEWHERE ],
			'a page that is not a proposal page, never asked about consent' => [
				false, null, null, false, ProposalRule::LEFT_ELSEWHERE ],
			'a proposal never reviewed' => [ true, $author, $unreviewed, false, $unreviewed ],
			'a proposal changed since its review' => [ true, $author, $changed, false, $changed ],
			'no consent, before any review' => [ true, $noConsent, $unreviewed, false, ConsentRule::LEFT_NO_CONSENT ],
			'a no, before any review' => [ true, $optedOut, $changed, false, ConsentRule::LEFT_OPTED_OUT ],
			'a proposal page without a consent answer' => [ true, null, null, false, ConsentRule::LEFT_MISSING ],
		];
	}

	/**
	 * @dataProvider provideDecisions
	 */
	public function testDecide(
		bool $isProposal,
		?ConsentDecision $consent,
		?string $review,
		bool $used,
		string $reason
	): void {
		$decision = ProposalRule::decide( $isProposal, $consent, $review );
		$this->assertSame( [ $used, $reason ], [ $decision->used, $decision->reason ] );
	}

	public function testLeftOutReasons(): void {
		$this->assertSame(
			ConsentRule::leftOutReasons( ConsentRule::OPT_IN ),
			ProposalRule::leftOutReasons( ConsentRule::OPT_IN, false ),
			'without a review extension, the reasons are those of consent'
		);
		$this->assertSame(
			[ ConsentRule::LEFT_OPTED_OUT, ConsentRule::LEFT_WITHDRAWN, ConsentRule::LEFT_NO_CONSENT,
				ConsentRule::LEFT_NOT_AUTHOR, ProposalRule::LEFT_UNREVIEWED, ProposalRule::LEFT_CHANGED ],
			ProposalRule::leftOutReasons( ConsentRule::OPT_IN, true )
		);
		$this->assertSame(
			[ ConsentRule::LEFT_OPTED_OUT, ConsentRule::LEFT_WITHDRAWN, ProposalRule::LEFT_UNREVIEWED,
				ProposalRule::LEFT_CHANGED ],
			ProposalRule::leftOutReasons( ConsentRule::OPT_OUT, true )
		);
		$this->assertNotContains(
			ProposalRule::LEFT_ELSEWHERE,
			ProposalRule::leftOutReasons( ConsentRule::OPT_IN, true ),
			'a page that is not a proposal page is counted on its own'
		);
	}

	public function testIndexIsAskedOnlyAboutNumbersAndNames(): void {
		$result = ProposalRule::namespaces( [ 3002, 'User', false, [ 2 ] ], static function ( $entry ): ?int {
			if ( !is_int( $entry ) && !is_string( $entry ) ) {
				throw new LogicException( 'asked about ' . gettype( $entry ) );
			}
			return self::index( $entry );
		} );
		$this->assertSame( [ [ 3002, 2 ], [ 'boolean', 'array' ] ], $result );
	}
}
