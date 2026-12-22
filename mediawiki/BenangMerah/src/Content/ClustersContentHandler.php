<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Content;

use MediaWiki\Content\Content;
use MediaWiki\Content\JsonContentHandler;
use MediaWiki\Content\Renderer\ContentParseParams;
use MediaWiki\Content\ValidationParams;
use MediaWiki\Deferred\MWCallableUpdate;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersValidator;
use MediaWiki\Extension\BenangMerah\CurationService;
use MediaWiki\Extension\BenangMerah\DecisionCache;
use MediaWiki\Extension\BenangMerah\Hooks;
use MediaWiki\Extension\BenangMerah\ProposalLookup;
use MediaWiki\Extension\BenangMerah\ReadingIndex;
use MediaWiki\Extension\BenangMerah\ScreeningReasons;
use MediaWiki\Extension\BenangMerah\View\ClustersRenderer;
use MediaWiki\Extension\BenangMerah\View\LanguageLocalizer;
use MediaWiki\Extension\BenangMerah\View\UnreadableNotice;
use MediaWiki\Extension\BenangMerah\WikithonPages;
use MediaWiki\Html\Html;
use MediaWiki\Json\FormatJson;
use MediaWiki\MediaWikiServices;
use MediaWiki\Parser\ParserOutput;
use MediaWiki\Revision\SlotRecord;
use MediaWiki\Revision\SlotRenderingProvider;
use MediaWiki\Title\Title;
use StatusValue;
use stdClass;
use Wikimedia\Rdbms\IDBAccessObject;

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
 * other way in is refused by ClustersContent::isValid(). The same goes for
 * what the engine's screening found (see ClustersDocument::withoutReasons()):
 * a wiki's copy says read_first in place of the reasons, which only users
 * with the benangmerah-consent right see (see ScreeningReasons). An import checks nothing else, so the page view
 * reads a result with the checks of a save, and shows a page that fails them
 * as JSON, under a message that says what is wrong.
 *
 * The page view counts only the proposals its reader may see, as
 * Special:BenangMerah does, so it is made again at each view and kept in no
 * parser cache: a proposal withdrawn since leaves its counts at once. Which
 * proposals the policy uses may come from DecisionCache, which drops them as
 * soon as anything they were decided from changes.
 *
 * Each save of a result page brings the reading index up to date (see
 * ReadingIndex), and deleting the page takes its rows and the screening
 * reasons kept for it away. When the index changes, what DecisionCache keeps
 * of the result goes too.
 */
class ClustersContentHandler extends JsonContentHandler {

	private WikithonPages $pages;

	private ReadingIndex $readingIndex;

	private ScreeningReasons $screening;

	private DecisionCache $decisions;

	/**
	 * @param string $modelId
	 * @param WikithonPages $pages
	 * @param ReadingIndex $readingIndex
	 * @param ScreeningReasons $screening
	 * @param DecisionCache $decisions
	 */
	public function __construct(
		string $modelId,
		WikithonPages $pages,
		ReadingIndex $readingIndex,
		ScreeningReasons $screening,
		DecisionCache $decisions
	) {
		parent::__construct( $modelId );
		$this->pages = $pages;
		$this->readingIndex = $readingIndex;
		$this->screening = $screening;
		$this->decisions = $decisions;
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
		// Words and screening reasons come first, with a message that says where they
		// are: the parent would only call the content not valid, as
		// ClustersContent::isValid() does.
		$parsed = $content->getData();
		if ( $parsed->isGood() && $parsed->getValue() instanceof stdClass ) {
			$document = new ClustersDocument( $parsed->getValue() );
			$words = [ ...ClustersValidator::wordErrors( $document ), ...ClustersValidator::reasonErrors( $document ) ];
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
	 * words, and what the engine's screening found, are taken out here instead,
	 * whatever the dump holds.
	 *
	 * @inheritDoc
	 */
	public function importTransform( $blob, $format = null ) {
		$blob = parent::importTransform( $blob, $format );
		$data = json_decode( $blob );
		if ( !$data instanceof stdClass ) {
			return $blob;
		}
		$document = new ClustersDocument( $data );
		if ( !$document->getWordPaths() && !$document->getReasonPaths() ) {
			return $blob;
		}
		return FormatJson::encode(
			ClustersDocument::withoutReasons( ClustersDocument::withoutWords( $data ) ), "\t", FormatJson::UTF8_OK
		);
	}

	/**
	 * After each save of a result page, the reading index learns which proposals
	 * it lists close proposals for, and which pages it pins its proposals to. A
	 * page that holds no result this wiki can read lists none.
	 *
	 * @inheritDoc
	 */
	public function getSecondaryDataUpdates(
		Title $title, Content $content, $role, SlotRenderingProvider $slotOutput
	) {
		$updates = parent::getSecondaryDataUpdates( $title, $content, $role, $slotOutput );
		if ( $role !== SlotRecord::MAIN ) {
			return $updates;
		}
		$read = $this->pages->readContent( $content, $title );
		$document = $read->isOK() ? $read->getValue() : null;
		$updates[] = new MWCallableUpdate( function () use ( $title, $document ) {
			$pageId = $title->getArticleID( IDBAccessObject::READ_LATEST );
			if ( $this->readingIndex->update( $pageId, $document ) ) {
				$this->decisions->purgeResults( [ $pageId ] );
			}
		}, __METHOD__ );
		return $updates;
	}

	/**
	 * A deleted result page leaves the reading index, and the screening reasons
	 * kept apart from it go with it.
	 *
	 * @inheritDoc
	 */
	public function getDeletionUpdates( Title $title, $role ) {
		$updates = parent::getDeletionUpdates( $title, $role );
		$pageId = $title->getArticleID();
		if ( $role !== SlotRecord::MAIN || $pageId <= 0 ) {
			return $updates;
		}
		$updates[] = new MWCallableUpdate( function () use ( $pageId ) {
			if ( $this->readingIndex->update( $pageId, null ) ) {
				$this->decisions->purgeResults( [ $pageId ] );
			}
			$this->screening->forget( $pageId );
		}, __METHOD__ );
		return $updates;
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
		/** @var ClustersDocument $doc */
		$doc = $read->getValue();
		/** @var ProposalLookup $lookup */
		$lookup = $services->get( 'BenangMerah.ProposalLookup' );
		$reader = $services->getUserFactory()->newFromUserIdentity(
			$cpoParams->getParserOptions()->getUserIdentity()
		);
		$title = Title::newFromPageReference( $cpoParams->getPage() );
		$renderer = new ClustersRenderer(
			new LanguageLocalizer( $language ),
			$language,
			$services->getLinkRenderer(),
			$services->getLanguageNameUtils(),
			null,
			$lookup->count( $reader, $doc, $doc->getResponseIds(), $title->getArticleID() )
		);
		Hooks::markLive( $parserOutput );
		$parserOutput->setContentHolderText( Html::rawElement( 'div', [ 'class' => 'ext-benangmerah' ],
			$renderer->renderPageView( $doc, $title )
		) );
		foreach ( $renderer->getLinkedTitles() as $linked ) {
			$parserOutput->addLink( $linked );
		}
		$parserOutput->addModuleStyles( [ 'ext.benangMerah.styles' ] );
		// The table of groups is a tab stop only while it scrolls.
		$parserOutput->addModules( [ 'ext.benangMerah.scroll' ] );
	}

}
