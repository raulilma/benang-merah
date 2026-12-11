<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Clusters;

use InvalidArgumentException;
use JsonException;
use stdClass;

/**
 * Read access to one grouping result (clusters.json) for one Wikithon.
 *
 * The data is kept as decoded by json_decode() without associative arrays, so
 * that JSON objects stay stdClass and JSON arrays stay PHP lists. That keeps an
 * empty object ({}) apart from an empty list ([]) when the result is written back.
 *
 * Merges are soft: a merged group keeps its own members and gets the status
 * "merged" and a "merged_into" pointer. Readers show it inside the group it was
 * merged into, and every response is still listed exactly once.
 *
 * Since schema 1.1 a result can also list, for each proposal, its closest
 * proposals in other languages ("neighbours"). They are pointers too: id,
 * language and similarity, never words.
 *
 * This class has no MediaWiki dependencies, so it can be unit tested on its own.
 */
class ClustersDocument {

	/** Statuses a group can have, from the schema. */
	public const STATUSES = [ 'auto', 'confirmed', 'merged', 'rejected' ];

	/**
	 * Keys of an excerpt that hold a proposal's words. The engine writes them;
	 * the wiki keeps only the pointer (response_id, lang, url) and reads the
	 * words from the proposal's page when it shows them.
	 */
	public const WORD_KEYS = [ 'text', 'gloss' ];

	/**
	 * Flag reasons that keep a proposal's words from being quoted before a
	 * person has read them (since schema 1.1). They do not judge anyone.
	 */
	public const SCREENING = [ 'personal_data', 'link', 'needs_care' ];

	private stdClass $data;

	/** @var array<string,stdClass> Groups by id */
	private array $groupsById = [];

	/**
	 * @param stdClass $data Decoded clusters.json
	 */
	public function __construct( stdClass $data ) {
		$this->data = $data;
		foreach ( $this->getGroups() as $group ) {
			if ( isset( $group->id ) && is_string( $group->id ) ) {
				$this->groupsById[$group->id] = $group;
			}
		}
	}

	/**
	 * @param string $json
	 * @return self
	 * @throws InvalidArgumentException When the text is not a JSON object
	 */
	public static function newFromJson( string $json ): self {
		try {
			$data = json_decode( $json, false, 512, JSON_THROW_ON_ERROR );
		} catch ( JsonException $e ) {
			throw new InvalidArgumentException( 'Not valid JSON: ' . $e->getMessage() );
		}
		if ( !$data instanceof stdClass ) {
			throw new InvalidArgumentException( 'The JSON text is not an object' );
		}
		return new self( $data );
	}

	/**
	 * @return stdClass The underlying data. Callers must not change it.
	 */
	public function getData(): stdClass {
		return $this->data;
	}

	/**
	 * @return string
	 */
	public function getWikithonId(): string {
		return (string)( $this->data->wikithon->id ?? '' );
	}

	/**
	 * @return array<string,string> The question per language code
	 */
	public function getQuestion(): array {
		return self::multitext( $this->data->wikithon->question ?? null );
	}

	/**
	 * @return string|null synthetic, nusax or wiki, when given
	 */
	public function getSource(): ?string {
		$source = $this->data->wikithon->source ?? null;
		return is_string( $source ) ? $source : null;
	}

	/**
	 * @return stdClass
	 */
	public function getGenerator(): stdClass {
		$generator = $this->data->generator ?? null;
		return $generator instanceof stdClass ? $generator : new stdClass();
	}

	/**
	 * @return string
	 */
	public function getGeneratedAt(): string {
		return (string)( $this->data->generated_at ?? '' );
	}

	/**
	 * @param string $field One of responses_total, responses_grouped, responses_unique, responses_flagged
	 * @return int
	 */
	public function getCount( string $field ): int {
		return (int)( $this->data->summary->$field ?? 0 );
	}

	/**
	 * @return array<string,int> Responses per original language, largest first
	 */
	public function getLanguageCounts(): array {
		return self::sortCounts( self::counts( $this->data->summary->languages ?? null ) );
	}

	/**
	 * @return stdClass[] All groups in stored order, including merged and rejected ones
	 */
	public function getGroups(): array {
		$groups = $this->data->groups ?? [];
		return is_array( $groups ) ? array_values( array_filter( $groups, 'is_object' ) ) : [];
	}

	/**
	 * @param string $id
	 * @return stdClass|null
	 */
	public function getGroup( string $id ): ?stdClass {
		return $this->groupsById[$id] ?? null;
	}

	/**
	 * @return stdClass[] Groups that are not merged into another group, in stored order
	 */
	public function getTopLevelGroups(): array {
		return array_values( array_filter(
			$this->getGroups(),
			static fn ( stdClass $group ) => self::getStatus( $group ) !== 'merged'
		) );
	}

	/**
	 * @param string $targetId
	 * @return stdClass[] Groups merged into the given group
	 */
	public function getMergedInto( string $targetId ): array {
		return array_values( array_filter(
			$this->getGroups(),
			static fn ( stdClass $group ) => self::getStatus( $group ) === 'merged'
				&& ( $group->curation->merged_into ?? null ) === $targetId
		) );
	}

	/**
	 * @return stdClass[] Groups marked as a priority that are neither merged nor rejected
	 */
	public function getPriorityGroups(): array {
		return array_values( array_filter(
			$this->getTopLevelGroups(),
			static fn ( stdClass $group ) => self::isPriority( $group )
		) );
	}

	/**
	 * Members of a group together with the members of groups merged into it.
	 *
	 * @param stdClass $group
	 * @return string[]
	 */
	public function getCombinedMembers( stdClass $group ): array {
		$members = self::stringList( $group->members ?? [] );
		foreach ( $this->getMergedInto( (string)$group->id ) as $merged ) {
			$members = array_merge( $members, self::stringList( $merged->members ?? [] ) );
		}
		return $members;
	}

	/**
	 * @param stdClass $group
	 * @return int Size of the group plus the sizes of groups merged into it
	 */
	public function getCombinedSize( stdClass $group ): int {
		$size = (int)( $group->size ?? 0 );
		foreach ( $this->getMergedInto( (string)$group->id ) as $merged ) {
			$size += (int)( $merged->size ?? 0 );
		}
		return $size;
	}

	/**
	 * @param stdClass $group
	 * @return array<string,int> Members per original language, merged groups included, largest first
	 */
	public function getCombinedLanguages( stdClass $group ): array {
		$counts = self::counts( $group->languages ?? null );
		foreach ( $this->getMergedInto( (string)$group->id ) as $merged ) {
			foreach ( self::counts( $merged->languages ?? null ) as $lang => $count ) {
				$counts[$lang] = ( $counts[$lang] ?? 0 ) + $count;
			}
		}
		return self::sortCounts( $counts );
	}

	/**
	 * @param stdClass $group
	 * @return string[] Keywords of the group, then new ones from merged groups
	 */
	public function getCombinedKeywords( stdClass $group ): array {
		$keywords = self::stringList( $group->keywords ?? [] );
		foreach ( $this->getMergedInto( (string)$group->id ) as $merged ) {
			$keywords = array_merge( $keywords, self::stringList( $merged->keywords ?? [] ) );
		}
		return array_values( array_unique( $keywords ) );
	}

	/**
	 * @param stdClass $group
	 * @return stdClass[] Representatives of the group, then those of merged groups
	 */
	public function getCombinedRepresentatives( stdClass $group ): array {
		$excerpts = self::objectList( $group->representatives ?? [] );
		foreach ( $this->getMergedInto( (string)$group->id ) as $merged ) {
			$excerpts = array_merge( $excerpts, self::objectList( $merged->representatives ?? [] ) );
		}
		return $excerpts;
	}

	/**
	 * @return stdClass[] One excerpt per response that joined no group
	 */
	public function getUnique(): array {
		return self::objectList( $this->data->unique ?? [] );
	}

	/**
	 * @return stdClass[]
	 */
	public function getFlags(): array {
		return self::objectList( $this->data->flags ?? [] );
	}

	/**
	 * @return array<string,stdClass[]> For each proposal the engine compared, by its
	 *  response id, its closest proposals in other languages, closest first: pointers
	 *  with response_id, lang and similarity (since schema 1.1). Empty for a result
	 *  without them.
	 */
	public function getNeighbours(): array {
		$out = [];
		$neighbours = $this->data->neighbours ?? null;
		if ( $neighbours instanceof stdClass ) {
			foreach ( get_object_vars( $neighbours ) as $responseId => $pointers ) {
				$out[(string)$responseId] = self::objectList( $pointers );
			}
		}
		return $out;
	}

	/**
	 * @return array<string,true> Ids of the responses the engine flagged for words
	 *  that a person should read before they are quoted (SCREENING)
	 */
	public function getScreened(): array {
		$screened = [];
		foreach ( $this->getFlags() as $flag ) {
			if ( array_intersect( self::SCREENING, self::stringList( $flag->reasons ?? [] ) ) ) {
				$screened[(string)( $flag->response_id ?? '' )] = true;
			}
		}
		return $screened;
	}

	/**
	 * @return string[] Every response the result names, each once: group members,
	 *  quoted responses, unique voices, flagged responses and the ones they repeat
	 */
	public function getResponseIds(): array {
		$ids = [];
		foreach ( $this->getGroups() as $group ) {
			$ids = array_merge( $ids, self::stringList( $group->members ?? [] ) );
		}
		$ids = array_merge( $ids, $this->getQuotedIds() );
		foreach ( $this->getFlags() as $flag ) {
			foreach ( [ 'response_id', 'duplicate_of' ] as $key ) {
				if ( isset( $flag->$key ) && is_string( $flag->$key ) ) {
					$ids[] = $flag->$key;
				}
			}
		}
		return array_values( array_unique( $ids ) );
	}

	/**
	 * @return string[] The responses that excerpts point to, each once: the
	 *  representatives of every group, then the unique voices
	 */
	public function getQuotedIds(): array {
		$ids = [];
		foreach ( self::excerptsByPath( $this->data ) as $excerpt ) {
			if ( isset( $excerpt->response_id ) && is_string( $excerpt->response_id ) ) {
				$ids[] = $excerpt->response_id;
			}
		}
		return array_values( array_unique( $ids ) );
	}

	/**
	 * @return string[] JSON Pointers to the excerpts, or the pointers to neighbours,
	 *  that still carry a proposal's words, such as /groups/0/representatives/1, in
	 *  document order
	 */
	public function getWordPaths(): array {
		$paths = [];
		foreach ( self::pointersByPath( $this->data ) as $path => $excerpt ) {
			foreach ( self::WORD_KEYS as $key ) {
				if ( property_exists( $excerpt, $key ) ) {
					$paths[] = $path;
					break;
				}
			}
		}
		return $paths;
	}

	/**
	 * The result as the wiki keeps it: every excerpt, and every pointer to a
	 * neighbour, points to its proposal and carries none of its words.
	 *
	 * @param stdClass $data Decoded clusters.json; not changed
	 * @return stdClass A copy without the text and gloss of excerpts and neighbours
	 */
	public static function withoutWords( stdClass $data ): stdClass {
		$copy = json_decode( json_encode( $data, JSON_THROW_ON_ERROR ), false, 512, JSON_THROW_ON_ERROR );
		foreach ( self::pointersByPath( $copy ) as $excerpt ) {
			foreach ( self::WORD_KEYS as $key ) {
				unset( $excerpt->$key );
			}
		}
		return $copy;
	}

	/**
	 * Every excerpt: the representatives of each group, then the unique voices.
	 * Anything that is not shaped as the schema says is skipped, so this also
	 * works on data that was never validated.
	 *
	 * @param stdClass $data
	 * @return array<string,stdClass> Excerpts by JSON Pointer
	 */
	private static function excerptsByPath( stdClass $data ): array {
		$excerpts = [];
		$groups = $data->groups ?? null;
		foreach ( is_array( $groups ) ? $groups : [] as $g => $group ) {
			$representatives = $group instanceof stdClass ? ( $group->representatives ?? null ) : null;
			foreach ( is_array( $representatives ) ? $representatives : [] as $r => $excerpt ) {
				if ( $excerpt instanceof stdClass ) {
					$excerpts["/groups/$g/representatives/$r"] = $excerpt;
				}
			}
		}
		$unique = $data->unique ?? null;
		foreach ( is_array( $unique ) ? $unique : [] as $u => $excerpt ) {
			if ( $excerpt instanceof stdClass ) {
				$excerpts["/unique/$u"] = $excerpt;
			}
		}
		return $excerpts;
	}

	/**
	 * Every excerpt, then every pointer to a neighbour: the places where a
	 * result could carry a proposal's words. The engine writes none into the
	 * pointers to neighbours, and the schema allows none, but an XML import is
	 * not checked, so they are looked at too. Skips what is not shaped as the
	 * schema says, like excerptsByPath().
	 *
	 * @param stdClass $data
	 * @return array<string,stdClass> Excerpts and pointers by JSON Pointer
	 */
	private static function pointersByPath( stdClass $data ): array {
		$pointers = self::excerptsByPath( $data );
		$neighbours = $data->neighbours ?? null;
		if ( $neighbours instanceof stdClass ) {
			foreach ( get_object_vars( $neighbours ) as $responseId => $list ) {
				$key = strtr( (string)$responseId, [ '~' => '~0', '/' => '~1' ] );
				foreach ( is_array( $list ) ? $list : [] as $n => $pointer ) {
					if ( $pointer instanceof stdClass ) {
						$pointers["/neighbours/$key/$n"] = $pointer;
					}
				}
			}
		}
		return $pointers;
	}

	/**
	 * @param stdClass $group
	 * @return string auto, confirmed, merged or rejected
	 */
	public static function getStatus( stdClass $group ): string {
		$status = $group->curation->status ?? 'auto';
		return in_array( $status, self::STATUSES, true ) ? $status : 'auto';
	}

	/**
	 * @param stdClass $group
	 * @return bool Whether the group counts as a priority: marked so, and neither merged nor rejected
	 */
	public static function isPriority( stdClass $group ): bool {
		return ( $group->curation->priority ?? false ) === true
			&& !in_array( self::getStatus( $group ), [ 'merged', 'rejected' ], true );
	}

	/**
	 * @param stdClass $group
	 * @return string The curator's note, or an empty string
	 */
	public static function getNote( stdClass $group ): string {
		$note = $group->curation->note ?? '';
		return is_string( $note ) ? $note : '';
	}

	/**
	 * @param stdClass $group
	 * @return array<string,string> The label per language code
	 */
	public static function getLabels( stdClass $group ): array {
		return self::multitext( $group->label->text ?? null );
	}

	/**
	 * @param stdClass $group
	 * @return bool Whether a curator wrote or changed the label
	 */
	public static function isCuratorLabel( stdClass $group ): bool {
		return ( $group->label->source ?? 'auto' ) === 'curator';
	}

	/**
	 * Pick the text to show from a map of language code to text: the first of the
	 * preferred languages that has text, otherwise the first language that has text.
	 *
	 * @param array<string,string> $texts
	 * @param string[] $preferred Language codes, most preferred first
	 * @return array{0:string,1:string}|null Language code and text
	 */
	public static function pick( array $texts, array $preferred ): ?array {
		foreach ( $preferred as $lang ) {
			if ( isset( $texts[$lang] ) && trim( $texts[$lang] ) !== '' ) {
				return [ $lang, $texts[$lang] ];
			}
		}
		foreach ( $texts as $lang => $text ) {
			if ( trim( $text ) !== '' ) {
				return [ (string)$lang, $text ];
			}
		}
		return null;
	}

	/**
	 * @param mixed $value
	 * @return array<string,string>
	 */
	private static function multitext( $value ): array {
		$out = [];
		if ( $value instanceof stdClass ) {
			foreach ( get_object_vars( $value ) as $lang => $text ) {
				if ( is_string( $text ) ) {
					$out[(string)$lang] = $text;
				}
			}
		}
		return $out;
	}

	/**
	 * @param mixed $value
	 * @return array<string,int>
	 */
	private static function counts( $value ): array {
		$out = [];
		if ( $value instanceof stdClass ) {
			foreach ( get_object_vars( $value ) as $lang => $count ) {
				if ( is_int( $count ) ) {
					$out[(string)$lang] = $count;
				}
			}
		}
		return $out;
	}

	/**
	 * Sort by count, largest first; ties keep their order.
	 *
	 * @param array<string,int> $counts
	 * @return array<string,int>
	 */
	private static function sortCounts( array $counts ): array {
		$order = array_flip( array_keys( $counts ) );
		uksort( $counts, static fn ( $a, $b ) => [ $counts[$b], $order[$a] ] <=> [ $counts[$a], $order[$b] ] );
		return $counts;
	}

	/**
	 * @param mixed $value
	 * @return string[]
	 */
	private static function stringList( $value ): array {
		return is_array( $value ) ? array_values( array_filter( $value, 'is_string' ) ) : [];
	}

	/**
	 * @param mixed $value
	 * @return stdClass[]
	 */
	private static function objectList( $value ): array {
		return is_array( $value ) ? array_values( array_filter( $value, 'is_object' ) ) : [];
	}
}
