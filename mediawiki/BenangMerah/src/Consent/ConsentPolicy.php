<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Consent;

use MediaWiki\Title\Title;
use Wikimedia\Message\MessageValue;

/**
 * Decides whether the consent of a proposal counts, for ProposalPolicy, which
 * decides whether it may be used: exported for grouping, named and quoted. It
 * reads the settings, the consent and opt-out categories, the curators'
 * records and, only where the answer depends on it, a page's history, then
 * applies ConsentRule.
 *
 * Consent is decided on the revision whose words are used: the latest or,
 * where a later edit waits for review, the revision a reviewer accepted. What
 * a revision says is what it answered when it was saved, as RevisionAnswers
 * recorded it (see ConsentHistory), so a change to a template cannot turn an
 * old revision into a yes. A no counts at once all the same: in the edit that
 * waits for review, and in the page's category links as they are now, as
 * after a template change, since a no always wins.
 *
 * Everything is keyed by page id, so a proposal keeps its answer when its page
 * is moved. Nothing is remembered between requests except what each revision
 * answered, which never changes, so a new answer counts from the next view and
 * the next export.
 *
 * While a setting is not usable, no proposal is used, the export stops, and
 * Special:BenangMerah says what is wrong.
 */
class ConsentPolicy {

	/** @var mixed */
	private $modeSetting;

	private ?string $mode;

	private CategorySetting $consentCategory;

	private CategorySetting $optOutCategory;

	private ConsentLog $log;

	private ConsentHistory $history;

	/** @var MessageValue[]|null */
	private ?array $problems = null;

	/**
	 * @param mixed $modeSetting The value of $wgBenangMerahConsentMode
	 * @param CategorySetting $consentCategory Where pages say yes ($wgBenangMerahConsentCategory)
	 * @param CategorySetting $optOutCategory Where pages say no ($wgBenangMerahOptOutCategory)
	 * @param ConsentLog $log
	 * @param ConsentHistory $history
	 */
	public function __construct(
		$modeSetting,
		CategorySetting $consentCategory,
		CategorySetting $optOutCategory,
		ConsentLog $log,
		ConsentHistory $history
	) {
		$this->modeSetting = $modeSetting;
		$this->mode = ConsentRule::mode( $modeSetting );
		$this->consentCategory = $consentCategory;
		$this->optOutCategory = $optOutCategory;
		$this->log = $log;
		$this->history = $history;
	}

	/**
	 * @return string|null ConsentRule::OPT_IN or ConsentRule::OPT_OUT, or null when
	 *  the setting is not a mode
	 */
	public function getMode(): ?string {
		return $this->mode;
	}

	/**
	 * @return Title|null The category where pages say yes, when the setting names one
	 */
	public function getConsentCategory(): ?Title {
		return $this->consentCategory->getTitle();
	}

	/**
	 * @return Title|null The category where pages say no, when the setting names one
	 */
	public function getOptOutCategory(): ?Title {
		return $this->optOutCategory->getTitle();
	}

	/**
	 * Opt-in mode reads both categories, opt-out mode only the opt-out one. With
	 * an unknown mode both are checked, to report everything at once.
	 *
	 * @return MessageValue[] What makes the settings unusable; empty when they are fine
	 */
	public function getProblems(): array {
		if ( $this->problems === null ) {
			$this->problems = [];
			if ( $this->mode === null ) {
				$this->problems[] = MessageValue::new( 'benangmerah-consent-error-mode' )->plaintextParams(
					'$wgBenangMerahConsentMode',
					is_scalar( $this->modeSetting ) ? (string)$this->modeSetting : gettype( $this->modeSetting ),
					ConsentRule::OPT_IN,
					ConsentRule::OPT_OUT
				);
			}
			$categories = $this->mode === ConsentRule::OPT_OUT
				? [ $this->optOutCategory ]
				: [ $this->consentCategory, $this->optOutCategory ];
			foreach ( $categories as $category ) {
				$problem = $category->getProblem();
				if ( $problem ) {
					$this->problems[] = $problem;
				}
			}
		}
		return $this->problems;
	}

	/**
	 * @param Title[] $pages Proposal pages, by any keys
	 * @param array<int,int> $accepted For each page whose latest revision waits for
	 *  review, by page id, the revision a reviewer accepted, which consent is decided
	 *  on instead. Every other page is decided on its latest revision.
	 * @return array<int,ConsentDecision> A decision for each page that exists, by page id
	 */
	public function decide( array $pages, array $accepted = [] ): array {
		$ids = [];
		$latest = [];
		foreach ( $pages as $page ) {
			$id = $page->getArticleID();
			if ( $id > 0 ) {
				$ids[$id] = $id;
				$latest[$id] = $page->getLatestRevID();
			}
		}
		if ( !$ids ) {
			return [];
		}
		$decisions = [];
		if ( $this->getProblems() ) {
			foreach ( $ids as $id ) {
				$decisions[$id] = new ConsentDecision( false, ConsentRule::LEFT_SETTINGS );
			}
			return $decisions;
		}
		$mode = (string)$this->mode;
		$accepted = array_intersect_key( $accepted, $ids );
		$current = array_diff_key( $ids, $accepted );
		$category = $this->getConsentCategory();
		$categoryKey = $category ? $category->getDBkey() : '';
		$optOut = $this->getOptOutCategory();
		$optOutKey = $optOut ? $optOut->getDBkey() : '';

		// What the latest revision of each page said when it was saved. Its no
		// counts, and so do the category links when they say no now, also on a
		// page with an edit that waits for review.
		$latestOf = array_intersect_key( $latest, $current );
		$linkedNo = $this->optOutCategory->getMembersAmong( $ids );
		$optedOut = $linkedNo;
		foreach ( $this->history->latestInCategory( $latestOf, $optOutKey, static fn () => $linkedNo ) as $id => $no ) {
			if ( $no === true ) {
				$optedOut[$id] = true;
			}
		}
		$saysYes = [];
		if ( $mode === ConsentRule::OPT_IN ) {
			$answers = $this->history->latestInCategory(
				$latestOf,
				$categoryKey,
				fn ( array $pageIds ) => $this->consentCategory->getMembersAmong( $pageIds )
			);
			foreach ( $answers as $id => $yes ) {
				if ( $yes === true ) {
					$saysYes[$id] = true;
				}
			}
		}

		if ( $accepted ) {
			$this->history->preload(
				array_merge( array_values( $accepted ), array_values( array_intersect_key( $latest, $accepted ) ) ),
				[ $categoryKey, $optOutKey ]
			);
		}
		foreach ( $accepted as $id => $revId ) {
			if ( ConsentRule::saysNo(
				$this->history->isInCategory( $revId, $optOutKey ),
				$this->history->isInCategory( $latest[$id], $optOutKey )
			) ) {
				$optedOut[$id] = true;
			} elseif ( $mode === ConsentRule::OPT_IN && ConsentRule::saysYes(
				$this->history->isInCategory( $revId, $categoryKey ),
				$this->history->isInCategory( $latest[$id], $categoryKey )
			) ) {
				$saysYes[$id] = true;
			}
		}
		$records = $this->log->getLatest( $ids );

		// A page's history matters only when its own yes decides, or when a curator's
		// record of consent does, which a no that the page said later may have ended.
		$traced = $mode !== ConsentRule::OPT_IN ? [] : array_filter(
			$ids,
			static fn ( int $id ) => !isset( $optedOut[$id] ) && ( isset( $records[$id] )
				? $records[$id][0] === ConsentRule::RECORD_CONSENT
				: isset( $saysYes[$id] ) )
		);
		$histories = $traced ? $this->history->getRevisions( $traced ) : [];
		// One query for what the revisions that may be read below answered.
		$read = [];
		foreach ( $histories as $id => $history ) {
			$parts = [ $history ];
			if ( isset( $accepted[$id] ) ) {
				$parts[] = ConsentRule::historyUntil( $history, $accepted[$id] );
			}
			foreach ( $parts as $part ) {
				$read[] = array_column( array_slice( $part, -ConsentRule::MAX_REVISIONS_READ - 1 ), 'id' );
			}
		}
		if ( $read ) {
			$this->history->preload(
				array_values( array_unique( array_merge( ...$read ) ) ), [ $categoryKey, $optOutKey ]
			);
		}
		$saysNo = fn ( int $revId ): ?bool => $this->history->isInCategory( $revId, $optOutKey );
		$carriesYes = fn ( int $revId ): ?bool => ConsentRule::carriesYes(
			$this->history->isInCategory( $revId, $categoryKey ),
			static fn () => $saysNo( $revId )
		);
		foreach ( array_intersect_key( $records, $traced ) as $id => [ , $recordedAt ] ) {
			if ( ConsentRule::endsRecord( $histories[$id] ?? [], $recordedAt, $saysNo ) ) {
				unset( $records[$id] );
			}
		}

		foreach ( $ids as $id ) {
			$decisions[$id] = ConsentRule::decide(
				$mode,
				isset( $optedOut[$id] ),
				$records[$id][0] ?? null,
				isset( $saysYes[$id] ),
				static fn () => ConsentRule::givenByAuthor(
					$histories[$id] ?? [], $accepted[$id] ?? null, $carriesYes
				)
			);
		}
		return $decisions;
	}
}
