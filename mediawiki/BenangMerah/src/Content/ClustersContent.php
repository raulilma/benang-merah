<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Content;

use MediaWiki\Content\JsonContent;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\WikithonPages;
use stdClass;

/**
 * A grouping result stored as JSON on a page in the BenangMerah namespace.
 * It is plain JSON, edited and diffed like any JSON page.
 */
class ClustersContent extends JsonContent {

	/**
	 * @param string $text
	 * @param string $modelId
	 */
	public function __construct( $text, $modelId = WikithonPages::CONTENT_MODEL ) {
		parent::__construct( $text, $modelId );
	}

	/**
	 * Valid when the JSON parses and keeps none of the proposals' words, and
	 * nothing of what the engine's screening found but read_first (see
	 * ClustersDocument::withoutReasons()). MediaWiki asks this before it stores
	 * the content of any new revision, so such a result is refused however it
	 * arrives, even through a script that skips the save checks, such as
	 * importTextFiles.php. Revisions that are already stored are read without
	 * asking.
	 *
	 * @return bool
	 */
	public function isValid() {
		if ( !parent::isValid() ) {
			return false;
		}
		$data = $this->getData()->getValue();
		if ( !$data instanceof stdClass ) {
			return true;
		}
		$document = new ClustersDocument( $data );
		return !$document->getWordPaths() && !$document->getReasonPaths();
	}
}
