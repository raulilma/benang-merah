<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Consent;

use Exception;
use MediaWiki\Extension\BenangMerah\ProposalRule;
use MediaWiki\Revision\RevisionLookup;
use MediaWiki\Revision\RevisionRecord;
use MediaWiki\Revision\RevisionRenderer;
use Psr\Log\LoggerInterface;
use Wikimedia\IPUtils;
use Wikimedia\ObjectCache\WANObjectCache;
use Wikimedia\Rdbms\IConnectionProvider;

/**
 * What ConsentRule needs to know about a page's history: who made each
 * revision, and whether a revision put the page in a category: an older one
 * that may have recorded the yes, or, where a later edit waits for review, the
 * revision a reviewer accepted and the edit that waits.
 *
 * Whether a revision puts its page in a category is read by rendering that
 * revision, as MediaWiki does when it saves a page's links. A revision never
 * changes, so the answer is cached by revision id; a new answer always comes
 * with a new revision, which is checked against the page's category links as
 * they are now. A revision whose text is hidden, or that was suppressed, is
 * never read, and no answer cached before that is used.
 */
class ConsentHistory {

	private IConnectionProvider $dbProvider;

	private RevisionLookup $revisionLookup;

	private RevisionRenderer $revisionRenderer;

	private WANObjectCache $cache;

	private LoggerInterface $logger;

	/**
	 * @param IConnectionProvider $dbProvider
	 * @param RevisionLookup $revisionLookup
	 * @param RevisionRenderer $revisionRenderer
	 * @param WANObjectCache $cache
	 * @param LoggerInterface $logger
	 */
	public function __construct(
		IConnectionProvider $dbProvider,
		RevisionLookup $revisionLookup,
		RevisionRenderer $revisionRenderer,
		WANObjectCache $cache,
		LoggerInterface $logger
	) {
		$this->dbProvider = $dbProvider;
		$this->revisionLookup = $revisionLookup;
		$this->revisionRenderer = $revisionRenderer;
		$this->cache = $cache;
		$this->logger = $logger;
	}

	/**
	 * @param int[] $pageIds
	 * @return array<int,array<int,array{id:int,actor:int,named:bool}>> The revisions of
	 *  each page, oldest first, by page id. A revision is named when it was made by a
	 *  user name rather than an IP address.
	 */
	public function getRevisions( array $pageIds ): array {
		$pageIds = array_values( array_unique( array_filter( $pageIds ) ) );
		if ( !$pageIds ) {
			return [];
		}
		$rows = $this->dbProvider->getReplicaDatabase()->newSelectQueryBuilder()
			->select( [ 'rev_page', 'rev_id', 'rev_actor', 'actor_name' ] )
			->from( 'revision' )
			->join( 'actor', null, 'actor_id = rev_actor' )
			->where( [ 'rev_page' => $pageIds ] )
			->orderBy( [ 'rev_page', 'rev_timestamp', 'rev_id' ] )
			->caller( __METHOD__ )
			->fetchResultSet();
		$revisions = [];
		foreach ( $rows as $row ) {
			$revisions[(int)$row->rev_page][] = [
				'id' => (int)$row->rev_id,
				'actor' => (int)$row->rev_actor,
				'named' => !IPUtils::isIPAddress( (string)$row->actor_name ),
			];
		}
		return $revisions;
	}

	/**
	 * @param int $revId
	 * @param string $category A category's DB key, without the namespace
	 * @return bool|null Whether that revision puts its page in the category, or null
	 *  when the revision cannot be read, or must not be: its text is hidden, or it
	 *  was suppressed
	 */
	public function isInCategory( int $revId, string $category ): ?bool {
		$revision = $this->revisionLookup->getRevisionById( $revId );
		if ( !$revision || ProposalRule::isHidden( $revision->getVisibility() ) ) {
			return null;
		}
		$answer = $this->cache->getWithSetCallback(
			$this->cache->makeKey( 'benangmerah-revision-category', $revId, md5( $category ) ),
			WANObjectCache::TTL_WEEK,
			function ( $old, &$ttl ) use ( $revision, $category ) {
				$categories = $this->categoriesOf( $revision );
				if ( $categories === null ) {
					$ttl = WANObjectCache::TTL_UNCACHEABLE;
					return 'unknown';
				}
				return in_array( $category, $categories, true ) ? 'yes' : 'no';
			}
		);
		return $answer === 'unknown' ? null : $answer === 'yes';
	}

	/**
	 * @param RevisionRecord $revision
	 * @return string[]|null DB keys of the categories the revision puts its page in,
	 *  or null when it cannot be read
	 */
	private function categoriesOf( RevisionRecord $revision ): ?array {
		try {
			// Rendered as for the page's links; a hidden or suppressed revision never
			// gets here. Only the answer leaves this class, never the text.
			$rendered = $this->revisionRenderer->getRenderedRevision( $revision, null, null, [
				'audience' => RevisionRecord::RAW,
				'for-links-update' => true,
			] );
			if ( !$rendered ) {
				return null;
			}
			$names = $rendered->getRevisionParserOutput( [ 'generate-html' => false ] )->getCategoryNames();
		} catch ( Exception $e ) {
			$this->logger->warning( 'Cannot read the categories of revision {revId}: {message}', [
				'revId' => $revision->getId(),
				'message' => $e->getMessage(),
			] );
			return null;
		}
		return array_map( 'strval', $names );
	}
}
