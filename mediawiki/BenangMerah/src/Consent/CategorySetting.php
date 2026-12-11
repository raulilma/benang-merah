<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Consent;

use MediaWiki\Category\Category;
use MediaWiki\Title\Title;
use MediaWiki\Title\TitleFactory;
use Wikimedia\Message\MessageValue;

/**
 * A setting that names a category a proposal page joins to say yes or no,
 * such as $wgBenangMerahConsentCategory. The name may be given with or
 * without the namespace prefix. A setting that is not a category name, or
 * that names a category without a page, is a problem: a typo would otherwise
 * name an empty category and quietly count nobody.
 */
class CategorySetting {

	private string $setting;

	/** @var mixed */
	private $value;

	private TitleFactory $titleFactory;

	private ?Title $title = null;

	private bool $resolved = false;

	/** @var array<int,true>|null Page ids of the members, once loaded */
	private ?array $pageIds = null;

	/**
	 * @param string $setting The setting, as an administrator writes it, such as
	 *  "$wgBenangMerahConsentCategory"
	 * @param mixed $value Its value
	 * @param TitleFactory $titleFactory
	 */
	public function __construct( string $setting, $value, TitleFactory $titleFactory ) {
		$this->setting = $setting;
		$this->value = $value;
		$this->titleFactory = $titleFactory;
	}

	/**
	 * @return Title|null The category, or null when the value does not name one
	 */
	public function getTitle(): ?Title {
		if ( !$this->resolved ) {
			$this->resolved = true;
			$title = is_string( $this->value ) && trim( $this->value ) !== ''
				? $this->titleFactory->newFromText( $this->value, NS_CATEGORY )
				: null;
			if ( $title && $title->inNamespace( NS_CATEGORY ) && !$title->isExternal() ) {
				$this->title = $title;
			}
		}
		return $this->title;
	}

	/**
	 * @return MessageValue|null What is wrong with the setting, or null when it is usable
	 */
	public function getProblem(): ?MessageValue {
		$title = $this->getTitle();
		if ( !$title ) {
			return MessageValue::new( 'benangmerah-consent-error-category' )
				->plaintextParams( $this->setting, is_scalar( $this->value ) ? (string)$this->value : '' );
		}
		if ( !$title->exists() ) {
			return MessageValue::new( 'benangmerah-consent-error-missing' )
				->plaintextParams( $this->setting, $title->getPrefixedText() );
		}
		return null;
	}

	/**
	 * @return array<int,true> Page ids of the pages in the category, as its
	 *  category links say now
	 */
	public function getPageIds(): array {
		if ( $this->pageIds === null ) {
			$this->pageIds = [];
			$title = $this->getTitle();
			if ( $title ) {
				foreach ( Category::newFromTitle( $title )->getMembers() as $member ) {
					$this->pageIds[$member->getArticleID()] = true;
				}
			}
		}
		return $this->pageIds;
	}
}
