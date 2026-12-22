<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Clusters;

use stdClass;

/**
 * Curators moving proposals: from a group, or from the unique voices, into
 * another group or out of every group, and a new group made from some of the
 * proposals of a group or of the unique voices (a split). A curator also takes
 * proposals an import suggested for a group into it, from wherever each one
 * is. Curation::apply() hands over a copy of the result, which this class
 * changes.
 *
 * A move keeps the result whole. Every proposal stays listed exactly once, the
 * counts of each group and of the summary follow, and no group is left with
 * fewer than two proposals: a group that would be is removed, and the
 * proposal it had left joins the unique voices, or the group it was merged
 * into. A group whose proposals changed loses its cohesion and its borderline
 * mark, which describe the group as the engine drew it. Each proposal keeps
 * the similarity the engine measured, against the group the engine put it
 * in; a proposal a curator moved has none. The result records where a curator
 * moved each proposal they moved (curation.moved), so that an import can keep
 * it there.
 *
 * This class has no MediaWiki dependencies, so it can be unit tested on its own.
 */
final class Moves {

	private stdClass $data;

	private ClustersDocument $doc;

	/** @var array<string,string> The language of each proposal the result gives one for */
	private array $langs = [];

	/** @var stdClass|null The group a split makes */
	private ?stdClass $added = null;

	/** @var array<string,stdClass> Groups that lost proposals, by id */
	private array $left = [];

	/** @var array<string,stdClass> Groups whose proposals changed, by id */
	private array $changed = [];

	/** @var array<string,true> Groups removed */
	private array $removed = [];

	/** @var stdClass[] Representatives that left their group, to quote in the group a split makes */
	private array $quotes = [];

	/** @var array<int,array{0:string,1:array<int,string|int>}> Further parts of the edit summary */
	private array $more = [];

	/**
	 * @param stdClass $data A copy of the result, which is changed
	 */
	private function __construct( stdClass $data ) {
		$this->data = $data;
		$this->doc = new ClustersDocument( $data );
		$this->langs = $this->doc->getLanguages();
	}

	/**
	 * @param stdClass $data A copy of the result, which is changed
	 * @param string $from The group the proposals are in, or ClustersDocument::UNIQUE
	 * @param mixed $proposals Response ids
	 * @param string $into The group to move them into, or ClustersDocument::UNIQUE
	 * @return CurationChange
	 * @throws CurationException
	 */
	public static function move( stdClass $data, string $from, $proposals, string $into ): CurationChange {
		$moves = new self( $data );
		$chosen = $moves->chosen( $from, $proposals );
		if ( $into === '' ) {
			// The menu's first choice is empty, so that nothing is moved by accident.
			throw new CurationException( 'benangmerah-error-move-into' );
		}
		if ( $into === $from ) {
			throw $into === ClustersDocument::UNIQUE
				? new CurationException( 'benangmerah-error-move-same-unique' )
				: new CurationException( 'benangmerah-error-move-same', [ $into ] );
		}
		if ( $into !== ClustersDocument::UNIQUE ) {
			$moves->assertTarget( $into );
		}
		foreach ( $chosen as $responseId => [ $place, $lang ] ) {
			$moves->takeOut( (string)$responseId, $place, $lang );
			$moves->putIn( (string)$responseId, $lang, $into );
			$moves->recordMove( (string)$responseId, $into );
		}
		$moves->tidy();
		$count = count( $chosen );
		if ( $from === ClustersDocument::UNIQUE ) {
			[ $key, $params ] = [ 'benangmerah-editsummary-move-in', [ $count, $into ] ];
		} elseif ( $into === ClustersDocument::UNIQUE ) {
			[ $key, $params ] = [ 'benangmerah-editsummary-move-out', [ $count, $from ] ];
		} else {
			[ $key, $params ] = [ 'benangmerah-editsummary-move', [ $count, $from, $into ] ];
		}
		return new CurationChange( $moves->data, true, $key, $params, $moves->more );
	}

	/**
	 * Move proposals suggested for a group into it, each from where it is now,
	 * as a curator moving them would.
	 *
	 * @param stdClass $data A copy of the result, which is changed
	 * @param string $into The group they are suggested for
	 * @param mixed $proposals Response ids, each suggested for the group
	 * @return CurationChange
	 * @throws CurationException
	 */
	public static function take( stdClass $data, string $into, $proposals ): CurationChange {
		$moves = new self( $data );
		$group = $moves->group( $into );
		if ( !$group ) {
			throw new CurationException( 'benangmerah-error-nogroup', [ $into ] );
		}
		$ids = Curation::chosenIds( $proposals );
		if ( !$ids ) {
			throw new CurationException( 'benangmerah-error-suggested-choose' );
		}
		if ( count( $ids ) > Curation::MAX_PROPOSALS ) {
			throw new CurationException( 'benangmerah-error-move-many', [ Curation::MAX_PROPOSALS ] );
		}
		$moves->assertTarget( $into );
		$open = array_flip( $moves->doc->getOpenSuggestions( $group ) );
		$chosen = [];
		foreach ( $ids as $responseId ) {
			if ( !isset( $open[$responseId] ) ) {
				throw new CurationException( 'benangmerah-error-notsuggested', [ $responseId, $into ] );
			}
			$lang = $moves->langs[$responseId] ?? null;
			if ( $lang === null ) {
				throw new CurationException( 'benangmerah-error-move-nolang', [ $responseId ] );
			}
			$chosen[$responseId] = [ (string)$moves->doc->getPlace( $responseId ), $lang ];
		}
		foreach ( $chosen as $responseId => [ $place, $lang ] ) {
			$moves->takeOut( (string)$responseId, $place, $lang );
			$moves->putIn( (string)$responseId, $lang, $into );
			$moves->recordMove( (string)$responseId, $into );
		}
		$moves->tidy();
		return new CurationChange( $moves->data, true, 'benangmerah-editsummary-take',
			[ count( $chosen ), $into ], $moves->more );
	}

	/**
	 * @param stdClass $data A copy of the result, which is changed
	 * @param string $from The group the proposals are in, or ClustersDocument::UNIQUE
	 * @param mixed $proposals Response ids, at least two
	 * @return CurationChange
	 * @throws CurationException
	 */
	public static function split( stdClass $data, string $from, $proposals ): CurationChange {
		$moves = new self( $data );
		$chosen = $moves->chosen( $from, $proposals );
		if ( count( $chosen ) < 2 ) {
			throw new CurationException( 'benangmerah-error-split-few' );
		}
		if ( $from !== ClustersDocument::UNIQUE ) {
			$group = $moves->group( $from );
			if ( $group && count( $chosen ) === count( $moves->doc->getCombinedMembers( $group ) ) ) {
				throw new CurationException( 'benangmerah-error-split-all', [ $from ] );
			}
		}
		$newId = $moves->addGroup( $from );
		foreach ( $chosen as $responseId => [ $place, $lang ] ) {
			$moves->takeOut( (string)$responseId, $place, $lang );
			$moves->putIn( (string)$responseId, $lang, $newId );
			$moves->recordMove( (string)$responseId, $newId );
		}
		$added = $moves->added;
		$added->representatives = $moves->quotes ?: [ $moves->representative( $added->members ) ];
		$moves->tidy();
		$count = count( $chosen );
		return $from === ClustersDocument::UNIQUE
			? new CurationChange( $moves->data, true, 'benangmerah-editsummary-split-unique',
				[ $count, $newId ], $moves->more )
			: new CurationChange( $moves->data, true, 'benangmerah-editsummary-split',
				[ $count, $from, $newId ], $moves->more );
	}

	/**
	 * The proposals chosen, each once, with where each is and its language.
	 *
	 * @param string $from
	 * @param mixed $proposals
	 * @return array<string,array{0:string,1:string}> Place and language by response id
	 * @throws CurationException
	 */
	private function chosen( string $from, $proposals ): array {
		if ( $from !== ClustersDocument::UNIQUE && !$this->group( $from ) ) {
			throw new CurationException( 'benangmerah-error-nogroup', [ $from ] );
		}
		$ids = array_values( array_unique( array_filter(
			is_array( $proposals ) ? $proposals : [],
			static fn ( $id ) => is_string( $id ) && $id !== ''
		) ) );
		if ( !$ids ) {
			throw new CurationException( 'benangmerah-error-move-choose' );
		}
		if ( count( $ids ) > Curation::MAX_PROPOSALS ) {
			throw new CurationException( 'benangmerah-error-move-many', [ Curation::MAX_PROPOSALS ] );
		}
		$chosen = [];
		foreach ( $ids as $responseId ) {
			$place = $this->doc->getPlace( $responseId );
			if ( $from === ClustersDocument::UNIQUE ) {
				if ( $place !== ClustersDocument::UNIQUE ) {
					throw new CurationException( 'benangmerah-error-move-notunique', [ $responseId ] );
				}
			} elseif ( $place === null || $place === ClustersDocument::UNIQUE
				|| ( $place !== $from && $this->mergedInto( $place ) !== $from )
			) {
				throw new CurationException( 'benangmerah-error-move-notin', [ $responseId, $from ] );
			}
			$lang = $this->langs[$responseId] ?? null;
			if ( $lang === null ) {
				throw new CurationException( 'benangmerah-error-move-nolang', [ $responseId ] );
			}
			$chosen[$responseId] = [ $place, $lang ];
		}
		return $chosen;
	}

	/**
	 * @param string $into
	 * @throws CurationException When proposals cannot be moved into the group
	 */
	private function assertTarget( string $into ): void {
		$target = $this->group( $into );
		if ( !$target ) {
			throw new CurationException( 'benangmerah-error-nogroup', [ $into ] );
		}
		$status = ClustersDocument::getStatus( $target );
		if ( $status === 'merged' ) {
			throw new CurationException(
				'benangmerah-error-move-into-merged', [ $into, (string)( $target->curation->merged_into ?? '' ) ]
			);
		}
		if ( $status === 'rejected' ) {
			throw new CurationException( 'benangmerah-error-move-into-rejected', [ $into ] );
		}
	}

	/**
	 * Add an empty group for a split, after the group split, or after the last
	 * group for unique voices. Its id is the next free one, above the groups
	 * on the list of decisions an import could not carry over too.
	 *
	 * @param string $from
	 * @return string The new group's id
	 */
	private function addGroup( string $from ): string {
		$last = 0;
		$position = count( $this->data->groups );
		foreach ( $this->data->groups as $index => $group ) {
			if ( preg_match( '/^g([0-9]+)$/D', (string)$group->id, $m ) ) {
				$last = max( $last, (int)$m[1] );
			}
			if ( $group->id === $from ) {
				$position = $index + 1;
			}
		}
		foreach ( $this->doc->getUncarried() as $entry ) {
			if ( preg_match( '/^g([0-9]+)$/D', (string)( $entry->group ?? '' ), $m ) ) {
				$last = max( $last, (int)$m[1] );
			}
		}
		$id = 'g' . ( $last + 1 );
		$this->added = (object)[
			'id' => $id,
			'label' => (object)[ 'text' => new stdClass(), 'source' => 'auto' ],
			'keywords' => [],
			'size' => 0,
			'languages' => new stdClass(),
			'representatives' => [],
			'members' => [],
			'member_details' => new stdClass(),
			'curation' => (object)[ 'status' => 'auto' ],
		];
		array_splice( $this->data->groups, $position, 0, [ $this->added ] );
		return $id;
	}

	/**
	 * @param string $responseId
	 * @param string $place A group id, or ClustersDocument::UNIQUE
	 * @param string $lang
	 */
	private function takeOut( string $responseId, string $place, string $lang ): void {
		if ( $place === ClustersDocument::UNIQUE ) {
			$this->data->unique = array_values( array_filter(
				$this->data->unique,
				static fn ( stdClass $excerpt ) => $excerpt->response_id !== $responseId
			) );
			return;
		}
		$group = $this->group( $place );
		$group->members = array_values( array_filter(
			$group->members, static fn ( string $member ) => $member !== $responseId
		) );
		$group->size = count( $group->members );
		if ( isset( $group->member_details ) && $group->member_details instanceof stdClass ) {
			unset( $group->member_details->$responseId );
		}
		$this->tally( $group, $lang, -1 );
		$kept = [];
		foreach ( $group->representatives as $excerpt ) {
			if ( $excerpt->response_id === $responseId ) {
				$this->quotes[] = $excerpt;
			} else {
				$kept[] = $excerpt;
			}
		}
		$group->representatives = $kept;
		$this->left[$place] = $group;
		$this->changed[$place] = $group;
	}

	/**
	 * @param string $responseId
	 * @param string $lang
	 * @param string $into A group id, or ClustersDocument::UNIQUE
	 */
	private function putIn( string $responseId, string $lang, string $into ): void {
		if ( $into === ClustersDocument::UNIQUE ) {
			$this->data->unique[] = (object)[ 'response_id' => $responseId, 'lang' => $lang ];
			return;
		}
		$group = $this->group( $into );
		$group->members[] = $responseId;
		$group->size = count( $group->members );
		// A proposal suggested for the group, or turned down for it, is neither
		// once it is in.
		self::setRecord( $group, 'suggested', array_diff( ClustersDocument::getSuggested( $group ), [ $responseId ] ) );
		self::setRecord( $group, 'declined', array_diff( ClustersDocument::getDeclined( $group ), [ $responseId ] ) );
		// A result that gives no details for the group's members gets none for this one either.
		if ( isset( $group->member_details ) && $group->member_details instanceof stdClass ) {
			$group->member_details->$responseId = (object)[ 'lang' => $lang ];
		}
		$this->tally( $group, $lang, 1 );
		$this->changed[$into] = $group;
	}

	/**
	 * After the moves: remove each group left with fewer than two proposals,
	 * give each other group that lost its quoted proposals a new one, drop the
	 * marks that described the groups as the engine drew them, and count again.
	 */
	private function tidy(): void {
		// A group merged into another goes first, so that the proposal it may
		// leave behind has joined that other group before its turn comes.
		uasort( $this->left, static fn ( stdClass $a, stdClass $b ) =>
			( ClustersDocument::getStatus( $a ) === 'merged' ? 0 : 1 )
			<=> ( ClustersDocument::getStatus( $b ) === 'merged' ? 0 : 1 )
		);
		foreach ( $this->left as $group ) {
			if ( count( $group->members ) < 2 ) {
				$this->remove( $group );
			} elseif ( !$group->representatives ) {
				$group->representatives = [ $this->representative( $group->members ) ];
			}
		}
		foreach ( $this->changed as $id => $group ) {
			if ( !isset( $this->removed[$id] ) ) {
				unset( $group->cohesion, $group->borderline );
			}
		}
		foreach ( $this->data->unique as $excerpt ) {
			if ( isset( $this->removed[$excerpt->closest_group->id ?? ''] ) ) {
				unset( $excerpt->closest_group );
			}
		}
		$grouped = 0;
		foreach ( $this->data->groups as $group ) {
			$grouped += count( $group->members );
		}
		$this->data->summary->responses_grouped = $grouped;
		$this->data->summary->responses_unique = count( $this->data->unique );
	}

	/**
	 * Remove a group left with fewer than two proposals. The one it may have
	 * left joins the group it is merged into, or else the unique voices.
	 *
	 * @param stdClass $group
	 * @throws CurationException When other groups are merged into it
	 */
	private function remove( stdClass $group ): void {
		$id = (string)$group->id;
		$children = [];
		foreach ( $this->data->groups as $other ) {
			if ( ClustersDocument::getStatus( $other ) === 'merged'
				&& ( $other->curation->merged_into ?? null ) === $id
			) {
				$children[] = (string)$other->id;
			}
		}
		if ( $children ) {
			throw new CurationException(
				'benangmerah-error-move-keeps-merged', [ $id, count( $children ), implode( ', ', $children ) ]
			);
		}
		$this->data->groups = array_values( array_filter(
			$this->data->groups, static fn ( stdClass $other ) => $other !== $group
		) );
		$this->removed[$id] = true;
		$target = ClustersDocument::getStatus( $group ) === 'merged'
			? (string)$group->curation->merged_into
			: ClustersDocument::UNIQUE;
		$into = $this->group( $target );
		if ( $into ) {
			// What was turned down for it stays turned down for the group it was merged into.
			$declined = array_diff( array_unique( array_merge(
				ClustersDocument::getDeclined( $into ), ClustersDocument::getDeclined( $group )
			) ), $into->members );
			self::setRecord( $into, 'declined', $declined );
			self::setRecord( $into, 'suggested', array_diff( ClustersDocument::getSuggested( $into ), $declined ) );
		}
		$last = $group->members[0] ?? null;
		if ( $last === null ) {
			$this->more[] = [ 'benangmerah-editsummary-removed-empty', [ $id ] ];
			return;
		}
		$lang = $this->langs[$last] ?? null;
		if ( $lang === null ) {
			throw new CurationException( 'benangmerah-error-move-nolang', [ $last ] );
		}
		$this->putIn( $last, $lang, $target );
		// No curator chose where it went, so the record of moves leaves it out.
		$this->recordMove( $last, null );
		$this->more[] = $target === ClustersDocument::UNIQUE
			? [ 'benangmerah-editsummary-removed', [ $id ] ]
			: [ 'benangmerah-editsummary-removed-merged', [ $id, $target ] ];
	}

	/**
	 * Keep the record of where curators moved proposals, which leaves out the
	 * fields it does not need.
	 *
	 * @param string $responseId
	 * @param string|null $place Where a curator moved it, or null when no curator chose
	 */
	private function recordMove( string $responseId, ?string $place ): void {
		$curation = $this->data->curation ?? new stdClass();
		$moved = $curation->moved ?? new stdClass();
		if ( $place === null ) {
			unset( $moved->$responseId );
		} else {
			$moved->$responseId = $place;
		}
		if ( get_object_vars( $moved ) ) {
			$curation->moved = $moved;
		} else {
			unset( $curation->moved );
		}
		if ( get_object_vars( $curation ) ) {
			$this->data->curation = $curation;
		} else {
			unset( $this->data->curation );
		}
	}

	/**
	 * @param string[] $members
	 * @return stdClass An excerpt to quote for a group that has none left
	 * @throws CurationException When the result gives the language of none of them
	 */
	private function representative( array $members ): stdClass {
		$excerpt = $this->doc->pickRepresentative( $members, $this->langs );
		if ( !$excerpt ) {
			throw new CurationException( 'benangmerah-error-move-nolang', [ $members[0] ] );
		}
		return $excerpt;
	}

	/**
	 * @param stdClass $group
	 * @param string $lang
	 * @param int $by
	 */
	private function tally( stdClass $group, string $lang, int $by ): void {
		$counts = [];
		foreach ( (array)( $group->languages ?? [] ) as $code => $count ) {
			$counts[(string)$code] = (int)$count;
		}
		$counts[$lang] = ( $counts[$lang] ?? 0 ) + $by;
		if ( $counts[$lang] <= 0 ) {
			unset( $counts[$lang] );
		}
		// Largest first, as the engine writes them; ties keep their order.
		$order = array_flip( array_keys( $counts ) );
		uksort( $counts, static fn ( $a, $b ) => [ $counts[$b], $order[$a] ] <=> [ $counts[$a], $order[$b] ] );
		$group->languages = (object)$counts;
	}

	/**
	 * @param string $id
	 * @return stdClass|null The group, including the one a split adds
	 */
	private function group( string $id ): ?stdClass {
		if ( $this->added && $this->added->id === $id ) {
			return $this->added;
		}
		return $this->doc->getGroup( $id );
	}

	/**
	 * @param stdClass $group
	 * @param string $field suggested or declined
	 * @param string[] $proposals None takes the field away
	 */
	private static function setRecord( stdClass $group, string $field, array $proposals ): void {
		if ( $proposals ) {
			$group->curation->$field = array_values( $proposals );
		} else {
			unset( $group->curation->$field );
		}
	}

	/**
	 * @param string $id
	 * @return string|null The group the given group is merged into, if it is
	 */
	private function mergedInto( string $id ): ?string {
		$group = $this->group( $id );
		return $group && ClustersDocument::getStatus( $group ) === 'merged'
			? (string)( $group->curation->merged_into ?? '' )
			: null;
	}
}
