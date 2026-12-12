<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Config\Config;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\ReadingKeys;
use MediaWiki\Extension\BenangMerah\View\ClustersRenderer;
use MediaWiki\Languages\LanguageNameUtils;
use MediaWiki\Linker\LinkRenderer;
use MediaWiki\Page\Article;
use MediaWiki\Page\Hook\ArticleViewFooterHook;
use MediaWiki\Permissions\Authority;
use MediaWiki\Title\Title;
use stdClass;

/**
 * The reading box ($wgBenangMerahReadingBox, off by default): on the page of a
 * proposal, up to three proposals in other languages that the engine found
 * close to it (its neighbours in the result, since schema 1.1), linked, with
 * their titles and languages.
 *
 * It is made each time the page is viewed, from the result and the proposal
 * pages as they are at that moment, and decided like every view: ProposalLookup
 * asks ProposalPolicy about each page (proposal pages, consent and opt-out,
 * reviewed revisions) and the reader's rights, and the result's flags keep out
 * a proposal whose words a person should read first. A proposal that is
 * withdrawn leaves the box at the next view, and a page that shows the box
 * tells browsers and caches not to keep it. The box appears only on a proposal
 * page that the views may show themselves, and only when its reader may see at
 * least one of the close proposals. It reads only the results that the reading
 * index (see ReadingIndex) says name the proposal, and only those its reader
 * may read: a wiki can keep its results out of some readers' reach.
 *
 * Whether contributors want to see other people's proposals on their own page
 * is a question for the youth panel, so the box is off until a wiki turns it on.
 */
class ReadingBox implements ArticleViewFooterHook {

	private Config $config;

	private ProposalPolicy $policy;

	private ProposalLookup $lookup;

	private WikithonPages $pages;

	private MovedPages $movedPages;

	private ReadingIndex $readingIndex;

	private LinkRenderer $linkRenderer;

	private LanguageNameUtils $languageNameUtils;

	/**
	 * @param Config $config
	 * @param ProposalPolicy $policy
	 * @param ProposalLookup $lookup
	 * @param WikithonPages $pages
	 * @param MovedPages $movedPages
	 * @param ReadingIndex $readingIndex
	 * @param LinkRenderer $linkRenderer
	 * @param LanguageNameUtils $languageNameUtils
	 */
	public function __construct(
		Config $config,
		ProposalPolicy $policy,
		ProposalLookup $lookup,
		WikithonPages $pages,
		MovedPages $movedPages,
		ReadingIndex $readingIndex,
		LinkRenderer $linkRenderer,
		LanguageNameUtils $languageNameUtils
	) {
		$this->config = $config;
		$this->policy = $policy;
		$this->lookup = $lookup;
		$this->pages = $pages;
		$this->movedPages = $movedPages;
		$this->readingIndex = $readingIndex;
		$this->linkRenderer = $linkRenderer;
		$this->languageNameUtils = $languageNameUtils;
	}

	/**
	 * @param Article $article
	 * @param bool $patrolFooterShown
	 * @return void
	 */
	public function onArticleViewFooter( $article, $patrolFooterShown ) {
		if ( !$this->config->get( 'BenangMerahReadingBox' ) ) {
			return;
		}
		$page = $article->getTitle();
		// Only the current revision of a page where proposals live; the rest of
		// the wiki pays nothing for the box.
		if ( !$page->exists() || !$article->isCurrent()
			|| !in_array( $page->getNamespace(), $this->policy->getPages()->getNamespaces(), true )
		) {
			return;
		}
		$context = $article->getContext();
		$found = $this->findReadingList( $page, $context->getAuthority() );
		if ( !$found ) {
			return;
		}
		[ $result, $ownId, $pointers ] = $found;
		$ids = array_map( static fn ( stdClass $pointer ): string => (string)$pointer->response_id, $pointers );
		$proposals = $this->lookup->load(
			$context->getAuthority(), $result, array_merge( [ $ownId ], $ids ), [], $ids
		);
		// A proposal that the views do not show, because its author took back the
		// yes or it waits for a review, lists nothing either.
		$own = $proposals->getPage( $ownId );
		if ( !$own || $own->getArticleID() !== $page->getArticleID() ) {
			return;
		}
		$renderer = new ClustersRenderer(
			$context,
			$context->getLanguage(),
			$this->linkRenderer,
			$this->languageNameUtils,
			$proposals
		);
		$html = $renderer->renderReadingBox( $pointers );
		if ( $html === '' ) {
			return;
		}
		$out = $context->getOutput();
		// Read live: a proposal withdrawn after this view must not stay in a copy.
		$out->disableClientCache();
		$out->lowerCdnMaxage( 0 );
		$out->addModuleStyles( [ 'ext.benangMerah.styles' ] );
		$out->addHTML( $html );
	}

	/**
	 * Find the proposal in a result: by the id of its page, or in a result made
	 * before results named pages by id, under the title its page has now, or
	 * under one it had when the result was made, if it was moved since. Only the
	 * results the reading index names for it are read, and only those the reader
	 * may read. ProposalLookup then checks that the id leads to this very page.
	 *
	 * @param Title $page
	 * @param Authority $reader
	 * @return array{0:ClustersDocument,1:string,2:stdClass[]}|null The result, the id
	 *  it knows the proposal by, and the close proposals the box may list; null when
	 *  no result the reader may read has any
	 */
	private function findReadingList( Title $page, Authority $reader ): ?array {
		$titles = array_merge( [ $page->getPrefixedDBkey() ], $this->movedPages->formerTitles( $page ) );
		$pageId = $page->getArticleID();
		foreach ( $this->readingIndex->find( ReadingKeys::forPage( $pageId, $titles ) ) as $resultPage ) {
			if ( !$reader->definitelyCan( 'read', $resultPage ) ) {
				continue;
			}
			$result = $this->pages->loadLatest( $resultPage );
			if ( !$result ) {
				continue;
			}
			foreach ( ReadingKeys::ids( $result->document, $pageId, $titles ) as $id ) {
				$pointers = $result->document->getReadingList( $id );
				if ( $pointers ) {
					return [ $result->document, $id, $pointers ];
				}
			}
		}
		return null;
	}
}
