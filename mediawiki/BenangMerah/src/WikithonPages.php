<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Content\JsonContent;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Page\PageReference;
use MediaWiki\Revision\RevisionLookup;
use MediaWiki\Revision\RevisionRecord;
use MediaWiki\Revision\SlotRecord;
use MediaWiki\Title\Title;
use MediaWiki\Title\TitleFactory;
use stdClass;
use Wikimedia\Rdbms\IConnectionProvider;

/**
 * Where grouping results live: one page per Wikithon in the BenangMerah
 * namespace, titled with the Wikithon's id. The result for
 * "Wikithon:Sampah_Upacara" is on "BenangMerah:Wikithon:Sampah_Upacara".
 */
class WikithonPages {

	/** Content model of the pages in the BenangMerah namespace. */
	public const CONTENT_MODEL = 'BenangMerahClusters';

	/** The list on Special:BenangMerah shows this many results on a page. */
	public const LIST_LIMIT = 50;

	private RevisionLookup $revisionLookup;

	private IConnectionProvider $dbProvider;

	private TitleFactory $titleFactory;

	/**
	 * @param RevisionLookup $revisionLookup
	 * @param IConnectionProvider $dbProvider
	 * @param TitleFactory $titleFactory
	 */
	public function __construct(
		RevisionLookup $revisionLookup,
		IConnectionProvider $dbProvider,
		TitleFactory $titleFactory
	) {
		$this->revisionLookup = $revisionLookup;
		$this->dbProvider = $dbProvider;
		$this->titleFactory = $titleFactory;
	}

	/**
	 * The page that holds the result for a Wikithon.
	 *
	 * @param string $wikithon A Wikithon id, or a full title already in the BenangMerah namespace
	 * @return Title|null Null when no valid title can be made from the input
	 */
	public function getTitle( string $wikithon ): ?Title {
		$wikithon = trim( $wikithon );
		if ( $wikithon === '' ) {
			return null;
		}
		$title = $this->titleFactory->newFromText( $wikithon );
		if ( $title && $title->getNamespace() === NS_BENANGMERAH ) {
			return $title;
		}
		return $this->titleFactory->makeTitleSafe( NS_BENANGMERAH, $wikithon );
	}

	/**
	 * @param PageReference $page A page in the BenangMerah namespace
	 * @return string The Wikithon id it holds the result for
	 */
	public function getWikithonId( PageReference $page ): string {
		return $page->getDBkey();
	}

	/**
	 * Whether a result belongs on the given page, so that a page can never hold
	 * the result for another Wikithon.
	 *
	 * @param PageReference $page
	 * @param ClustersDocument $document
	 * @return bool
	 */
	public function belongsOn( PageReference $page, ClustersDocument $document ): bool {
		$expected = $this->getTitle( $document->getWikithonId() );
		return $expected !== null && $expected->isSamePageAs( $page );
	}

	/**
	 * @param PageReference $page
	 * @return LoadedResult|null The current result, or null when the page does not exist
	 *  or does not hold a readable result
	 */
	public function loadLatest( PageReference $page ): ?LoadedResult {
		$revision = $this->revisionLookup->getRevisionByTitle( $page );
		return $revision ? $this->fromRevision( $revision ) : null;
	}

	/**
	 * @param RevisionRecord $revision
	 * @return LoadedResult|null Null when the revision does not hold a readable result,
	 *  including when its content was hidden by revision deletion
	 */
	public function fromRevision( RevisionRecord $revision ): ?LoadedResult {
		$content = $revision->getContent( SlotRecord::MAIN );
		if ( !$content instanceof JsonContent ) {
			return null;
		}
		$data = $content->getData();
		if ( !$data->isGood() || !$data->getValue() instanceof stdClass ) {
			return null;
		}
		return new LoadedResult(
			$this->titleFactory->newFromPageIdentity( $revision->getPage() ),
			$revision,
			new ClustersDocument( $data->getValue() )
		);
	}

	/**
	 * @return int How many pages the BenangMerah namespace has
	 */
	public function countResults(): int {
		return $this->dbProvider->getReplicaDatabase()->newSelectQueryBuilder()
			->from( 'page' )
			->where( [ 'page_namespace' => NS_BENANGMERAH ] )
			->caller( __METHOD__ )
			->fetchRowCount();
	}

	/**
	 * One page of the results on the wiki, ordered by title. Each result is read
	 * when the caller asks for the next one, so only one is held at a time.
	 *
	 * @param int $offset How many results come before this page
	 * @param int $limit How many results this page has at most
	 * @return iterable<LoadedResult> Pages that do not hold a readable result are left out
	 */
	public function listResults( int $offset = 0, int $limit = self::LIST_LIMIT ): iterable {
		$rows = $this->dbProvider->getReplicaDatabase()->newSelectQueryBuilder()
			->select( [ 'page_latest' ] )
			->from( 'page' )
			->where( [ 'page_namespace' => NS_BENANGMERAH ] )
			->orderBy( 'page_title' )
			->offset( max( 0, $offset ) )
			->limit( $limit )
			->caller( __METHOD__ )
			->fetchFieldValues();
		foreach ( $rows as $revId ) {
			$revision = $this->revisionLookup->getRevisionById( (int)$revId );
			$result = $revision ? $this->fromRevision( $revision ) : null;
			if ( $result ) {
				yield $result;
			}
		}
	}
}
