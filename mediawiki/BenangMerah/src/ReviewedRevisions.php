<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use ApprovedRevs;
use FlaggableWikiPage;
use MediaWiki\Title\Title;
use Psr\Log\LoggerInterface;
use Throwable;
use Wikimedia\Message\MessageValue;
use Wikimedia\Rdbms\IConnectionProvider;

/**
 * Which revision of each proposal page is used, on a wiki where FlaggedRevs
 * or Approved Revs may review pages before readers see them, for example
 * because minors write there. Where one of them reviews a proposal's page, it
 * is the revision a reviewer accepted, even while a later edit waits for
 * review; otherwise the latest revision (see ProposalRule::revision()). A
 * page that neither reviews, and every page of a wiki that runs neither, is
 * used as before.
 *
 * Each extension is asked through its own classes, as it decides itself which
 * pages it reviews: FlaggedRevs for the stable revision of a page it reviews,
 * Approved Revs for the approved revision of a page it can approve. When the
 * answer cannot be read, the proposal waits, as if it were not reviewed yet.
 *
 * A revision whose text is hidden, or that was suppressed, is never read, so
 * a proposal whose revision is one of them is left out (ProposalRule::isHidden()).
 */
class ReviewedRevisions {

	/** The review extensions Benang Merah knows, by the names in their extension.json */
	public const EXTENSIONS = [ 'FlaggedRevs', 'Approved Revs' ];

	/** @var string[] */
	private array $extensions;

	private IConnectionProvider $dbProvider;

	private LoggerInterface $logger;

	/**
	 * @param string[] $extensions Those of self::EXTENSIONS that this wiki runs
	 * @param IConnectionProvider $dbProvider
	 * @param LoggerInterface $logger
	 */
	public function __construct( array $extensions, IConnectionProvider $dbProvider, LoggerInterface $logger ) {
		$this->extensions = array_values( array_intersect( self::EXTENSIONS, $extensions ) );
		$this->dbProvider = $dbProvider;
		$this->logger = $logger;
	}

	/**
	 * @return string[] The review extensions this wiki runs
	 */
	public function getNames(): array {
		return $this->extensions;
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
				$problems[] = MessageValue::new( 'benangmerah-review-error' )->plaintextParams( $extension );
			}
		}
		return $problems;
	}

	/**
	 * @param array<int,Title> $pages Proposal pages, by page id
	 * @return array<int,array{0:int,1:bool}|string> For each page, by page id: the
	 *  revision to use and whether a reviewer accepted it; or why there is none,
	 *  ProposalRule::LEFT_UNREVIEWED or ProposalRule::LEFT_HIDDEN
	 */
	public function choose( array $pages ): array {
		$chosen = [];
		foreach ( $pages as $id => $page ) {
			$accepted = [];
			foreach ( $this->extensions as $extension ) {
				$reviewed = $this->reviewedRevision( $extension, $page );
				if ( $reviewed !== null ) {
					$accepted[$extension] = $reviewed;
				}
			}
			$revision = ProposalRule::revision( $accepted, $page->getLatestRevID() );
			$chosen[$id] = is_int( $revision ) ? [ $revision, (bool)$accepted ] : $revision;
		}
		$readable = $this->readable( array_filter( $chosen, 'is_array' ) );
		foreach ( $chosen as $id => $answer ) {
			if ( is_array( $answer ) && !isset( $readable[$id] ) ) {
				$chosen[$id] = ProposalRule::LEFT_HIDDEN;
			}
		}
		return $chosen;
	}

	/**
	 * One query for every page instead of one per page.
	 *
	 * @param array<int,array{0:int,1:bool}> $chosen The revision chosen for each page, by page id
	 * @return array<int,true> The pages, by id, whose chosen revision is one of their
	 *  own and may be read
	 */
	private function readable( array $chosen ): array {
		$revisions = [];
		foreach ( $chosen as [ $revision ] ) {
			if ( $revision > 0 ) {
				$revisions[] = $revision;
			}
		}
		$readable = [];
		$dbr = $this->dbProvider->getReplicaDatabase();
		foreach ( array_chunk( array_values( array_unique( $revisions ) ), 500 ) as $chunk ) {
			$rows = $dbr->newSelectQueryBuilder()
				->select( [ 'rev_id', 'rev_page', 'rev_deleted' ] )
				->from( 'revision' )
				->where( [ 'rev_id' => $chunk ] )
				->caller( __METHOD__ )
				->fetchResultSet();
			foreach ( $rows as $row ) {
				$id = (int)$row->rev_page;
				if ( isset( $chosen[$id] ) && $chosen[$id][0] === (int)$row->rev_id
					&& !ProposalRule::isHidden( (int)$row->rev_deleted )
				) {
					$readable[$id] = true;
				}
			}
		}
		return $readable;
	}

	/**
	 * @param string $extension One of self::EXTENSIONS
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
	 * @param string $extension One of self::EXTENSIONS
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
				'extension' => $extension,
				'page' => $page->getPrefixedText(),
				'message' => $e->getMessage(),
			] );
			return 0;
		}
	}
}
