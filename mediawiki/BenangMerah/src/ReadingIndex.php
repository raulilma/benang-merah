<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\ReadingKeys;
use MediaWiki\Title\Title;
use MediaWiki\Title\TitleFactory;
use Wikimedia\Rdbms\IConnectionProvider;

/**
 * Which results list close proposals for which proposal, in the
 * benangmerah_reading table, so that the reading box on a proposal's page
 * reads only the results that name it; and which results pin a proposal to
 * which page, so that a change to the page purges what the views keep of
 * those results (see DecisionCache, and ReadingKeys for the keys).
 *
 * The rows of a result page are made again from its content each time a
 * revision of it is saved, whoever saves it and however (an import, a curator
 * action, an edit, an undo, an XML import), as a secondary data update of the
 * page, and refreshLinks.php makes them again for pages saved before the table
 * existed, or before it held the pages. They go when the page is deleted. Only
 * rows that change are written, so a curator action, which changes neither the
 * close proposals nor the proposals a result names, writes none.
 */
class ReadingIndex {

	public const TABLE = 'benangmerah_reading';

	/** The reading box reads at most this many results that name a proposal. */
	public const MAX_RESULTS = 10;

	/** Rows written in one query. */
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
	 * Make the rows of a result page agree with the result it holds now.
	 *
	 * @param int $resultPageId
	 * @param ClustersDocument|null $doc The result, or null when the page is gone or
	 *  holds no result this wiki can read
	 * @return bool Whether any row changed
	 */
	public function update( int $resultPageId, ?ClustersDocument $doc ): bool {
		if ( $resultPageId <= 0 ) {
			return false;
		}
		$dbw = $this->dbProvider->getPrimaryDatabase();
		$had = array_map( 'strval', $dbw->newSelectQueryBuilder()
			->select( 'bmrd_key' )
			->from( self::TABLE )
			->where( [ 'bmrd_result' => $resultPageId ] )
			->caller( __METHOD__ )
			->fetchFieldValues() );
		$keys = $doc ? array_values( array_unique(
			array_merge( ReadingKeys::forResult( $doc ), ReadingKeys::forNamed( $doc ) )
		) ) : [];
		$gone = array_values( array_diff( $had, $keys ) );
		$new = array_values( array_diff( $keys, $had ) );
		foreach ( array_chunk( $gone, self::BATCH ) as $chunk ) {
			$dbw->newDeleteQueryBuilder()
				->deleteFrom( self::TABLE )
				->where( [ 'bmrd_result' => $resultPageId, 'bmrd_key' => $chunk ] )
				->caller( __METHOD__ )
				->execute();
		}
		foreach ( array_chunk( $new, self::BATCH ) as $added ) {
			$dbw->newInsertQueryBuilder()
				->insertInto( self::TABLE )
				->ignore()
				->rows( array_map(
					static fn ( string $key ) => [ 'bmrd_key' => $key, 'bmrd_result' => $resultPageId ],
					$added
				) )
				->caller( __METHOD__ )
				->execute();
		}
		return $gone || $new;
	}

	/**
	 * @param int $resultPageId
	 * @param string $marker What ReadingKeys::marker() gives for the result it holds
	 * @return bool Whether the index holds the page of every proposal of that result
	 */
	public function has( int $resultPageId, string $marker ): bool {
		return (bool)$this->dbProvider->getReplicaDatabase()->newSelectQueryBuilder()
			->select( 'bmrd_result' )
			->from( self::TABLE )
			->where( [ 'bmrd_key' => $marker, 'bmrd_result' => $resultPageId ] )
			->caller( __METHOD__ )
			->fetchField();
	}

	/**
	 * Read from the primary database, as it is asked right after a change.
	 *
	 * @param int[] $pageIds Pages of proposals
	 * @return int[] The result pages that pin a proposal to one of them, each once
	 */
	public function resultsNaming( array $pageIds ): array {
		$keys = [];
		foreach ( $pageIds as $pageId ) {
			if ( $pageId > 0 ) {
				$keys[] = ReadingKeys::named( (int)$pageId );
			}
		}
		$results = [];
		foreach ( array_chunk( array_values( array_unique( $keys ) ), self::BATCH ) as $chunk ) {
			$found = $this->dbProvider->getPrimaryDatabase()->newSelectQueryBuilder()
				->select( 'bmrd_result' )
				->distinct()
				->from( self::TABLE )
				->where( [ 'bmrd_key' => $chunk ] )
				->caller( __METHOD__ )
				->fetchFieldValues();
			foreach ( $found as $result ) {
				$results[(int)$result] = true;
			}
		}
		return array_keys( $results );
	}

	/**
	 * @param string[] $keys A proposal's keys (see ReadingKeys::forPage())
	 * @return Title[] The result pages that list close proposals for it, ordered
	 *  by title, at most MAX_RESULTS
	 */
	public function find( array $keys ): array {
		if ( !$keys ) {
			return [];
		}
		$rows = $this->dbProvider->getReplicaDatabase()->newSelectQueryBuilder()
			->select( [ 'page_id', 'page_namespace', 'page_title' ] )
			->distinct()
			->from( self::TABLE )
			->join( 'page', null, 'page_id = bmrd_result' )
			->where( [ 'bmrd_key' => $keys ] )
			->orderBy( 'page_title' )
			->limit( self::MAX_RESULTS )
			->caller( __METHOD__ )
			->fetchResultSet();
		$titles = [];
		foreach ( $rows as $row ) {
			$titles[] = $this->titleFactory->newFromRow( $row );
		}
		return $titles;
	}
}
