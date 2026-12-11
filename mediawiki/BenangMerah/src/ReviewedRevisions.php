<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use ApprovedRevs;
use FlaggableWikiPage;
use MediaWiki\Revision\RevisionAccessException;
use MediaWiki\Revision\RevisionLookup;
use MediaWiki\Title\Title;
use Psr\Log\LoggerInterface;
use Throwable;
use Wikimedia\Message\MessageValue;

/**
 * Which proposals a reviewer accepted, on a wiki where FlaggedRevs or
 * Approved Revs reviews pages before readers see them, for example because
 * minors write there. Where one of them reviews a proposal's page, the
 * proposal is used only while what its page says now is what a reviewer
 * accepted (see ProposalRule::review()). A page that neither reviews, and
 * every page of a wiki that runs neither, is used as before.
 *
 * Each extension is asked through its own classes, as it decides itself which
 * pages it reviews: FlaggedRevs for the stable revision of a page it reviews,
 * Approved Revs for the approved revision of a page it can approve. When the
 * answer cannot be read, the proposal waits, as if it were not reviewed yet.
 */
class ReviewedRevisions {

	/** The review extensions Benang Merah knows, by the name MediaWiki loads them by */
	public const EXTENSIONS = [
		'FlaggedRevs' => 'FlaggedRevs',
		'ApprovedRevs' => 'Approved Revs',
	];

	/** @var string[] */
	private array $extensions;

	private RevisionLookup $revisionLookup;

	private LoggerInterface $logger;

	/**
	 * @param string[] $extensions The keys of self::EXTENSIONS that this wiki runs
	 * @param RevisionLookup $revisionLookup
	 * @param LoggerInterface $logger
	 */
	public function __construct( array $extensions, RevisionLookup $revisionLookup, LoggerInterface $logger ) {
		$this->extensions = array_values( array_intersect( array_keys( self::EXTENSIONS ), $extensions ) );
		$this->revisionLookup = $revisionLookup;
		$this->logger = $logger;
	}

	/**
	 * @return string[] The review extensions this wiki runs, by the names people know them by
	 */
	public function getNames(): array {
		return array_map( static fn ( string $extension ) => self::EXTENSIONS[$extension], $this->extensions );
	}

	/**
	 * A review extension whose classes are not what Benang Merah asks, after a
	 * change in that extension, is a problem: no proposal is used until it is
	 * fixed, rather than every proposal being used unreviewed.
	 *
	 * @return MessageValue[]
	 */
	public function getProblems(): array {
		$problems = [];
		foreach ( $this->extensions as $extension ) {
			if ( !$this->canAsk( $extension ) ) {
				$problems[] = MessageValue::new( 'benangmerah-review-error' )
					->plaintextParams( self::EXTENSIONS[$extension] );
			}
		}
		return $problems;
	}

	/**
	 * @param array<int,Title> $pages Proposal pages, by page id
	 * @return array<int,string> Why a page waits for a reviewer, by page id, for the
	 *  pages that do: ProposalRule::LEFT_UNREVIEWED or ProposalRule::LEFT_CHANGED
	 */
	public function check( array $pages ): array {
		$waiting = [];
		foreach ( $pages as $id => $page ) {
			foreach ( $this->extensions as $extension ) {
				$reviewed = $this->reviewedRevision( $extension, $page );
				$latest = $page->getLatestRevID();
				$reason = ProposalRule::review(
					$reviewed,
					$latest,
					fn () => $this->sameText( (int)$reviewed, $latest )
				);
				if ( $reason !== null ) {
					$waiting[$id] = $reason;
					break;
				}
			}
		}
		return $waiting;
	}

	/**
	 * @param string $extension A key of self::EXTENSIONS
	 * @return bool Whether the extension's classes have what Benang Merah asks them
	 */
	private function canAsk( string $extension ): bool {
		if ( $extension === 'FlaggedRevs' ) {
			return method_exists( FlaggableWikiPage::class, 'getTitleInstance' )
				&& method_exists( FlaggableWikiPage::class, 'isReviewable' )
				&& method_exists( FlaggableWikiPage::class, 'getStable' );
		}
		return method_exists( ApprovedRevs::class, 'pageIsApprovable' )
			&& method_exists( ApprovedRevs::class, 'getApprovedRevID' );
	}

	/**
	 * @param string $extension A key of self::EXTENSIONS
	 * @param Title $page
	 * @return int|null The revision a reviewer accepted, 0 when the extension reviews
	 *  the page but accepted none of its revisions yet, or null when it does not review it
	 */
	private function reviewedRevision( string $extension, Title $page ): ?int {
		try {
			if ( $extension === 'FlaggedRevs' ) {
				$flaggable = FlaggableWikiPage::getTitleInstance( $page );
				return $flaggable->isReviewable() ? (int)$flaggable->getStable() : null;
			}
			return ApprovedRevs::pageIsApprovable( $page ) ? (int)ApprovedRevs::getApprovedRevID( $page ) : null;
		} catch ( Throwable $e ) {
			$this->logger->warning( 'Cannot read what {extension} accepted of {page}: {message}', [
				'extension' => self::EXTENSIONS[$extension],
				'page' => $page->getPrefixedText(),
				'message' => $e->getMessage(),
			] );
			return 0;
		}
	}

	/**
	 * @param int $reviewed
	 * @param int $latest
	 * @return bool Whether both revisions are of the same page and have the same text,
	 *  as after an edit that was undone
	 */
	private function sameText( int $reviewed, int $latest ): bool {
		$old = $this->revisionLookup->getRevisionById( $reviewed );
		$new = $this->revisionLookup->getRevisionById( $latest );
		if ( !$old || !$new || $old->getPageId() !== $new->getPageId() ) {
			return false;
		}
		try {
			return $old->getSha1() === $new->getSha1();
		} catch ( RevisionAccessException $e ) {
			return false;
		}
	}
}
