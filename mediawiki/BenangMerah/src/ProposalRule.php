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
 * 2. Its consent counts (see ConsentRule).
 * 3. Where FlaggedRevs or Approved Revs reviews its page, what the page says
 *    now is what a reviewer accepted: its latest revision is the reviewed one,
 *    or has the same text. Until then the proposal waits, whether it was never
 *    reviewed or changed since its last review.
 */
class ProposalRule {

	/** Left out: not a proposal page */
	public const LEFT_ELSEWHERE = 'elsewhere';
	/** Left out: the wiki reviews its page, and no revision of it was accepted yet */
	public const LEFT_UNREVIEWED = 'unreviewed';
	/** Left out: the wiki reviews its page, and the page changed since its last review */
	public const LEFT_CHANGED = 'changed';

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
	 * Whether a review extension lets a proposal be used.
	 *
	 * Semantic MediaWiki holds the words of a page's latest revision, and the
	 * consent categories are read as the page's links are now. So a proposal is
	 * used only while its latest revision is what a reviewer accepted, never
	 * through an older reviewed revision: the words and the consent would then
	 * come from two different versions of the page.
	 *
	 * @param int|null $reviewed The revision a reviewer accepted; 0 when the
	 *  extension reviews the page but accepted none of its revisions yet; null
	 *  when it does not review the page
	 * @param int $latest The page's latest revision
	 * @param callable():bool $sameText Whether the latest revision has the same
	 *  text as the reviewed one. Called only when the answer decides.
	 * @return string|null self::LEFT_UNREVIEWED or self::LEFT_CHANGED when the
	 *  proposal waits for a reviewer, or null when it may be used
	 */
	public static function review( ?int $reviewed, int $latest, callable $sameText ): ?string {
		if ( $reviewed === null ) {
			// Nobody reviews this page, so readers see its latest revision too.
			return null;
		}
		if ( $reviewed <= 0 ) {
			return self::LEFT_UNREVIEWED;
		}
		if ( $reviewed === $latest || $sameText() ) {
			return null;
		}
		return self::LEFT_CHANGED;
	}

	/**
	 * @param bool $isProposal Whether the page is a proposal page
	 * @param ConsentDecision|null $consent What ConsentRule decided for it, or null
	 *  when it was not asked
	 * @param string|null $review What review() said, or null when nothing holds it back
	 * @return ConsentDecision
	 */
	public static function decide( bool $isProposal, ?ConsentDecision $consent, ?string $review ): ConsentDecision {
		if ( !$isProposal ) {
			return new ConsentDecision( false, self::LEFT_ELSEWHERE );
		}
		if ( !$consent ) {
			return new ConsentDecision( false, ConsentRule::LEFT_MISSING );
		}
		if ( !$consent->used || $review === null ) {
			return $consent;
		}
		return new ConsentDecision( false, $review );
	}

	/**
	 * Why a proposal can be left out, in the order reports list them. A page
	 * that is not a proposal page is not a proposal left out, so reports count
	 * it on its own.
	 *
	 * @param string $mode ConsentRule::OPT_IN or ConsentRule::OPT_OUT
	 * @param bool $reviewed Whether FlaggedRevs or Approved Revs runs on the wiki
	 * @return string[]
	 */
	public static function leftOutReasons( string $mode, bool $reviewed ): array {
		return array_merge(
			ConsentRule::leftOutReasons( $mode ),
			$reviewed ? [ self::LEFT_UNREVIEWED, self::LEFT_CHANGED ] : []
		);
	}
}
