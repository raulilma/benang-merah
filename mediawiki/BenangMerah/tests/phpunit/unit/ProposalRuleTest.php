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

	public static function provideRevisions(): array {
		$flagged = 'FlaggedRevs';
		$approved = 'Approved Revs';
		return [
			// what each extension that reviews the page accepted, latest revision => revision used
			'the wiki does not review the page: its latest revision' => [ [], 12, 12 ],
			'no revision was accepted yet' => [ [ $approved => 0 ], 12, ProposalRule::LEFT_UNREVIEWED ],
			'a revision id that cannot be one' => [ [ $flagged => -3 ], 12, ProposalRule::LEFT_UNREVIEWED ],
			'the latest revision was accepted' => [ [ $approved => 12 ], 12, 12 ],
			'a later edit waits for review: the accepted revision, not the latest' => [
				[ $flagged => 10 ], 12, 10 ],
			'an undone edit: still the accepted revision, whose words are the same' => [
				[ $approved => 10 ], 14, 10 ],
			'both extensions accepted the same revision' => [ [ $flagged => 10, $approved => 10 ], 12, 10 ],
			'two extensions accepted different revisions: none is accepted by both' => [
				[ $flagged => 12, $approved => 10 ], 12, ProposalRule::LEFT_UNREVIEWED ],
			'one of two extensions accepted nothing yet' => [
				[ $flagged => 10, $approved => 0 ], 12, ProposalRule::LEFT_UNREVIEWED ],
		];
	}

	/**
	 * @dataProvider provideRevisions
	 * @param array<string,int> $accepted
	 * @param int $latest
	 * @param int|string $expected
	 */
	public function testRevision( array $accepted, int $latest, $expected ): void {
		$this->assertSame( $expected, ProposalRule::revision( $accepted, $latest ) );
	}

	public static function provideHidden(): array {
		// RevisionRecord::DELETED_TEXT, DELETED_COMMENT, DELETED_USER and DELETED_RESTRICTED
		$text = 1;
		$comment = 2;
		$user = 4;
		$suppressed = 8;
		return [
			'nothing hidden' => [ 0, false ],
			'only the edit summary hidden' => [ $comment, false ],
			'only the user name hidden' => [ $user, false ],
			'the text hidden' => [ $text, true ],
			'the text and everything else hidden' => [ $text | $comment | $user, true ],
			'the text suppressed' => [ $text | $suppressed, true ],
			'only the user name, but suppressed' => [ $user | $suppressed, true ],
			'only the edit summary, but suppressed' => [ $comment | $suppressed, true ],
		];
	}

	/**
	 * @dataProvider provideHidden
	 */
	public function testIsHidden( int $deleted, bool $expected ): void {
		$this->assertSame( $expected, ProposalRule::isHidden( $deleted ) );
	}

	public static function provideDecisions(): array {
		$author = new ConsentDecision( true, ConsentRule::USED_AUTHOR );
		$record = new ConsentDecision( true, ConsentRule::USED_RECORD );
		$noConsent = new ConsentDecision( false, ConsentRule::LEFT_NO_CONSENT );
		$optedOut = new ConsentDecision( false, ConsentRule::LEFT_OPTED_OUT );
		$unreviewed = ProposalRule::LEFT_UNREVIEWED;
		$hidden = ProposalRule::LEFT_HIDDEN;
		return [
			// proposal page, revision, consent, accepted, pending => used, reason, revision, accepted, pending
			'a proposal its author said yes to, on a page nobody reviews' => [
				true, 12, $author, false, false, [ true, ConsentRule::USED_AUTHOR, 12, false, false ] ],
			'a proposal a reviewer accepted as it is now' => [
				true, 12, $author, true, false, [ true, ConsentRule::USED_AUTHOR, 12, true, false ] ],
			'a proposal whose later edit waits for review: its accepted revision' => [
				true, 10, $author, true, true, [ true, ConsentRule::USED_AUTHOR, 10, true, true ] ],
			'consent a curator recorded, while an edit waits' => [
				true, 10, $record, true, true, [ true, ConsentRule::USED_RECORD, 10, true, true ] ],
			'a page nobody reviews never waits' => [
				true, 12, $author, false, true, [ true, ConsentRule::USED_AUTHOR, 12, false, false ] ],
			'a user page that says yes' => [
				false, 12, $author, false, false, [ false, ProposalRule::LEFT_ELSEWHERE, 0, false, false ] ],
			'a user page, whatever else holds' => [
				false, $unreviewed, $optedOut, false, false, [ false, ProposalRule::LEFT_ELSEWHERE, 0, false, false ] ],
			'a page that is not a proposal page, never asked about anything else' => [
				false, null, null, false, false, [ false, ProposalRule::LEFT_ELSEWHERE, 0, false, false ] ],
			'a proposal never reviewed, before its consent is asked' => [
				true, $unreviewed, null, false, false, [ false, $unreviewed, 0, false, false ] ],
			'a proposal whose revision is hidden' => [
				true, $hidden, null, false, false, [ false, $hidden, 0, false, false ] ],
			'no consent on the accepted revision' => [
				true, 10, $noConsent, true, true, [ false, ConsentRule::LEFT_NO_CONSENT, 0, false, false ] ],
			'a no, while an edit waits for review' => [
				true, 10, $optedOut, true, true, [ false, ConsentRule::LEFT_OPTED_OUT, 0, false, false ] ],
			'a proposal page without a consent answer' => [
				true, 12, null, false, false, [ false, ConsentRule::LEFT_MISSING, 0, false, false ] ],
			'a proposal page without a revision' => [
				true, 0, $author, false, false, [ false, ConsentRule::LEFT_MISSING, 0, false, false ] ],
		];
	}

	/**
	 * @dataProvider provideDecisions
	 * @param bool $isProposal
	 * @param int|string|null $revision
	 * @param ConsentDecision|null $consent
	 * @param bool $accepted
	 * @param bool $pending
	 * @param array $expected
	 */
	public function testDecide(
		bool $isProposal,
		$revision,
		?ConsentDecision $consent,
		bool $accepted,
		bool $pending,
		array $expected
	): void {
		$decision = ProposalRule::decide( $isProposal, $revision, $consent, $accepted, $pending );
		$this->assertSame(
			$expected,
			[ $decision->used, $decision->reason, $decision->revision, $decision->accepted, $decision->pending ]
		);
	}

	public function testLeftOutReasons(): void {
		$this->assertSame(
			ConsentRule::leftOutReasons( ConsentRule::OPT_IN ),
			ProposalRule::leftOutReasons( ConsentRule::OPT_IN, false ),
			'without a review extension, the reasons are those of consent'
		);
		$this->assertSame(
			[ ConsentRule::LEFT_OPTED_OUT, ConsentRule::LEFT_WITHDRAWN, ConsentRule::LEFT_NO_CONSENT,
				ConsentRule::LEFT_NOT_AUTHOR, ProposalRule::LEFT_UNREVIEWED, ProposalRule::LEFT_HIDDEN ],
			ProposalRule::leftOutReasons( ConsentRule::OPT_IN, true )
		);
		$this->assertSame(
			[ ConsentRule::LEFT_OPTED_OUT, ConsentRule::LEFT_WITHDRAWN, ProposalRule::LEFT_UNREVIEWED,
				ProposalRule::LEFT_HIDDEN ],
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
