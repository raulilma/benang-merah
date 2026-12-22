<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Consent;

/**
 * The rule that decides whether the consent of a proposal counts, so that it
 * may be used: exported for grouping, named and quoted (ProposalRule asks the
 * other questions). ConsentPolicy gathers what the rule needs from the wiki;
 * the rule itself has no MediaWiki dependencies, so it can be unit tested on
 * its own.
 *
 * - Opt-in, the default: a proposal is used only when its author said yes in
 *   a revision of their own, or when a curator recorded the yes its writer
 *   gave outside the wiki, such as on paper. A parent's or guardian's
 *   agreement is a record of its own, which GuardianRecord asks for in
 *   addition to the writer's yes, never instead of it.
 * - Opt-out, for Wikithons where every writer is an adult: every proposal is
 *   used unless it says no.
 *
 * A no always wins, in both modes: the opt-out category, or a curator's
 * record that consent was withdrawn. In opt-in mode, a no that the page said,
 * or a yes that was taken off it, also holds when someone else edits the page
 * next: only its author, or a curator's newer record, gives the consent again
 * (see carriesYes() and endsRecord()). In opt-out mode, the opt-out category
 * counts while the page is in it.
 *
 * Consent is decided on the revision whose words are used (see ProposalRule).
 * Where a later edit waits for review, that is the revision a reviewer
 * accepted, and the yes has to be there, but a no in the edit that waits, or
 * a yes taken back there, counts at once all the same (see saysNo() and
 * saysYes()).
 */
class ConsentRule {

	public const OPT_IN = 'opt-in';
	public const OPT_OUT = 'opt-out';

	/** A curator's record: consent was given outside the wiki */
	public const RECORD_CONSENT = 'consent';
	/** A curator's record: consent was withdrawn */
	public const RECORD_WITHDRAW = 'withdraw';

	/** Used: its author said yes, in a revision of their own */
	public const USED_AUTHOR = 'author';
	/** Used: a curator recorded consent given outside the wiki */
	public const USED_RECORD = 'record';
	/** Used: opt-out mode, and it does not say no */
	public const USED_NOT_OPTED_OUT = 'not-opted-out';

	/** Left out: its page is in the opt-out category */
	public const LEFT_OPTED_OUT = 'opted-out';
	/** Left out: a curator recorded that consent was withdrawn */
	public const LEFT_WITHDRAWN = 'withdrawn';
	/** Left out: opt-in mode, and nobody said yes */
	public const LEFT_NO_CONSENT = 'no-consent';
	/** Left out: opt-in mode, and the yes on its page was not recorded by its author */
	public const LEFT_NOT_AUTHOR = 'not-author';
	/** Left out: its page is not there any more */
	public const LEFT_MISSING = 'missing';
	/** Left out: a setting is not usable, so no proposal is used (see ProposalPolicy) */
	public const LEFT_SETTINGS = 'settings';

	/**
	 * At most this many older revisions of one page are read to find the one
	 * that recorded consent, or a no since a curator recorded it. A yes, or a
	 * curator's record, that lies further back is not confirmed, so it does not
	 * count.
	 */
	public const MAX_REVISIONS_READ = 50;

	/**
	 * @param mixed $setting The value of $wgBenangMerahConsentMode
	 * @return string|null The mode, or null when the value is not a mode
	 */
	public static function mode( $setting ): ?string {
		return in_array( $setting, [ self::OPT_IN, self::OPT_OUT ], true ) ? $setting : null;
	}

	/**
	 * @param string $mode self::OPT_IN or self::OPT_OUT
	 * @return string[] Why a proposal can be left out in that mode, in the order reports list them
	 */
	public static function leftOutReasons( string $mode ): array {
		return $mode === self::OPT_OUT
			? [ self::LEFT_OPTED_OUT, self::LEFT_WITHDRAWN ]
			: [ self::LEFT_OPTED_OUT, self::LEFT_WITHDRAWN, self::LEFT_NO_CONSENT, self::LEFT_NOT_AUTHOR ];
	}

	/**
	 * @param string $mode self::OPT_IN or self::OPT_OUT. Anything else is taken as opt-in.
	 * @param bool $optedOut Whether the page is in the opt-out category
	 * @param string|null $record The latest curator's record for the page:
	 *  self::RECORD_CONSENT, self::RECORD_WITHDRAW, or null when there is none
	 * @param bool $saysYes Whether the page is in the consent category
	 * @param callable():bool $byAuthor Whether that yes was recorded by the page's
	 *  author. Called only when the answer decides.
	 * @return ConsentDecision
	 */
	public static function decide(
		string $mode,
		bool $optedOut,
		?string $record,
		bool $saysYes,
		callable $byAuthor
	): ConsentDecision {
		if ( $optedOut ) {
			return new ConsentDecision( false, self::LEFT_OPTED_OUT );
		}
		if ( $record === self::RECORD_WITHDRAW ) {
			return new ConsentDecision( false, self::LEFT_WITHDRAWN );
		}
		if ( $mode === self::OPT_OUT ) {
			return new ConsentDecision( true, self::USED_NOT_OPTED_OUT );
		}
		if ( $record === self::RECORD_CONSENT ) {
			return new ConsentDecision( true, self::USED_RECORD );
		}
		if ( !$saysYes ) {
			return new ConsentDecision( false, self::LEFT_NO_CONSENT );
		}
		return $byAuthor()
			? new ConsentDecision( true, self::USED_AUTHOR )
			: new ConsentDecision( false, self::LEFT_NOT_AUTHOR );
	}

	/**
	 * Whether a page whose latest revision waits for review is in a category
	 * that says no, the opt-out category: when the revision a reviewer accepted
	 * is in it, and also when only the edit that waits is, since a no wins at
	 * once, reviewed or not. A revision whose categories cannot be read counts
	 * as saying no.
	 *
	 * @param bool|null $accepted Whether the accepted revision is in the category,
	 *  or null when that cannot be told
	 * @param bool|null $latest The same for the latest revision
	 * @return bool
	 */
	public static function saysNo( ?bool $accepted, ?bool $latest ): bool {
		return $accepted !== false || $latest !== false;
	}

	/**
	 * Whether a page whose latest revision waits for review is in the consent
	 * category: only when the accepted revision and the latest one both are. So
	 * a yes added in an edit that waits does not count before a reviewer accepts
	 * it, and a yes taken back there counts at once.
	 *
	 * @param bool|null $accepted Whether the accepted revision is in the category,
	 *  or null when that cannot be told
	 * @param bool|null $latest The same for the latest revision
	 * @return bool
	 */
	public static function saysYes( ?bool $accepted, ?bool $latest ): bool {
		return $accepted === true && $latest === true;
	}

	/**
	 * What a revision said for a category, the consent category or the opt-out
	 * one: the answer recorded when it was saved (see RevisionAnswers). Only a
	 * revision saved before Benang Merah recorded answers is read again, with
	 * the templates as they are now, since nothing else can tell. A revision
	 * saved since then that has no answer, because its record is not written
	 * yet or could not be, tells nothing: reading it now could let a changed
	 * template answer for it.
	 *
	 * @param bool|null $recorded The answer recorded for the revision, or null when there is none
	 * @param bool $savedBefore Whether the revision was saved before answers were recorded
	 * @param callable():?bool $readNow What the revision says when it is read now, or null when
	 *  that cannot be told. Called only for a revision saved before, without an answer.
	 * @return bool|null Whether the revision put its page in the category, or null when that
	 *  cannot be told
	 */
	public static function answer( ?bool $recorded, bool $savedBefore, callable $readNow ): ?bool {
		if ( $recorded !== null ) {
			return $recorded;
		}
		return $savedBefore ? $readNow() : null;
	}

	/**
	 * Whether a revision carries the yes: it is in the consent category, and
	 * not in the opt-out category as well, since a no always wins. So a yes
	 * left next to a no is not a yes, and once the no is off again, it is a new
	 * one, which only the author can give (see recordedByAuthor()).
	 *
	 * @param bool|null $yes Whether the revision is in the consent category, or null when
	 *  that cannot be told
	 * @param callable():?bool $no The same for the opt-out category. Called only when the
	 *  revision is in the consent category.
	 * @return bool|null Null when it cannot be told
	 */
	public static function carriesYes( ?bool $yes, callable $no ): ?bool {
		if ( $yes !== true ) {
			return $yes;
		}
		$saysNo = $no();
		return $saysNo === null ? null : !$saysNo;
	}

	/**
	 * Whether the yes of a page is its author's own, on the revision consent is
	 * decided on and, where later edits wait for review, on the latest one too.
	 * Those edits give no yes, but what the author takes back in one of them
	 * counts at once (see saysNo() and saysYes()), and stays taken back when
	 * someone else edits next: only the author gives the yes again.
	 *
	 * @param array<int,array{id:int,actor:int,named:bool}> $revisions The page's
	 *  revisions, oldest first
	 * @param int|null $accepted The revision a reviewer accepted, when later edits wait
	 *  for review; null when consent is decided on the latest
	 * @param callable(int):?bool $carriesYes Whether the revision with this id carries the
	 *  yes (see carriesYes()), or null when that cannot be told
	 * @return bool
	 */
	public static function givenByAuthor( array $revisions, ?int $accepted, callable $carriesYes ): bool {
		return self::recordedByAuthor( $revisions, $carriesYes )
			&& ( $accepted === null
				|| self::recordedByAuthor( self::historyUntil( $revisions, $accepted ), $carriesYes ) );
	}

	/**
	 * Whether a no that a page said after a curator recorded consent for it
	 * ended that record. Only the page's author can take that no off again (see
	 * recordedByAuthor() for who that is). When anyone else does, the record
	 * no longer counts, until a curator records consent again or the author
	 * says yes. What the page said before the record does not end it.
	 *
	 * @param array<int,array{id:int,actor:int,named:bool,time:string}> $revisions The
	 *  page's revisions, oldest first, each with when it was saved, in 14 digits
	 * @param string $recordedAt When the curator recorded consent, in 14 digits
	 * @param callable(int):?bool $saysNo Whether the revision with this id is in the
	 *  opt-out category, or null when that cannot be told, which counts as a no
	 * @param int $maxRead Read at most this many revisions with $saysNo. A record with more
	 *  revisions after it is not confirmed, so it does not count.
	 * @return bool
	 */
	public static function endsRecord(
		array $revisions,
		string $recordedAt,
		callable $saysNo,
		int $maxRead = self::MAX_REVISIONS_READ
	): bool {
		$revisions = array_values( $revisions );
		$next = null;
		$read = 0;
		foreach ( array_reverse( $revisions ) as $revision ) {
			if ( $revision['time'] < $recordedAt ) {
				return false;
			}
			if ( $read++ >= $maxRead ) {
				return true;
			}
			if ( $saysNo( $revision['id'] ) !== false ) {
				return !$next || !$revisions[0]['named'] || $next['actor'] !== $revisions[0]['actor'];
			}
			$next = $revision;
		}
		return false;
	}

	/**
	 * A page's history up to the revision its consent is decided on, for
	 * givenByAuthor(): the edits after it wait for review, so they do not give
	 * the yes.
	 *
	 * @param array<int,array{id:int,actor:int,named:bool}> $revisions The page's
	 *  revisions, oldest first
	 * @param int $revId The revision consent is decided on
	 * @return array<int,array{id:int,actor:int,named:bool}> The revisions up to and
	 *  including that one, oldest first; none when it is not among them
	 */
	public static function historyUntil( array $revisions, int $revId ): array {
		$until = [];
		foreach ( $revisions as $revision ) {
			$until[] = $revision;
			if ( $revision['id'] === $revId ) {
				return $until;
			}
		}
		return [];
	}

	/**
	 * Whether the revision that recorded a page's yes was made by its author.
	 * That revision is the first of the latest unbroken run of revisions that
	 * carry the yes; the latest revision carries it, which the caller checked.
	 *
	 * The author is whoever made the first revision, and only a named user
	 * counts: an IP address can be shared, by a whole school for example, so
	 * a yes recorded from one is never taken as the author's. A temporary
	 * account counts as an IP address, on purpose: it belongs to a browser,
	 * which a whole class may share, not to a person, and once it expires
	 * nobody can edit as it again. A revision whose text is hidden, or that
	 * was suppressed, is never read, so where the answer depends on one, the
	 * yes is not confirmed.
	 *
	 * @param array<int,array{id:int,actor:int,named:bool}> $revisions The page's
	 *  revisions, oldest first
	 * @param callable(int):?bool $carriesYes Whether the revision with this id
	 *  carries the yes, or null when that cannot be told
	 * @param int $maxRead Read at most this many revisions with $carriesYes
	 * @return bool
	 */
	public static function recordedByAuthor(
		array $revisions,
		callable $carriesYes,
		int $maxRead = self::MAX_REVISIONS_READ
	): bool {
		$revisions = array_values( $revisions );
		if ( !$revisions || !$revisions[0]['named'] ) {
			return false;
		}
		$author = $revisions[0]['actor'];
		$firstOther = null;
		foreach ( $revisions as $index => $revision ) {
			if ( $revision['actor'] !== $author ) {
				$firstOther = $index;
				break;
			}
		}
		if ( $firstOther === null ) {
			// The author made every revision, so whichever recorded the yes was theirs.
			return true;
		}
		$start = count( $revisions ) - 1;
		$read = 0;
		while ( $start > 0 ) {
			if ( $start < $firstOther ) {
				// The run starts here or earlier, where only the author made revisions.
				return true;
			}
			if ( $read++ >= $maxRead ) {
				return false;
			}
			$carries = $carriesYes( $revisions[$start - 1]['id'] );
			if ( $carries === null ) {
				return false;
			}
			if ( !$carries ) {
				break;
			}
			$start--;
		}
		return $revisions[$start]['actor'] === $author;
	}
}
