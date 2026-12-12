<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Consent;

use MediaWiki\Extension\BenangMerah\Export\RevisionData;
use MediaWiki\Title\Title;
use SMW\DIProperty;
use SMW\DIWikiPage;
use SMW\Store;
use SMWDataItem;
use SMWDIBlob;
use SMWDINumber;
use Throwable;

/**
 * The age band each proposal gives, in the Semantic MediaWiki property that
 * $wgBenangMerahAgeBandProperty names, read only to decide whether it needs
 * a guardian's agreement (see GuardianRecord). It is never exported, shown or
 * kept anywhere else.
 *
 * The age band is read from Semantic MediaWiki's data for the page, which
 * holds the revision whose words are used, except where a later edit waits
 * for review: then it is read from the revision a reviewer accepted.
 */
class AgeBands {

	private Store $store;

	private RevisionData $revisions;

	private string $property;

	/**
	 * @param Store $store
	 * @param RevisionData $revisions Where accepted revisions are read
	 * @param string $property The property that holds the age band
	 */
	public function __construct( Store $store, RevisionData $revisions, string $property ) {
		$this->store = $store;
		$this->revisions = $revisions;
		$this->property = $property;
	}

	/**
	 * @param array<int,Title> $pages Proposal pages, by page id
	 * @param array<int,int> $accepted For each page whose latest revision waits for
	 *  review, by page id, the revision a reviewer accepted
	 * @return array<int,string[]> The age bands each page gives, by page id; none for a
	 *  page that gives none, or whose age band cannot be read
	 */
	public function read( array $pages, array $accepted ): array {
		try {
			$property = DIProperty::newFromUserLabel( $this->property );
		} catch ( Throwable $e ) {
			return [];
		}
		$bands = [];
		foreach ( $pages as $id => $page ) {
			try {
				if ( isset( $accepted[$id] ) ) {
					$data = $this->revisions->get( $page, $accepted[$id] );
					$items = $data ? $data->getPropertyValues( $property ) : [];
				} else {
					$items = $this->store->getPropertyValues( DIWikiPage::newFromTitle( $page ), $property );
				}
			} catch ( Throwable $e ) {
				$items = [];
			}
			$bands[$id] = array_values( array_filter( array_map( [ self::class, 'text' ], $items ) ) );
		}
		return $bands;
	}

	/**
	 * @param SMWDataItem $item
	 * @return string
	 */
	private static function text( SMWDataItem $item ): string {
		if ( $item instanceof SMWDIBlob ) {
			return trim( $item->getString() );
		}
		if ( $item instanceof SMWDINumber ) {
			return (string)$item->getNumber();
		}
		if ( $item instanceof DIWikiPage ) {
			return $item->getTitle() ? $item->getTitle()->getText() : '';
		}
		return trim( $item->getSerialization() );
	}
}
