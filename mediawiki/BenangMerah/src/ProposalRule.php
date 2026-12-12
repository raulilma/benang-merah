<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Extension\BenangMerah\Consent\ConsentDecision;
use MediaWiki\Extension\BenangMerah\Consent\ConsentRule;

/**
 * The rule that decides whether a page may be used as a proposal: exported
 * for grouping, named and quoted. ProposalPolicy gathers what the rule needs
 * from the wiki; the rule itself has no MediaWiki dependencies, so it can be
 * unit tested on its own.
 *
 * A page is used only when all of these hold, asked in this order:
 *
 * 1. It is a proposal page: it is in one of the namespaces that hold
 *    proposals and, when the wiki names one, in the proposal category. Any
 *    other page that carries the Wikithon property, such as a user page, is
 *    not a proposal, and nothing else about it is read.
 * 2. It has a revision to use (see revision()): where FlaggedRevs or Approved
 *    Revs reviews its page, the revision a reviewer accepted, even when a later
 *    edit waits for review; otherwise its latest revision. A proposal that no
 *    reviewer has accepted yet waits.
 * 3. That revision may be read: its text is not hidden and it was not
 *    suppressed (see isHidden()).
 * 4. Its consent counts on that revision (see ConsentRule), so the words that
 *    are used and the yes that lets them be used come from the same revision.
 *    A no in a later edit that waits for review wins at once all the same.
 */
class ProposalRule {

	/** Left out: not a proposal page */
	public const LEFT_ELSEWHERE = 'elsewhere';
	/** Left out: the wiki reviews its page, and no revision of it was accepted yet */
	public const LEFT_UNREVIEWED = 'unreviewed';
	/** Left out: the revision it would be read from is hidden or suppressed, or cannot be read */
	public const LEFT_HIDDEN = 'hidden';
	/**
	 * Left out: a subobject of a page, not a page of its own. Consent, its author
	 * and its review are decided for a whole page, so a wiki needs one page per
	 * proposal, unless $wgBenangMerahSubobjects lets it keep several on one page.
	 */
	public const LEFT_SUBOBJECT = 'subobject';

	/**
	 * What revision deletion hides that keeps a revision from being read: its
	 * text (RevisionRecord::DELETED_TEXT) or, whatever it hides, suppression
	 * (RevisionRecord::DELETED_RESTRICTED). The values are MediaWiki's, so that
	 * this class needs none of its classes.
	 */
	public const HIDDEN_BITS = 1 | 8;

	/**
	 * Reads $wgBenangMerahProposalNamespaces: a list of namespaces, each given
	 * by its number, such as NS_MAIN, or by its name.
	 *
	 * @param mixed $setting The value of the setting
	 * @param callable(int|string):?int $index The namespace an entry names, or null
	 *  when it names none that can hold pages
	 * @return array{0:int[],1:string[]}|null The namespaces, each once, and the entries
	 *  that name none, as written; or null when the setting is not a list with at least
	 *  one entry
	 */
	public static function namespaces( $setting, callable $index ): ?array {
		if ( !is_array( $setting ) || !$setting ) {
			return null;
		}
		$namespaces = [];
		$unknown = [];
		foreach ( $setting as $entry ) {
			$namespace = is_int( $entry ) || is_string( $entry ) ? $index( $entry ) : null;
			if ( $namespace === null ) {
				$unknown[] = is_int( $entry ) || is_string( $entry ) ? (string)$entry : gettype( $entry );
			} else {
				$namespaces[$namespace] = $namespace;
			}
		}
		return [ array_values( $namespaces ), $unknown ];
	}

	/**
	 * Which revision of a proposal's page is used: its words are read from it,
	 * and its consent is decided on it.
	 *
	 * Where a review extension reviews the page, it is the revision a reviewer
	 * accepted, also while a later edit waits for review, as readers see it then.
	 * Benang Merah reads that revision itself, never Semantic MediaWiki's data
	 * for the page, which can hold another revision. On a page that no extension
	 * reviews, readers see the latest revision, so that one is used.
	 *
	 * @param array<string,int> $accepted What each review extension that reviews
	 *  the page accepted, by the extension's name: a revision id, or 0 when it
	 *  accepted none of the page's revisions yet. Empty when none reviews the page.
	 * @param int $latest The page's latest revision
	 * @return int|string The revision to use, or self::LEFT_UNREVIEWED when no
	 *  revision was accepted yet, or when two extensions that review the page
	 *  accepted different revisions, so that none is accepted by both
	 */
	public static function revision( array $accepted, int $latest ): int|string {
		if ( !$accepted ) {
			// Nobody reviews this page, so readers see its latest revision too.
			return $latest;
		}
		$revisions = array_unique( array_values( $accepted ) );
		$revision = (int)reset( $revisions );
		if ( count( $revisions ) > 1 || $revision <= 0 ) {
			return self::LEFT_UNREVIEWED;
		}
		return $revision;
	}

	/**
	 * @param int $deleted What revision deletion hid of a revision: its rev_deleted
	 *  field, as RevisionRecord::getVisibility() gives it
	 * @return bool Whether the revision must not be read: its text is hidden, or it
	 *  was suppressed
	 */
	public static function isHidden( int $deleted ): bool {
		return ( $deleted & self::HIDDEN_BITS ) !== 0;
	}

	/**
	 * @param bool $isProposal Whether the page is a proposal page
	 * @param int|string|null $revision The revision to use (see revision()), or why
	 *  there is none: self::LEFT_UNREVIEWED or self::LEFT_HIDDEN; null when it was
	 *  not asked
	 * @param ConsentDecision|null $consent What ConsentRule decided for that revision,
	 *  or null when it was not asked
	 * @param bool $accepted Whether a reviewer accepted that revision
	 * @param bool $pending Whether a later revision waits for review
	 * @return ConsentDecision Which revision is used, when the proposal is used
	 */
	public static function decide(
		bool $isProposal,
		int|string|null $revision,
		?ConsentDecision $consent,
		bool $accepted = false,
		bool $pending = false
	): ConsentDecision {
		if ( !$isProposal ) {
			return new ConsentDecision( false, self::LEFT_ELSEWHERE );
		}
		if ( is_string( $revision ) ) {
			return new ConsentDecision( false, $revision );
		}
		if ( !$revision || !$consent ) {
			return new ConsentDecision( false, ConsentRule::LEFT_MISSING );
		}
		if ( !$consent->used ) {
			return $consent;
		}
		return new ConsentDecision( true, $consent->reason, $revision, $accepted, $accepted && $pending );
	}

	/**
	 * Why a proposal can be left out, in the order reports list them. A page
	 * that is not a proposal page is not a proposal left out, so reports count
	 * it on its own. A revision that cannot be read is listed where pages are
	 * reviewed, since an accepted revision can be an old one whose text was
	 * hidden since; elsewhere reports name the reason only when it happens.
	 *
	 * @param string $mode ConsentRule::OPT_IN or ConsentRule::OPT_OUT
	 * @param bool $reviewed Whether FlaggedRevs or Approved Revs runs on the wiki
	 * @return string[]
	 */
	public static function leftOutReasons( string $mode, bool $reviewed ): array {
		return array_merge(
			ConsentRule::leftOutReasons( $mode ),
			$reviewed ? [ self::LEFT_UNREVIEWED, self::LEFT_HIDDEN ] : []
		);
	}
}
