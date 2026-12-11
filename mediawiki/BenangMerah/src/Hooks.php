<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\ChangeTags\Hook\ChangeTagsListActiveHook;
use MediaWiki\ChangeTags\Hook\ListDefinedTagsHook;
use MediaWiki\Content\Hook\ContentModelCanBeUsedOnHook;
use MediaWiki\Extension\BenangMerah\Clusters\DirectionControls;
use MediaWiki\Extension\BenangMerah\View\ClustersRenderer;
use MediaWiki\Extension\BenangMerah\View\LanguageLocalizer;
use MediaWiki\Hook\ParserFirstCallInitHook;
use MediaWiki\Html\Html;
use MediaWiki\Languages\LanguageNameUtils;
use MediaWiki\Parser\Parser;

/**
 * Hook handlers: the {{#benangmerah:}} parser function, the content model of
 * the BenangMerah namespace, and the change tags on Benang Merah edits.
 */
class Hooks implements
	ParserFirstCallInitHook,
	ContentModelCanBeUsedOnHook,
	ListDefinedTagsHook,
	ChangeTagsListActiveHook
{

	private WikithonPages $pages;

	private LanguageNameUtils $languageNameUtils;

	/**
	 * @param WikithonPages $pages
	 * @param LanguageNameUtils $languageNameUtils
	 */
	public function __construct( WikithonPages $pages, LanguageNameUtils $languageNameUtils ) {
		$this->pages = $pages;
		$this->languageNameUtils = $languageNameUtils;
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
		$revision = $parser->fetchCurrentRevisionRecordOfTitle( $title );
		$parser->getOutput()->addTemplate(
			$title, $title->getArticleID(), $revision ? $revision->getId() : null
		);
		$parser->getOutput()->addModuleStyles( [ 'ext.benangMerah.styles' ] );
		$result = $revision ? $this->pages->fromRevision( $revision ) : null;
		if ( !$result ) {
			// Not an error: a Wikithon has no result until its responses are grouped,
			// and the page refreshes when one is imported.
			$html = Html::rawElement( 'div', [ 'class' => 'ext-benangmerah ext-benangmerah-embed' ],
				Html::element( 'p', [ 'class' => 'ext-benangmerah-none' ],
					$localizer->msg( 'benangmerah-embed-noresult' )
						->plaintextParams( DirectionControls::strip(
							strtr( $this->pages->getWikithonId( $title ), '_', ' ' )
						) )->text()
				)
			);
			return [ $html, 'isHTML' => true, 'noparse' => true ];
		}
		$renderer = new ClustersRenderer(
			$localizer,
			$parser->getTargetLanguage(),
			$parser->getLinkRenderer(),
			$this->languageNameUtils
		);
		$html = $renderer->renderEmbed( $result->document );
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
