<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Consent;

use MediaWiki\Title\Title;
use Wikimedia\Message\MessageValue;

/**
 * A parent's or guardian's agreement, which a curator records on
 * Special:BenangMerahConsent, for the proposals of writers under 18. Where
 * $wgBenangMerahGuardianRecord asks for it, a proposal is used only once a
 * curator recorded it, in addition to the consent ConsentRule asks for. A
 * curator can record instead that the writer is 18 or over, as the host's own
 * registration shows, which spares the proposal the same way, so that no age
 * band needs to be on the wiki at all.
 *
 * - "under18", the default: for each proposal whose page ever gave an age
 *   band under 18, or none (see isAdultByBand()). An age band counts as 18 or
 *   over only when it is a number, or a range whose lowest age is, such as
 *   "18", "18+", "18-19", "20 to 21" or "18 or over"; anything else counts as
 *   under 18, so that a mistake keeps a proposal out rather than in. Where the
 *   wiki reads no age band, every proposal needs a record.
 * - "all": for every proposal, as for a Wikithon of school pupils that asks
 *   no age.
 * - "none": for no proposal, as for a Wikithon of adults only.
 *
 * A recorded withdrawal of either takes the proposal out again, and is a no,
 * which always wins: it counts whatever the setting asks for and whatever age
 * band the page gives, until a curator records one of the two again.
 *
 * Benang Merah only records that a guardian agreed, or that a writer is 18 or
 * over. The wording a guardian agrees to is the host's and the youth panel's
 * to write.
 */
class GuardianRecord {

	public const UNDER18 = 'under18';
	public const ALL = 'all';
	public const NONE = 'none';

	/** A curator's record: a parent or guardian agreed, outside the wiki */
	public const RECORD = 'guardian';
	/** A curator's record: the writer is 18 or over, as the host's own registration shows */
	public const RECORD_ADULT = 'adult';
	/**
	 * A curator's record: the parent's or guardian's agreement was withdrawn, or
	 * the writer is not 18 or over after all. It takes back either record above.
	 */
	public const RECORD_WITHDRAW = 'guardian-withdraw';

	/** Left out: it needs a guardian's agreement, and none is recorded */
	public const LEFT_NO_GUARDIAN = 'no-guardian';
	/** Left out: the latest record says that the agreement, or 18 or over, was withdrawn */
	public const LEFT_WITHDRAWN = 'guardian-withdrawn';

	/** The youngest age that counts as an adult's */
	public const ADULT = 18;

	/** @var mixed */
	private $setting;

	private ConsentLog $log;

	private AgeBands $ageBands;

	/**
	 * @param mixed $setting The value of $wgBenangMerahGuardianRecord
	 * @param ConsentLog $log Where curators' records are kept
	 * @param AgeBands $ageBands What each revision of a proposal answered for its age band
	 */
	public function __construct( $setting, ConsentLog $log, AgeBands $ageBands ) {
		$this->setting = $setting;
		$this->log = $log;
		$this->ageBands = $ageBands;
	}

	/**
	 * @param mixed $setting The value of $wgBenangMerahGuardianRecord
	 * @return string|null self::UNDER18, self::ALL or self::NONE, or null when the value
	 *  is none of them
	 */
	public static function mode( $setting ): ?string {
		return in_array( $setting, [ self::UNDER18, self::ALL, self::NONE ], true ) ? $setting : null;
	}

	/**
	 * @return string|null Who needs a guardian's agreement, or null when the setting is
	 *  not usable
	 */
	public function getMode(): ?string {
		return self::mode( $this->setting );
	}

	/**
	 * @return MessageValue[] What makes the setting unusable; empty when it is fine
	 */
	public function getProblems(): array {
		if ( $this->getMode() !== null ) {
			return [];
		}
		return [ MessageValue::new( 'benangmerah-guardian-error-setting' )->plaintextParams(
			'$wgBenangMerahGuardianRecord',
			is_scalar( $this->setting ) ? (string)$this->setting : gettype( $this->setting ),
			self::UNDER18,
			self::ALL,
			self::NONE
		) ];
	}

	/**
	 * Whether an age band is an adult's: a number, or a range whose lowest age
	 * is, of 18 or more. Spaces, "+", the words for years and "or over" are
	 * allowed, in English and Indonesian.
	 *
	 * @param string $band An age band as a writer gave it
	 * @return bool
	 */
	public static function isAdult( string $band ): bool {
		// A number, then "+" or a range word and a second number, then the word for years,
		// then "or over".
		$range = '(?:-|\x{2013}|to|sampai|hingga|s\.?\s?d\.?|s\/d)';
		$over = '(?:(?:or|and)\s+(?:over|older|above)|ke\s+atas|atau\s+lebih)';
		$matched = preg_match(
			"/^\\s*(\\d{1,3})\\s*(?:\\+|$range\\s*(\\d{1,3}))?\\s*(?:tahun|thn|years?|yrs?)?\\s*$over?\\s*$/iu",
			$band,
			$parts
		);
		if ( !$matched ) {
			return false;
		}
		$lowest = (int)$parts[1];
		$highest = isset( $parts[2] ) && $parts[2] !== '' ? (int)$parts[2] : $lowest;
		return $lowest >= self::ADULT && $highest >= $lowest;
	}

	/**
	 * @param string[] $bands The age bands one revision gives, often one; none when it
	 *  gives none
	 * @return bool Whether they make it a revision of a writer of 18 or over: there is
	 *  one at least, and each is an adult's (see isAdult()). Two bands, one under 18,
	 *  count as under 18.
	 */
	public static function bandsAreAdult( array $bands ): bool {
		if ( !$bands ) {
			return false;
		}
		foreach ( $bands as $band ) {
			if ( !self::isAdult( (string)$band ) ) {
				return false;
			}
		}
		return true;
	}

	/**
	 * Whether a page's own age band spares it the guardian's record: only when
	 * every one of its revisions gave a band of 18 or over when it was saved.
	 *
	 * - It goes one way: a single revision that gave a band under 18, or none,
	 *   keeps the page needing the record, whatever later revisions give, until
	 *   a curator records otherwise. That holds for an edit that waits for
	 *   review too, as a no does (see ConsentRule::saysNo()), while a band of
	 *   18 or over there counts only once it is accepted, with the rest.
	 * - Only the author's own band can spare it, as only the author's yes counts
	 *   (see ConsentRule::recordedByAuthor()): the page's first revision, which
	 *   its author made, has to give one, and the author has to be a named
	 *   user, since an IP address or a temporary account can be shared. An edit
	 *   by anyone else can then only keep the page needing the record: changing
	 *   a band under 18, or none, never spares it.
	 * - A revision whose answer cannot be told, because it was not recorded or
	 *   its text is hidden, counts as giving none.
	 *
	 * @param array<int,array{id:int,actor:int,named:bool}> $revisions Every revision of
	 *  the page, oldest first, those after the one whose words are used included
	 * @param int $used The revision whose words are used: the latest or, where a later edit
	 *  waits for review, the one a reviewer accepted
	 * @param callable(int):?bool $adult Whether the revision with this id gave a band of 18
	 *  or over when it was saved, or null when that cannot be told
	 * @return bool
	 */
	public static function isAdultByBand( array $revisions, int $used, callable $adult ): bool {
		$revisions = array_values( $revisions );
		if ( !$revisions || !$revisions[0]['named']
			|| !in_array( $used, array_column( $revisions, 'id' ), true )
		) {
			return false;
		}
		foreach ( $revisions as $revision ) {
			if ( $adult( $revision['id'] ) !== true ) {
				return false;
			}
		}
		return true;
	}

	/**
	 * @param string $mode self::UNDER18, self::ALL or self::NONE
	 * @param bool $adult Whether the page's own age band is 18 or over (see isAdultByBand())
	 * @return bool Whether the proposal needs a curator's record: a guardian's agreement,
	 *  or that its writer is 18 or over
	 */
	public static function isNeeded( string $mode, bool $adult ): bool {
		if ( $mode === self::NONE ) {
			return false;
		}
		return $mode !== self::UNDER18 || !$adult;
	}

	/**
	 * @param ConsentDecision $decision What consent alone decided
	 * @param bool $needed Whether the proposal needs a curator's record. A recorded
	 *  withdrawal counts also when it does not.
	 * @param string|null $record The latest of the curators' records for the page that
	 *  answer it: self::RECORD, self::RECORD_ADULT, self::RECORD_WITHDRAW, or null when
	 *  there is none
	 * @return ConsentDecision
	 */
	public static function decide( ConsentDecision $decision, bool $needed, ?string $record ): ConsentDecision {
		if ( !$decision->used || self::spares( $record ) ) {
			return $decision;
		}
		if ( $record === self::RECORD_WITHDRAW ) {
			return new ConsentDecision( false, self::LEFT_WITHDRAWN );
		}
		return $needed ? new ConsentDecision( false, self::LEFT_NO_GUARDIAN ) : $decision;
	}

	/**
	 * @param string|null $record The latest of the curators' records for a page that
	 *  answer whether it needs a guardian's agreement
	 * @return bool Whether that record lets the proposal be used: a guardian agreed, or its
	 *  writer is 18 or over
	 */
	public static function spares( ?string $record ): bool {
		return $record === self::RECORD || $record === self::RECORD_ADULT;
	}

	/**
	 * Take out each proposal that needs a curator's record and has none, and
	 * each whose latest record is a withdrawal.
	 *
	 * @param array<int,ConsentDecision> $decisions What consent decided, by page id
	 * @param array<int,Title> $pages The proposal pages, by page id
	 * @param array<int,int> $pending For each page whose latest revision waits for review,
	 *  the revision a reviewer accepted, whose words are used
	 * @return array<int,ConsentDecision> The decisions, by page id
	 */
	public function apply( array $decisions, array $pages, array $pending ): array {
		$mode = $this->getMode();
		if ( $mode === null ) {
			return $decisions;
		}
		$used = [];
		foreach ( $decisions as $id => $decision ) {
			if ( $decision->used && isset( $pages[$id] ) ) {
				$used[] = $id;
			}
		}
		if ( !$used ) {
			return $decisions;
		}
		$records = $this->log->getLatestGuardian( $used );
		// The age band matters only for a proposal without a curator's record.
		$unknown = [];
		$revisions = [];
		foreach ( $used as $id ) {
			if ( $mode === self::UNDER18 && !isset( $records[$id] ) ) {
				$unknown[$id] = $pages[$id];
				$revisions[$id] = $pending[$id] ?? $pages[$id]->getLatestRevID();
			}
		}
		$adult = $unknown ? $this->ageBands->adultPages( $unknown, $revisions ) : [];
		foreach ( $used as $id ) {
			$decisions[$id] = self::decide(
				$decisions[$id],
				self::isNeeded( $mode, isset( $adult[$id] ) ),
				$records[$id] ?? null
			);
		}
		return $decisions;
	}
}
