<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Content;

use MediaWiki\Content\JsonContent;
use MediaWiki\Extension\BenangMerah\WikithonPages;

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
}
