<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Deferred\DeferredUpdates;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\ReadingKeys;
use Wikimedia\ObjectCache\WANObjectCache;
use Wikimedia\Rdbms\IConnectionProvider;

/**
 * Which proposals of a result ProposalPolicy uses, kept in the object cache,
 * so that a view of a large Wikithon need not decide for every one of them
 * again to count them. Only that is kept: whether its reader may read each
 * page is asked at each view, since it can change with nothing on the wiki
 * changing (a setting, an extension such as Lockdown, the reader's groups),
 * and so are which proposals a view names, links or quotes (ProposalLookup).
 *
 * What is kept for a result is found by the proposals it names and their
 * pages, so every revision of a result that names the same proposals, as
 * after a curator action, finds the same entry, and by the settings that
 * decide, so that a change to one of them takes effect at once. It is kept
 * for an hour at most, and dropped at once when anything it was decided from
 * changes: a proposal's page is saved, imported, moved, merged, deleted or
 * restored, a revision of it is hidden, its categories or page properties
 * change, a reviewer accepts or rejects a revision of it, a curator records
 * consent, a guardian's agreement or that its writer is 18 or over, or the
 * answers of one of its revisions are recorded. The reading index tells which
 * results pin a proposal to the page that changed (see ReadingIndex). A block
 * that hides a user's name, or its end, hides or shows every revision they
 * made, so it drops what is kept for every result.
 *
 * So it is kept only for a result that pins every proposal it names to a
 * page (revisions, since schema 1.1), and only once the reading index holds
 * all of those pages: until then, a change to one of them could not find the
 * result. A result made before, which names its proposals by title, is
 * decided at each view, as are all results on a wiki where a page's review
 * can change on its own (see ServiceWiring).
 *
 * It is kept in the database's object cache, whatever $wgMainCacheType is, so
 * that a change made by a maintenance script or a job reaches what web
 * requests read.
 */
class DecisionCache {

	/** How long a result's decisions are kept at most, in seconds */
	public const TTL = 3600;

	/** Raised whenever what is kept, or how it is decided, changes. */
	private const VERSION = 1;

	/** A result is purged again for the same request's next change after this many seconds. */
	private const PURGE_EVERY = 1.0;

	private ?WANObjectCache $cache;

	private ReadingIndex $index;

	private IConnectionProvider $dbProvider;

	private string $settings;

	/** @var array<int,float> When this request last purged each result, by page id */
	private array $purged = [];

	/**
	 * @param WANObjectCache|null $cache Where decisions are kept, or null to keep none
	 * @param ReadingIndex $index Which results pin a proposal to which page
	 * @param IConnectionProvider $dbProvider
	 * @param string $settings What the settings that decide are, as a hash, so that
	 *  decisions made under others are never used
	 */
	public function __construct(
		?WANObjectCache $cache, ReadingIndex $index, IConnectionProvider $dbProvider, string $settings
	) {
		$this->cache = $cache;
		$this->index = $index;
		$this->dbProvider = $dbProvider;
		$this->settings = $settings;
	}

	/**
	 * @param int $resultPageId The result page
	 * @param ClustersDocument $doc The result it holds
	 * @param callable():string[] $decide Which of the result's proposals the policy uses
	 *  now, by response id, decided for every one of them
	 * @return string[]|null Which of them it uses, kept or decided now, or null when
	 *  nothing may be kept for this result, so that the caller decides as before
	 */
	public function getUsed( int $resultPageId, ClustersDocument $doc, callable $decide ): ?array {
		$marker = ReadingKeys::marker( $doc );
		if ( !$this->cache || $resultPageId <= 0 || $marker === null ) {
			return null;
		}
		$used = $this->cache->getWithSetCallback(
			$this->valueKey( $resultPageId, $marker ),
			self::TTL,
			function ( $old, &$ttl, array &$setOpts ) use ( $resultPageId, $marker, $decide ) {
				$dbr = $this->dbProvider->getReplicaDatabase();
				$lag = $dbr->getSessionLagStatus();
				$setOpts['lag'] = $lag['lag'];
				$setOpts['since'] = $lag['since'];
				// Asked first, from the same database as the decisions: once the index
				// holds the result's pages, a later change to one of them finds it.
				if ( !$this->index->has( $resultPageId, $marker ) ) {
					$ttl = WANObjectCache::TTL_UNCACHEABLE;
				}
				return array_values( array_map( 'strval', $decide() ) );
			},
			[ 'checkKeys' => $this->checkKeys( $resultPageId ) ]
		);
		return is_array( $used ) ? $used : null;
	}

	/**
	 * What is kept for a result, without deciding anything when nothing is kept,
	 * for a view that counts only a few of its proposals, as an embed does.
	 *
	 * @param int $resultPageId The result page
	 * @param ClustersDocument $doc The result it holds
	 * @return string[]|null Which of its proposals the policy uses, or null when
	 *  nothing is kept for it now
	 */
	public function peekUsed( int $resultPageId, ClustersDocument $doc ): ?array {
		$marker = ReadingKeys::marker( $doc );
		if ( !$this->cache || $resultPageId <= 0 || $marker === null ) {
			return null;
		}
		$ttl = null;
		$used = $this->cache->get(
			$this->valueKey( $resultPageId, $marker ), $ttl, $this->checkKeys( $resultPageId )
		);
		// A negative time to live: purged or expired since it was kept.
		return is_array( $used ) && $ttl !== null && $ttl > 0 ? $used : null;
	}

	/**
	 * Drop what is kept for every result that pins a proposal to one of these
	 * pages, once the change to them is saved.
	 *
	 * @param int[] $pageIds Pages of proposals that changed
	 */
	public function purgePages( array $pageIds ): void {
		$pageIds = array_values( array_unique( array_filter(
			array_map( 'intval', $pageIds ), static fn ( int $id ) => $id > 0
		) ) );
		if ( !$this->cache || !$pageIds ) {
			return;
		}
		DeferredUpdates::addCallableUpdate( function () use ( $pageIds ) {
			$this->touch( $this->index->resultsNaming( $pageIds ) );
		}, DeferredUpdates::PRESEND );
	}

	/**
	 * Drop what is kept for these results, once the change to them is saved.
	 *
	 * @param int[] $resultPageIds
	 */
	public function purgeResults( array $resultPageIds ): void {
		if ( !$this->cache || !$resultPageIds ) {
			return;
		}
		DeferredUpdates::addCallableUpdate( function () use ( $resultPageIds ) {
			$this->touch( $resultPageIds );
		}, DeferredUpdates::PRESEND );
	}

	/**
	 * Drop what is kept for every result, once the change is saved.
	 */
	public function purgeAll(): void {
		if ( !$this->cache ) {
			return;
		}
		DeferredUpdates::addCallableUpdate( function () {
			$this->cache->touchCheckKey( $this->cache->makeKey( 'benangmerah-used-all' ) );
		}, DeferredUpdates::PRESEND );
	}

	/**
	 * @param int[] $resultPageIds
	 */
	private function touch( array $resultPageIds ): void {
		$now = microtime( true );
		foreach ( $resultPageIds as $resultPageId ) {
			$resultPageId = (int)$resultPageId;
			// A purge holds off what is kept for some seconds after it (HOLDOFF_TTL), so
			// a maintenance script that records many answers purges each result about once
			// a second, not once for each answer.
			if ( $resultPageId <= 0 || $now - ( $this->purged[$resultPageId] ?? 0.0 ) < self::PURGE_EVERY ) {
				continue;
			}
			$this->purged[$resultPageId] = $now;
			$this->cache->touchCheckKey( $this->checkKey( $resultPageId ) );
		}
	}

	/**
	 * @param int $resultPageId
	 * @param string $marker What ReadingKeys::marker() gives for the result
	 * @return string The key under which the result's decisions are kept
	 */
	private function valueKey( int $resultPageId, string $marker ): string {
		return $this->cache->makeKey(
			'benangmerah-used', self::VERSION, $resultPageId, sha1( $marker . "\n" . $this->settings )
		);
	}

	/**
	 * @param int $resultPageId
	 * @return string The key that, touched, drops what is kept for the result
	 */
	private function checkKey( int $resultPageId ): string {
		return $this->cache->makeKey( 'benangmerah-used-result', $resultPageId );
	}

	/**
	 * @param int $resultPageId
	 * @return string[] The keys that, touched, drop what is kept for the result: its own,
	 *  and the one for every result
	 */
	private function checkKeys( int $resultPageId ): array {
		return [ $this->checkKey( $resultPageId ), $this->cache->makeKey( 'benangmerah-used-all' ) ];
	}
}
