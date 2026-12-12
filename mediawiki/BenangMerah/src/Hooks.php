<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\ChangeTags\Hook\ChangeTagsListActiveHook;
use MediaWiki\ChangeTags\Hook\ListDefinedTagsHook;
use MediaWiki\Content\Hook\ContentModelCanBeUsedOnHook;
use MediaWiki\Extension\BenangMerah\Clusters\DirectionControls;
use MediaWiki\Extension\BenangMerah\View\ClustersRenderer;
use MediaWiki\Extension\BenangMerah\View\LanguageLocalizer;
use MediaWiki\Hook\MovePageIsValidMoveHook;
use MediaWiki\Hook\ParserFirstCallInitHook;
use MediaWiki\Html\Html;
use MediaWiki\Languages\LanguageNameUtils;
use MediaWiki\Message\Message;
use MediaWiki\Output\Hook\OutputPageParserOutputHook;
use MediaWiki\Parser\Parser;
use MediaWiki\Parser\ParserOutput;
use MediaWiki\Revision\SlotRecord;
use MediaWiki\SpecialPage\SpecialPage;
use MediaWiki\User\UserFactory;

/**
 * Hook handlers: the {{#benangmerah:}} parser function, the content model of
 * the BenangMerah namespace, moves in it, the change tags on Benang Merah
 * edits, and pages whose counts must be made again at each view.
 */
class Hooks implements
	ParserFirstCallInitHook,
	ContentModelCanBeUsedOnHook,
	MovePageIsValidMoveHook,
	ListDefinedTagsHook,
	ChangeTagsListActiveHook,
	OutputPageParserOutputHook
{

	/**
	 * Marks the output of a page that counts proposals, the result page or a
	 * page that embeds one: no cache may keep it, so that a proposal withdrawn
	 * since leaves its counts at once.
	 */
	public const LIVE_COUNTS = 'benangmerah-live-counts';

	private WikithonPages $pages;

	private LanguageNameUtils $languageNameUtils;

	private UserFactory $userFactory;

	private ProposalLookup $proposalLookup;

	/**
	 * @param WikithonPages $pages
	 * @param LanguageNameUtils $languageNameUtils
	 * @param UserFactory $userFactory
	 * @param ProposalLookup $proposalLookup
	 */
	public function __construct(
		WikithonPages $pages, LanguageNameUtils $languageNameUtils, UserFactory $userFactory,
		ProposalLookup $proposalLookup
	) {
		$this->pages = $pages;
		$this->languageNameUtils = $languageNameUtils;
		$this->userFactory = $userFactory;
		$this->proposalLookup = $proposalLookup;
	}

	/**
	 * Output that counts proposals as they are now goes into no parser cache
	 * (see markLive()); this keeps it out of the browser's and the CDN's too.
	 *
	 * @inheritDoc
	 */
	public function onOutputPageParserOutput( $outputPage, $parserOutput ): void {
		if ( $parserOutput->getExtensionData( self::LIVE_COUNTS ) ) {
			$outputPage->disableClientCache();
			$outputPage->lowerCdnMaxage( 0 );
		}
	}

	/**
	 * Keep output that counts proposals out of every cache: it is made again
	 * at each view, so that it counts only the proposals that may be seen then.
	 *
	 * @param ParserOutput $output
	 */
	public static function markLive( ParserOutput $output ): void {
		$output->updateCacheExpiry( 0 );
		$output->setExtensionData( self::LIVE_COUNTS, true );
	}

	/** @inheritDoc */
	public function onParserFirstCallInit( $parser ) {
		$parser->setFunctionHook( 'benangmerah', [ $this, 'renderEmbed' ] );
	}

	/**
	 * {{#benangmerah:<Wikithon id>}}: the priority groups of a Wikithon.
	 *
	 * The result page is registered as a template of the page that embeds it,
	 * so an edit to the result (a curator action or a new import) purges and
	 * re-renders every page that embeds it, as an edit to a template does.
	 *
	 * The page that embeds a result shows the same groups to all its readers, so
	 * it shows them only when a reader who is not logged in may read the result
	 * page, and otherwise a link to the result, which Special:BenangMerah shows
	 * to those who may read it. A wiki that keeps results out of some readers'
	 * reach changes nothing for them by embedding one. (Transclusion in
	 * MediaWiki has the same limit, and no such check.) Its sizes and languages
	 * count the proposals a reader who is not logged in may see, so the page is
	 * made again at each view, as a page that embeds a special page is.
	 *
	 * @param Parser $parser
	 * @param string $wikithon
	 * @return array
	 */
	public function renderEmbed( Parser $parser, $wikithon = '' ): array {
		$localizer = new LanguageLocalizer( $parser->getTargetLanguage() );
		$title = $this->pages->getTitle( (string)$wikithon );
		if ( !$title ) {
			return $this->error( $localizer->msg( 'benangmerah-embed-error-missing-id' )->text() );
		}
		if ( !$parser->incrementExpensiveFunctionCount() ) {
			return $this->error( $localizer->msg( 'benangmerah-embed-error-expensive' )->text() );
		}
		$parser->getOutput()->addModuleStyles( [ 'ext.benangMerah.styles' ] );
		// The latest revision as the database holds it. The parser's own lookup
		// goes through the link cache, which for this namespace lives in the main
		// object cache: when that is APCu, inside the web server, an import from
		// the command line cannot clear it, and a page refreshed by the job queue
		// would still show the result before the import.
		$revision = $this->pages->getLatestRevision( $title );
		$parser->getOutput()->addTemplate(
			$title, $title->getArticleID(), $revision ? $revision->getId() : null
		);
		$name = DirectionControls::strip( strtr( $this->pages->getWikithonId( $title ), '_', ' ' ) );
		if ( !$this->userFactory->newAnonymous()->definitelyCan( 'read', $title ) ) {
			return [
				Html::rawElement( 'div', [ 'class' => 'ext-benangmerah ext-benangmerah-embed' ],
					Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-embed-restricted' ],
						$localizer->msg( 'benangmerah-embed-restricted' )->plaintextParams( $name )
							->rawParams( $parser->getLinkRenderer()->makeKnownLink(
								SpecialPage::getTitleFor( 'BenangMerah', $this->pages->getWikithonId( $title ) ),
								$localizer->msg( 'benangmerah-embed-more' )->text()
							) )->escaped()
					)
				),
				'isHTML' => true,
				'noparse' => true,
			];
		}
		if ( !$revision ) {
			// Not an error: a Wikithon has no result until its responses are grouped,
			// and the page refreshes when one is imported.
			$html = Html::rawElement( 'div', [ 'class' => 'ext-benangmerah ext-benangmerah-embed' ],
				Html::element( 'p', [ 'class' => 'ext-benangmerah-none' ],
					$localizer->msg( 'benangmerah-embed-noresult' )->plaintextParams( $name )->text()
				)
			);
			return [ $html, 'isHTML' => true, 'noparse' => true ];
		}
		$read = $this->pages->read( $revision );
		if ( !$read->isOK() ) {
			// The page holds no result this wiki can read; Special:BenangMerah says why.
			return [
				Html::rawElement( 'strong', [ 'class' => 'error' ],
					$localizer->msg( 'benangmerah-embed-error-unreadable' )->plaintextParams( $name )->rawParams(
						$parser->getLinkRenderer()->makeKnownLink(
							SpecialPage::getTitleFor( 'BenangMerah', $this->pages->getWikithonId( $title ) ),
							$localizer->msg( 'benangmerah-embed-error-unreadable-link' )->text()
						)
					)->escaped()
				),
				'isHTML' => true,
				'noparse' => true,
			];
		}
		$result = $read->getValue();
		$doc = $result->document;
		$members = [];
		foreach ( $doc->getPriorityGroups() as $group ) {
			array_push( $members, ...$doc->getCombinedMembers( $group ) );
		}
		$renderer = new ClustersRenderer(
			$localizer,
			$parser->getTargetLanguage(),
			$parser->getLinkRenderer(),
			$this->languageNameUtils,
			null,
			// What is kept of the result, or else only the members of its priority groups, decided now.
			$this->proposalLookup->count(
				$this->userFactory->newAnonymous(), $doc, $members, $result->title->getArticleID(), false
			)
		);
		self::markLive( $parser->getOutput() );
		$html = $renderer->renderEmbed( $doc );
		foreach ( $renderer->getLinkedTitles() as $linked ) {
			$parser->getOutput()->addLink( $linked );
		}
		return [ $html, 'isHTML' => true, 'noparse' => true ];
	}

	/**
	 * @param string $text
	 * @return array Parser function result with an error message
	 */
	private function error( string $text ): array {
		return [ Html::element( 'strong', [ 'class' => 'error' ], $text ), 'isHTML' => true, 'noparse' => true ];
	}

	/**
	 * Pages in the BenangMerah namespace only hold grouping results.
	 *
	 * @inheritDoc
	 */
	public function onContentModelCanBeUsedOn( $contentModel, $title, &$ok ) {
		if ( $title->getNamespace() === NS_BENANGMERAH && $contentModel !== WikithonPages::CONTENT_MODEL ) {
			$ok = false;
			return false;
		}
		return true;
	}

	/**
	 * A result page cannot be moved: it is named after its Wikithon, and the
	 * views, the curator actions and the imports find it by that name, so a
	 * moved page would hold a result for a Wikithon it is no longer named after.
	 * The one move allowed is to the title its result names, which puts right a
	 * page that was moved before this rule, or brought in under another title.
	 *
	 * @inheritDoc
	 */
	public function onMovePageIsValidMove( $oldTitle, $newTitle, $status ) {
		if ( !$oldTitle->inNamespace( NS_BENANGMERAH ) ) {
			return true;
		}
		$revision = $this->pages->getLatestRevision( $oldTitle );
		$read = $revision ? $this->pages->readContent( $revision->getContent( SlotRecord::MAIN ) ) : null;
		if ( $read && $read->isOK() && $this->pages->belongsOn( $newTitle, $read->getValue() ) ) {
			return true;
		}
		$status->fatal( 'benangmerah-move-refused',
			Message::plaintextParam( $this->pages->getWikithonId( $oldTitle ) ) );
		return true;
	}

	/** @inheritDoc */
	public function onListDefinedTags( &$tags ) {
		$tags[] = CurationService::TAG_CURATION;
		$tags[] = CurationService::TAG_IMPORT;
	}

	/** @inheritDoc */
	public function onChangeTagsListActive( &$tags ) {
		$tags[] = CurationService::TAG_CURATION;
		$tags[] = CurationService::TAG_IMPORT;
	}
}
