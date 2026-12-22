<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\Consent;

use LogicException;
use MediaWiki\Extension\BenangMerah\Consent\ConsentDecision;
use MediaWiki\Extension\BenangMerah\Consent\ConsentRule;
use PHPUnit\Framework\TestCase;

/**
 * @covers \MediaWiki\Extension\BenangMerah\Consent\ConsentRule
 * @covers \MediaWiki\Extension\BenangMerah\Consent\ConsentDecision
 */
class ConsentRuleTest extends TestCase {

	/** The actor ids of the users in these histories. */
	private const AUTHOR = 1;
	private const OTHER = 2;
	private const CURATOR = 3;

	public static function provideModes(): array {
		return [
			'opt-in' => [ 'opt-in', ConsentRule::OPT_IN ],
			'opt-out' => [ 'opt-out', ConsentRule::OPT_OUT ],
			'another word' => [ 'opt-maybe', null ],
			'a capital letter' => [ 'Opt-in', null ],
			'no hyphen' => [ 'optin', null ],
			'spaces around it' => [ ' opt-in ', null ],
			'empty' => [ '', null ],
			'null' => [ null, null ],
			'true' => [ true, null ],
			'a list' => [ [ 'opt-in' ], null ],
		];
	}

	/**
	 * @dataProvider provideModes
	 * @param mixed $setting
	 * @param string|null $expected
	 */
	public function testMode( $setting, ?string $expected ): void {
		$this->assertSame( $expected, ConsentRule::mode( $setting ) );
	}

	public function testLeftOutReasons(): void {
		$this->assertSame(
			[ ConsentRule::LEFT_OPTED_OUT, ConsentRule::LEFT_WITHDRAWN, ConsentRule::LEFT_NO_CONSENT,
				ConsentRule::LEFT_NOT_AUTHOR ],
			ConsentRule::leftOutReasons( ConsentRule::OPT_IN )
		);
		$this->assertSame(
			[ ConsentRule::LEFT_OPTED_OUT, ConsentRule::LEFT_WITHDRAWN ],
			ConsentRule::leftOutReasons( ConsentRule::OPT_OUT )
		);
	}

	public static function provideDecisions(): array {
		$in = ConsentRule::OPT_IN;
		$out = ConsentRule::OPT_OUT;
		$consent = ConsentRule::RECORD_CONSENT;
		$withdraw = ConsentRule::RECORD_WITHDRAW;
		return [
			// mode, opted out, curator's record, says yes, yes by author => used, reason, author asked
			'opt-in: the author said yes' => [ $in, false, null, true, true, true, ConsentRule::USED_AUTHOR, true ],
			'opt-in: someone else said yes' => [
				$in, false, null, true, false, false, ConsentRule::LEFT_NOT_AUTHOR, true ],
			'opt-in: nobody said yes' => [ $in, false, null, false, true, false, ConsentRule::LEFT_NO_CONSENT, false ],
			'opt-in: a curator recorded consent' => [
				$in, false, $consent, false, false, true, ConsentRule::USED_RECORD, false ],
			'opt-in: a curator recorded consent over a yes by someone else' => [
				$in, false, $consent, true, false, true, ConsentRule::USED_RECORD, false ],
			'opt-in: the page says no, over the author\'s yes' => [
				$in, true, null, true, true, false, ConsentRule::LEFT_OPTED_OUT, false ],
			'opt-in: the page says no, over a curator\'s record of consent' => [
				$in, true, $consent, false, false, false, ConsentRule::LEFT_OPTED_OUT, false ],
			'opt-in: a curator recorded a withdrawal, over the author\'s yes' => [
				$in, false, $withdraw, true, true, false, ConsentRule::LEFT_WITHDRAWN, false ],
			'opt-out: no answer' => [
				$out, false, null, false, false, true, ConsentRule::USED_NOT_OPTED_OUT, false ],
			'opt-out: a yes changes nothing' => [
				$out, false, null, true, false, true, ConsentRule::USED_NOT_OPTED_OUT, false ],
			'opt-out: the page says no' => [
				$out, true, null, false, false, false, ConsentRule::LEFT_OPTED_OUT, false ],
			'opt-out: a curator recorded a withdrawal' => [
				$out, false, $withdraw, false, false, false, ConsentRule::LEFT_WITHDRAWN, false ],
			'an unknown mode counts as opt-in' => [
				'opt-maybe', false, null, false, false, false, ConsentRule::LEFT_NO_CONSENT, false ],
		];
	}

	/**
	 * @dataProvider provideDecisions
	 */
	public function testDecide(
		string $mode,
		bool $optedOut,
		?string $record,
		bool $saysYes,
		bool $byAuthor,
		bool $used,
		string $reason,
		bool $authorAsked
	): void {
		$asked = false;
		$author = static function () use ( &$asked, $byAuthor ) {
			$asked = true;
			return $byAuthor;
		};
		$decision = ConsentRule::decide( $mode, $optedOut, $record, $saysYes, $author );
		$this->assertInstanceOf( ConsentDecision::class, $decision );
		$this->assertSame( [ $used, $reason ], [ $decision->used, $decision->reason ] );
		$this->assertSame( $authorAsked, $asked, 'whether the page history was needed' );
	}

	public static function provideHistories(): array {
		$a = self::AUTHOR;
		$o = self::OTHER;
		$c = self::CURATOR;
		// Each revision: [ who made it, whether it carries the yes ]. The last one
		// always carries it; the rule is only asked when the page says yes now.
		return [
			'the author made every revision' => [ [ [ $a, false ], [ $a, true ], [ $a, true ] ], true, [] ],
			'the author said yes, then someone else edited' => [ [ [ $a, true ], [ $o, true ] ], true, [ 1 ] ],
			'the author said yes, then a curator moved the page' => [
				[ [ $a, true ], [ $a, true ], [ $c, true ] ], true, [ 2 ] ],
			'someone else added the yes' => [ [ [ $a, false ], [ $o, true ] ], false, [ 1 ] ],
			'someone else added the yes, then the author edited something else' => [
				[ [ $a, false ], [ $o, true ], [ $a, true ] ], false, [ 2, 1 ] ],
			'the author said yes after someone else edited' => [
				[ [ $a, false ], [ $o, false ], [ $a, true ] ], true, [ 2 ] ],
			'the author said yes, someone else edited, the author edited again' => [
				[ [ $a, false ], [ $a, true ], [ $o, true ], [ $a, true ] ], true, [ 3, 2 ] ],
			'someone else took the yes away and put it back' => [
				[ [ $a, true ], [ $o, false ], [ $o, true ] ], false, [ 2 ] ],
			'someone else took the yes away, and the author put it back' => [
				[ [ $a, true ], [ $o, false ], [ $a, true ] ], true, [ 2 ] ],
			'a curator\'s edit, not a record, does not stand in for the author' => [
				[ [ $a, false ], [ $c, true ] ], false, [ 1 ] ],
		];
	}

	/**
	 * @dataProvider provideHistories
	 * @param array[] $history
	 * @param bool $expected
	 * @param int[] $expectedReads Revision ids read, in order
	 */
	public function testRecordedByAuthor( array $history, bool $expected, array $expectedReads ): void {
		[ $revisions, $carries ] = self::history( $history );
		$reads = [];
		$result = ConsentRule::recordedByAuthor( $revisions, static function ( int $id ) use ( &$reads, $carries ) {
			$reads[] = $id;
			return $carries[$id];
		} );
		$this->assertSame( $expected, $result );
		$this->assertSame( $expectedReads, $reads, 'the older revisions read' );
	}

	public function testNoHistory(): void {
		$this->assertFalse( ConsentRule::recordedByAuthor( [], self::noRead() ) );
	}

	public function testAuthorWithoutAName(): void {
		$revisions = [ [ 'id' => 1, 'actor' => self::AUTHOR, 'named' => false ] ];
		$this->assertFalse( ConsentRule::recordedByAuthor( $revisions, self::noRead() ),
			'a yes from an IP address is not taken as the author\'s' );
	}

	public function testUnreadableRevision(): void {
		[ $revisions ] = self::history( [ [ self::AUTHOR, true ], [ self::OTHER, true ] ] );
		$this->assertFalse( ConsentRule::recordedByAuthor( $revisions, static fn () => null ),
			'a revision that cannot be read leaves the yes unconfirmed' );
	}

	public function testHistoryTooLong(): void {
		$history = [ [ self::AUTHOR, true ] ];
		for ( $i = 0; $i < 5; $i++ ) {
			$history[] = [ self::OTHER, true ];
		}
		[ $revisions, $carries ] = self::history( $history );
		$read = static fn ( int $id ) => $carries[$id];
		$this->assertTrue( ConsentRule::recordedByAuthor( $revisions, $read, 5 ) );
		$this->assertFalse( ConsentRule::recordedByAuthor( $revisions, $read, 4 ),
			'a yes further back than the revisions read is not confirmed' );
	}

	public static function provideWaitingEdits(): array {
		return [
			// in the category: accepted revision, latest revision => says no, says yes
			'neither' => [ false, false, false, false ],
			'both' => [ true, true, true, true ],
			'only the accepted revision: the edit that waits took it out' => [ true, false, true, false ],
			'only the edit that waits: it is not accepted yet' => [ false, true, true, false ],
			'the accepted revision cannot be read' => [ null, true, true, false ],
			'the edit that waits cannot be read' => [ true, null, true, false ],
			'neither can be read' => [ null, null, true, false ],
		];
	}

	/**
	 * @dataProvider provideWaitingEdits
	 */
	public function testWaitingEdits( ?bool $accepted, ?bool $latest, bool $no, bool $yes ): void {
		$this->assertSame( $no, ConsentRule::saysNo( $accepted, $latest ),
			'a no in either revision wins, and so does a revision that cannot be read' );
		$this->assertSame( $yes, ConsentRule::saysYes( $accepted, $latest ),
			'a yes counts only when both revisions carry it' );
	}

	public static function provideAnswers(): array {
		return [
			'a recorded yes, though the templates say no now' => [ true, false, false, true ],
			'a recorded no, though the templates say yes now' => [ false, false, true, false ],
			'a recorded yes of a revision saved before' => [ true, true, false, true ],
			'a recorded no of a revision saved before' => [ false, true, true, false ],
			'saved before answers were recorded, without one: read now' => [ null, true, true, true ],
			'saved before, read now, no' => [ null, true, false, false ],
			'saved before, cannot be read now' => [ null, true, null, null ],
			'saved since, without an answer: not read' => [ null, false, true, null ],
		];
	}

	/**
	 * @dataProvider provideAnswers
	 */
	public function testAnswer( ?bool $recorded, bool $savedBefore, ?bool $now, ?bool $expected ): void {
		$read = 0;
		$answer = ConsentRule::answer( $recorded, $savedBefore, static function () use ( $now, &$read ) {
			$read++;
			return $now;
		} );
		$this->assertSame( $expected, $answer );
		$this->assertSame( $recorded === null && $savedBefore ? 1 : 0, $read,
			'only a revision saved before answers were recorded, without one, is read now' );
	}

	public function testATemplateChangeDoesNotMakeAnAuthor(): void {
		// The author saved a no, another user then saved a yes. A template that now
		// says yes for every revision would make the author's revision start the yes.
		[ $revisions ] = self::history( [ [ self::AUTHOR, false ], [ self::OTHER, true ] ] );
		$recorded = [ 1 => false, 2 => true ];
		$this->assertFalse( ConsentRule::recordedByAuthor(
			$revisions,
			static fn ( int $id ) => ConsentRule::answer( $recorded[$id], false, static fn () => true )
		), 'the recorded answers decide, not the templates as they are now' );
		$this->assertTrue( ConsentRule::recordedByAuthor(
			$revisions,
			static fn ( int $id ) => ConsentRule::answer( null, true, static fn () => true )
		), 'as rendering both revisions with such a template would have it' );
	}

	public function testHistoryUntil(): void {
		[ $revisions ] = self::history( [ [ self::AUTHOR, true ], [ self::AUTHOR, true ], [ self::OTHER, true ] ] );
		$this->assertSame( array_slice( $revisions, 0, 2 ), ConsentRule::historyUntil( $revisions, 2 ),
			'the edits after the accepted revision do not count' );
		$this->assertSame( $revisions, ConsentRule::historyUntil( $revisions, 3 ),
			'the latest revision was accepted: the whole history' );
		$this->assertSame( [], ConsentRule::historyUntil( $revisions, 7 ),
			'a revision that is not among them: nothing to read' );
		$this->assertSame( [], ConsentRule::historyUntil( [], 1 ) );
	}

	public static function provideAcceptedHistories(): array {
		$a = self::AUTHOR;
		$o = self::OTHER;
		// Each revision: [ who made it, whether it carries the yes ]. Revision 2 was
		// accepted; the ones after it wait for review.
		return [
			'the author said yes, someone else\'s edit waits' => [
				[ [ $a, false ], [ $a, true ], [ $o, true ] ], true ],
			'someone else added the yes in the accepted revision' => [
				[ [ $a, false ], [ $o, true ], [ $a, true ] ], false ],
			'only someone else made the accepted revision, after the author\'s yes' => [
				[ [ $a, true ], [ $o, true ], [ $o, true ] ], true ],
			'the author took the yes back in an edit that waits, someone else put it back' => [
				[ [ $a, true ], [ $a, true ], [ $a, false ], [ $o, true ] ], false ],
			'the author took it back and gave it again, both in edits that wait' => [
				[ [ $a, true ], [ $o, true ], [ $a, false ], [ $a, true ] ], true ],
		];
	}

	/**
	 * @dataProvider provideAcceptedHistories
	 * @param array[] $history
	 * @param bool $expected
	 */
	public function testGivenByAuthorWhileEditsWait( array $history, bool $expected ): void {
		[ $revisions, $carries ] = self::history( $history );
		$this->assertSame( $expected, ConsentRule::givenByAuthor(
			$revisions, 2, static fn ( int $id ) => $carries[$id]
		) );
	}

	public static function provideCarried(): array {
		return [
			// in the consent category, in the opt-out category => carries the yes
			'a yes' => [ true, false, true ],
			'a yes next to a no' => [ true, true, false ],
			'a yes next to what cannot be told' => [ true, null, null ],
			'no yes' => [ false, null, false ],
			'a yes that cannot be told' => [ null, false, null ],
		];
	}

	/**
	 * @dataProvider provideCarried
	 */
	public function testCarriesYes( ?bool $yes, ?bool $no, ?bool $expected ): void {
		$this->assertSame( $expected, ConsentRule::carriesYes( $yes, static fn () => $no ) );
	}

	public function testOnlyANamedAuthorTakesTheNoOff(): void {
		$revisions = self::noAfterARecord();
		$saysNo = static fn ( int $id ) => $id === 2;
		$this->assertFalse( ConsentRule::endsRecord( $revisions, '20260102030401', $saysNo ),
			'the author said no after the record, and took it off again' );
		$revisions[0]['named'] = false;
		$this->assertTrue( ConsentRule::endsRecord( $revisions, '20260102030401', $saysNo ),
			'an IP address can be shared, so whoever took the no off is not known to be its author' );
	}

	public function testANoInTheSecondOfTheRecordCounts(): void {
		$revisions = self::noAfterARecord();
		$revisions[2]['actor'] = self::OTHER;
		$saysNo = static fn ( int $id ) => $id === 2;
		$this->assertTrue( ConsentRule::endsRecord( $revisions, '20260102030402', $saysNo ),
			'which of the two came first cannot be told' );
		$this->assertFalse( ConsentRule::endsRecord( $revisions, '20260102030403', $saysNo ),
			'the record is newer than the no' );
		$this->assertFalse( ConsentRule::endsRecord( $revisions, '20260102030404', self::noRead() ),
			'no revision is newer than the record, so none is read' );
	}

	public function testARecordTooFarBack(): void {
		$revisions = self::noAfterARecord();
		$never = static fn () => false;
		$this->assertFalse( ConsentRule::endsRecord( $revisions, '20260102030401', $never, 3 ) );
		$this->assertTrue( ConsentRule::endsRecord( $revisions, '20260102030401', $never, 2 ),
			'a record with more revisions after it than are read is not confirmed' );
	}

	/**
	 * @return array[] Three revisions by the author, one a second, as ConsentRule takes them
	 */
	private static function noAfterARecord(): array {
		[ $revisions ] = self::history( [ [ self::AUTHOR, false ], [ self::AUTHOR, false ], [ self::AUTHOR, false ] ] );
		foreach ( $revisions as $index => &$revision ) {
			$revision['time'] = '2026010203040' . ( $index + 1 );
		}
		return $revisions;
	}

	/**
	 * @param array[] $history [ actor, carries the yes ] for each revision, oldest first
	 * @return array{0:array,1:array<int,bool>} Revisions as ConsentRule takes them,
	 *  and whether each carries the yes, by revision id
	 */
	private static function history( array $history ): array {
		$revisions = [];
		$carries = [];
		foreach ( $history as $index => [ $actor, $yes ] ) {
			$id = $index + 1;
			$revisions[] = [ 'id' => $id, 'actor' => $actor, 'named' => true ];
			$carries[$id] = $yes;
		}
		return [ $revisions, $carries ];
	}

	private static function noRead(): callable {
		return static function () {
			throw new LogicException( 'No revision should be read' );
		};
	}
}
