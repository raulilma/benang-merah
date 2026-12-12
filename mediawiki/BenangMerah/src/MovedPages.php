<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Title\Title;
use MediaWiki\Title\TitleFactory;
use Wikimedia\Rdbms\IConnectionProvider;
use Wikimedia\Rdbms\SelectQueryBuilder;
use Wikimedia\Timestamp\ConvertibleTimestamp;

/**
 * Follows proposals whose pages were moved. A result names each proposal by
 * the title its page had when it was exported. Once the page is moved, that
 * title is a redirect, or nothing at all when the move left no redirect, so
 * the page is found by its id instead: the move log keeps the id of every
 * page that was moved away from a title.
 *
 * Only moves are followed. A title that someone turned into a redirect by
 * editing it is not the proposal any more, so it is not followed, and neither
 * is a move whose log entry an administrator hid.
 *
 * This is how a result made before results named each proposal's page by its
 * id (revisions, since schema 1.1) finds its proposals. So that a page created
 * after such a result, at a title it names or elsewhere and moved there, does
 * not take the place of the proposal the result named, a page counts only if
 * its first revision is older than the result.
 */
class MovedPages {

	/** How many titles one query of the move log looks for */
	private const BATCH = 500;

	private IConnectionProvider $dbProvider;

	private TitleFactory $titleFactory;

	/**
	 * @param IConnectionProvider $dbProvider
	 * @param TitleFactory $titleFactory
	 */
	public function __construct( IConnectionProvider $dbProvider, TitleFactory $titleFactory ) {
		$this->dbProvider = $dbProvider;
		$this->titleFactory = $titleFactory;
	}

	/**
	 * @param array<string,Title> $titles Titles from a result, by any key. Load
	 *  them in a link batch first.
	 * @param string $madeAt When the result was made (its generated_at): a page
	 *  whose first revision is not older is left out
	 * @return array<string,Title> The current page of each title, under the same
	 *  key: the title's own page while it exists and is not a redirect, otherwise
	 *  the page that was last moved away from it, wherever that page is now. A title
	 *  without a current page is left out.
	 */
	public function resolve( array $titles, string $madeAt ): array {
		$current = [];
		$moved = [];
		foreach ( $titles as $key => $title ) {
			if ( $title->exists() && !$title->isRedirect() ) {
				$current[$key] = $title;
			} else {
				$moved[$key] = $title;
			}
		}
		if ( !$moved ) {
			return $this->madeBefore( $current, $madeAt );
		}

		// The titles of each namespace in lists of at most BATCH: a condition for
		// each title, joined by OR, makes a query that SQLite refuses from about a
		// thousand titles on, and a view may look up every proposal of a result.
		$byNamespace = [];
		foreach ( $moved as $title ) {
			$byNamespace[$title->getNamespace()][$title->getDBkey()] = true;
		}
		$dbr = $this->dbProvider->getReplicaDatabase();
		$pageIds = [];
		foreach ( $byNamespace as $namespace => $keys ) {
			foreach ( array_chunk( array_map( 'strval', array_keys( $keys ) ), self::BATCH ) as $batch ) {
				$rows = $dbr->newSelectQueryBuilder()
					->select( [ 'log_namespace', 'log_title', 'log_page' ] )
					->from( 'logging' )
					->where( [
						'log_type' => 'move',
						'log_deleted' => 0,
						'log_namespace' => $namespace,
						'log_title' => $batch,
					] )
					->orderBy( [ 'log_timestamp', 'log_id' ] )
					->caller( __METHOD__ )
					->fetchResultSet();
				foreach ( $rows as $row ) {
					// A move log entry names the old title and keeps the id of the moved page.
					$pageIds[$row->log_namespace . ':' . $row->log_title] = (int)$row->log_page;
				}
			}
		}

		foreach ( $moved as $key => $title ) {
			$pageId = $pageIds[$title->getNamespace() . ':' . $title->getDBkey()] ?? 0;
			$page = $pageId ? $this->titleFactory->newFromID( $pageId ) : null;
			if ( $page && $page->exists() && !$page->isRedirect() ) {
				$current[$key] = $page;
			}
		}
		return $this->madeBefore( $current, $madeAt );
	}

	/**
	 * @param int[] $revisions Revision ids, by any key
	 * @param string $madeAt When a result was made (its generated_at)
	 * @return array<int,true> Those of them saved before then, as keys
	 */
	public function savedBefore( array $revisions, string $madeAt ): array {
		$before = ConvertibleTimestamp::convert( TS_MW, $madeAt );
		$ids = array_values( array_unique( array_filter( $revisions ) ) );
		if ( !$before || !$ids ) {
			return [];
		}
		$dbr = $this->dbProvider->getReplicaDatabase();
		$older = $dbr->newSelectQueryBuilder()
			->select( 'rev_id' )
			->from( 'revision' )
			->where( [ 'rev_id' => $ids, $dbr->expr( 'rev_timestamp', '<', $dbr->timestamp( $before ) ) ] )
			->caller( __METHOD__ )
			->fetchFieldValues();
		return array_fill_keys( array_map( 'intval', $older ), true );
	}

	/**
	 * @param int[] $pageIds Pages, by any key
	 * @param string $madeAt When a result was made (its generated_at)
	 * @return array<int,int> The last revision of each page saved before then, by page
	 *  id: the one an export made for that result read, where nobody reviews the page.
	 *  A page with no revision that old is left out.
	 */
	public function lastRevisionsBefore( array $pageIds, string $madeAt ): array {
		$before = ConvertibleTimestamp::convert( TS_MW, $madeAt );
		if ( !$before ) {
			return [];
		}
		$dbr = $this->dbProvider->getReplicaDatabase();
		$revisions = [];
		foreach ( array_unique( array_filter( $pageIds ) ) as $pageId ) {
			$revId = $dbr->newSelectQueryBuilder()
				->select( 'rev_id' )
				->from( 'revision' )
				->where( [ 'rev_page' => $pageId, $dbr->expr( 'rev_timestamp', '<', $dbr->timestamp( $before ) ) ] )
				->orderBy( [ 'rev_timestamp', 'rev_id' ], SelectQueryBuilder::SORT_DESC )
				->limit( 1 )
				->caller( __METHOD__ )
				->fetchField();
			if ( $revId ) {
				$revisions[(int)$pageId] = (int)$revId;
			}
		}
		return $revisions;
	}

	/**
	 * @param array<string,Title> $pages Pages that exist, by any key
	 * @param string $madeAt When a result was made (its generated_at)
	 * @return array<string,Title> Those of the pages whose first revision is older,
	 *  under the same keys
	 */
	private function madeBefore( array $pages, string $madeAt ): array {
		$before = ConvertibleTimestamp::convert( TS_MW, $madeAt );
		$ids = array_values( array_unique( array_map( static fn ( Title $page ) => $page->getArticleID(), $pages ) ) );
		if ( !$before || !$ids ) {
			return [];
		}
		$rows = $this->dbProvider->getReplicaDatabase()->newSelectQueryBuilder()
			->select( [ 'rev_page', 'first' => 'MIN(rev_timestamp)' ] )
			->from( 'revision' )
			->where( [ 'rev_page' => $ids ] )
			->groupBy( 'rev_page' )
			->caller( __METHOD__ )
			->fetchResultSet();
		$older = [];
		foreach ( $rows as $row ) {
			if ( (string)ConvertibleTimestamp::convert( TS_MW, $row->first ) < $before ) {
				$older[(int)$row->rev_page] = true;
			}
		}
		return array_filter( $pages, static fn ( Title $page ) => isset( $older[$page->getArticleID()] ) );
	}

	/**
	 * The titles a page had before it was moved, so that a result made before
	 * the move still finds it: the move log keeps the old title and the id of
	 * the moved page.
	 *
	 * @param Title $page A page that exists
	 * @return string[] Prefixed DB keys of its former titles, oldest first
	 */
	public function formerTitles( Title $page ): array {
		if ( !$page->getArticleID() ) {
			return [];
		}
		$rows = $this->dbProvider->getReplicaDatabase()->newSelectQueryBuilder()
			->select( [ 'log_namespace', 'log_title' ] )
			->from( 'logging' )
			->where( [ 'log_type' => 'move', 'log_deleted' => 0, 'log_page' => $page->getArticleID() ] )
			->orderBy( [ 'log_timestamp', 'log_id' ] )
			->caller( __METHOD__ )
			->fetchResultSet();
		$titles = [];
		foreach ( $rows as $row ) {
			$title = $this->titleFactory->makeTitleSafe( (int)$row->log_namespace, $row->log_title );
			if ( $title ) {
				$titles[$title->getPrefixedDBkey()] = true;
			}
		}
		unset( $titles[$page->getPrefixedDBkey()] );
		return array_map( 'strval', array_keys( $titles ) );
	}
}
