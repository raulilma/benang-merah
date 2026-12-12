<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Clusters;

/**
 * The keys of the reading index (see ReadingIndex): which proposals a result
 * lists close proposals for, so that the reading box on a proposal's page
 * reads only the results that name it, instead of every result on the wiki;
 * and which pages a result pins its proposals to, so that a change to one of
 * them purges what the views keep of the result (see DecisionCache).
 *
 * A result names a proposal by the id of its page when it pins it to the page
 * the engine read (revisions, since schema 1.1), and otherwise, as in a result
 * made before, by its id, which is the title its page had. So for the reading
 * box a proposal has one of two keys: "p" and its page id, or "t" and the
 * SHA-1 of its id, in hexadecimal, which fits any title in the same few
 * bytes. A page looks itself up under its id, and under its title and every
 * title it had before a move.
 *
 * A result that pins every proposal it names also has the key "n" and the page
 * id of each of them, and a marker, "m" and the SHA-1 of every proposal it
 * names with its page, which says that the index holds all of those keys.
 *
 * Without MediaWiki dependencies, so that unit tests cover it.
 */
final class ReadingKeys {

	/**
	 * @param ClustersDocument $doc
	 * @return string[] The key of each proposal the result lists close proposals
	 *  for that the reading box may show, each once
	 */
	public static function forResult( ClustersDocument $doc ): array {
		$pinned = $doc->getRevisions();
		$keys = [];
		foreach ( array_keys( $doc->getNeighbours() ) as $responseId ) {
			$responseId = (string)$responseId;
			if ( !$doc->getReadingList( $responseId ) ) {
				continue;
			}
			$keys[] = isset( $pinned[$responseId] )
				? self::page( $pinned[$responseId][0] )
				: self::title( $responseId );
		}
		return array_values( array_unique( $keys ) );
	}

	/**
	 * @param ClustersDocument $doc
	 * @return string[] The key of the page of each proposal the result names, each
	 *  once, then its marker (see marker()); none when it does not pin every one
	 *  of them to a page
	 */
	public static function forNamed( ClustersDocument $doc ): array {
		$marker = self::marker( $doc );
		if ( $marker === null ) {
			return [];
		}
		$keys = [];
		foreach ( $doc->getRevisions() as [ $pageId ] ) {
			$keys[] = self::named( $pageId );
		}
		$keys = array_values( array_unique( $keys ) );
		$keys[] = $marker;
		return $keys;
	}

	/**
	 * @param ClustersDocument $doc
	 * @return string|null The key that says the index holds the page of every
	 *  proposal the result names: "m" and the SHA-1 of each proposal's id and its
	 *  page id, in order, so that two revisions of a result that name the same
	 *  proposals on the same pages have the same one. Null when the result names
	 *  none, or does not pin every one of them to a page.
	 */
	public static function marker( ClustersDocument $doc ): ?string {
		$pinned = $doc->getRevisions();
		$ids = $doc->getResponseIds();
		sort( $ids, SORT_STRING );
		$lines = '';
		foreach ( $ids as $id ) {
			if ( !isset( $pinned[$id] ) ) {
				return null;
			}
			$lines .= $id . "\t" . $pinned[$id][0] . "\n";
		}
		return $lines === '' ? null : 'm' . sha1( $lines );
	}

	/**
	 * @param int $pageId A proposal's page
	 * @return string The key under which the index lists the results that pin a
	 *  proposal to that page
	 */
	public static function named( int $pageId ): string {
		return 'n' . $pageId;
	}

	/**
	 * @param int $pageId The proposal's page
	 * @param string[] $titles Its title and the titles it had, as prefixed DB keys
	 * @return string[] The keys a result may list it under
	 */
	public static function forPage( int $pageId, array $titles ): array {
		$keys = $pageId > 0 ? [ self::page( $pageId ) ] : [];
		foreach ( $titles as $title ) {
			$keys[] = self::title( $title );
		}
		return array_values( array_unique( $keys ) );
	}

	/**
	 * The ids a result may know a page by, in the order the reading box tries
	 * them: the proposals it pins to the page, then each of the page's titles
	 * that it does not pin to a page, as a result made before pins proposals
	 * to none.
	 *
	 * @param ClustersDocument $doc
	 * @param int $pageId
	 * @param string[] $titles Its title and the titles it had, as prefixed DB keys
	 * @return string[]
	 */
	public static function ids( ClustersDocument $doc, int $pageId, array $titles ): array {
		$pinned = $doc->getRevisions();
		$ids = array_map( 'strval', array_keys( array_filter(
			$pinned, static fn ( array $read ) => $read[0] === $pageId
		) ) );
		foreach ( $titles as $title ) {
			if ( !isset( $pinned[$title] ) ) {
				$ids[] = $title;
			}
		}
		return array_values( array_unique( $ids ) );
	}

	/**
	 * @param int $pageId
	 * @return string
	 */
	private static function page( int $pageId ): string {
		return 'p' . $pageId;
	}

	/**
	 * @param string $id A proposal's id, the title its page had
	 * @return string
	 */
	private static function title( string $id ): string {
		return 't' . sha1( $id );
	}
}
