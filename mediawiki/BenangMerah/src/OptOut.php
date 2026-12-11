<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Category\Category;
use MediaWiki\Title\Title;
use MediaWiki\Title\TitleFactory;

/**
 * Contributors can opt out by putting their response page in a category
 * ($wgBenangMerahOptOutCategory, "Benang Merah opt-out" by default).
 * exportResponses.php leaves those pages out, and Special:BenangMerah neither
 * quotes nor names them, even when an older result still points to them.
 */
class OptOut {

	private string $categoryName;

	private TitleFactory $titleFactory;

	/** @var array<string,true>|null Prefixed DB keys of opted out pages, once loaded */
	private ?array $pages = null;

	/**
	 * @param string $categoryName Category name without the namespace prefix
	 * @param TitleFactory $titleFactory
	 */
	public function __construct( string $categoryName, TitleFactory $titleFactory ) {
		$this->categoryName = $categoryName;
		$this->titleFactory = $titleFactory;
	}

	/**
	 * @return Title|null The opt-out category, or null when the setting is not a valid name
	 */
	public function getCategory(): ?Title {
		return $this->titleFactory->makeTitleSafe( NS_CATEGORY, $this->categoryName );
	}

	/**
	 * @return array<string,true> Prefixed DB keys of the pages in the opt-out category
	 */
	public function getPages(): array {
		if ( $this->pages === null ) {
			$this->pages = [];
			$category = $this->getCategory();
			if ( $category ) {
				foreach ( Category::newFromTitle( $category )->getMembers() as $member ) {
					$this->pages[$member->getPrefixedDBkey()] = true;
				}
			}
		}
		return $this->pages;
	}

	/**
	 * @param string $responseId A response id, normally a page title
	 * @return bool Whether that response's page is in the opt-out category
	 */
	public function isOptedOut( string $responseId ): bool {
		$title = $this->titleFactory->newFromText( $responseId );
		return $title !== null && isset( $this->getPages()[$title->getPrefixedDBkey()] );
	}
}
