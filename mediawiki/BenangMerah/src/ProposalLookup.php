<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Cache\LinkBatchFactory;
use MediaWiki\Extension\BenangMerah\Clusters\LiveExcerpt;
use MediaWiki\Extension\BenangMerah\Export\ExportException;
use MediaWiki\Extension\BenangMerah\Export\ResponseExporter;
use MediaWiki\Permissions\Authority;
use MediaWiki\Revision\RevisionRecord;
use MediaWiki\Title\Title;
use MediaWiki\Title\TitleFactory;
use Psr\Log\LoggerInterface;
use Wikimedia\Rdbms\IConnectionProvider;

/**
 * Decides, each time a view is made, what a reader may see of the proposals a
 * result names, and reads the words of the ones it quotes from their pages.
 * A result page keeps pointers only, so this is the one place words come from.
 *
 * A proposal is shown only while its page exists and is not a redirect, the
 * text of its current revision is not hidden, it is not in the opt-out
 * category, and the reader may read it. Otherwise it is withdrawn: not
 * linked, not named and not quoted. A quoted proposal whose page no longer has
 * words in any language is withdrawn too.
 *
 * Words are read through Semantic MediaWiki, with the field map, exactly as
 * exportResponses.php reads them. A wiki without Semantic MediaWiki has no such
 * source: views then link to each proposal that is shown instead of quoting it.
 */
class ProposalLookup {

	private OptOut $optOut;

	private LinkBatchFactory $linkBatchFactory;

	private IConnectionProvider $dbProvider;

	private TitleFactory $titleFactory;

	private ?ResponseExporter $source;

	private LoggerInterface $logger;

	/**
	 * @param OptOut $optOut
	 * @param LinkBatchFactory $linkBatchFactory
	 * @param IConnectionProvider $dbProvider
	 * @param TitleFactory $titleFactory
	 * @param ResponseExporter|null $source Where words are read, or null when this wiki has no source
	 * @param LoggerInterface $logger
	 */
	public function __construct(
		OptOut $optOut,
		LinkBatchFactory $linkBatchFactory,
		IConnectionProvider $dbProvider,
		TitleFactory $titleFactory,
		?ResponseExporter $source,
		LoggerInterface $logger
	) {
		$this->optOut = $optOut;
		$this->linkBatchFactory = $linkBatchFactory;
		$this->dbProvider = $dbProvider;
		$this->titleFactory = $titleFactory;
		$this->source = $source;
		$this->logger = $logger;
	}

	/**
	 * @param Authority $reader Who the view is for
	 * @param string[] $responseIds Every proposal the view names
	 * @param string[] $quotedIds The proposals it quotes
	 * @return ProposalSet
	 */
	public function load( Authority $reader, array $responseIds, array $quotedIds ): ProposalSet {
		$titles = [];
		foreach ( array_unique( array_merge( $responseIds, $quotedIds ) ) as $id ) {
			$title = $this->titleFactory->newFromText( (string)$id );
			// Only a page of this wiki can be checked; anything else counts as withdrawn.
			if ( $title && $title->canExist() ) {
				$titles[(string)$id] = $title;
			}
		}
		if ( $titles ) {
			// One query for every page instead of one per page.
			$this->linkBatchFactory->newLinkBatch( array_values( $titles ) )->setCaller( __METHOD__ )->execute();
		}
		$hidden = $this->revisionsWithHiddenText( $titles );

		$shown = [];
		foreach ( $titles as $id => $title ) {
			if ( $title->exists()
				&& !$title->isRedirect()
				&& !isset( $hidden[$title->getLatestRevID()] )
				&& !$this->optOut->isOptedOut( $id )
				&& $reader->definitelyCan( 'read', $title )
			) {
				$shown[$id] = $title;
			}
		}

		$texts = [];
		$canQuote = $this->source !== null;
		if ( $this->source ) {
			try {
				foreach ( array_unique( $quotedIds ) as $id ) {
					if ( !isset( $shown[$id] ) ) {
						continue;
					}
					$words = $this->source->readTexts( $shown[$id] );
					if ( LiveExcerpt::fromTexts( '', $words ) ) {
						$texts[$id] = $words;
					} else {
						// The page is there, but its author took the words out.
						unset( $shown[$id] );
					}
				}
			} catch ( ExportException $e ) {
				$this->logger->warning( 'Cannot read the words of proposals: {message}', [
					'message' => $e->getMessage(),
				] );
				$texts = [];
				$canQuote = false;
			}
		}
		return new ProposalSet( $shown, $texts, $canQuote );
	}

	/**
	 * @param Title[] $titles
	 * @return array<int,true> Ids of the current revisions, among those pages, whose text is hidden
	 */
	private function revisionsWithHiddenText( array $titles ): array {
		$latest = [];
		foreach ( $titles as $title ) {
			$revId = $title->exists() ? $title->getLatestRevID() : 0;
			if ( $revId ) {
				$latest[] = $revId;
			}
		}
		if ( !$latest ) {
			return [];
		}
		$rows = $this->dbProvider->getReplicaDatabase()->newSelectQueryBuilder()
			->select( [ 'rev_id', 'rev_deleted' ] )
			->from( 'revision' )
			->where( [ 'rev_id' => array_values( array_unique( $latest ) ) ] )
			->caller( __METHOD__ )
			->fetchResultSet();
		$hidden = [];
		foreach ( $rows as $row ) {
			if ( (int)$row->rev_deleted & RevisionRecord::DELETED_TEXT ) {
				$hidden[(int)$row->rev_id] = true;
			}
		}
		return $hidden;
	}
}
