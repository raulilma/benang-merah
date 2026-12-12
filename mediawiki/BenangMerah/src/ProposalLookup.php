<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Cache\LinkBatchFactory;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\LiveExcerpt;
use MediaWiki\Extension\BenangMerah\Clusters\ShownCounts;
use MediaWiki\Extension\BenangMerah\Consent\ConsentDecision;
use MediaWiki\Extension\BenangMerah\Export\ExportException;
use MediaWiki\Extension\BenangMerah\Export\ResponseExporter;
use MediaWiki\Page\PageStore;
use MediaWiki\Permissions\Authority;
use MediaWiki\Revision\RevisionLookup;
use MediaWiki\Title\Title;
use MediaWiki\Title\TitleFactory;
use Psr\Log\LoggerInterface;
use Throwable;
use WeakMap;

/**
 * Decides, each time a view is made, what a reader may see of the proposals a
 * result names, and reads the words of the ones it quotes from their pages.
 * A result page keeps pointers only, so this is the one place words come from.
 *
 * A result names the page each proposal was read from by its id, and the
 * revision it was read from (revisions, since schema 1.1). The page is found
 * by that id, so a move keeps it, and a page deleted and created again, or
 * another page at its title, is not it. A result made before has titles only:
 * MovedPages follows them, and counts a page only if it is older than the
 * result.
 *
 * A proposal is shown only while its page exists, ProposalPolicy says it may
 * be used (it is a proposal page; where the wiki reviews pages, a reviewer
 * accepted a revision of it; the revision it is read from is neither hidden
 * nor suppressed; and its consent counts on that revision), and the reader may
 * read it. Otherwise it is withdrawn: not linked, not named and not quoted. A
 * quoted proposal whose revision has no words in any language is withdrawn too.
 *
 * A proposal that is shown is quoted, and its title shown, only while the
 * revision ProposalPolicy chose is still the one the result was made from, or
 * one with the same text, as a move or a change of protection leaves it: those
 * are the words the engine screened. After an edit, or once a reviewer accepts
 * a later revision, the views link to it instead, as changed since the
 * result, until the next result. For a result made before results named
 * revisions, a revision saved before the result counts as screened, and a
 * later one only with the text the page had then.
 *
 * Words are read with the field map, exactly as exportResponses.php reads
 * them: from that revision, through Semantic MediaWiki. A wiki without
 * Semantic MediaWiki has no such source: views then link to each proposal that
 * is shown instead of quoting it.
 *
 * A view decides once for each proposal: what it decided to count is used
 * again for the proposals it then names or quotes. To count, it may take
 * which proposals the policy uses from DecisionCache, and then asks only
 * whether its reader may read each of their pages; the proposals it names,
 * links or quotes are always decided at the view.
 */
class ProposalLookup {

	private ProposalPolicy $policy;

	private MovedPages $movedPages;

	private LinkBatchFactory $linkBatchFactory;

	private TitleFactory $titleFactory;

	private PageStore $pageStore;

	private RevisionLookup $revisionLookup;

	private ?ResponseExporter $source;

	private LoggerInterface $logger;

	private bool $subobjects;

	private ?DecisionCache $cache;

	/**
	 * What each view decided so far, by the result it shows: the page found for
	 * each proposal, or null for one with none, by response id, and the policy's
	 * decision for each page, by page id. A view holds its result while it is
	 * made, and nothing else does, so this goes with it.
	 *
	 * @var WeakMap<ClustersDocument,array{0:array<string,?Title>,1:array<int,ConsentDecision>}>
	 */
	private WeakMap $decided;

	/**
	 * @param ProposalPolicy $policy
	 * @param MovedPages $movedPages
	 * @param LinkBatchFactory $linkBatchFactory
	 * @param TitleFactory $titleFactory
	 * @param PageStore $pageStore
	 * @param RevisionLookup $revisionLookup
	 * @param ResponseExporter|null $source Where words are read, or null when this wiki has no source
	 * @param LoggerInterface $logger
	 * @param bool $subobjects Whether a subobject of a page may be a proposal
	 *  ($wgBenangMerahSubobjects). When not, a result's "Page#name" is withdrawn.
	 * @param DecisionCache|null $cache Where the views keep which proposals of a
	 *  result the policy uses, or null to decide at each view
	 */
	public function __construct(
		ProposalPolicy $policy,
		MovedPages $movedPages,
		LinkBatchFactory $linkBatchFactory,
		TitleFactory $titleFactory,
		PageStore $pageStore,
		RevisionLookup $revisionLookup,
		?ResponseExporter $source,
		LoggerInterface $logger,
		bool $subobjects = false,
		?DecisionCache $cache = null
	) {
		$this->policy = $policy;
		$this->movedPages = $movedPages;
		$this->linkBatchFactory = $linkBatchFactory;
		$this->titleFactory = $titleFactory;
		$this->pageStore = $pageStore;
		$this->revisionLookup = $revisionLookup;
		$this->source = $source;
		$this->logger = $logger;
		$this->subobjects = $subobjects;
		$this->cache = $cache;
		$this->decided = new WeakMap();
	}

	/**
	 * @param Authority $reader Who the view is for
	 * @param ClustersDocument $result The result that names the proposals
	 * @param string[] $responseIds Every proposal the view names
	 * @param string[] $quotedIds The proposals it quotes
	 * @param string[] $titledIds The proposals whose titles it shows, as the reading box does
	 * @return ProposalSet
	 */
	public function load(
		Authority $reader, ClustersDocument $result, array $responseIds, array $quotedIds, array $titledIds = []
	): ProposalSet {
		$pinned = $result->getRevisions();
		$madeAt = $result->getGeneratedAt();
		$asked = array_values( array_map( 'strval',
			array_unique( array_merge( $responseIds, $quotedIds, $titledIds ) )
		) );
		[ $pages, $decisions ] = $this->decide( $result, $this->proposalIds( $asked ) );

		$shown = [];
		// The revision each proposal that is shown would be read from now.
		$revisions = [];
		foreach ( $pages as $id => $page ) {
			$decision = $decisions[$page->getArticleID()] ?? null;
			if ( !$decision || !$decision->used || !$reader->definitelyCan( 'read', $page ) ) {
				continue;
			}
			$shown[$id] = $page;
			$revisions[$id] = $decision->revision;
		}
		// Only words and titles need the screened revision; a link or a name does not.
		$wanted = array_flip( array_map( 'strval', array_merge( $quotedIds, $titledIds ) ) );
		$read = array_intersect_key( $revisions, $wanted );
		$changed = $this->changedSince( $pinned, $madeAt, $read, $shown );

		$texts = [];
		$named = [];
		$canQuote = $this->source !== null;
		if ( $this->source ) {
			try {
				foreach ( array_unique( $titledIds ) as $id ) {
					if ( isset( $shown[$id] ) && !isset( $changed[$id] ) ) {
						$named[$id] = $this->source->readTitles( $shown[$id], $revisions[$id] );
					}
				}
				foreach ( array_unique( $quotedIds ) as $id ) {
					if ( !isset( $shown[$id] ) || isset( $changed[$id] ) ) {
						continue;
					}
					$words = $this->source->readTexts( $shown[$id], $revisions[$id] );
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
		return new ProposalSet( $shown, $texts, $canQuote, $named, $changed, $asked );
	}

	/**
	 * What the views count: which of the given proposals the reader may see, as
	 * load() decides it, without reading any words. For a result whose decisions
	 * DecisionCache may keep, which proposals the policy uses comes from there,
	 * and only whether the reader may read each of their pages is asked now.
	 *
	 * @param Authority $reader Who the view is for
	 * @param ClustersDocument $result The result that names the proposals
	 * @param string[] $responseIds The proposals to count
	 * @param int $resultPageId The page that holds the result, or 0 when there is none
	 * @param bool $keep Whether to decide for every proposal of the result, to keep it,
	 *  when nothing is kept yet; when not, as for an embed that counts a few of them,
	 *  only the given proposals are decided then
	 * @return ShownCounts
	 */
	public function count(
		Authority $reader, ClustersDocument $result, array $responseIds, int $resultPageId = 0, bool $keep = true
	): ShownCounts {
		$used = $this->cachedUse( $result, $resultPageId, $keep );
		if ( $used === null ) {
			return new ShownCounts( $result, $this->load( $reader, $result, $responseIds, [] )->getShownIds() );
		}
		$wanted = array_intersect_key( $used, array_flip( array_map( 'strval', $responseIds ) ) );
		$shown = [];
		foreach ( $this->pagesById( array_intersect_key( $result->getRevisions(), $wanted ) ) as $id => $page ) {
			if ( $reader->definitelyCan( 'read', $page ) ) {
				$shown[] = (string)$id;
			}
		}
		return new ShownCounts( $result, $shown );
	}

	/**
	 * @param ClustersDocument $result
	 * @param int $resultPageId
	 * @param bool $keep Whether to decide for every proposal to keep it, when nothing is kept
	 * @return array<string,true>|null Which proposals of the result the policy uses, by
	 *  response id, as DecisionCache keeps them or as decided now, or null when it
	 *  keeps nothing for this result
	 */
	private function cachedUse( ClustersDocument $result, int $resultPageId, bool $keep ): ?array {
		// While the settings are not usable, no proposal is used, which costs nothing to decide.
		if ( !$this->cache || $resultPageId <= 0 || $this->policy->getProblems() ) {
			return null;
		}
		if ( !$keep ) {
			$used = $this->cache->peekUsed( $resultPageId, $result );
			return $used === null ? null : array_fill_keys( $used, true );
		}
		$used = $this->cache->getUsed( $resultPageId, $result, function () use ( $result ): array {
			[ $pages, $decisions ] = $this->decide(
				$result, $this->proposalIds( array_keys( $result->getRevisions() ) )
			);
			$used = [];
			foreach ( $pages as $id => $page ) {
				$decision = $decisions[$page->getArticleID()] ?? null;
				if ( $decision && $decision->used ) {
					$used[] = (string)$id;
				}
			}
			return $used;
		} );
		return $used === null ? null : array_fill_keys( $used, true );
	}

	/**
	 * @param array<int|string> $ids
	 * @return string[] Those that may be proposals: without a "#" unless subobjects may be
	 */
	private function proposalIds( array $ids ): array {
		$ids = array_map( 'strval', $ids );
		if ( !$this->subobjects ) {
			// A subobject shares its page's consent, author and review, so each
			// proposal needs a page of its own; no title holds a "#".
			$ids = array_filter( $ids, static fn ( string $id ) => !str_contains( $id, '#' ) );
		}
		return array_values( $ids );
	}

	/**
	 * Find the pages of these proposals and decide for them, once in a view: what
	 * was decided for the same result before is used again.
	 *
	 * @param ClustersDocument $result
	 * @param string[] $ids
	 * @return array{0:array<string,Title>,1:array<int,ConsentDecision>} The page of
	 *  each of them that has one, by response id, and the policy's decision for each
	 *  page, by page id
	 */
	private function decide( ClustersDocument $result, array $ids ): array {
		[ $found, $decisions ] = $this->decided[$result] ?? [ [], [] ];
		$todo = array_values( array_filter( $ids, static fn ( string $id ) => !array_key_exists( $id, $found ) ) );
		if ( $todo ) {
			$pages = $this->findPages( $result, $todo );
			$decisions = $this->policy->decide( $pages ) + $decisions;
			foreach ( $todo as $id ) {
				$found[$id] = $pages[$id] ?? null;
			}
			$this->decided[$result] = [ $found, $decisions ];
		}
		$pages = [];
		foreach ( $ids as $id ) {
			if ( $found[$id] ?? null ) {
				$pages[$id] = $found[$id];
			}
		}
		return [ $pages, $decisions ];
	}

	/**
	 * @param ClustersDocument $result
	 * @param string[] $ids
	 * @return array<string,Title> The page of each of the proposals that has one, by
	 *  response id: by the page id the result pins it to, or else by its id, which
	 *  was its title, followed through moves
	 */
	private function findPages( ClustersDocument $result, array $ids ): array {
		$pinned = $result->getRevisions();
		$pages = $this->pagesById( array_intersect_key( $pinned, array_flip( $ids ) ) );
		$titles = [];
		foreach ( $ids as $id ) {
			if ( isset( $pinned[$id] ) ) {
				continue;
			}
			$title = $this->titleFactory->newFromText( $id );
			// Only a page of this wiki can be checked; anything else counts as withdrawn.
			if ( $title && $title->canExist() ) {
				$titles[$id] = $title;
			}
		}
		if ( $titles ) {
			// One query for every page instead of one per page.
			$this->linkBatchFactory->newLinkBatch( array_values( $titles ) )->setCaller( __METHOD__ )->execute();
			$pages += $this->movedPages->resolve( $titles, $result->getGeneratedAt() );
		}
		return $pages;
	}

	/**
	 * @param array<string,array{0:int,1:int}> $pinned [ page id, revision id ] the result
	 *  names, by response id
	 * @param string $madeAt When the result was made (its generated_at)
	 * @param array<string,int> $revisions The revision each proposal would be read from
	 *  now, by response id
	 * @param array<string,Title> $pages Their pages, by response id
	 * @return array<string,true> Those whose words now are not the ones the engine
	 *  screened, by response id
	 */
	private function changedSince( array $pinned, string $madeAt, array $revisions, array $pages ): array {
		$screened = [];
		$unpinned = [];
		foreach ( $revisions as $id => $revision ) {
			if ( isset( $pinned[$id] ) ) {
				$screened[$id] = $pinned[$id][1];
			} else {
				$unpinned[$id] = $revision;
			}
		}
		if ( $unpinned ) {
			// A result made before results named revisions: a revision saved before
			// it counts as the one the engine screened; after a later one, the page's
			// last revision before it does.
			$older = $this->movedPages->savedBefore( $unpinned, $madeAt );
			$edited = [];
			foreach ( $unpinned as $id => $revision ) {
				if ( isset( $older[$revision] ) ) {
					$screened[$id] = $revision;
				} else {
					$edited[$id] = $pages[$id]->getArticleID();
				}
			}
			$before = $edited ? $this->movedPages->lastRevisionsBefore( $edited, $madeAt ) : [];
			foreach ( $edited as $id => $pageId ) {
				$screened[$id] = $before[$pageId] ?? 0;
			}
		}
		$changed = [];
		foreach ( $revisions as $id => $revision ) {
			if ( $screened[$id] !== $revision && !$this->sameText( $screened[$id], $revision ) ) {
				$changed[(string)$id] = true;
			}
		}
		return $changed;
	}

	/**
	 * @param int $screened The revision the engine screened, or 0 when there is none
	 * @param int $now The revision a view would read now
	 * @return bool Whether both hold the same text, so that the words read now are
	 *  the ones the engine screened
	 */
	private function sameText( int $screened, int $now ): bool {
		if ( $screened <= 0 ) {
			return false;
		}
		try {
			$then = $this->revisionLookup->getRevisionById( $screened );
			$current = $this->revisionLookup->getRevisionById( $now );
			return $then && $current && $then->getSha1() === $current->getSha1();
		} catch ( Throwable $e ) {
			return false;
		}
	}

	/**
	 * @param array<string,array{0:int,1:int}> $pinned [ page id, revision id ], by response id
	 * @return array<string,Title> The page each of them names, by response id, for the
	 *  pages that exist and are not redirects; a page someone turned into a redirect
	 *  by editing it is not the proposal any more
	 */
	private function pagesById( array $pinned ): array {
		if ( !$pinned ) {
			return [];
		}
		$found = [];
		$records = $this->pageStore->newSelectQueryBuilder()
			->wherePageIds( array_values( array_unique( array_column( $pinned, 0 ) ) ) )
			->caller( __METHOD__ )
			->fetchPageRecords();
		foreach ( $records as $record ) {
			if ( !$record->isRedirect() ) {
				$found[$record->getId()] = $this->titleFactory->newFromPageIdentity( $record );
			}
		}
		$pages = [];
		foreach ( $pinned as $id => [ $pageId ] ) {
			if ( isset( $found[$pageId] ) ) {
				$pages[(string)$id] = $found[$pageId];
			}
		}
		return $pages;
	}
}
