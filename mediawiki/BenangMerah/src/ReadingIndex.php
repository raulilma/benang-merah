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
 * reads only the results that name it (see ReadingKeys for the keys).
 *
 * The rows of a result page are made again from its content each time a
 * revision of it is saved, whoever saves it and however (an import, a curator
 * action, an edit, an undo, an XML import), as a secondary data update of the
 * page, and refreshLinks.php makes them again for pages saved before the table
 * existed. They go when the page is deleted. Only rows that change are written,
 * so a curator action, which changes no close proposals, writes none.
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
	 */
	public function update( int $resultPageId, ?ClustersDocument $doc ): void {
		if ( $resultPageId <= 0 ) {
			return;
		}
		$dbw = $this->dbProvider->getPrimaryDatabase();
		$had = array_map( 'strval', $dbw->newSelectQueryBuilder()
			->select( 'bmrd_key' )
			->from( self::TABLE )
			->where( [ 'bmrd_result' => $resultPageId ] )
			->caller( __METHOD__ )
			->fetchFieldValues() );
		$keys = $doc ? ReadingKeys::forResult( $doc ) : [];
		foreach ( array_chunk( array_values( array_diff( $had, $keys ) ), self::BATCH ) as $gone ) {
			$dbw->newDeleteQueryBuilder()
				->deleteFrom( self::TABLE )
				->where( [ 'bmrd_result' => $resultPageId, 'bmrd_key' => $gone ] )
				->caller( __METHOD__ )
				->execute();
		}
		foreach ( array_chunk( array_values( array_diff( $keys, $had ) ), self::BATCH ) as $added ) {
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
