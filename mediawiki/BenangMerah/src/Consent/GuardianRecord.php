<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Consent;

use MediaWiki\Title\Title;
use Wikimedia\Message\MessageValue;

/**
 * A parent's or guardian's agreement, which a curator records on
 * Special:BenangMerahConsent, for the proposals of writers under 18. Where
 * $wgBenangMerahGuardianRecord asks for it, a proposal is used only once a
 * curator recorded it, in addition to the consent ConsentRule asks for, and
 * a recorded withdrawal of it takes the proposal out again.
 *
 * - "under18", the default: for each proposal whose age band is under 18,
 *   or that has none. An age band counts as 18 or over only when it is a
 *   number, or a range whose lowest age is, such as "18", "18+", "18-19" or
 *   "20 to 21"; anything else counts as under 18, so that a mistake keeps a
 *   proposal out rather than in.
 * - "all": for every proposal, as for a Wikithon of school pupils that asks
 *   no age.
 * - "none": for no proposal, as for a Wikithon of adults only.
 *
 * Benang Merah only records that a guardian agreed. The wording a guardian
 * agrees to is the host's and the youth panel's to write.
 */
class GuardianRecord {

	public const UNDER18 = 'under18';
	public const ALL = 'all';
	public const NONE = 'none';

	/** A curator's record: a parent or guardian agreed, outside the wiki */
	public const RECORD = 'guardian';
	/** A curator's record: the parent's or guardian's agreement was withdrawn */
	public const RECORD_WITHDRAW = 'guardian-withdraw';

	/** Left out: it needs a guardian's agreement, and none is recorded */
	public const LEFT_NO_GUARDIAN = 'no-guardian';

	/** The youngest age that counts as an adult's */
	public const ADULT = 18;

	/** @var mixed */
	private $setting;

	private ConsentLog $log;

	private ?AgeBands $ageBands;

	/**
	 * @param mixed $setting The value of $wgBenangMerahGuardianRecord
	 * @param ConsentLog $log Where curators' records are kept
	 * @param AgeBands|null $ageBands Where proposals' age bands are read, or null on a
	 *  wiki that has no place for them, where no proposal has one
	 */
	public function __construct( $setting, ConsentLog $log, ?AgeBands $ageBands ) {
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
	 * is, of 18 or more. Spaces, "+" and the words for years are allowed.
	 *
	 * @param string $band An age band as a writer gave it
	 * @return bool
	 */
	public static function isAdult( string $band ): bool {
		// A number, then "+" or a range word and a second number, then the word for years.
		$range = '(?:-|\x{2013}|to|sampai|hingga|s\.?\s?d\.?|s\/d)';
		$matched = preg_match(
			"/^\\s*(\\d{1,3})\\s*(?:\\+|$range\\s*(\\d{1,3}))?\\s*(?:tahun|thn|years?|yrs?)?\\s*$/iu",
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
	 * @param string $mode self::UNDER18, self::ALL or self::NONE
	 * @param string[] $bands The age bands the proposal gives, often one; none when it
	 *  gives none
	 * @return bool Whether the proposal needs a guardian's agreement
	 */
	public static function isNeeded( string $mode, array $bands ): bool {
		if ( $mode === self::NONE ) {
			return false;
		}
		if ( $mode !== self::UNDER18 || !$bands ) {
			return true;
		}
		foreach ( $bands as $band ) {
			if ( !self::isAdult( $band ) ) {
				return true;
			}
		}
		return false;
	}

	/**
	 * @param ConsentDecision $decision What consent alone decided
	 * @param bool $needed Whether the proposal needs a guardian's agreement
	 * @param string|null $record The latest guardian's record for the page:
	 *  self::RECORD, self::RECORD_WITHDRAW, or null when there is none
	 * @return ConsentDecision
	 */
	public static function decide( ConsentDecision $decision, bool $needed, ?string $record ): ConsentDecision {
		if ( !$decision->used || !$needed || $record === self::RECORD ) {
			return $decision;
		}
		return new ConsentDecision( false, self::LEFT_NO_GUARDIAN );
	}

	/**
	 * Take out each proposal that needs a guardian's agreement and has none.
	 *
	 * @param array<int,ConsentDecision> $decisions What consent decided, by page id
	 * @param array<int,Title> $pages The proposal pages, by page id
	 * @param array<int,int> $pending For each page whose latest revision waits for review,
	 *  the revision a reviewer accepted, which the age band is read from instead
	 * @return array<int,ConsentDecision> The decisions, by page id
	 */
	public function apply( array $decisions, array $pages, array $pending ): array {
		$mode = $this->getMode();
		if ( $mode === null || $mode === self::NONE ) {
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
		// The age band matters only for a proposal without a guardian's record.
		$unknown = [];
		foreach ( $used as $id ) {
			if ( $mode === self::UNDER18 && ( $records[$id] ?? null ) !== self::RECORD ) {
				$unknown[$id] = $pages[$id];
			}
		}
		$bands = $unknown && $this->ageBands
			? $this->ageBands->read( $unknown, array_intersect_key( $pending, $unknown ) )
			: [];
		foreach ( $used as $id ) {
			$decisions[$id] = self::decide(
				$decisions[$id],
				self::isNeeded( $mode, $bands[$id] ?? [] ),
				$records[$id] ?? null
			);
		}
		return $decisions;
	}
}
