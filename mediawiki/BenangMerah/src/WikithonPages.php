<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Content\Content;
use MediaWiki\Content\JsonContent;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersValidator;
use MediaWiki\Message\Message;
use MediaWiki\Page\PageReference;
use MediaWiki\Revision\RevisionLookup;
use MediaWiki\Revision\RevisionRecord;
use MediaWiki\Revision\SlotRecord;
use MediaWiki\Title\Title;
use MediaWiki\Title\TitleFactory;
use StatusValue;
use stdClass;
use Wikimedia\ObjectCache\BagOStuff;
use Wikimedia\Rdbms\IConnectionProvider;

/**
 * Where grouping results live: one page per Wikithon in the BenangMerah
 * namespace, titled with the Wikithon's id. The result for
 * "Wikithon:Sampah_Upacara" is on "BenangMerah:Wikithon:Sampah_Upacara".
 *
 * A result is read only after the checks that every save makes: an XML import
 * (Special:Import, importDump.php) stores revisions without them, so a page can
 * hold JSON that is not a result, a result in a format version this wiki does
 * not read, or the result for another Wikithon. Such a page counts as holding
 * no readable result, and read() says why, so that the views can say so too
 * instead of failing. The answer of the schema check, which takes time on a
 * large result, is kept in the object cache under a hash of the text.
 */
class WikithonPages {

	/** Content model of the pages in the BenangMerah namespace. */
	public const CONTENT_MODEL = 'BenangMerahClusters';

	/** The list on Special:BenangMerah shows this many results on a page at most. */
	public const LIST_LIMIT = 50;

	/**
	 * The list on Special:BenangMerah reads at most this many bytes of results on a
	 * page, as much as one result of the largest size a page may have by default
	 * (2 MiB), so that the cost of a page of the list does not grow with the size
	 * of the results. A larger result has a page of its own.
	 */
	public const LIST_BYTES = 2 * 1024 * 1024;

	/** Say at most this many of the problems that make a page unreadable. */
	public const MAX_PROBLEMS = 10;

	private RevisionLookup $revisionLookup;

	private IConnectionProvider $dbProvider;

	private TitleFactory $titleFactory;

	private ClustersValidator $validator;

	private BagOStuff $cache;

	/**
	 * @param RevisionLookup $revisionLookup
	 * @param IConnectionProvider $dbProvider
	 * @param TitleFactory $titleFactory
	 * @param ClustersValidator $validator
	 * @param BagOStuff $cache Keeps the answers of the validator
	 */
	public function __construct(
		RevisionLookup $revisionLookup,
		IConnectionProvider $dbProvider,
		TitleFactory $titleFactory,
		ClustersValidator $validator,
		BagOStuff $cache
	) {
		$this->revisionLookup = $revisionLookup;
		$this->dbProvider = $dbProvider;
		$this->titleFactory = $titleFactory;
		$this->validator = $validator;
		$this->cache = $cache;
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
	 * @param PageReference $page
	 * @return RevisionRecord|null The page's current revision, or null when it does not exist
	 */
	public function getLatestRevision( PageReference $page ): ?RevisionRecord {
		return $this->revisionLookup->getRevisionByTitle( $page );
	}

	/**
	 * @param PageReference $page
	 * @return StatusValue|null See read(); null when the page does not exist
	 */
	public function readLatest( PageReference $page ): ?StatusValue {
		$revision = $this->getLatestRevision( $page );
		return $revision ? $this->read( $revision ) : null;
	}

	/**
	 * @param int $revId
	 * @param PageReference $page
	 * @return LoadedResult|null The result in that revision of the page, or null when
	 *  it is not a revision of that page or holds no readable result
	 */
	public function loadRevision( int $revId, PageReference $page ): ?LoadedResult {
		$revision = $this->revisionLookup->getRevisionById( $revId );
		return $revision && $revision->getPage()->isSamePageAs( $page ) ? $this->fromRevision( $revision ) : null;
	}

	/**
	 * @param RevisionRecord $revision
	 * @return LoadedResult|null Null when the revision does not hold a readable result,
	 *  including when its content was hidden by revision deletion
	 */
	public function fromRevision( RevisionRecord $revision ): ?LoadedResult {
		$status = $this->read( $revision );
		return $status->isOK() ? $status->getValue() : null;
	}

	/**
	 * @param RevisionRecord $revision A revision of a page in the BenangMerah namespace
	 * @return StatusValue Good, with the LoadedResult as its value, when the revision
	 *  holds a result that this wiki reads and that belongs on its page; otherwise not
	 *  OK, with a message for each problem (see readContent())
	 */
	public function read( RevisionRecord $revision ): StatusValue {
		$title = $this->titleFactory->newFromPageIdentity( $revision->getPage() );
		$status = $this->readContent( $revision->getContent( SlotRecord::MAIN ), $title );
		if ( !$status->isOK() ) {
			return $status;
		}
		return StatusValue::newGood( new LoadedResult( $title, $revision, $status->getValue() ) );
	}

	/**
	 * Read the content of a result page with the checks every save makes: it is
	 * a JSON object, in a format version this wiki reads, that fits the clusters
	 * schema and the accounting rule and, when a page is given, belongs on that
	 * page. Not the rule against words, which only applies to new revisions:
	 * views take no words from a result.
	 *
	 * @param Content|null $content Null when the content is hidden or missing
	 * @param PageReference|null $page The page the content is on
	 * @return StatusValue Good, with the ClustersDocument as its value, or not OK
	 *  with up to MAX_PROBLEMS messages that say what is wrong
	 */
	public function readContent( ?Content $content, ?PageReference $page = null ): StatusValue {
		if ( !$content ) {
			return StatusValue::newFatal( 'benangmerah-unreadable-hidden' );
		}
		if ( !$content instanceof JsonContent ) {
			return StatusValue::newFatal( 'benangmerah-unreadable-json' );
		}
		$data = $content->getData();
		if ( !$data->isGood() || !$data->getValue() instanceof stdClass ) {
			return StatusValue::newFatal( 'benangmerah-unreadable-json' );
		}
		$status = StatusValue::newGood();
		foreach ( array_slice( $this->problems( $content->getText(), $data->getValue() ), 0, self::MAX_PROBLEMS )
			as [ $key, $params ]
		) {
			// The parameters come from the page: show them as text, never as wikitext,
			// and each number as the reader's language writes it.
			$status->fatal( $key, ...array_map(
				static fn ( $param ) => is_string( $param )
					? Message::plaintextParam( $param )
					: Message::numParam( $param ),
				$params
			) );
		}
		if ( !$status->isOK() ) {
			return $status;
		}
		$document = new ClustersDocument( $data->getValue() );
		if ( $page && !$this->belongsOn( $page, $document ) ) {
			return StatusValue::newFatal( 'benangmerah-validation-title',
				Message::plaintextParam( $this->getWikithonId( $page ) ),
				Message::plaintextParam( $document->getWikithonId() ) );
		}
		return StatusValue::newGood( $document );
	}

	/**
	 * What the validator says about a result, kept in the object cache under a
	 * hash of its text, so that a large result is checked once, not on every
	 * view. A save checks it here too, so the first view after it finds the answer.
	 *
	 * @param string $text The JSON text of the result
	 * @param mixed $data The same, decoded, with objects as stdClass
	 * @return array<int,array{0:string,1:array<int,string|int>}> As ClustersValidator::validate()
	 */
	public function problems( string $text, $data ): array {
		return $this->cache->getWithSetCallback(
			$this->cache->makeKey( 'benangmerah-check', $this->validator->getFingerprint(), sha1( $text ) ),
			BagOStuff::TTL_WEEK,
			fn () => $this->validator->validate( $data )
		);
	}

	/**
	 * @return int[] The size of each page in the BenangMerah namespace, in bytes,
	 *  ordered by title as listPages() lists them
	 */
	public function listSizes(): array {
		return array_map( 'intval', $this->dbProvider->getReplicaDatabase()->newSelectQueryBuilder()
			->select( 'page_len' )
			->from( 'page' )
			->where( [ 'page_namespace' => NS_BENANGMERAH ] )
			->orderBy( 'page_title' )
			->caller( __METHOD__ )
			->fetchFieldValues() );
	}

	/**
	 * One page of the pages in the BenangMerah namespace, ordered by title, each
	 * as read. Each page is read when the caller asks for the next one, so only
	 * one result is held at a time.
	 *
	 * @param int $offset How many pages come before this page of them
	 * @param int $limit How many pages this page of them has at most
	 * @return iterable<array{0:Title,1:RevisionRecord,2:StatusValue}> Each page, its
	 *  current revision, and what read() says about that revision
	 */
	public function listPages( int $offset = 0, int $limit = self::LIST_LIMIT ): iterable {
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
			if ( $revision ) {
				$title = $this->titleFactory->newFromPageIdentity( $revision->getPage() );
				yield [ $title, $revision, $this->read( $revision ) ];
			}
		}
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
		foreach ( $this->listPages( $offset, $limit ) as [ , , $status ] ) {
			if ( $status->isOK() ) {
				yield $status->getValue();
			}
		}
	}
}
