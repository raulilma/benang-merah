<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Extension\BenangMerah\Consent\ConsentDecision;
use MediaWiki\Extension\BenangMerah\Consent\ConsentPolicy;
use MediaWiki\Extension\BenangMerah\Consent\ConsentRule;
use MediaWiki\Title\Title;
use Wikimedia\Message\MessageValue;

/**
 * The one place that decides whether a page may be used as a proposal:
 * exported for grouping, named and quoted. exportResponses.php and
 * Special:BenangMerah both ask it, page by page, so they always agree.
 *
 * It asks three questions, in the order of ProposalRule, and each only of the
 * pages that passed the ones before: whether the page is a proposal page
 * (ProposalPages), whether its consent counts (ConsentPolicy), and, where
 * FlaggedRevs or Approved Revs reviews it, whether what it says now is what a
 * reviewer accepted (ReviewedRevisions). So neither the consent, the history
 * nor the words of a page that is not a proposal page are ever read.
 *
 * Everything is keyed by page id, so a proposal keeps its answer when its page
 * is moved, as long as it stays among the proposal pages.
 *
 * While a setting is not usable, no page is used, the export stops, and
 * Special:BenangMerah says what is wrong.
 */
class ProposalPolicy {

	private ProposalPages $pages;

	private ConsentPolicy $consent;

	private ReviewedRevisions $review;

	/** @var MessageValue[]|null */
	private ?array $problems = null;

	/**
	 * @param ProposalPages $pages
	 * @param ConsentPolicy $consent
	 * @param ReviewedRevisions $review
	 */
	public function __construct( ProposalPages $pages, ConsentPolicy $consent, ReviewedRevisions $review ) {
		$this->pages = $pages;
		$this->consent = $consent;
		$this->review = $review;
	}

	/**
	 * @return ProposalPages Where the proposal pages are
	 */
	public function getPages(): ProposalPages {
		return $this->pages;
	}

	/**
	 * @return ConsentPolicy The consent mode and categories
	 */
	public function getConsent(): ConsentPolicy {
		return $this->consent;
	}

	/**
	 * @return ReviewedRevisions The review extensions this wiki runs
	 */
	public function getReview(): ReviewedRevisions {
		return $this->review;
	}

	/**
	 * @return MessageValue[] What makes the settings unusable, in the order the
	 *  questions are asked; empty when they are fine
	 */
	public function getProblems(): array {
		if ( $this->problems === null ) {
			$this->problems = array_merge(
				$this->pages->getProblems(),
				$this->consent->getProblems(),
				$this->review->getProblems()
			);
		}
		return $this->problems;
	}

	/**
	 * @param Title[] $pages Pages that may be proposals, by any keys
	 * @return array<int,ConsentDecision> A decision for each page that exists, by page id
	 */
	public function decide( array $pages ): array {
		$byId = [];
		foreach ( $pages as $page ) {
			$id = $page->getArticleID();
			if ( $id > 0 ) {
				$byId[$id] = $page;
			}
		}
		if ( !$byId ) {
			return [];
		}
		$decisions = [];
		if ( $this->getProblems() ) {
			foreach ( $byId as $id => $page ) {
				$decisions[$id] = new ConsentDecision( false, ConsentRule::LEFT_SETTINGS );
			}
			return $decisions;
		}

		$proposals = array_intersect_key( $byId, $this->pages->getMembersAmong( $byId ) );
		$consent = $this->consent->decide( $proposals );
		$consented = array_filter(
			$proposals,
			static fn ( int $id ) => isset( $consent[$id] ) && $consent[$id]->used,
			ARRAY_FILTER_USE_KEY
		);
		$waiting = $consented ? $this->review->check( $consented ) : [];

		foreach ( $byId as $id => $page ) {
			$decisions[$id] = ProposalRule::decide(
				isset( $proposals[$id] ),
				$consent[$id] ?? null,
				$waiting[$id] ?? null
			);
		}
		return $decisions;
	}
}
