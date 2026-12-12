<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Export;

use MediaWiki\Extension\BenangMerah\ProposalRule;
use MediaWiki\Page\ParserOutputAccess;
use MediaWiki\Page\WikiPageFactory;
use MediaWiki\Parser\ParserOptions;
use MediaWiki\Revision\RevisionLookup;
use MediaWiki\Title\Title;
use Psr\Log\LoggerInterface;
use SMW\ParserData;
use SMW\SemanticData;
use Throwable;

/**
 * What one revision of a page says, as Semantic MediaWiki reads it while the
 * revision is parsed: the values that the revision's own text gives to
 * properties. ResponseExporter reads the revision a reviewer accepted this
 * way, rather than Semantic MediaWiki's data for the page, which holds one
 * revision only and is not always the accepted one: with FlaggedRevs it is
 * the latest, which may wait for review, and with Approved Revs it can still
 * be one approved before.
 *
 * The revision is parsed as for a reader without an account, through
 * MediaWiki's parser cache, which keeps the rendered page as it does for
 * every reader; Benang Merah keeps nothing.
 */
class RevisionData {

	private RevisionLookup $revisionLookup;

	private ParserOutputAccess $parserOutputAccess;

	private WikiPageFactory $wikiPageFactory;

	private LoggerInterface $logger;

	/**
	 * @param RevisionLookup $revisionLookup
	 * @param ParserOutputAccess $parserOutputAccess
	 * @param WikiPageFactory $wikiPageFactory
	 * @param LoggerInterface $logger
	 */
	public function __construct(
		RevisionLookup $revisionLookup,
		ParserOutputAccess $parserOutputAccess,
		WikiPageFactory $wikiPageFactory,
		LoggerInterface $logger
	) {
		$this->revisionLookup = $revisionLookup;
		$this->parserOutputAccess = $parserOutputAccess;
		$this->wikiPageFactory = $wikiPageFactory;
		$this->logger = $logger;
	}

	/**
	 * @param Title $page A page, without a fragment
	 * @param int $revId One of its revisions
	 * @return SemanticData|null What the revision's text says, or null when it is not
	 *  a revision of this page, its text is hidden, it was suppressed, or it cannot be
	 *  parsed
	 */
	public function get( Title $page, int $revId ): ?SemanticData {
		$revision = $this->revisionLookup->getRevisionById( $revId );
		if ( !$revision || $revision->getPageId() !== $page->getArticleID()
			|| ProposalRule::isHidden( $revision->getVisibility() )
		) {
			return null;
		}
		try {
			$status = $this->parserOutputAccess->getParserOutput(
				$this->wikiPageFactory->newFromTitle( $page ),
				ParserOptions::newFromAnon(),
				$revision
			);
			if ( $status->isOK() ) {
				return ( new ParserData( $page, $status->getValue() ) )->getSemanticData();
			}
			$message = (string)$status;
		} catch ( Throwable $e ) {
			$message = $e->getMessage();
		}
		$this->logger->warning( 'Cannot read revision {revId} of {page}: {message}', [
			'revId' => $revId,
			'page' => $page->getPrefixedText(),
			'message' => $message,
		] );
		return null;
	}
}
