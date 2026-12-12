<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Consent;

/**
 * Whether one proposal may be used, and why. A proposal that is not used is
 * neither exported for grouping nor named nor quoted. ConsentRule decides it
 * for consent, and ProposalRule for everything else, including which revision
 * of the proposal's page is used.
 *
 * This class has no MediaWiki dependencies, so it can be unit tested on its own.
 */
class ConsentDecision {

	/**
	 * @param bool $used Whether the proposal may be used
	 * @param string $reason One of the ConsentRule::USED_* or ConsentRule::LEFT_*
	 *  constants, or one of the ProposalRule::LEFT_* constants
	 * @param int $revision The revision of the proposal's page that is used: its words
	 *  are read from it, and its consent was decided on it. 0 when the proposal is not
	 *  used, or when ConsentRule alone decided.
	 * @param bool $accepted Whether a reviewer accepted that revision, on a page that
	 *  FlaggedRevs or Approved Revs reviews. Its words are then read from the revision
	 *  itself rather than from Semantic MediaWiki's data for the page.
	 * @param bool $pending Whether a later revision of the page waits for review, so
	 *  that the words come from an older revision than the latest
	 */
	public function __construct(
		public readonly bool $used,
		public readonly string $reason,
		public readonly int $revision = 0,
		public readonly bool $accepted = false,
		public readonly bool $pending = false
	) {
	}
}
