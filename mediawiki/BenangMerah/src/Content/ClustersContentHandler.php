<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Content;

use MediaWiki\Content\Content;
use MediaWiki\Content\JsonContentHandler;
use MediaWiki\Content\Renderer\ContentParseParams;
use MediaWiki\Content\ValidationParams;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersValidator;
use MediaWiki\Extension\BenangMerah\CurationService;
use MediaWiki\Extension\BenangMerah\View\ClustersRenderer;
use MediaWiki\Extension\BenangMerah\View\LanguageLocalizer;
use MediaWiki\Extension\BenangMerah\View\UnreadableNotice;
use MediaWiki\Extension\BenangMerah\WikithonPages;
use MediaWiki\Html\Html;
use MediaWiki\Json\FormatJson;
use MediaWiki\MediaWikiServices;
use MediaWiki\Parser\ParserOutput;
use MediaWiki\Title\Title;
use StatusValue;
use stdClass;

/**
 * Content handler for grouping results. The text is JSON, as for core's JSON
 * pages; on top of that, every save is checked against the clusters schema and
 * the accounting rule, and the page shows a readable summary instead of a
 * table of keys.
 *
 * A result on the wiki points to proposals and never copies their words: a
 * save whose excerpts carry text or a gloss is refused with a message that
 * says where, and an XML import (Special:Import, importDump.php), which skips
 * the save checks, has them taken out before the revision is stored. Any
 * other way in is refused by ClustersContent::isValid(). An import checks
 * nothing else, so the page view reads a result with the checks of a save, and
 * shows a page that fails them as JSON, under a message that says what is wrong.
 */
class ClustersContentHandler extends JsonContentHandler {

	private WikithonPages $pages;

	/**
	 * @param string $modelId
	 * @param WikithonPages $pages
	 */
	public function __construct( string $modelId, WikithonPages $pages ) {
		parent::__construct( $modelId );
		$this->pages = $pages;
	}

	/** @inheritDoc */
	protected function getContentClass() {
		return ClustersContent::class;
	}

	/** @inheritDoc */
	public function canBeUsedOn( Title $title ) {
		return $title->getNamespace() === NS_BENANGMERAH && parent::canBeUsedOn( $title );
	}

	/** @inheritDoc */
	public function validateSave( Content $content, ValidationParams $validationParams ) {
		'@phan-var ClustersContent $content';
		// Words come first, with a message that says where they are: the parent
		// would only call the content not valid, as ClustersContent::isValid() does.
		$parsed = $content->getData();
		if ( $parsed->isGood() && $parsed->getValue() instanceof stdClass ) {
			$words = ClustersValidator::wordErrors( new ClustersDocument( $parsed->getValue() ) );
			if ( $words ) {
				$status = StatusValue::newGood();
				foreach ( $words as [ $key, $params ] ) {
					$status->fatal( $key, ...CurationService::messageParams( $params ) );
				}
				return $status;
			}
		}
		$status = parent::validateSave( $content, $validationParams );
		if ( !$status->isOK() ) {
			return $status;
		}
		$data = $parsed->getValue();
		// Through WikithonPages, which keeps the answer for the first view after the save.
		foreach ( $this->pages->problems( $content->getText(), $data ) as [ $key, $params ] ) {
			// The parameters come from the page: show them as text, never as wikitext.
			$status->fatal( $key, ...CurationService::messageParams( $params ) );
		}
		if ( $status->isOK() ) {
			$document = new ClustersDocument( $data );
			$page = $validationParams->getPageIdentity();
			if ( !$this->pages->belongsOn( $page, $document ) ) {
				$status->fatal( 'benangmerah-validation-title', ...CurationService::messageParams(
					[ $this->pages->getWikithonId( $page ), $document->getWikithonId() ] ) );
			}
		}
		return $status;
	}

	/**
	 * Imported revisions are stored without the save checks, so the proposals'
	 * words are taken out here instead, whatever the dump holds.
	 *
	 * @inheritDoc
	 */
	public function importTransform( $blob, $format = null ) {
		$blob = parent::importTransform( $blob, $format );
		$data = json_decode( $blob );
		if ( !$data instanceof stdClass || !( new ClustersDocument( $data ) )->getWordPaths() ) {
			return $blob;
		}
		return FormatJson::encode( ClustersDocument::withoutWords( $data ), "\t", FormatJson::UTF8_OK );
	}

	/** @inheritDoc */
	protected function fillParserOutput(
		Content $content,
		ContentParseParams $cpoParams,
		ParserOutput &$parserOutput
	) {
		'@phan-var ClustersContent $content';
		if ( !$cpoParams->getGenerateHtml() ) {
			parent::fillParserOutput( $content, $cpoParams, $parserOutput );
			return;
		}
		$language = $cpoParams->getParserOptions()->getUserLangObj();
		$read = $this->pages->readContent( $content, $cpoParams->getPage() );
		if ( !$read->isOK() ) {
			// Not a result this wiki can show: the JSON as it is, and what is wrong with it.
			parent::fillParserOutput( $content, $cpoParams, $parserOutput );
			$localizer = new LanguageLocalizer( $language );
			$history = MediaWikiServices::getInstance()->getLinkRenderer()->makeKnownLink(
				$cpoParams->getPage(), $localizer->msg( 'benangmerah-history' )->text(), [], [ 'action' => 'history' ]
			);
			$notice = UnreadableNotice::html(
				$localizer, $read, $localizer->msg( 'benangmerah-page-unreadable' ), $history
			);
			$parserOutput->setContentHolderText( $notice . $parserOutput->getContentHolderText() );
			$parserOutput->addModuleStyles( [ 'ext.benangMerah.styles' ] );
			return;
		}
		$services = MediaWikiServices::getInstance();
		$renderer = new ClustersRenderer(
			new LanguageLocalizer( $language ),
			$language,
			$services->getLinkRenderer(),
			$services->getLanguageNameUtils()
		);
		$parserOutput->setContentHolderText( Html::rawElement( 'div', [ 'class' => 'ext-benangmerah' ],
			$renderer->renderPageView( $read->getValue(), Title::newFromPageReference( $cpoParams->getPage() ) )
		) );
		foreach ( $renderer->getLinkedTitles() as $linked ) {
			$parserOutput->addLink( $linked );
		}
		$parserOutput->addModuleStyles( [ 'ext.benangMerah.styles' ] );
		// The table of groups is a tab stop only while it scrolls.
		$parserOutput->addModules( [ 'ext.benangMerah.scroll' ] );
	}

}
