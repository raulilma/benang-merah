<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Cache\LinkBatchFactory;
use MediaWiki\Extension\BenangMerah\Clusters\LiveExcerpt;
use MediaWiki\Extension\BenangMerah\Export\ExportException;
use MediaWiki\Extension\BenangMerah\Export\ResponseExporter;
use MediaWiki\Permissions\Authority;
use MediaWiki\Title\TitleFactory;
use Psr\Log\LoggerInterface;

/**
 * Decides, each time a view is made, what a reader may see of the proposals a
 * result names, and reads the words of the ones it quotes from their pages.
 * A result page keeps pointers only, so this is the one place words come from.
 *
 * A proposal whose page was moved is followed to where it is now (see
 * MovedPages). It is shown only while its page exists, ProposalPolicy says it
 * may be used (it is a proposal page; where the wiki reviews pages, a reviewer
 * accepted a revision of it; the revision it is read from is neither hidden
 * nor suppressed; and its consent counts on that revision), and the reader may
 * read it. Otherwise it is withdrawn: not linked, not named and not quoted. A
 * quoted proposal whose revision has no words in any language is withdrawn too.
 *
 * Words are read with the field map, exactly as exportResponses.php reads
 * them: through Semantic MediaWiki, from the revision ProposalPolicy chose,
 * which is the one a reviewer accepted where pages are reviewed, even while a
 * later edit waits for review. A wiki without Semantic MediaWiki has no such
 * source: views then link to each proposal that is shown instead of quoting it.
 */
class ProposalLookup {

	private ProposalPolicy $policy;

	private MovedPages $movedPages;

	private LinkBatchFactory $linkBatchFactory;

	private TitleFactory $titleFactory;

	private ?ResponseExporter $source;

	private LoggerInterface $logger;

	/**
	 * @param ProposalPolicy $policy
	 * @param MovedPages $movedPages
	 * @param LinkBatchFactory $linkBatchFactory
	 * @param TitleFactory $titleFactory
	 * @param ResponseExporter|null $source Where words are read, or null when this wiki has no source
	 * @param LoggerInterface $logger
	 */
	public function __construct(
		ProposalPolicy $policy,
		MovedPages $movedPages,
		LinkBatchFactory $linkBatchFactory,
		TitleFactory $titleFactory,
		?ResponseExporter $source,
		LoggerInterface $logger
	) {
		$this->policy = $policy;
		$this->movedPages = $movedPages;
		$this->linkBatchFactory = $linkBatchFactory;
		$this->titleFactory = $titleFactory;
		$this->source = $source;
		$this->logger = $logger;
	}

	/**
	 * @param Authority $reader Who the view is for
	 * @param string[] $responseIds Every proposal the view names
	 * @param string[] $quotedIds The proposals it quotes
	 * @param string[] $titledIds The proposals whose titles it shows, as the reading box does
	 * @return ProposalSet
	 */
	public function load(
		Authority $reader, array $responseIds, array $quotedIds, array $titledIds = []
	): ProposalSet {
		$titles = [];
		foreach ( array_unique( array_merge( $responseIds, $quotedIds, $titledIds ) ) as $id ) {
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
		$pages = $this->movedPages->resolve( $titles );
		$decisions = $this->policy->decide( $pages );

		$shown = [];
		// The revision a reviewer accepted, for each proposal read from one.
		$accepted = [];
		foreach ( $pages as $id => $page ) {
			$decision = $decisions[$page->getArticleID()] ?? null;
			if ( $decision && $decision->used && $reader->definitelyCan( 'read', $page ) ) {
				$shown[$id] = $page;
				$accepted[$id] = $decision->accepted ? $decision->revision : 0;
			}
		}

		$texts = [];
		$named = [];
		$canQuote = $this->source !== null;
		if ( $this->source ) {
			try {
				foreach ( array_unique( $titledIds ) as $id ) {
					if ( isset( $shown[$id] ) ) {
						$named[$id] = $this->source->readTitles( $shown[$id], $accepted[$id] );
					}
				}
				foreach ( array_unique( $quotedIds ) as $id ) {
					if ( !isset( $shown[$id] ) ) {
						continue;
					}
					$words = $this->source->readTexts( $shown[$id], $accepted[$id] );
					if ( LiveExcerpt::fromTexts( '', $words ) ) {
						$texts[$id] = $words;
					} else {
						// The page is there, but its author took the words out, or its
						// revision cannot be read.
						unset( $shown[$id] );
					}
				}
			} catch ( ExportException $e ) {
				$this->logger->warning( 'Cannot read the words of proposals: {message}', [
					'message' => $e->getMessage(),
				] );
				$texts = [];
				$named = [];
				$canQuote = false;
			}
		}
		return new ProposalSet( $shown, $texts, $canQuote, $named );
	}
}
