<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Extension\BenangMerah\Consent\ConsentDecision;
use MediaWiki\Extension\BenangMerah\Consent\ConsentPolicy;
use MediaWiki\Extension\BenangMerah\Consent\ConsentRule;
use MediaWiki\Extension\BenangMerah\Consent\GuardianRecord;
use MediaWiki\Title\Title;
use Wikimedia\Message\MessageValue;

/**
 * The one place that decides whether a page may be used as a proposal:
 * exported for grouping, named and quoted, and from which of its revisions.
 * exportResponses.php and Special:BenangMerah both ask it, page by page, so
 * they always agree.
 *
 * It asks its questions in the order of ProposalRule, and each only of the
 * pages that passed the ones before: whether the page is a proposal page
 * (ProposalPages); which of its revisions is used (ReviewedRevisions): where
 * FlaggedRevs or Approved Revs reviews it, the one a reviewer accepted, even
 * while a later edit waits for review, and otherwise the latest, as long as
 * that revision may be read; whether its consent counts on that revision
 * (ConsentPolicy); and, where it needs one, whether a curator recorded a
 * parent's or guardian's agreement (GuardianRecord). So neither the consent,
 * the history nor the words of a page that is not a proposal page are ever
 * read.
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

	private ?GuardianRecord $guardian;

	/** @var MessageValue[]|null */
	private ?array $problems = null;

	/**
	 * @param ProposalPages $pages
	 * @param ConsentPolicy $consent
	 * @param ReviewedRevisions $review
	 * @param GuardianRecord|null $guardian Who needs a guardian's agreement; null for nobody
	 */
	public function __construct(
		ProposalPages $pages,
		ConsentPolicy $consent,
		ReviewedRevisions $review,
		?GuardianRecord $guardian = null
	) {
		$this->pages = $pages;
		$this->consent = $consent;
		$this->review = $review;
		$this->guardian = $guardian;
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
	 * @return ReviewedRevisions The review extensions this wiki runs, and which revision is used
	 */
	public function getReview(): ReviewedRevisions {
		return $this->review;
	}

	/**
	 * @return GuardianRecord|null Who needs a guardian's agreement; null for nobody
	 */
	public function getGuardian(): ?GuardianRecord {
		return $this->guardian;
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
				$this->guardian ? $this->guardian->getProblems() : [],
				$this->review->getProblems()
			);
		}
		return $this->problems;
	}

	/**
	 * @param Title[] $pages Pages that may be proposals, by any keys
	 * @return array<int,ConsentDecision> A decision for each page that exists, by page id.
	 *  A proposal that is used carries the revision its words are read from.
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
		$chosen = $proposals ? $this->review->choose( $proposals ) : [];
		$usable = array_filter( $chosen, 'is_array' );
		// Where a later edit waits for review, consent is decided on the accepted revision.
		$pending = [];
		foreach ( $usable as $id => [ $revision, $accepted ] ) {
			if ( $accepted && $revision !== $proposals[$id]->getLatestRevID() ) {
				$pending[$id] = $revision;
			}
		}
		$consent = $usable ? $this->consent->decide( array_intersect_key( $proposals, $usable ), $pending ) : [];
		if ( $this->guardian && $consent ) {
			$consent = $this->guardian->apply( $consent, $proposals, $pending );
		}

		foreach ( $byId as $id => $page ) {
			$answer = $chosen[$id] ?? null;
			$decisions[$id] = ProposalRule::decide(
				isset( $proposals[$id] ),
				is_array( $answer ) ? $answer[0] : $answer,
				$consent[$id] ?? null,
				is_array( $answer ) && $answer[1],
				isset( $pending[$id] )
			);
		}
		return $decisions;
	}
}
