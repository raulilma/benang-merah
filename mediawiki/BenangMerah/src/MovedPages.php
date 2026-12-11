<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Title\Title;
use MediaWiki\Title\TitleFactory;
use Wikimedia\Rdbms\IConnectionProvider;

/**
 * Follows proposals whose pages were moved. A result names each proposal by
 * the title its page had when it was exported. Once the page is moved, that
 * title is a redirect, or nothing at all when the move left no redirect, so
 * the page is found by its id instead: the move log keeps the id of every
 * page that was moved away from a title.
 *
 * Only moves are followed. A title that someone turned into a redirect by
 * editing it is not the proposal any more, so it is not followed.
 */
class MovedPages {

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
	 * @return array<string,Title> The current page of each title, under the same
	 *  key: the title's own page while it exists and is not a redirect, otherwise
	 *  the page that was last moved away from it, wherever that page is now. A title
	 *  without a current page is left out.
	 */
	public function resolve( array $titles ): array {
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
			return $current;
		}

		$dbr = $this->dbProvider->getReplicaDatabase();
		$conds = [];
		foreach ( $moved as $title ) {
			$conds[] = $dbr->andExpr( [
				'log_namespace' => $title->getNamespace(),
				'log_title' => $title->getDBkey(),
			] );
		}
		$rows = $dbr->newSelectQueryBuilder()
			->select( [ 'log_namespace', 'log_title', 'log_page' ] )
			->from( 'logging' )
			->where( [ 'log_type' => 'move', $dbr->orExpr( $conds ) ] )
			->orderBy( [ 'log_timestamp', 'log_id' ] )
			->caller( __METHOD__ )
			->fetchResultSet();
		$pageIds = [];
		foreach ( $rows as $row ) {
			// A move log entry names the old title and keeps the id of the moved page.
			$pageIds[$row->log_namespace . ':' . $row->log_title] = (int)$row->log_page;
		}

		foreach ( $moved as $key => $title ) {
			$pageId = $pageIds[$title->getNamespace() . ':' . $title->getDBkey()] ?? 0;
			$page = $pageId ? $this->titleFactory->newFromID( $pageId ) : null;
			if ( $page && $page->exists() && !$page->isRedirect() ) {
				$current[$key] = $page;
			}
		}
		return $current;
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
			->where( [ 'log_type' => 'move', 'log_page' => $page->getArticleID() ] )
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
