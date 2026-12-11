<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Config\Config;
use MediaWiki\Extension\BenangMerah\View\ClustersRenderer;
use MediaWiki\Languages\LanguageNameUtils;
use MediaWiki\Linker\LinkRenderer;
use MediaWiki\Page\Article;
use MediaWiki\Page\Hook\ArticleViewFooterHook;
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
 * least one of the close proposals.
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

	private LinkRenderer $linkRenderer;

	private LanguageNameUtils $languageNameUtils;

	/**
	 * @param Config $config
	 * @param ProposalPolicy $policy
	 * @param ProposalLookup $lookup
	 * @param WikithonPages $pages
	 * @param MovedPages $movedPages
	 * @param LinkRenderer $linkRenderer
	 * @param LanguageNameUtils $languageNameUtils
	 */
	public function __construct(
		Config $config,
		ProposalPolicy $policy,
		ProposalLookup $lookup,
		WikithonPages $pages,
		MovedPages $movedPages,
		LinkRenderer $linkRenderer,
		LanguageNameUtils $languageNameUtils
	) {
		$this->config = $config;
		$this->policy = $policy;
		$this->lookup = $lookup;
		$this->pages = $pages;
		$this->movedPages = $movedPages;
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
		$found = $this->findReadingList( $page );
		if ( !$found ) {
			return;
		}
		[ $ownId, $pointers ] = $found;
		$context = $article->getContext();
		$ids = array_map( static fn ( stdClass $pointer ): string => (string)$pointer->response_id, $pointers );
		$proposals = $this->lookup->load( $context->getAuthority(), array_merge( [ $ownId ], $ids ), [], $ids );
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
	 * Find the proposal in a result: under the title its page has now, or under
	 * one it had when the result was made, if it was moved since.
	 *
	 * @param Title $page
	 * @return array{0:string,1:stdClass[]}|null The id the result knows the proposal
	 *  by, and the close proposals the box may list; null when no result has any
	 */
	private function findReadingList( Title $page ): ?array {
		$ids = array_merge( [ $page->getPrefixedDBkey() ], $this->movedPages->formerTitles( $page ) );
		$total = $this->pages->countResults();
		for ( $offset = 0; $offset < $total; $offset += WikithonPages::LIST_LIMIT ) {
			foreach ( $this->pages->listResults( $offset ) as $result ) {
				foreach ( $ids as $id ) {
					$pointers = $result->document->getReadingList( $id );
					if ( $pointers ) {
						return [ $id, $pointers ];
					}
				}
			}
		}
		return null;
	}
}
