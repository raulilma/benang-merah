<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Content;

use MediaWiki\Content\Content;
use MediaWiki\Content\JsonContentHandler;
use MediaWiki\Content\Renderer\ContentParseParams;
use MediaWiki\Content\ValidationParams;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersValidator;
use MediaWiki\Extension\BenangMerah\View\ClustersRenderer;
use MediaWiki\Extension\BenangMerah\View\LanguageLocalizer;
use MediaWiki\Extension\BenangMerah\WikithonPages;
use MediaWiki\Html\Html;
use MediaWiki\MediaWikiServices;
use MediaWiki\Parser\ParserOutput;
use MediaWiki\Title\Title;
use stdClass;

/**
 * Content handler for grouping results. The text is JSON, as for core's JSON
 * pages; on top of that, every save is checked against the clusters schema and
 * the accounting rule, and the page shows a readable summary instead of a
 * table of keys.
 */
class ClustersContentHandler extends JsonContentHandler {

	private ClustersValidator $validator;

	private WikithonPages $pages;

	/**
	 * @param string $modelId
	 * @param ClustersValidator $validator
	 * @param WikithonPages $pages
	 */
	public function __construct( string $modelId, ClustersValidator $validator, WikithonPages $pages ) {
		parent::__construct( $modelId );
		$this->validator = $validator;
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
		$status = parent::validateSave( $content, $validationParams );
		if ( !$status->isOK() ) {
			return $status;
		}
		'@phan-var ClustersContent $content';
		$data = $content->getData()->getValue();
		foreach ( $this->validator->validate( $data ) as [ $key, $params ] ) {
			$status->fatal( $key, ...$params );
		}
		if ( $status->isOK() ) {
			$document = new ClustersDocument( $data );
			$page = $validationParams->getPageIdentity();
			if ( !$this->pages->belongsOn( $page, $document ) ) {
				$status->fatal( 'benangmerah-validation-title',
					$this->pages->getWikithonId( $page ), $document->getWikithonId() );
			}
		}
		return $status;
	}

	/** @inheritDoc */
	protected function fillParserOutput(
		Content $content,
		ContentParseParams $cpoParams,
		ParserOutput &$parserOutput
	) {
		'@phan-var ClustersContent $content';
		$data = $content->getData();
		if ( !$cpoParams->getGenerateHtml() || !$data->isGood() || !$data->getValue() instanceof stdClass ) {
			parent::fillParserOutput( $content, $cpoParams, $parserOutput );
			return;
		}
		$services = MediaWikiServices::getInstance();
		$language = $cpoParams->getParserOptions()->getUserLangObj();
		$renderer = new ClustersRenderer(
			new LanguageLocalizer( $language ),
			$language,
			$services->getLinkRenderer(),
			$services->getLanguageNameUtils()
		);
		$parserOutput->setContentHolderText( Html::rawElement( 'div', [ 'class' => 'ext-benangmerah' ],
			$renderer->renderPageView(
				new ClustersDocument( $data->getValue() ),
				Title::newFromPageReference( $cpoParams->getPage() )
			)
		) );
		foreach ( $renderer->getLinkedTitles() as $linked ) {
			$parserOutput->addLink( $linked );
		}
		$parserOutput->addModuleStyles( [ 'ext.benangMerah.styles' ] );
	}
}
