<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Revision\RevisionRecord;
use MediaWiki\Title\Title;

/**
 * A grouping result as read from one revision of a page in the BenangMerah namespace.
 */
class LoadedResult {

	/**
	 * @param Title $title The page in the BenangMerah namespace
	 * @param RevisionRecord $revision The revision the result was read from
	 * @param ClustersDocument $document The result
	 */
	public function __construct(
		public readonly Title $title,
		public readonly RevisionRecord $revision,
		public readonly ClustersDocument $document
	) {
	}
}
