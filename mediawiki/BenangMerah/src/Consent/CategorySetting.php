<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Consent;

use InvalidArgumentException;
use MediaWiki\Linker\LinksMigration;
use MediaWiki\Title\Title;
use MediaWiki\Title\TitleFactory;
use Wikimedia\Message\MessageValue;
use Wikimedia\Rdbms\IConnectionProvider;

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

	private IConnectionProvider $dbProvider;

	private LinksMigration $linksMigration;

	private ?Title $title = null;

	private bool $resolved = false;

	/**
	 * @param string $setting The setting, as an administrator writes it, such as
	 *  "$wgBenangMerahConsentCategory"
	 * @param mixed $value Its value
	 * @param TitleFactory $titleFactory
	 * @param IConnectionProvider $dbProvider
	 * @param LinksMigration $linksMigration
	 */
	public function __construct(
		string $setting,
		$value,
		TitleFactory $titleFactory,
		IConnectionProvider $dbProvider,
		LinksMigration $linksMigration
	) {
		$this->setting = $setting;
		$this->value = $value;
		$this->titleFactory = $titleFactory;
		$this->dbProvider = $dbProvider;
		$this->linksMigration = $linksMigration;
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
	 * Reads only the pages asked about, so a view costs the same however many
	 * proposals a wiki holds.
	 *
	 * @param int[] $pageIds
	 * @return array<int,true> Those of the pages that are in the category, as
	 *  its category links say now
	 */
	public function getMembersAmong( array $pageIds ): array {
		$title = $this->getTitle();
		$pageIds = array_values( array_unique( array_filter( array_map( 'intval', $pageIds ) ) ) );
		if ( !$title || !$pageIds ) {
			return [];
		}
		try {
			// MediaWiki 1.45 and later link categories through the linktarget table.
			$target = $this->linksMigration->getLinksConditions( 'categorylinks', $title );
		} catch ( InvalidArgumentException $e ) {
			$target = [ 'cl_to' => $title->getDBkey() ];
		}
		$dbr = $this->dbProvider->getReplicaDatabase();
		$members = [];
		foreach ( array_chunk( $pageIds, 500 ) as $chunk ) {
			$ids = $dbr->newSelectQueryBuilder()
				->select( 'cl_from' )
				->from( 'categorylinks' )
				->where( $target )
				->andWhere( [ 'cl_from' => $chunk ] )
				->caller( __METHOD__ )
				->fetchFieldValues();
			foreach ( $ids as $id ) {
				$members[(int)$id] = true;
			}
		}
		return $members;
	}
}
