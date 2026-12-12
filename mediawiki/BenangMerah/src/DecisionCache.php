<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use JobQueueGroup;
use MediaWiki\Deferred\DeferredUpdates;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\ReadingKeys;
use Psr\Log\LoggerInterface;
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
 * decide (see settingsHash()), so that a change to one of them takes effect
 * at once. It is kept for an hour at most, and dropped at once when anything
 * it was decided from changes: a proposal's page is saved, imported, moved,
 * merged, deleted or restored, a revision of it is hidden, its categories or
 * page properties change, a reviewer accepts or rejects a revision of it, a
 * curator records consent, a guardian's agreement or that its writer is 18 or
 * over, or the answers of one of its revisions are recorded. The reading
 * index tells which results pin a proposal to the page that changed (see
 * ReadingIndex). A block that hides a user's name, or its end, hides or shows
 * every revision they made, so it drops what is kept for every result. For
 * some seconds after such a purge, every view decides again, even one that
 * comes a moment after another view kept (see isFresh()). When the object
 * cache does not take such a purge, for example because its database is busy,
 * the purge is logged and made again from a job (DecisionPurgeJob).
 *
 * So it is kept only for a result that pins every proposal it names to a
 * page (revisions, since schema 1.1), and only once the reading index holds
 * all of those pages: until then, a change to one of them could not find the
 * result. A result made before, which names its proposals by title, is
 * decided at each view, as are all results on a wiki where a page's review
 * can change on its own (see ServiceWiring). Only web requests keep what they
 * decide (see mayKeep()), and only in their first seconds (see isYoung()).
 *
 * It is kept in the database's object cache, whatever $wgMainCacheType is, so
 * that a change made by a maintenance script or a job reaches what web
 * requests read.
 */
class DecisionCache {

	/** How long a result's decisions are kept at most, in seconds */
	public const TTL = 3600;

	/**
	 * MediaWiki's settings that decide which proposals are used, by their names in
	 * its configuration: Benang Merah's own; which namespaces there are and which
	 * names lead to them (the content language's, $wgExtraNamespaces and
	 * $wgNamespaceAliases); which accounts are temporary, whose yes does not count
	 * ($wgAutoCreateTempUser); FlaggedRevs' settings; and $wgCacheEpoch, which
	 * MediaWiki raises when LocalSettings.php changes. A setting changed in a file
	 * that LocalSettings.php includes leaves $wgCacheEpoch as it was, so each
	 * setting that decides is named here.
	 */
	public const SETTINGS = [
		'BenangMerahProposalNamespaces', 'BenangMerahProposalCategory', 'BenangMerahConsentMode',
		'BenangMerahConsentCategory', 'BenangMerahOptOutCategory', 'BenangMerahGuardianRecord',
		'BenangMerahAgeBandProperty', 'BenangMerahSubobjects', 'LanguageCode', 'ExtraNamespaces',
		'NamespaceAliases', 'AutoCreateTempUser', 'FlaggedRevsNamespaces', 'FlaggedRevsProtection',
		'CacheEpoch',
	];

	/** Approved Revs' settings that decide which pages it reviews, which it reads as globals */
	public const GLOBALS = [ 'egApprovedRevsEnabledNamespaces', 'egApprovedRevsNamespaces' ];

	/** Raised whenever what is kept, or how it is decided, changes. */
	private const VERSION = 1;

	/** A result is purged again for the same process's next change after this many seconds. */
	private const PURGE_EVERY = 1.0;

	/**
	 * For how many seconds from its start a web request keeps what it decides: the
	 * hold-off of a purge (WANObjectCache::HOLDOFF_TTL, 11 seconds), less one second,
	 * since the object cache keeps the time of a purge in whole seconds, and less
	 * PURGE_EVERY, since a change can come that long after the purge that covers it.
	 */
	private const KEEP_FOR = 9.0;

	private ?WANObjectCache $cache;

	private ReadingIndex $index;

	private IConnectionProvider $dbProvider;

	private JobQueueGroup $jobs;

	private LoggerInterface $logger;

	private string $settings;

	private bool $keep;

	/** When this request began, in seconds since the epoch */
	private float $requestStarted;

	/** @var array<int,float> When this process last purged each result, by page id */
	private array $purged = [];

	/**
	 * @param WANObjectCache|null $cache Where decisions are kept, or null to keep none
	 * @param ReadingIndex $index Which results pin a proposal to which page
	 * @param IConnectionProvider $dbProvider
	 * @param JobQueueGroup $jobs Where a purge that failed goes, to be made again
	 * @param LoggerInterface $logger
	 * @param string $settings What the settings that decide are, as settingsHash() gives
	 *  them, so that decisions made under others are never used
	 * @param bool $keep Whether this process keeps what it decides, as mayKeep() says;
	 *  when not, it uses what web requests kept, and decides the rest at each view
	 * @param float $requestStarted When this request began, as PHP gives it
	 *  ($_SERVER['REQUEST_TIME_FLOAT']): it keeps what it decides only while it is
	 *  young, as isYoung() says
	 */
	public function __construct(
		?WANObjectCache $cache,
		ReadingIndex $index,
		IConnectionProvider $dbProvider,
		JobQueueGroup $jobs,
		LoggerInterface $logger,
		string $settings,
		bool $keep,
		float $requestStarted
	) {
		$this->cache = $cache;
		$this->index = $index;
		$this->dbProvider = $dbProvider;
		$this->jobs = $jobs;
		$this->logger = $logger;
		$this->settings = $settings;
		$this->keep = $keep;
		$this->requestStarted = $requestStarted;
	}

	/**
	 * Whether a process may keep what it decides. Approved Revs and FlaggedRevs keep
	 * which revision of a page a reviewer accepted, as they read it, for as long as a
	 * process runs, and a job runner can run for hours: a job that counts a result
	 * after a reviewer took an approval back could decide from the old approval. So a
	 * job runner or a maintenance script, told apart from a web request as MediaWiki
	 * tells them apart, keeps nothing it decides: it uses what web requests kept, and
	 * decides the rest each time. A web request keeps only while it is young (see
	 * isYoung()).
	 *
	 * @param string $entryPoint MW_ENTRY_POINT, which is "cli" for every maintenance
	 *  script, runJobs.php included
	 * @param bool $jobRunner Whether MEDIAWIKI_JOB_RUNNER is defined, as runJobs.php and a
	 *  job runner that runs jobs over HTTP define it
	 * @param string $sapi PHP_SAPI
	 * @return bool
	 */
	public static function mayKeep( string $entryPoint, bool $jobRunner, string $sapi ): bool {
		return !$jobRunner && $entryPoint !== 'cli' && $sapi !== 'cli' && $sapi !== 'phpdbg';
	}

	/**
	 * Whether a web request is still young enough to keep what it decides. What
	 * Approved Revs and FlaggedRevs read of a page's review lasts as long as the
	 * request does, and a request can run for a while: MediaWiki runs jobs at the end
	 * of one ($wgJobRunRate), or through Special:RunJobs for up to 30 seconds, and a
	 * slow view takes long too. MediaWiki gives no sure way to tell a job there from
	 * the rest of the request: no hook runs around a job, and a refreshLinks job
	 * parses a page with the reason of the change that queued it, such as an edit.
	 * A request that keeps only in its first KEEP_FOR seconds keeps whatever it read
	 * before a change while the purge for that change holds what is kept off, and
	 * the views use nothing kept then (see isFresh()). So a job at the end of a young
	 * request keeps what it decides as a view would, and once the request has run for
	 * longer, nothing that runs in it keeps anything.
	 *
	 * @param float $requestStarted When the request began
	 * @param float $now
	 * @return bool
	 */
	public static function isYoung( float $requestStarted, float $now ): bool {
		return $now - $requestStarted < self::KEEP_FOR;
	}

	/**
	 * @param callable(string):mixed $setting The value of one of SETTINGS, or null when
	 *  the wiki has no such setting
	 * @param callable(string):mixed $global The value of one of GLOBALS, or null
	 * @param string $version This version of Benang Merah
	 * @param string[] $loaded The extensions that decide, besides Benang Merah, that the
	 *  wiki runs: those that review pages, and Semantic MediaWiki
	 * @return string A hash of what decides which proposals are used, besides the wiki's
	 *  pages, so that what was decided under other settings is never used
	 */
	public static function settingsHash(
		callable $setting, callable $global, string $version, array $loaded
	): string {
		$settings = [ 'version' => $version, 'loaded' => array_values( $loaded ) ];
		foreach ( self::SETTINGS as $name ) {
			$settings[$name] = $setting( $name );
		}
		foreach ( self::GLOBALS as $name ) {
			$settings[$name] = $global( $name );
		}
		return sha1( serialize( $settings ) );
	}

	/**
	 * @param array $pageIds Page ids, as a list or as the keys of an array whose values
	 *  are true: MediaWiki 1.43 and 1.47 give the pages that an undelete restored as
	 *  [ page id => true ] (PageUndeleteComplete), though the hook's documentation
	 *  says a list
	 * @return int[] Each id once, without those below 1
	 */
	public static function pageIds( array $pageIds ): array {
		$ids = [];
		foreach ( $pageIds as $key => $value ) {
			$id = (int)( $value === true ? $key : $value );
			if ( $id > 0 ) {
				$ids[$id] = $id;
			}
		}
		return array_values( $ids );
	}

	/**
	 * Purge each of these results with $touch, except one that this process purged
	 * less than PURGE_EVERY seconds ago, so that a maintenance script that records
	 * many answers purges each result about once a second, not once for each answer.
	 * The views use nothing decided during the hold-off of a purge (HOLDOFF_TTL,
	 * 11 seconds), so that purge covers the change too. A purge that failed holds
	 * nothing off, so it is not counted: the next change purges again.
	 *
	 * @param int[] $resultPageIds
	 * @param array<int,float> &$purged When this process last purged each result, by page id
	 * @param float $now
	 * @param callable(int):bool $touch Purges one result, by page id; false when that failed
	 * @return int[] The results whose purge failed
	 */
	public static function touchEach( array $resultPageIds, array &$purged, float $now, callable $touch ): array {
		$failed = [];
		foreach ( self::pageIds( $resultPageIds ) as $id ) {
			if ( $now - ( $purged[$id] ?? -INF ) < self::PURGE_EVERY ) {
				continue;
			}
			if ( $touch( $id ) ) {
				$purged[$id] = $now;
			} else {
				$failed[] = $id;
			}
		}
		return $failed;
	}

	/**
	 * Whether a view may use what the object cache gives back for a result: only
	 * while no purge holds it off, so that for about 11 seconds after a purge
	 * (WANObjectCache::HOLDOFF_TTL) every view decides again. In those seconds,
	 * WANObjectCache::getWithSetCallback() gives back a value kept less than 50 to
	 * 100 ms before, if it was kept after the purge. But the object cache keeps the
	 * time of a purge in whole seconds, so a value kept just before a purge, in the
	 * same second, counts as kept after it: a view right after another would count
	 * with what the first kept, without a record or an edit made between them. So
	 * the views read what is kept with get() and keep with set() instead.
	 *
	 * @param mixed $value What WANObjectCache::get() gave back, false when nothing is kept
	 * @param float|null $curTTL The time to live it gave with the value: negative once a
	 *  purge holds the value off or it expired, null when nothing is kept
	 * @return bool
	 */
	public static function isFresh( $value, ?float $curTTL ): bool {
		return is_array( $value ) && $curTTL !== null && $curTTL > 0;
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
		$key = $this->valueKey( $resultPageId, $marker );
		$curTTL = null;
		$kept = $this->cache->get( $key, $curTTL, $this->checkKeys( $resultPageId ) );
		if ( self::isFresh( $kept, $curTTL ) ) {
			return $kept;
		}
		if ( !$this->keep || !self::isYoung( $this->requestStarted, microtime( true ) ) ) {
			return array_values( array_map( 'strval', $decide() ) );
		}
		$lag = $this->dbProvider->getReplicaDatabase()->getSessionLagStatus();
		// Asked first, from the same database as the decisions: once the index
		// holds the result's pages, a later change to one of them finds it.
		$indexed = $this->index->has( $resultPageId, $marker );
		$deciding = microtime( true );
		$used = array_values( array_map( 'strval', $decide() ) );
		$decided = microtime( true );
		// Asked again once it is decided: what the request read before a change is
		// held off only while the request is young.
		if ( $indexed && self::isYoung( $this->requestStarted, $decided ) ) {
			$this->cache->set( $key, $used, self::TTL, [
				'lag' => $lag['lag'],
				'since' => $lag['since'],
				'walltime' => $decided - $deciding,
				'creating' => $kept === false,
			] );
		}
		return $used;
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
		$curTTL = null;
		$used = $this->cache->get(
			$this->valueKey( $resultPageId, $marker ), $curTTL, $this->checkKeys( $resultPageId )
		);
		return self::isFresh( $used, $curTTL ) ? $used : null;
	}

	/**
	 * Drop what is kept for every result that pins a proposal to one of these
	 * pages, once the change to them is saved.
	 *
	 * @param array $pageIds Pages of proposals that changed, as pageIds() takes them
	 */
	public function purgePages( array $pageIds ): void {
		$pageIds = self::pageIds( $pageIds );
		if ( !$this->cache || !$pageIds ) {
			return;
		}
		DeferredUpdates::addCallableUpdate( function () use ( $pageIds ) {
			$this->purgeNow( $this->index->resultsNaming( $pageIds ), false );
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
			$this->purgeNow( $resultPageIds, false );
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
			$this->purgeNow( [], true );
		}, DeferredUpdates::PRESEND );
	}

	/**
	 * Purge again what a purge that failed left, as DecisionPurgeJob does.
	 *
	 * @param int[] $resultPageIds
	 * @param bool $all Whether to purge what is kept for every result
	 * @return bool Whether the object cache took the purge; if not, the job queue
	 *  runs the job again later
	 */
	public function retry( array $resultPageIds, bool $all ): bool {
		if ( !$this->cache ) {
			// Nothing is kept any more, as after a change to $wgFlaggedRevsProtection.
			return true;
		}
		[ $failed, $allFailed ] = $this->touch( $resultPageIds, $all );
		if ( !$failed && !$allFailed ) {
			return true;
		}
		$this->logger->warning(
			'The object cache did not take the purge of what the views keep of {what} from a job either;' .
				' the job queue will run it again',
			[ 'what' => self::what( $failed, $allFailed ) ]
		);
		return false;
	}

	/**
	 * Purge these results, or every result, now. A purge the object cache does not
	 * take is logged and made again from a job, which runs once the database that
	 * holds the job queue takes it.
	 *
	 * @param int[] $resultPageIds
	 * @param bool $all Whether to purge what is kept for every result
	 */
	private function purgeNow( array $resultPageIds, bool $all ): void {
		[ $failed, $allFailed ] = $this->touch( $resultPageIds, $all );
		if ( !$failed && !$allFailed ) {
			return;
		}
		$this->logger->warning(
			'The object cache did not take the purge of what the views keep of {what}; a job will purge it again',
			[ 'what' => self::what( $failed, $allFailed ) ]
		);
		$this->jobs->lazyPush( new DecisionPurgeJob( [ 'results' => $failed, 'all' => $allFailed ], $this ) );
	}

	/**
	 * @param int[] $resultPageIds
	 * @param bool $all Whether to purge what is kept for every result
	 * @return array{0:int[],1:bool} The results whose purge failed, and whether the purge
	 *  of every result failed
	 */
	private function touch( array $resultPageIds, bool $all ): array {
		$failed = self::touchEach(
			$resultPageIds,
			$this->purged,
			microtime( true ),
			fn ( int $id ): bool => $this->cache->touchCheckKey( $this->checkKey( $id ) )
		);
		return [ $failed, $all && !$this->cache->touchCheckKey( $this->allKey() ) ];
	}

	/**
	 * @param int[] $failed
	 * @param bool $all
	 * @return string What a purge that failed was for, for the log
	 */
	private static function what( array $failed, bool $all ): string {
		if ( $all ) {
			return 'every result';
		}
		return ( count( $failed ) === 1 ? 'the result on page ' : 'the results on pages ' ) .
			implode( ', ', $failed );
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
	 * @return string The key that, touched, drops what is kept for every result
	 */
	private function allKey(): string {
		return $this->cache->makeKey( 'benangmerah-used-all' );
	}

	/**
	 * @param int $resultPageId
	 * @return string[] The keys that, touched, drop what is kept for the result: its own,
	 *  and the one for every result
	 */
	private function checkKeys( int $resultPageId ): array {
		return [ $this->checkKey( $resultPageId ), $this->allKey() ];
	}
}
