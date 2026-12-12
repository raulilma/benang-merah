<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Clusters;

use stdClass;

/**
 * Curator actions on a grouping result. Each action takes the current result
 * and returns a changed copy; saving it as a wiki edit is up to the caller.
 *
 * Merges are soft, as the schema intends: the merged group keeps its members,
 * gets the status "merged" and points at the group it joined. That keeps every
 * response listed exactly once, keeps the diff small, and makes a merge easy to
 * undo, either with "unmerge" or by reverting the edit.
 *
 * Curators also move proposals between groups, out of them and into them,
 * and make a new group from some of the proposals of a group or of the unique
 * voices (see Moves).
 *
 * After an import that carried their work over (see Carry), curators act on
 * what it left them: they give the decisions on the list of those it could
 * not carry over to a group, or take them off the list, and they move the
 * proposals it suggested for a group into it, or turn them down, so that the
 * next import does not suggest them for that group again. A curator can take
 * a decline back, so that an import may suggest the proposal again.
 *
 * When two curators work on one result, an action only conflicts with a change
 * to a group it acts on (see changedGroups()); a change to any other group is
 * kept, and the action is applied to the result as it is now.
 *
 * This class has no MediaWiki dependencies, so it can be unit tested on its own.
 */
class Curation {

	public const OPERATIONS = [
		'rename', 'confirm', 'reject', 'setpriority', 'clearpriority', 'note', 'merge', 'unmerge', 'move', 'split',
		'give', 'dismiss', 'take', 'decline', 'undecline',
	];

	/** The most proposals one action takes: as many as the list of a group's proposals shows at once. */
	public const MAX_PROPOSALS = 500;

	public const MAX_LABEL_LENGTH = 200;

	public const MAX_NOTE_LENGTH = 2000;

	/**
	 * @param stdClass $data The current result. It is not changed.
	 * @param string $op One of self::OPERATIONS
	 * @param string $groupId The group to act on. For move and split, the group the
	 *  proposals are in, or ClustersDocument::UNIQUE for the unique voices. For give
	 *  and dismiss, the group an entry on the list of decisions names.
	 * @param array $args For rename, either 'labels' (language code to text), which
	 *  replace every label, or 'lang' and 'label', which set the label in one language
	 *  and keep the others as the result has them; 'note' for note, where an empty
	 *  note removes it; 'into' (target group id) for merge and give; 'proposals'
	 *  (response ids) for move, split, take, decline and undecline, and 'into' for
	 *  move, a group id or ClustersDocument::UNIQUE
	 * @phan-param array{labels?:array<string,string>,lang?:string,label?:string,note?:string|null,into?:string,
	 *  proposals?:string[]} $args
	 * @return CurationChange
	 * @throws CurationException When the action cannot be applied
	 */
	public static function apply( stdClass $data, string $op, string $groupId, array $args = [] ): CurationChange {
		if ( !in_array( $op, self::OPERATIONS, true ) ) {
			throw new CurationException( 'benangmerah-error-op', [ $op ] );
		}
		$copy = json_decode( json_encode( $data, JSON_THROW_ON_ERROR ), false, 512, JSON_THROW_ON_ERROR );
		if ( $op === 'move' ) {
			return Moves::move( $copy, $groupId, $args['proposals'] ?? [], (string)( $args['into'] ?? '' ) );
		}
		if ( $op === 'split' ) {
			return Moves::split( $copy, $groupId, $args['proposals'] ?? [] );
		}
		if ( $op === 'take' ) {
			return Moves::take( $copy, $groupId, $args['proposals'] ?? [] );
		}
		$doc = new ClustersDocument( $copy );
		if ( $op === 'give' || $op === 'dismiss' ) {
			$entry = $doc->getUncarriedEntry( $groupId );
			if ( !$entry ) {
				throw new CurationException( 'benangmerah-error-noentry', [ $groupId ] );
			}
			return $op === 'give'
				? self::give( $copy, $doc, $entry, (string)( $args['into'] ?? '' ) )
				: self::unlist( $copy, $entry, 'benangmerah-editsummary-dismiss', [ $groupId ] );
		}
		$group = $doc->getGroup( $groupId );
		if ( !$group ) {
			throw new CurationException( 'benangmerah-error-nogroup', [ $groupId ] );
		}
		if ( !isset( $group->curation ) || !$group->curation instanceof stdClass ) {
			$group->curation = (object)[ 'status' => 'auto' ];
		}
		$status = ClustersDocument::getStatus( $group );

		switch ( $op ) {
			case 'rename':
				$labels = $args['labels'] ?? null;
				if ( $labels === null ) {
					// One language changes; the others stay as the result has them now.
					$labels = ClustersDocument::getLabels( $group );
					$labels[(string)( $args['lang'] ?? '' )] = (string)( $args['label'] ?? '' );
				}
				return self::rename( $copy, $group, $labels );

			case 'confirm':
			case 'reject':
				$newStatus = $op === 'confirm' ? 'confirmed' : 'rejected';
				self::assertNotMerged( $group );
				if ( $status === $newStatus ) {
					return self::unchanged( $data );
				}
				$group->curation->status = $newStatus;
				return new CurationChange( $copy, true, "benangmerah-editsummary-$op", [ $groupId ] );

			case 'setpriority':
				self::assertNotMerged( $group );
				if ( $status === 'rejected' ) {
					throw new CurationException( 'benangmerah-error-priority-rejected', [ $groupId ] );
				}
				if ( ( $group->curation->priority ?? false ) === true ) {
					return self::unchanged( $data );
				}
				$group->curation->priority = true;
				return new CurationChange( $copy, true, 'benangmerah-editsummary-setpriority', [ $groupId ] );

			case 'clearpriority':
				if ( ( $group->curation->priority ?? false ) !== true ) {
					return self::unchanged( $data );
				}
				unset( $group->curation->priority );
				return new CurationChange( $copy, true, 'benangmerah-editsummary-clearpriority', [ $groupId ] );

			case 'note':
				// Only an empty note removes one: a note that is not given at all is a slip.
				if ( !isset( $args['note'] ) ) {
					throw new CurationException( 'benangmerah-error-note-missing', [ $groupId ] );
				}
				return self::note( $copy, $group, (string)$args['note'] );

			case 'merge':
				return self::merge( $copy, $doc, $group, (string)( $args['into'] ?? '' ) );

			case 'unmerge':
				if ( $status !== 'merged' ) {
					throw new CurationException( 'benangmerah-error-not-merged', [ $groupId ] );
				}
				$from = (string)( $group->curation->merged_into ?? '' );
				$group->curation->status = 'auto';
				unset( $group->curation->merged_into );
				return new CurationChange( $copy, true, 'benangmerah-editsummary-unmerge', [ $groupId, $from ] );

			case 'decline':
				return self::decline( $copy, $doc, $group, $args['proposals'] ?? [] );

			case 'undecline':
				self::assertNotMerged( $group );
				return self::undecline( $copy, $doc, $group, $args['proposals'] ?? [] );
		}
		// @codeCoverageIgnoreStart
		throw new CurationException( 'benangmerah-error-op', [ $op ] );
		// @codeCoverageIgnoreEnd
	}

	/**
	 * The groups an action acts on that changed between the result a curator saw
	 * and the result as it is now. An action acts on its group and, for a merge, on
	 * the group it joins and on the groups merged into it earlier, which move along.
	 * A move or a split acts on the group the proposals are in and on the groups
	 * merged into it, whose proposals the curator saw with its own, on the group
	 * they go to, and on every group that holds one of them in either result.
	 * Taking suggested proposals into a group acts on that group and on every
	 * group that holds one of them in either result. Giving the decisions of an
	 * entry on the list to a group acts on the entry and on that group, taking an
	 * entry off the list on the entry, and turning suggestions down on the group
	 * they were suggested for. Taking a decline back acts on the group and on the
	 * groups merged into it, whose records it may change too.
	 * When none of them changed, the action means the same on the result as it is
	 * now, so it can be applied there; otherwise it conflicts with the other change.
	 *
	 * @param ClustersDocument $seen The result the curator saw
	 * @param ClustersDocument $now The result as it is now
	 * @param string $op One of self::OPERATIONS
	 * @param string $groupId The group to act on
	 * @param array $args As for apply()
	 * @return string[] Ids of the groups, or of the entries on the list, that changed,
	 *  or that one of the two results lacks; empty when the action does not conflict
	 */
	public static function changedGroups(
		ClustersDocument $seen, ClustersDocument $now, string $op, string $groupId, array $args = []
	): array {
		if ( $op === 'give' || $op === 'dismiss' ) {
			$changed = json_encode( $seen->getUncarriedEntry( $groupId ) )
				!== json_encode( $now->getUncarriedEntry( $groupId ) ) ? [ $groupId ] : [];
			if ( $op === 'give' ) {
				$into = (string)( $args['into'] ?? '' );
				array_push( $changed, ...self::changedGroups( $seen, $now, 'confirm', $into ) );
			}
			return $changed;
		}
		$ids = [ $groupId ];
		if ( $op === 'merge' || $op === 'move' ) {
			$ids[] = (string)( $args['into'] ?? '' );
		}
		if ( $op === 'merge' || $op === 'move' || $op === 'split' || $op === 'undecline' ) {
			foreach ( [ $seen, $now ] as $doc ) {
				foreach ( $doc->getMergedInto( $groupId ) as $merged ) {
					$ids[] = (string)$merged->id;
				}
			}
		}
		if ( $op === 'move' || $op === 'split' || $op === 'take' ) {
			$proposals = is_array( $args['proposals'] ?? null ) ? $args['proposals'] : [];
			foreach ( [ $seen, $now ] as $doc ) {
				foreach ( $proposals as $responseId ) {
					$ids[] = (string)$doc->getPlace( (string)$responseId );
				}
			}
		}
		$changed = [];
		foreach ( array_unique( $ids ) as $id ) {
			if ( $id !== '' && $id !== ClustersDocument::UNIQUE
				&& json_encode( $seen->getGroup( $id ) ) !== json_encode( $now->getGroup( $id ) )
			) {
				$changed[] = $id;
			}
		}
		return $changed;
	}

	/**
	 * Clean label input: leave out direction controls (see DirectionControls),
	 * trim, collapse runs of white space, drop empty ones.
	 *
	 * @param array $labels Language code to text
	 * @return array<string,string>
	 * @throws CurationException
	 */
	public static function cleanLabels( array $labels ): array {
		$clean = [];
		foreach ( $labels as $lang => $text ) {
			$lang = (string)$lang;
			if ( !preg_match( ClustersDocument::LANGUAGE_CODE, $lang ) ) {
				throw new CurationException( 'benangmerah-error-label-lang', [ $lang ] );
			}
			$text = trim( (string)preg_replace( '/\s+/u', ' ', DirectionControls::strip( (string)$text ) ) );
			if ( $text === '' ) {
				continue;
			}
			if ( mb_strlen( $text ) > self::MAX_LABEL_LENGTH ) {
				throw new CurationException( 'benangmerah-error-label-long', [ self::MAX_LABEL_LENGTH ] );
			}
			$clean[$lang] = $text;
		}
		return $clean;
	}

	/**
	 * @param stdClass $copy
	 * @param stdClass $group
	 * @param array $labels
	 * @return CurationChange
	 */
	private static function rename( stdClass $copy, stdClass $group, array $labels ): CurationChange {
		$labels = self::cleanLabels( $labels );
		if ( !$labels ) {
			throw new CurationException( 'benangmerah-error-label-empty' );
		}
		if ( ClustersDocument::getLabels( $group ) === $labels && ClustersDocument::isCuratorLabel( $group ) ) {
			return self::unchanged( $copy );
		}
		if ( !isset( $group->label ) || !$group->label instanceof stdClass ) {
			$group->label = new stdClass();
		}
		$group->label->text = (object)$labels;
		$group->label->source = 'curator';
		return new CurationChange( $copy, true, 'benangmerah-editsummary-rename',
			[ (string)$group->id, new TextList( TextList::SEMICOLON, array_values( $labels ) ) ] );
	}

	/**
	 * @param stdClass $copy
	 * @param stdClass $group
	 * @param string $note
	 * @return CurationChange
	 */
	private static function note( stdClass $copy, stdClass $group, string $note ): CurationChange {
		$note = trim( str_replace( [ "\r\n", "\r" ], "\n", DirectionControls::strip( $note ) ) );
		if ( mb_strlen( $note ) > self::MAX_NOTE_LENGTH ) {
			throw new CurationException( 'benangmerah-error-note-long', [ self::MAX_NOTE_LENGTH ] );
		}
		$old = ClustersDocument::getNote( $group );
		if ( $note === $old ) {
			return self::unchanged( $copy );
		}
		if ( $note === '' ) {
			unset( $group->curation->note );
			$key = 'benangmerah-editsummary-note-remove';
		} else {
			$group->curation->note = $note;
			$key = $old === '' ? 'benangmerah-editsummary-note-add' : 'benangmerah-editsummary-note-change';
		}
		return new CurationChange( $copy, true, $key, [ (string)$group->id ] );
	}

	/**
	 * @param stdClass $copy
	 * @param ClustersDocument $doc
	 * @param stdClass $group
	 * @param string $into
	 * @return CurationChange
	 */
	private static function merge(
		stdClass $copy, ClustersDocument $doc, stdClass $group, string $into
	): CurationChange {
		$groupId = (string)$group->id;
		if ( $into === '' ) {
			// The merge menu's first choice is empty, so that nothing is merged by accident.
			throw new CurationException( 'benangmerah-error-merge-choose', [ $groupId ] );
		}
		$target = $doc->getGroup( $into );
		if ( !$target ) {
			throw new CurationException( 'benangmerah-error-nogroup', [ $into ] );
		}
		if ( $into === $groupId ) {
			throw new CurationException( 'benangmerah-error-merge-self', [ $groupId ] );
		}
		self::assertNotMerged( $group );
		$targetStatus = ClustersDocument::getStatus( $target );
		if ( $targetStatus === 'merged' ) {
			throw new CurationException(
				'benangmerah-error-merge-target-merged', [ $into, (string)( $target->curation->merged_into ?? '' ) ]
			);
		}
		if ( $targetStatus === 'rejected' ) {
			throw new CurationException( 'benangmerah-error-merge-target-rejected', [ $into ] );
		}
		// Groups merged into this one earlier move along, so there are never chains of merges.
		$moved = [];
		foreach ( $doc->getMergedInto( $groupId ) as $child ) {
			$child->curation->merged_into = $into;
			$moved[] = (string)$child->id;
		}
		$group->curation->status = 'merged';
		$group->curation->merged_into = $into;
		if ( $moved ) {
			return new CurationChange( $copy, true, 'benangmerah-editsummary-merge-with',
				[ $groupId, $into, count( $moved ), new TextList( TextList::COMMA, $moved ) ] );
		}
		return new CurationChange( $copy, true, 'benangmerah-editsummary-merge', [ $groupId, $into ] );
	}

	/**
	 * Give a group the decisions of an entry on the list, in place of its own,
	 * as if each was made on it: its label, note, status and priority, those
	 * the entry gives. The entry leaves the list.
	 *
	 * @param stdClass $copy
	 * @param ClustersDocument $doc
	 * @param stdClass $entry
	 * @param string $into The group that takes them
	 * @return CurationChange
	 */
	private static function give(
		stdClass $copy, ClustersDocument $doc, stdClass $entry, string $into
	): CurationChange {
		if ( $into === '' ) {
			// The menu's first choice is empty, so that nothing is given by accident.
			throw new CurationException( 'benangmerah-error-give-into', [ (string)$entry->group ] );
		}
		$group = $doc->getGroup( $into );
		if ( !$group ) {
			throw new CurationException( 'benangmerah-error-nogroup', [ $into ] );
		}
		if ( !isset( $group->curation ) || !$group->curation instanceof stdClass ) {
			$group->curation = (object)[ 'status' => 'auto' ];
		}
		self::assertNotMerged( $group );
		if ( ( $entry->priority ?? false ) === true && ClustersDocument::getStatus( $group ) === 'rejected' ) {
			throw new CurationException( 'benangmerah-error-priority-rejected', [ $into ] );
		}
		$label = $entry->label ?? null;
		$labels = self::cleanLabels(
			$label instanceof stdClass ? array_filter( get_object_vars( $label ), 'is_string' ) : []
		);
		if ( $labels ) {
			if ( !isset( $group->label ) || !$group->label instanceof stdClass ) {
				$group->label = new stdClass();
			}
			$group->label->text = (object)$labels;
			$group->label->source = 'curator';
		}
		$note = is_string( $entry->note ?? null )
			? trim( str_replace( [ "\r\n", "\r" ], "\n", DirectionControls::strip( $entry->note ) ) )
			: '';
		if ( $note !== '' ) {
			if ( mb_strlen( $note ) > self::MAX_NOTE_LENGTH ) {
				throw new CurationException( 'benangmerah-error-note-long', [ self::MAX_NOTE_LENGTH ] );
			}
			$group->curation->note = $note;
		}
		$status = $entry->status ?? null;
		if ( $status === 'confirmed' || $status === 'rejected' ) {
			$group->curation->status = $status;
		}
		if ( ( $entry->priority ?? false ) === true ) {
			$group->curation->priority = true;
		}
		return self::unlist( $copy, $entry, 'benangmerah-editsummary-give', [ (string)$entry->group, $into ] );
	}

	/**
	 * Take an entry off the list of decisions an import could not carry over.
	 *
	 * @param stdClass $copy
	 * @param stdClass $entry
	 * @param string $key Edit summary
	 * @param array $params Its parameters
	 * @return CurationChange
	 */
	private static function unlist( stdClass $copy, stdClass $entry, string $key, array $params ): CurationChange {
		$copy->curation->uncarried = array_values( array_filter(
			$copy->curation->uncarried, static fn ( $other ) => $other !== $entry
		) );
		if ( !$copy->curation->uncarried ) {
			unset( $copy->curation->uncarried );
			if ( !get_object_vars( $copy->curation ) ) {
				unset( $copy->curation );
			}
		}
		return new CurationChange( $copy, true, $key, $params );
	}

	/**
	 * Turn down proposals suggested for a group: they stay where they are, and
	 * the group records them, so that an import does not suggest them for it again.
	 *
	 * @param stdClass $copy
	 * @param ClustersDocument $doc
	 * @param stdClass $group
	 * @param mixed $proposals Response ids
	 * @return CurationChange
	 */
	private static function decline(
		stdClass $copy, ClustersDocument $doc, stdClass $group, $proposals
	): CurationChange {
		$groupId = (string)$group->id;
		$ids = self::chosenIds( $proposals );
		if ( !$ids ) {
			throw new CurationException( 'benangmerah-error-suggested-choose' );
		}
		if ( count( $ids ) > self::MAX_PROPOSALS ) {
			throw new CurationException( 'benangmerah-error-decline-many', [ self::MAX_PROPOSALS ] );
		}
		$open = array_flip( $doc->getOpenSuggestions( $group ) );
		foreach ( $ids as $responseId ) {
			if ( !isset( $open[$responseId] ) ) {
				throw new CurationException( 'benangmerah-error-notsuggested', [ $responseId, $groupId ] );
			}
		}
		$suggested = array_values( array_diff( ClustersDocument::getSuggested( $group ), $ids ) );
		if ( $suggested ) {
			$group->curation->suggested = $suggested;
		} else {
			unset( $group->curation->suggested );
		}
		$group->curation->declined = array_values( array_unique(
			array_merge( ClustersDocument::getDeclined( $group ), $ids )
		) );
		return new CurationChange( $copy, true, 'benangmerah-editsummary-decline', [ count( $ids ), $groupId ] );
	}

	/**
	 * Take back turning down proposals for a group: the group, or the group
	 * merged into it that holds them, no longer records them, so that an import
	 * may suggest them for it again. They stay where they are.
	 *
	 * @param stdClass $copy
	 * @param ClustersDocument $doc
	 * @param stdClass $group A group that is not merged into another
	 * @param mixed $proposals Response ids
	 * @return CurationChange
	 */
	private static function undecline(
		stdClass $copy, ClustersDocument $doc, stdClass $group, $proposals
	): CurationChange {
		$groupId = (string)$group->id;
		$ids = self::chosenIds( $proposals );
		if ( !$ids ) {
			throw new CurationException( 'benangmerah-error-declined-choose' );
		}
		if ( count( $ids ) > self::MAX_PROPOSALS ) {
			throw new CurationException( 'benangmerah-error-undecline-many', [ self::MAX_PROPOSALS ] );
		}
		$open = array_flip( $doc->getOpenDeclined( $group ) );
		$holders = $doc->getCombinedDeclined( $group );
		$taken = [];
		foreach ( $ids as $responseId ) {
			if ( !isset( $open[$responseId] ) ) {
				throw new CurationException( 'benangmerah-error-notdeclined', [ $responseId, $groupId ] );
			}
			$taken[$holders[$responseId]][] = $responseId;
		}
		foreach ( $taken as $holderId => $responseIds ) {
			$holder = $doc->getGroup( (string)$holderId );
			'@phan-var stdClass $holder';
			$declined = array_values( array_diff( ClustersDocument::getDeclined( $holder ), $responseIds ) );
			if ( $declined ) {
				$holder->curation->declined = $declined;
			} else {
				unset( $holder->curation->declined );
			}
		}
		return new CurationChange( $copy, true, 'benangmerah-editsummary-undecline', [ count( $ids ), $groupId ] );
	}

	/**
	 * @param mixed $proposals Response ids, as a curator sent them
	 * @return string[] Each of them once, without empty ones
	 */
	public static function chosenIds( $proposals ): array {
		return array_values( array_unique( array_filter(
			is_array( $proposals ) ? $proposals : [],
			static fn ( $id ) => is_string( $id ) && $id !== ''
		) ) );
	}

	/**
	 * @param stdClass $group
	 * @throws CurationException
	 */
	private static function assertNotMerged( stdClass $group ): void {
		if ( ClustersDocument::getStatus( $group ) === 'merged' ) {
			throw new CurationException(
				'benangmerah-error-merged', [ (string)$group->id, (string)( $group->curation->merged_into ?? '' ) ]
			);
		}
	}

	/**
	 * @param stdClass $data
	 * @return CurationChange
	 */
	private static function unchanged( stdClass $data ): CurationChange {
		return new CurationChange( $data, false, 'benangmerah-nochange', [] );
	}
}
