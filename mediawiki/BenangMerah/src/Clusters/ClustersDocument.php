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
 * language and similarity, never words. Each group can list its members'
 * languages and how similar each is to the rest of the group
 * ("member_details"), and each unique voice the group it is closest to
 * ("closest_group").
 *
 * The groups are indexed once, when the document is made: by id, which groups
 * are not merged, and which groups are merged into each group. So every lookup
 * costs the same however many groups a result has, and a view of all groups
 * costs time in proportion to their number. The index describes the data as it
 * was then; callers must not change the data afterwards.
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
	 * Fields of a result that hold proposals' words: the dictionary glosses of
	 * every proposal that may be quoted (since schema 1.1). Each headword
	 * repeats a proposal's own words, in order, so the wiki keeps none of them.
	 */
	public const WORD_FIELDS = [ 'glosses' ];

	/**
	 * Flag reasons that keep a proposal's words from being quoted before a
	 * person has read them (since schema 1.1). They do not judge anyone.
	 */
	public const SCREENING = [ 'personal_data', 'link', 'needs_care', 'unscreened_script', 'too_long' ];

	/**
	 * The one reason a wiki keeps in place of SCREENING (since schema 1.1): the
	 * proposal is not quoted until a person has read it on its page. The engine
	 * never writes it. A wiki's copy of a result says no more than this, so that
	 * a reader of the result does not learn what the engine found where: the
	 * reasons themselves are kept only for users with the benangmerah-consent
	 * right (see withoutReasons() and Rights).
	 */
	public const READ_FIRST = 'read_first';

	/**
	 * The ways a group can sit at the edge of the threshold (borderline, since
	 * schema 1.1): split, when a threshold 0.01 higher would divide it, and
	 * join, when one 0.01 lower would bring more proposals into it.
	 */
	public const BORDERLINE = [ 'split', 'join' ];

	/** The reading box on a proposal's page lists at most this many close proposals. */
	public const READING_LIST = 3;

	/**
	 * A language code as the schema takes it, written as MediaWiki writes it: two or
	 * three lowercase letters, optionally a script of four (ban-bali is Balinese in
	 * Balinese script), and nothing after. There is no region: MediaWiki has no
	 * code with a region for a language of Indonesia.
	 */
	public const LANGUAGE_CODE = '/^[a-z]{2,3}(-[a-z]{4})?$/D';

	/**
	 * Where a proposal that is in no group is: among the unique voices. Group ids
	 * start with g, so this never names a group.
	 */
	public const UNIQUE = 'unique';

	private stdClass $data;

	/** @var stdClass[] All groups, in stored order */
	private array $groups;

	/** @var array<string,stdClass> Groups by id */
	private array $groupsById = [];

	/** @var stdClass[] Groups that are not merged into another group, in stored order */
	private array $topLevel = [];

	/** @var array<string,stdClass[]> Groups merged into each group, by the id of that group */
	private array $mergedInto = [];

	/** How many groups are neither merged nor rejected, so that groups can be merged into them. */
	private int $openGroups = 0;

	/** @var array<string,true>|null See getScreened() */
	private ?array $screened = null;

	/** @var array<string,string>|null See getPlace() */
	private ?array $places = null;

	/**
	 * @param stdClass $data Decoded clusters.json
	 */
	public function __construct( stdClass $data ) {
		$this->data = $data;
		$groups = $data->groups ?? [];
		$this->groups = is_array( $groups ) ? array_values( array_filter( $groups, 'is_object' ) ) : [];
		foreach ( $this->groups as $group ) {
			if ( isset( $group->id ) && is_string( $group->id ) ) {
				$this->groupsById[$group->id] = $group;
			}
			$status = self::getStatus( $group );
			if ( $status !== 'merged' ) {
				$this->topLevel[] = $group;
				if ( $status !== 'rejected' ) {
					$this->openGroups++;
				}
			} elseif ( is_string( $group->curation->merged_into ?? null ) ) {
				$this->mergedInto[$group->curation->merged_into][] = $group;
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
		return $this->groups;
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
		return $this->topLevel;
	}

	/**
	 * @param string $targetId
	 * @return stdClass[] Groups merged into the given group, in stored order
	 */
	public function getMergedInto( string $targetId ): array {
		return $this->mergedInto[$targetId] ?? [];
	}

	/**
	 * @param stdClass $group
	 * @return bool Whether there is a group the given one could be merged into:
	 *  another group that is neither merged nor rejected
	 */
	public function hasMergeTarget( stdClass $group ): bool {
		$status = self::getStatus( $group );
		$self = $status !== 'merged' && $status !== 'rejected' ? 1 : 0;
		return $this->openGroups - $self > 0;
	}

	/**
	 * @param stdClass $group
	 * @return stdClass[] The groups the given one could be merged into, in stored
	 *  order: every other group that is neither merged nor rejected
	 */
	public function getMergeTargets( stdClass $group ): array {
		$id = $group->id ?? null;
		return array_values( array_filter(
			$this->topLevel,
			static fn ( stdClass $target ) => ( $target->id ?? null ) !== $id
				&& self::getStatus( $target ) !== 'rejected'
		) );
	}

	/**
	 * @param string $id
	 * @return stdClass|null The group shown in the list of groups that holds the
	 *  given group: the group itself, or the group it is merged into. Null when
	 *  there is no such group.
	 */
	public function getShownGroup( string $id ): ?stdClass {
		$group = $this->getGroup( $id );
		if ( !$group || self::getStatus( $group ) !== 'merged' ) {
			return $group;
		}
		$target = $this->getGroup( (string)( $group->curation->merged_into ?? '' ) );
		return $target && self::getStatus( $target ) !== 'merged' ? $target : null;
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
		return array_column( $this->getCombinedKeywordLanguages( $group ), 0 );
	}

	/**
	 * @param stdClass $group
	 * @param (callable(stdClass):bool)|null $include Which of these groups to take the
	 *  keywords of; every one when left out. The views ask ShownCounts::keywords().
	 * @return array<int,array{0:string,1:?string}> The keywords of the group, then new
	 *  ones from merged groups, each with the language the result gives it, or null
	 */
	public function getCombinedKeywordLanguages( stdClass $group, ?callable $include = null ): array {
		$keywords = [];
		foreach ( [ $group, ...$this->getMergedInto( (string)$group->id ) ] as $part ) {
			if ( !$include || $include( $part ) ) {
				$keywords = array_merge( $keywords, self::getKeywordLanguages( $part ) );
			}
		}
		$seen = [];
		$out = [];
		foreach ( $keywords as [ $keyword, $lang ] ) {
			if ( !isset( $seen["k$keyword"] ) ) {
				$seen["k$keyword"] = true;
				$out[] = [ $keyword, $lang ];
			}
		}
		return $out;
	}

	/**
	 * The keywords of one group, each with its language from keyword_langs
	 * (schema 1.1). A result that gives no languages, or not one per keyword,
	 * gives the keywords none: a wrong language would be worse than none.
	 *
	 * @param stdClass $group
	 * @return array<int,array{0:string,1:?string}> Each keyword with its language code, or null
	 */
	public static function getKeywordLanguages( stdClass $group ): array {
		$keywords = is_array( $group->keywords ?? null ) ? array_values( $group->keywords ) : [];
		$langs = is_array( $group->keyword_langs ?? null ) ? array_values( $group->keyword_langs ) : [];
		$aligned = count( $langs ) === count( $keywords );
		$out = [];
		foreach ( $keywords as $i => $keyword ) {
			if ( !is_string( $keyword ) ) {
				continue;
			}
			$lang = $aligned ? $langs[$i] : null;
			$out[] = [ $keyword, is_string( $lang ) && preg_match( self::LANGUAGE_CODE, $lang ) ? $lang : null ];
		}
		return $out;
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
	 * @param string $responseId
	 * @return string|null The id of the group the proposal is a member of, UNIQUE
	 *  for a unique voice, or null when the result places it nowhere
	 */
	public function getPlace( string $responseId ): ?string {
		if ( $this->places === null ) {
			$this->places = [];
			foreach ( $this->groups as $group ) {
				foreach ( self::stringList( $group->members ?? [] ) as $member ) {
					$this->places[$member] = (string)( $group->id ?? '' );
				}
			}
			foreach ( $this->getUnique() as $excerpt ) {
				if ( is_string( $excerpt->response_id ?? null ) ) {
					$this->places[$excerpt->response_id] = self::UNIQUE;
				}
			}
		}
		return $this->places[$responseId] ?? null;
	}

	/**
	 * @param string $responseId
	 * @return string|null Where the list of groups shows the proposal: the id of
	 *  the group that holds it, or of the group that one is merged into, UNIQUE
	 *  for a unique voice, or null when the result places it nowhere, or in a
	 *  merged group whose target is gone
	 */
	public function getShownPlace( string $responseId ): ?string {
		$place = $this->getPlace( $responseId );
		if ( $place === null || $place === self::UNIQUE ) {
			return $place;
		}
		$group = $this->getShownGroup( $place );
		return $group ? (string)$group->id : null;
	}

	/**
	 * The similarity the engine gave a proposal, where the result has one: for a
	 * member, its mean similarity to the other members of its group, and for a
	 * unique voice, to the members of the group it is closest to (since schema 1.1).
	 *
	 * @param string $responseId
	 * @return float|null Null for a proposal the engine did not measure, such as
	 *  one a curator moved, or a result without the fields
	 */
	public function getSimilarity( string $responseId ): ?float {
		$place = $this->getPlace( $responseId );
		if ( $place === self::UNIQUE ) {
			$closest = $this->getClosestGroup( $responseId );
			return $closest ? $closest[1] : null;
		}
		$group = $place === null ? null : $this->getGroup( $place );
		$details = $group ? self::getMemberDetails( $group ) : [];
		$similarity = isset( $details[$responseId] ) ? ( $details[$responseId]->similarity ?? null ) : null;
		return is_int( $similarity ) || is_float( $similarity ) ? (float)$similarity : null;
	}

	/**
	 * @param string $responseId A unique voice
	 * @return array{0:string,1:float}|null The id of the group the engine found it
	 *  closest to, and its mean similarity to that group's members (since schema
	 *  1.1); null when the result says none, or names a group it does not have
	 */
	public function getClosestGroup( string $responseId ): ?array {
		foreach ( $this->getUnique() as $excerpt ) {
			if ( ( $excerpt->response_id ?? null ) !== $responseId ) {
				continue;
			}
			$closest = $excerpt->closest_group ?? null;
			$id = $closest instanceof stdClass ? ( $closest->id ?? null ) : null;
			$similarity = $closest instanceof stdClass ? ( $closest->similarity ?? null ) : null;
			if ( !is_string( $id ) || !$this->getGroup( $id )
				|| !( is_int( $similarity ) || is_float( $similarity ) )
			) {
				return null;
			}
			return [ $id, (float)$similarity ];
		}
		return null;
	}

	/**
	 * @return array<string,string> Where a curator moved each proposal they moved,
	 *  by response id: a group id, or UNIQUE (curation.moved, since schema 1.1)
	 */
	public function getMoved(): array {
		$moved = $this->data->curation->moved ?? null;
		$out = [];
		if ( $moved instanceof stdClass ) {
			foreach ( get_object_vars( $moved ) as $responseId => $place ) {
				if ( is_string( $place ) ) {
					$out[(string)$responseId] = $place;
				}
			}
		}
		return $out;
	}

	/**
	 * @return string[] The proposals new since the latest import that carried
	 *  the curation over (curation.new, since schema 1.1)
	 */
	public function getNew(): array {
		return self::stringList( $this->data->curation->new ?? [] );
	}

	/**
	 * @return stdClass[] The decisions an import could not carry over, kept
	 *  for curators (curation.uncarried, since schema 1.1)
	 */
	public function getUncarried(): array {
		$list = $this->data->curation->uncarried ?? [];
		return array_values( array_filter(
			is_array( $list ) ? $list : [],
			static fn ( $entry ) => $entry instanceof stdClass && is_string( $entry->group ?? null )
		) );
	}

	/**
	 * @return bool Whether curators worked on the result, so that an import has
	 *  their work to carry over (see Carry) instead of replacing the page
	 */
	public function hasCuration(): bool {
		if ( $this->getMoved() || $this->getUncarried() ) {
			return true;
		}
		foreach ( $this->getGroups() as $group ) {
			if ( self::isCuratorLabel( $group )
				|| self::getStatus( $group ) !== 'auto'
				|| ( $group->curation->priority ?? false ) === true
				|| self::getNote( $group ) !== ''
				|| self::getDeclined( $group )
			) {
				return true;
			}
		}
		return false;
	}

	/**
	 * @param string $groupId
	 * @return stdClass|null The entry on the list of decisions an import could
	 *  not carry over that gives this group id, if there is one
	 */
	public function getUncarriedEntry( string $groupId ): ?stdClass {
		foreach ( $this->getUncarried() as $entry ) {
			if ( $entry->group === $groupId ) {
				return $entry;
			}
		}
		return null;
	}

	/**
	 * @param stdClass $group
	 * @return string[] Proposals suggested for the group (curation.suggested, since schema 1.1)
	 */
	public static function getSuggested( stdClass $group ): array {
		return self::stringList( $group->curation->suggested ?? [] );
	}

	/**
	 * @param stdClass $group
	 * @return string[] Proposals curators turned down as suggestions for the
	 *  group, which an import does not suggest for it again (curation.declined,
	 *  since schema 1.1)
	 */
	public static function getDeclined( stdClass $group ): array {
		return self::stringList( $group->curation->declined ?? [] );
	}

	/**
	 * What curators turned down for a group and for the groups merged into it,
	 * which an import takes as turned down for the group they joined.
	 *
	 * @param stdClass $group
	 * @return array<string,string> The id of the group whose record holds each of
	 *  them, by response id: the group's own first, then the merged groups' in
	 *  stored order
	 */
	public function getCombinedDeclined( stdClass $group ): array {
		$declined = [];
		foreach ( array_merge( [ $group ], $this->getMergedInto( (string)$group->id ) ) as $holder ) {
			foreach ( self::getDeclined( $holder ) as $responseId ) {
				$declined[$responseId] ??= (string)$holder->id;
			}
		}
		return $declined;
	}

	/**
	 * @param stdClass $group
	 * @return string[] The proposals turned down for the group, or for a group
	 *  merged into it, that the result still places, elsewhere than in the group
	 *  or a group merged into it
	 */
	public function getOpenDeclined( stdClass $group ): array {
		$own = array_flip( $this->getCombinedMembers( $group ) );
		return array_values( array_filter(
			array_map( 'strval', array_keys( $this->getCombinedDeclined( $group ) ) ),
			fn ( string $responseId ) => $this->getPlace( $responseId ) !== null && !isset( $own[$responseId] )
		) );
	}

	/**
	 * @param stdClass $group
	 * @return string[] The proposals suggested for the group that the result
	 *  still places, elsewhere than in the group or a group merged into it
	 */
	public function getOpenSuggestions( stdClass $group ): array {
		$own = array_flip( $this->getCombinedMembers( $group ) );
		return array_values( array_filter(
			self::getSuggested( $group ),
			fn ( string $responseId ) => $this->getPlace( $responseId ) !== null && !isset( $own[$responseId] )
		) );
	}

	/**
	 * Where the result gives a proposal's language: in its group's member
	 * details (since schema 1.1), in an excerpt that quotes it, or in a pointer
	 * to it among the closest proposals of another.
	 *
	 * @return array<string,string> Language by response id
	 */
	public function getLanguages(): array {
		$langs = [];
		foreach ( $this->getNeighbours() as $pointers ) {
			foreach ( $pointers as $pointer ) {
				if ( is_string( $pointer->response_id ?? null ) && is_string( $pointer->lang ?? null ) ) {
					$langs[$pointer->response_id] = $pointer->lang;
				}
			}
		}
		foreach ( self::excerptsByPath( $this->data ) as $excerpt ) {
			if ( is_string( $excerpt->response_id ?? null ) && is_string( $excerpt->lang ?? null ) ) {
				$langs[$excerpt->response_id] = $excerpt->lang;
			}
		}
		foreach ( $this->getGroups() as $group ) {
			foreach ( self::getMemberDetails( $group ) as $responseId => $detail ) {
				if ( is_string( $detail->lang ?? null ) ) {
					$langs[$responseId] = $detail->lang;
				}
			}
		}
		return $langs;
	}

	/**
	 * An excerpt to quote for a group that has none: its first proposal that
	 * the engine did not flag, or else the first one it did not flag for words
	 * a person should read first, or else its first proposal; each of them one
	 * whose language is known.
	 *
	 * @param string[] $members
	 * @param array<string,string> $langs Language by response id
	 * @return stdClass|null The excerpt, or null when the language of none is known
	 */
	public function pickRepresentative( array $members, array $langs ): ?stdClass {
		$flagged = array_fill_keys( array_map( 'strval', array_column( $this->getFlags(), 'response_id' ) ), true );
		$known = array_values( array_filter( $members, static fn ( string $member ) => isset( $langs[$member] ) ) );
		foreach ( [ $flagged, $this->getScreened(), [] ] as $avoid ) {
			foreach ( $known as $member ) {
				if ( !isset( $avoid[$member] ) ) {
					return (object)[ 'response_id' => $member, 'lang' => $langs[$member] ];
				}
			}
		}
		return null;
	}

	/**
	 * @return array<string,array{0:int,1:int}> The page and the revision each
	 *  proposal was read from, by response id: [ page id, revision id ]
	 *  (revisions, since schema 1.1). A proposal that came without them, as in a
	 *  result made before, has none.
	 */
	public function getRevisions(): array {
		$revisions = $this->data->revisions ?? null;
		$out = [];
		if ( $revisions instanceof stdClass ) {
			foreach ( get_object_vars( $revisions ) as $responseId => $read ) {
				$pageId = $read->page_id ?? null;
				$revisionId = $read->revision_id ?? null;
				if ( is_int( $pageId ) && is_int( $revisionId ) && $pageId > 0 && $revisionId > 0 ) {
					$out[(string)$responseId] = [ $pageId, $revisionId ];
				}
			}
		}
		return $out;
	}

	/**
	 * @return float|null The similarity threshold the engine grouped at, from
	 *  generator.settings, or null when the result does not say
	 */
	public function getThreshold(): ?float {
		$value = $this->data->generator->settings->threshold->value ?? null;
		return is_int( $value ) || is_float( $value ) ? (float)$value : null;
	}

	/**
	 * The engine's comparison of the proposals with chance (chance, since schema
	 * 1.1), when it found them no more alike than unrelated texts would be by
	 * chance, so that the groups are weak hints. It is a note on the grouping,
	 * never a gate: it hides, moves or changes no group.
	 *
	 * @return array{pairs:int,observed:int,expected:float,p:float,alpha:float}|null The
	 *  pairs the engine compared, those at its floor or above, how many chance would
	 *  give, the probability of as many by chance and the bar below which the
	 *  proposals count as more alike; null when the engine found them more alike
	 *  than chance, could not compare them, or the result does not say, as in
	 *  schema 1.0
	 */
	public function getChanceNote(): ?array {
		$chance = $this->data->chance ?? null;
		if ( !$chance instanceof stdClass || ( $chance->available ?? null ) !== true
			|| ( $chance->unrelated ?? null ) !== true
		) {
			return null;
		}
		$pairs = $chance->pairs ?? null;
		$observed = $chance->at_or_above_floor ?? null;
		$numbers = [ $chance->by_chance ?? null, $chance->p ?? null, $chance->alpha ?? null ];
		if ( !is_int( $pairs ) || !is_int( $observed ) ) {
			return null;
		}
		foreach ( $numbers as $number ) {
			if ( !is_int( $number ) && !is_float( $number ) ) {
				return null;
			}
		}
		return [
			'pairs' => $pairs,
			'observed' => $observed,
			'expected' => (float)$numbers[0],
			'p' => (float)$numbers[1],
			'alpha' => (float)$numbers[2],
		];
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
	 * The close proposals in other languages that the reading box on a
	 * proposal's page may list: the engine's neighbours of the proposal (since
	 * schema 1.1), closest first, at most READING_LIST. A proposal the engine
	 * flagged for words that a person should read first (SCREENING) is left
	 * out, as is a pointer without an id or a language. Whether each of the
	 * rest may be shown to a reader is decided when the box is shown, page by
	 * page, as in every view.
	 *
	 * @param string $responseId
	 * @return stdClass[]|null Pointers with response_id and lang, in order; null
	 *  when the result has no neighbours for the proposal
	 */
	public function getReadingList( string $responseId ): ?array {
		$neighbours = $this->data->neighbours ?? null;
		if ( !$neighbours instanceof stdClass || !property_exists( $neighbours, $responseId ) ) {
			return null;
		}
		$screened = $this->getScreened();
		$list = [];
		foreach ( self::objectList( $neighbours->$responseId ) as $pointer ) {
			$id = $pointer->response_id ?? null;
			$lang = $pointer->lang ?? null;
			if ( !is_string( $id ) || $id === '' || $id === $responseId || isset( $list[$id] )
				|| isset( $screened[$id] ) || !is_string( $lang ) || $lang === ''
			) {
				continue;
			}
			$list[$id] = $pointer;
			if ( count( $list ) === self::READING_LIST ) {
				break;
			}
		}
		return array_values( $list );
	}

	/**
	 * @return array<string,true> Ids of the responses the engine flagged for words
	 *  that a person should read before they are quoted (SCREENING, or READ_FIRST
	 *  in a wiki's copy)
	 */
	public function getScreened(): array {
		if ( $this->screened === null ) {
			$this->screened = [];
			foreach ( $this->getFlags() as $flag ) {
				if ( self::isHeld( $flag ) ) {
					$this->screened[(string)( $flag->response_id ?? '' )] = true;
				}
			}
		}
		return $this->screened;
	}

	/**
	 * @param stdClass $flag
	 * @return bool Whether the flag keeps its proposal from being quoted until a
	 *  person has read it: with a reason of SCREENING, or READ_FIRST in its place
	 */
	public static function isHeld( stdClass $flag ): bool {
		return (bool)array_intersect(
			[ ...self::SCREENING, self::READ_FIRST ], self::stringList( $flag->reasons ?? [] )
		);
	}

	/**
	 * What the engine's screening found, as curators see it: for each proposal
	 * flagged with a reason of SCREENING, all its reasons and the engine's note.
	 * This is what withoutReasons() takes out of a wiki's copy.
	 *
	 * @return array<string,stdClass> By response id: objects with reasons (a list
	 *  of strings) and, when the engine wrote one, detail
	 */
	public function getScreeningReasons(): array {
		$out = [];
		foreach ( $this->getFlags() as $flag ) {
			$reasons = self::stringList( $flag->reasons ?? [] );
			if ( !array_intersect( self::SCREENING, $reasons ) || !is_string( $flag->response_id ?? null ) ) {
				continue;
			}
			$found = (object)[ 'reasons' => $reasons ];
			if ( is_string( $flag->detail ?? null ) && trim( $flag->detail ) !== '' ) {
				$found->detail = $flag->detail;
			}
			$out[$flag->response_id] = $found;
		}
		return $out;
	}

	/**
	 * Where a result says what the engine's screening found, which a wiki's copy
	 * does not: a flag with a reason of SCREENING, the note of a flag with
	 * READ_FIRST, and an excerpt marked as masked.
	 *
	 * @return string[] JSON Pointers, such as /flags/2/reasons, /flags/3/detail or
	 *  /unique/4/masked, in document order
	 */
	public function getReasonPaths(): array {
		$paths = [];
		foreach ( self::excerptsByPath( $this->data ) as $path => $excerpt ) {
			if ( property_exists( $excerpt, 'masked' ) ) {
				$paths[] = "$path/masked";
			}
		}
		$flags = $this->data->flags ?? null;
		foreach ( is_array( $flags ) ? $flags : [] as $f => $flag ) {
			if ( !$flag instanceof stdClass ) {
				continue;
			}
			if ( array_intersect( self::SCREENING, self::stringList( $flag->reasons ?? [] ) ) ) {
				$paths[] = "/flags/$f/reasons";
			}
			if ( self::isHeld( $flag ) && property_exists( $flag, 'detail' ) ) {
				$paths[] = "/flags/$f/detail";
			}
		}
		return $paths;
	}

	/**
	 * The result as a wiki keeps it, without what the engine's screening found:
	 * the reasons of SCREENING in each flag become one READ_FIRST, after the
	 * flag's other reasons; such a flag loses the engine's note, which says what
	 * was found; and excerpts lose the mark that the engine masked words in its
	 * own quote, which a wiki does not show. The views do not quote a proposal
	 * with READ_FIRST, as they quote none with a reason of SCREENING.
	 *
	 * @param stdClass $data Decoded clusters.json; not changed
	 * @return stdClass A copy without them
	 */
	public static function withoutReasons( stdClass $data ): stdClass {
		$copy = json_decode( json_encode( $data, JSON_THROW_ON_ERROR ), false, 512, JSON_THROW_ON_ERROR );
		foreach ( self::excerptsByPath( $copy ) as $excerpt ) {
			unset( $excerpt->masked );
		}
		$flags = $copy->flags ?? null;
		foreach ( is_array( $flags ) ? $flags : [] as $flag ) {
			if ( !$flag instanceof stdClass || !self::isHeld( $flag ) ) {
				continue;
			}
			$reasons = array_values( array_diff(
				self::stringList( $flag->reasons ?? [] ), [ ...self::SCREENING, self::READ_FIRST ]
			) );
			$flag->reasons = [ ...$reasons, self::READ_FIRST ];
			unset( $flag->detail );
		}
		return $copy;
	}

	/**
	 * @param stdClass[]|null $flags Some of the flags, such as one page of them;
	 *  all of them when null
	 * @return string[] The responses the flags name, each once: the flagged
	 *  responses and the ones they repeat
	 */
	public function getFlaggedIds( ?array $flags = null ): array {
		$ids = [];
		foreach ( $flags ?? $this->getFlags() as $flag ) {
			foreach ( [ 'response_id', 'duplicate_of' ] as $key ) {
				if ( isset( $flag->$key ) && is_string( $flag->$key ) ) {
					$ids[$flag->$key] = true;
				}
			}
		}
		return array_map( 'strval', array_keys( $ids ) );
	}

	/**
	 * @return string[] Every response the result names, each once: group members,
	 *  quoted responses, unique voices, flagged responses and the ones they repeat
	 */
	public function getResponseIds(): array {
		$ids = [];
		foreach ( $this->getGroups() as $group ) {
			array_push( $ids, ...self::stringList( $group->members ?? [] ) );
		}
		array_push( $ids, ...$this->getQuotedIds(), ...$this->getFlaggedIds() );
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
	 *  document order, then to each field that holds words, such as /glosses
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
		foreach ( self::WORD_FIELDS as $field ) {
			if ( property_exists( $this->data, $field ) ) {
				$paths[] = "/$field";
			}
		}
		return $paths;
	}

	/**
	 * The result as the wiki keeps it: every excerpt, and every pointer to a
	 * neighbour, points to its proposal and carries none of its words.
	 *
	 * @param stdClass $data Decoded clusters.json; not changed
	 * @return stdClass A copy without the text and gloss of excerpts and neighbours,
	 *  and without the dictionary glosses
	 */
	public static function withoutWords( stdClass $data ): stdClass {
		$copy = json_decode( json_encode( $data, JSON_THROW_ON_ERROR ), false, 512, JSON_THROW_ON_ERROR );
		foreach ( self::pointersByPath( $copy ) as $excerpt ) {
			foreach ( self::WORD_KEYS as $key ) {
				unset( $excerpt->$key );
			}
		}
		foreach ( self::WORD_FIELDS as $field ) {
			unset( $copy->$field );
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
	 * How a group sits at the edge of the threshold, as the engine marked it.
	 * It is a hint for curators about the grouping, never about a proposal. A
	 * result without the field (schema 1.0) marks no group.
	 *
	 * @param stdClass $group
	 * @return string[] Of BORDERLINE, the ways that hold, in that order; empty for none
	 */
	public static function getBorderline( stdClass $group ): array {
		$mark = $group->borderline ?? null;
		if ( !$mark instanceof stdClass ) {
			return [];
		}
		return array_values( array_filter(
			self::BORDERLINE,
			static fn ( string $kind ): bool => ( $mark->$kind ?? false ) === true
		) );
	}

	/**
	 * @param stdClass $group
	 * @return array<string,stdClass> The member details by response id (since
	 *  schema 1.1): lang, and similarity where the engine measured it; empty
	 *  for a group without them
	 */
	public static function getMemberDetails( stdClass $group ): array {
		$details = $group->member_details ?? null;
		$out = [];
		if ( $details instanceof stdClass ) {
			foreach ( get_object_vars( $details ) as $responseId => $detail ) {
				if ( $detail instanceof stdClass ) {
					$out[(string)$responseId] = $detail;
				}
			}
		}
		return $out;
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
	 * Who gave the group the label the views show. A group of two, or one whose
	 * members share no keyword, gets no label from the engine, and a view names
	 * it by its id instead, so it has no source to tell.
	 *
	 * @param stdClass $group
	 * @return string|null 'curator' when a curator wrote or changed the label,
	 *  'auto' when the engine suggested it, or null when the group has no label
	 *  in any language, direction controls aside, as the views read it
	 */
	public static function getLabelSource( stdClass $group ): ?string {
		foreach ( DirectionControls::stripAll( self::getLabels( $group ) ) as $text ) {
			if ( trim( $text ) !== '' ) {
				return self::isCuratorLabel( $group ) ? 'curator' : 'auto';
			}
		}
		return null;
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
