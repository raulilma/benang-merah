<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Clusters;

use stdClass;

/**
 * What the views count of a result: only the proposals a reader may see now.
 * A proposal that is withdrawn, whose consent does not count, or that the
 * reader may not read is in no count, as it is in no list: the views count
 * what they would show. While every proposal is shown, each count is the one
 * the result gives.
 *
 * The mix of languages needs the language of each proposal left out. A result
 * gives it for each member of a group (member_details, since schema 1.1), for
 * each proposal it quotes and for each it points to among the closest
 * proposals of another. For a member it gives no language for, it is worked
 * out from the counts of its group, when the other members leave only one
 * language. When a proposal left out has no language that can be told, there
 * is no mix, rather than a wrong one.
 *
 * The words the engine took from a group's proposals, its keywords and the
 * label it suggested, show only while the reader may see enough of them: as
 * many as the engine needs to make a keyword or a label. A curator's label is
 * a person's own words, so it always shows.
 *
 * This class has no MediaWiki dependencies, so it can be unit tested on its own.
 */
class ShownCounts {

	/**
	 * A word becomes a keyword only when at least this many of a group's proposals
	 * use it. With fewer of them left to see, it could be the word of one person.
	 */
	private const KEYWORDS_FROM = 2;

	/**
	 * The engine suggests a label only for a group of at least this many: in a pair,
	 * a word that both use may still point at the two of them (LABEL_MIN_SIZE in
	 * engine/src/benang_merah/pipeline.py).
	 */
	private const LABEL_FROM = 3;

	private ClustersDocument $doc;

	/** @var array<string,true> */
	private array $shown;

	/** @var array<string,string>|null Language by response id, where the result gives it */
	private ?array $languages = null;

	/**
	 * @param ClustersDocument $doc
	 * @param string[] $shownIds The proposals the reader may see
	 */
	public function __construct( ClustersDocument $doc, array $shownIds ) {
		$this->doc = $doc;
		$this->shown = array_fill_keys( array_map( 'strval', $shownIds ), true );
	}

	/**
	 * The same counts, but for some proposals as a view decided them again, as it
	 * decides those it names, links or quotes, so that its counts always agree
	 * with what it shows.
	 *
	 * @param string[] $decidedIds The proposals decided again
	 * @param string[] $shownIds Those of them the reader may see
	 * @return self
	 */
	public function withDecided( array $decidedIds, array $shownIds ): self {
		$shown = $this->shown;
		foreach ( $decidedIds as $id ) {
			unset( $shown[(string)$id] );
		}
		foreach ( $shownIds as $id ) {
			$shown[(string)$id] = true;
		}
		if ( count( $shown ) === count( $this->shown ) && !array_diff_key( $shown, $this->shown ) ) {
			return $this;
		}
		return new self( $this->doc, array_keys( $shown ) );
	}

	/**
	 * @param string $responseId
	 * @return bool Whether the reader may see the proposal
	 */
	public function isShown( string $responseId ): bool {
		return isset( $this->shown[$responseId] );
	}

	/**
	 * @param string[] $responseIds
	 * @return string[] Those the reader may see, in the same order
	 */
	public function filter( array $responseIds ): array {
		return array_values( array_filter( $responseIds, fn ( string $id ) => isset( $this->shown[$id] ) ) );
	}

	/**
	 * The counts of the summary, as the accounting rule makes them: every
	 * proposal is in a group, a unique voice or flagged empty.
	 *
	 * @return array{total:int,grouped:int,unique:int,flagged:int}
	 */
	public function summary(): array {
		$grouped = 0;
		foreach ( $this->doc->getGroups() as $group ) {
			$grouped += count( $this->own( $group ) );
		}
		$unique = count( $this->unique() );
		$flagged = [];
		$empty = [];
		foreach ( $this->flags() as $flag ) {
			$flagged[$flag->response_id] = true;
			if ( in_array( 'empty', is_array( $flag->reasons ?? null ) ? $flag->reasons : [], true ) ) {
				$empty[$flag->response_id] = true;
			}
		}
		return [
			'total' => $grouped + $unique + count( $empty ),
			'grouped' => $grouped,
			'unique' => $unique,
			'flagged' => count( $flagged ),
		];
	}

	/**
	 * @return array<string,int>|null Proposals per original language, largest
	 *  first, or null when the language of a proposal left out cannot be told
	 */
	public function languages(): ?array {
		$counts = $this->doc->getLanguageCounts();
		foreach ( $this->doc->getGroups() as $group ) {
			$left = $this->leftOut( $group );
			if ( $left === null ) {
				return null;
			}
			$counts = self::minus( $counts, $left );
		}
		$left = [];
		foreach ( $this->doc->getUnique() as $excerpt ) {
			$id = $excerpt->response_id ?? null;
			if ( !is_string( $id ) || isset( $this->shown[$id] ) ) {
				continue;
			}
			if ( !is_string( $excerpt->lang ?? null ) ) {
				return null;
			}
			$left[$excerpt->lang] = ( $left[$excerpt->lang] ?? 0 ) + 1;
		}
		return self::minus( $counts, $left );
	}

	/**
	 * @param stdClass $group
	 * @return string[] The proposals of the group and of the groups merged into
	 *  it that the reader may see, in stored order
	 */
	public function members( stdClass $group ): array {
		return $this->filter( $this->doc->getCombinedMembers( $group ) );
	}

	/**
	 * @param stdClass $group
	 * @return int How many proposals of the group, and of the groups merged into
	 *  it, the reader may see
	 */
	public function size( stdClass $group ): int {
		return count( $this->members( $group ) );
	}

	/**
	 * @param stdClass $group
	 * @return int How many of the group's own proposals the reader may see,
	 *  leaving out those of groups merged into it
	 */
	public function ownSize( stdClass $group ): int {
		return count( $this->own( $group ) );
	}

	/**
	 * @param stdClass $group
	 * @return array<string,int>|null The proposals the reader may see of the group
	 *  and of the groups merged into it, per original language, largest first, or
	 *  null when the language of one left out cannot be told
	 */
	public function groupLanguages( stdClass $group ): ?array {
		$counts = [];
		foreach ( array_merge( [ $group ], $this->doc->getMergedInto( (string)$group->id ) ) as $part ) {
			$left = $this->leftOut( $part );
			if ( $left === null ) {
				return null;
			}
			foreach ( self::minus( self::stored( $part ), $left ) as $lang => $count ) {
				$counts[$lang] = ( $counts[$lang] ?? 0 ) + $count;
			}
		}
		return self::sorted( $counts );
	}

	/**
	 * @param stdClass $group
	 * @return array<string,string> The label the views show, per language code: a
	 *  curator's, or the engine's while the reader may see enough of the group's own
	 *  proposals; empty when the group shows by its id
	 */
	public function labels( stdClass $group ): array {
		return ClustersDocument::isCuratorLabel( $group ) || $this->mayShowWords( $group, self::LABEL_FROM )
			? ClustersDocument::getLabels( $group )
			: [];
	}

	/**
	 * @param stdClass $group
	 * @return string|null Who gave the label the views show (see
	 *  ClustersDocument::getLabelSource()), or null when they show none
	 */
	public function labelSource( stdClass $group ): ?string {
		return $this->labels( $group ) ? ClustersDocument::getLabelSource( $group ) : null;
	}

	/**
	 * @param stdClass $group
	 * @return array<int,array{0:string,1:?string}> The keywords of the group, then new
	 *  ones from the groups merged into it, each with its language or null, but none of
	 *  a group of which the reader may see too few proposals
	 */
	public function keywords( stdClass $group ): array {
		return $this->doc->getCombinedKeywordLanguages(
			$group, fn ( stdClass $part ) => $this->mayShowWords( $part, self::KEYWORDS_FROM )
		);
	}

	/**
	 * @return bool Whether the engine held a proposal that the reader may see back from quotes
	 */
	public function anyHeld(): bool {
		foreach ( $this->flags() as $flag ) {
			if ( ClustersDocument::isHeld( $flag ) ) {
				return true;
			}
		}
		return false;
	}

	/**
	 * @return stdClass[] The unique voices the reader may see, in stored order
	 */
	public function unique(): array {
		return array_values( array_filter( $this->doc->getUnique(),
			fn ( stdClass $excerpt ) => is_string( $excerpt->response_id ?? null )
				&& isset( $this->shown[$excerpt->response_id] )
		) );
	}

	/**
	 * @return stdClass[] The flags of the proposals the reader may see, in stored order
	 */
	public function flags(): array {
		return array_values( array_filter( $this->doc->getFlags(),
			fn ( stdClass $flag ) => is_string( $flag->response_id ?? null )
				&& isset( $this->shown[$flag->response_id] )
		) );
	}

	/**
	 * Whether the reader may see enough of the group's own proposals for the words
	 * the engine took from them. A smaller group of which nothing is left out keeps
	 * the label its result gives it, such as one that a curator moved a proposal out of.
	 *
	 * @param stdClass $group
	 * @param int $least How many of them the engine needs for such words
	 * @return bool
	 */
	private function mayShowWords( stdClass $group, int $least ): bool {
		$all = is_array( $group->members ?? null ) ? count( $group->members ) : 0;
		return $this->ownSize( $group ) >= max( self::KEYWORDS_FROM, min( $least, $all ) );
	}

	/**
	 * @param stdClass $group
	 * @return string[] The group's own proposals that the reader may see
	 */
	private function own( stdClass $group ): array {
		$members = is_array( $group->members ?? null ) ? $group->members : [];
		return $this->filter( array_values( array_filter( $members, 'is_string' ) ) );
	}

	/**
	 * @param stdClass $group
	 * @return array<string,int>|null The group's own proposals that are left out, per
	 *  original language, or null when the language of one of them cannot be told
	 */
	private function leftOut( stdClass $group ): ?array {
		$members = array_values( array_filter(
			is_array( $group->members ?? null ) ? $group->members : [], 'is_string'
		) );
		$left = array_values( array_filter( $members, fn ( string $id ) => !isset( $this->shown[$id] ) ) );
		if ( !$left ) {
			return [];
		}
		$this->languages ??= $this->doc->getLanguages();
		$counts = [];
		$unknown = 0;
		foreach ( $left as $id ) {
			if ( isset( $this->languages[$id] ) ) {
				$counts[$this->languages[$id]] = ( $counts[$this->languages[$id]] ?? 0 ) + 1;
			} else {
				$unknown++;
			}
		}
		if ( $unknown ) {
			// What the members of a known language leave of the group's counts is
			// the languages of the others; when only one is left, it is theirs.
			$rest = self::stored( $group );
			foreach ( $members as $id ) {
				if ( isset( $this->languages[$id] ) ) {
					$rest[$this->languages[$id]] = ( $rest[$this->languages[$id]] ?? 0 ) - 1;
				}
			}
			$rest = array_filter( $rest, static fn ( int $count ) => $count > 0 );
			if ( count( $rest ) !== 1 ) {
				return null;
			}
			$lang = (string)array_key_first( $rest );
			$counts[$lang] = ( $counts[$lang] ?? 0 ) + $unknown;
		}
		return $counts;
	}

	/**
	 * @param stdClass $group
	 * @return array<string,int> The group's own counts per language, as the result gives them
	 */
	private static function stored( stdClass $group ): array {
		$counts = [];
		$languages = $group->languages ?? null;
		if ( $languages instanceof stdClass ) {
			foreach ( get_object_vars( $languages ) as $lang => $count ) {
				if ( is_int( $count ) ) {
					$counts[(string)$lang] = $count;
				}
			}
		}
		return $counts;
	}

	/**
	 * @param array<string,int> $counts
	 * @param array<string,int> $less
	 * @return array<string,int> The counts less the others, without those that come
	 *  to nothing, largest first
	 */
	private static function minus( array $counts, array $less ): array {
		foreach ( $less as $lang => $count ) {
			if ( isset( $counts[$lang] ) ) {
				$counts[$lang] -= $count;
			}
		}
		return self::sorted( array_filter( $counts, static fn ( int $count ) => $count > 0 ) );
	}

	/**
	 * Sort by count, largest first; ties keep their order, as the result's own counts do.
	 *
	 * @param array<string,int> $counts
	 * @return array<string,int>
	 */
	private static function sorted( array $counts ): array {
		$order = array_flip( array_keys( $counts ) );
		uksort( $counts, static fn ( $a, $b ) => [ $counts[$b], $order[$a] ] <=> [ $counts[$a], $order[$b] ] );
		return $counts;
	}
}
