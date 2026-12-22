<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Clusters;

use stdClass;

/**
 * Carry the work of curators over from the result on the wiki to the engine's
 * new result, proposal by proposal, by the rules mediawiki/README.md gives
 * under "When the engine runs again":
 *
 * - a group that curators confirmed, rejected or merged, that another group is
 *   merged into, or that a curator moved a proposal into keeps its id, its
 *   proposals and its decisions;
 * - a proposal a curator moved stays where they put it;
 * - other proposals that the engine now puts with proposals of a kept group
 *   stay where the engine puts them, and the group lists them as suggested,
 *   unless it is rejected, or curators turned them down for it or for a group
 *   merged into it;
 * - every other proposal goes where the engine puts it;
 * - the label, note and priority of a group that is not kept follow the group
 *   of the new result that holds more than half of its proposals, which takes
 *   its id, or else go on a list for curators; what curators turned down for
 *   the group follows it too;
 * - proposals the result on the wiki did not place are marked as new;
 * - proposals the new result does not place leave every group, and take the
 *   words that the engine took from a kept group along.
 *
 * Without MediaWiki dependencies, so that unit tests cover each rule.
 */
final class Carry {

	private ClustersDocument $was;

	/** The new result, which becomes the carried one */
	private stdClass $data;

	private ClustersDocument $now;

	/** @var array<string,string> The language of each proposal either result gives one for */
	private array $langs;

	/** @var array<string,string> Where the new result places each proposal: a group id, or UNIQUE */
	private array $placed = [];

	/** @var array<string,stdClass> An excerpt that quotes each proposal, from the new result or else the old one */
	private array $excerpts = [];

	/** @var array<string,stdClass> The kept groups, by id, in the order of the result on the wiki */
	private array $kept = [];

	/** @var array<string,string> Where each kept proposal stays: a kept group's id, or UNIQUE */
	private array $stays = [];

	/** @var array<string,string> Where curators moved proposals, for those that stay there */
	private array $moved = [];

	/** @var stdClass[] Decisions for the list, from this import */
	private array $listed = [];

	/** @var string[] The groups whose decisions a group of the new result took over, with their ids */
	private array $carried = [];

	/** @var string[] Kept groups removed, as they kept fewer than two proposals */
	private array $removed = [];

	/** @var array<string,true> Kept groups that lost a proposal the new result does not place */
	private array $lost = [];

	/**
	 * @param stdClass $was The result on the wiki
	 * @param stdClass $new The engine's new result
	 */
	private function __construct( stdClass $was, stdClass $new ) {
		$this->was = new ClustersDocument( $was );
		$this->data = self::copy( $new );
		$this->now = new ClustersDocument( $this->data );
		foreach ( $this->now->getGroups() as $group ) {
			foreach ( $group->members as $member ) {
				$this->placed[(string)$member] = (string)$group->id;
			}
		}
		foreach ( $this->now->getUnique() as $excerpt ) {
			$this->placed[(string)$excerpt->response_id] = ClustersDocument::UNIQUE;
		}
		foreach ( [ $this->now, $this->was ] as $doc ) {
			$excerpts = $doc->getUnique();
			foreach ( $doc->getGroups() as $group ) {
				array_push( $excerpts, ...$group->representatives );
			}
			foreach ( $excerpts as $excerpt ) {
				$this->excerpts[(string)$excerpt->response_id] ??= self::copy( $excerpt );
			}
		}
		// The new result knows best, as the proposals may have changed.
		$this->langs = $this->now->getLanguages() + $this->was->getLanguages();
	}

	/**
	 * @param stdClass $was The result on the wiki, which curators worked on
	 * @param stdClass $new The engine's new result, checked, without words
	 * @return Carried
	 */
	public static function carry( stdClass $was, stdClass $new ): Carried {
		$carry = new self( $was, $new );
		$carry->keep();
		$carry->dropSmallGroups();
		$carry->letGo();
		$carry->renewWords();
		[ $groups, $suggested ] = $carry->engineGroups();
		$carry->assemble( $groups, $suggested );
		return $carry->report( $suggested );
	}

	/**
	 * Find the kept groups and the proposals that stay with them, or among the
	 * unique voices where a curator moved them.
	 */
	private function keep(): void {
		$moved = $this->was->getMoved();
		$movedInto = array_flip( array_values( $moved ) );
		foreach ( $this->was->getGroups() as $group ) {
			$id = (string)$group->id;
			if ( ClustersDocument::getStatus( $group ) !== 'auto'
				|| $this->was->getMergedInto( $id )
				|| isset( $movedInto[$id] )
			) {
				$this->kept[$id] = self::copy( $group );
			}
		}
		foreach ( $this->kept as $id => $group ) {
			$members = array_values( array_filter(
				$group->members, fn ( string $member ) => isset( $this->placed[$member] )
			) );
			if ( $members !== $group->members ) {
				$this->setMembers( $group, $members );
				$this->lost[$id] = true;
			} elseif ( !array_diff_key( array_flip( $members ), $this->langs ) ) {
				$this->setLanguages( $group );
			}
			foreach ( $members as $member ) {
				$this->stays[$member] = $id;
			}
		}
		foreach ( $moved as $responseId => $place ) {
			$responseId = (string)$responseId;
			if ( !isset( $this->placed[$responseId] ) ) {
				continue;
			}
			if ( $place === ClustersDocument::UNIQUE ) {
				$this->stays[$responseId] = ClustersDocument::UNIQUE;
			}
			if ( ( $this->stays[$responseId] ?? null ) === $place ) {
				$this->moved[$responseId] = $place;
			}
		}
	}

	/**
	 * Remove each kept group left with fewer than two proposals. The one it
	 * may have left joins the group it was merged into, and stays there as a
	 * moved proposal does, or else goes where the engine puts it; groups
	 * merged into it are merged no longer; and its decisions go on the list.
	 * What curators turned down for it stays turned down for the group it was
	 * merged into.
	 */
	private function dropSmallGroups(): void {
		// A group merged into another goes first, so that the proposal it may
		// leave behind has joined that other group before its turn comes.
		$order = $this->kept;
		uasort( $order, static fn ( stdClass $a, stdClass $b ) =>
			( ClustersDocument::getStatus( $a ) === 'merged' ? 0 : 1 )
			<=> ( ClustersDocument::getStatus( $b ) === 'merged' ? 0 : 1 )
		);
		foreach ( $order as $id => $group ) {
			if ( count( $group->members ) >= 2 ) {
				continue;
			}
			$id = (string)$id;
			$target = ClustersDocument::getStatus( $group ) === 'merged'
				? (string)( $group->curation->merged_into ?? '' )
				: '';
			$last = $group->members[0] ?? null;
			if ( $last !== null ) {
				unset( $this->stays[$last], $this->moved[$last] );
				if ( isset( $this->kept[$target] ) ) {
					$this->setMembers( $this->kept[$target], [ ...$this->kept[$target]->members, $last ] );
					$this->stays[$last] = $target;
					// The curators' merge put it there, so the next import keeps it there too.
					$this->moved[$last] = $target;
				}
			}
			if ( isset( $this->kept[$target] ) ) {
				$this->setDeclined( $this->kept[$target], [ $this->kept[$target], $group ] );
			}
			foreach ( $this->kept as $other ) {
				if ( ClustersDocument::getStatus( $other ) === 'merged'
					&& ( $other->curation->merged_into ?? null ) === $id
				) {
					$other->curation->status = 'auto';
					unset( $other->curation->merged_into );
				}
			}
			if ( self::hasDecisions( $group )
				|| in_array( ClustersDocument::getStatus( $group ), [ 'confirmed', 'rejected' ], true )
			) {
				$this->listGroup( $group, $group->members );
			}
			$this->removed[] = $id;
			unset( $this->kept[$id] );
		}
	}

	/**
	 * Let go of each kept group that has no reason left to be kept: one that
	 * was merged into a removed group, one whose groups merged into it were
	 * all removed, or one that a curator moved only proposals into that are
	 * gone. Its proposals go where the engine puts them, and its decisions
	 * follow them as those of any group that is not kept. So the next import
	 * keeps the same groups, and importing the same result again changes
	 * nothing.
	 */
	private function letGo(): void {
		$movedInto = array_flip( array_values( $this->moved ) );
		do {
			$changed = false;
			$targets = [];
			foreach ( $this->kept as $group ) {
				if ( ClustersDocument::getStatus( $group ) === 'merged' ) {
					$targets[(string)( $group->curation->merged_into ?? '' )] = true;
				}
			}
			foreach ( $this->kept as $id => $group ) {
				$id = (string)$id;
				if ( ClustersDocument::getStatus( $group ) !== 'auto'
					|| isset( $targets[$id] )
					|| isset( $movedInto[$id] )
				) {
					continue;
				}
				foreach ( $group->members as $member ) {
					if ( ( $this->stays[$member] ?? null ) === $id ) {
						unset( $this->stays[$member] );
					}
				}
				unset( $this->kept[$id] );
				$changed = true;
			}
		} while ( $changed );
	}

	/**
	 * Once a proposal has left a kept group, the words the engine took from the
	 * group may be that proposal's: its keywords and, unless a curator named it,
	 * its label. The group takes those of the group of the new result with the
	 * same proposals, which the engine drew without the one that left. Where
	 * there is no such group, it has none until a curator names it.
	 */
	private function renewWords(): void {
		foreach ( array_intersect_key( $this->kept, $this->lost ) as $group ) {
			$same = $this->now->getGroup( $this->placed[$group->members[0]] );
			if ( $same && ( count( $same->members ) !== count( $group->members )
				|| array_diff( $group->members, $same->members )
			) ) {
				$same = null;
			}
			$group->keywords = $same ? self::copy( $same->keywords ) : [];
			if ( isset( $same->keyword_langs ) ) {
				$group->keyword_langs = self::copy( $same->keyword_langs );
			} else {
				unset( $group->keyword_langs );
			}
			if ( !ClustersDocument::isCuratorLabel( $group ) ) {
				$group->label = $same ? self::copy( $same->label )
					: (object)[ 'text' => new stdClass(), 'source' => 'auto' ];
			}
		}
	}

	/**
	 * The groups of the new result, without the kept proposals, and the
	 * proposals each kept group gets as suggestions.
	 *
	 * @return array{0:array<string,stdClass>,1:array<string,array<string,true>>}
	 *  The groups that remain by the engine's id, and the suggestions by kept group
	 */
	private function engineGroups(): array {
		$groups = [];
		$suggested = [];
		$alone = [];
		// What curators turned down for a kept group, or for a group merged into it.
		$declined = [];
		foreach ( $this->kept as $id => $group ) {
			foreach ( ClustersDocument::getDeclined( $group ) as $member ) {
				$declined[$this->topOf( (string)$id )][$member] = true;
			}
		}
		foreach ( $this->now->getGroups() as $group ) {
			$free = [];
			$with = [];
			foreach ( $group->members as $member ) {
				$place = $this->stays[$member] ?? null;
				if ( $place === null ) {
					$free[] = $member;
				} elseif ( $place !== ClustersDocument::UNIQUE ) {
					$top = $this->topOf( $place );
					if ( ClustersDocument::getStatus( $this->kept[$top] ) !== 'rejected' ) {
						$with[$top] = true;
					}
				}
			}
			foreach ( array_keys( $with ) as $top ) {
				foreach ( $free as $member ) {
					if ( !isset( $declined[$top][$member] ) ) {
						$suggested[$top][$member] = true;
					}
				}
			}
			if ( count( $free ) >= 2 ) {
				if ( count( $free ) < count( $group->members ) ) {
					$this->setMembers( $group, $free );
				}
				$groups[(string)$group->id] = $group;
			} elseif ( $free ) {
				$alone[] = $free[0];
			}
		}
		// The unique voices: the engine's, less the proposals kept in a group,
		// then those left alone in a group of the new result, then those a
		// curator moved out of the groups that the engine put in one.
		$unique = [];
		foreach ( $this->now->getUnique() as $excerpt ) {
			$place = $this->stays[(string)$excerpt->response_id] ?? ClustersDocument::UNIQUE;
			if ( $place === ClustersDocument::UNIQUE ) {
				$unique[(string)$excerpt->response_id] = $excerpt;
			}
		}
		foreach ( $alone as $responseId ) {
			$unique[$responseId] = $this->excerpt( $responseId, false );
		}
		foreach ( $this->stays as $responseId => $place ) {
			if ( $place === ClustersDocument::UNIQUE && !isset( $unique[$responseId] ) ) {
				$unique[(string)$responseId] = $this->excerpt( (string)$responseId, false );
			}
		}
		$this->data->unique = array_values( $unique );
		return [ $groups, $suggested ];
	}

	/**
	 * Give the groups of the new result their ids and the decisions that
	 * follow them, and put the result together.
	 *
	 * @param array<string,stdClass> $groups The groups of the new result that remain, by the engine's id
	 * @param array<string,array<string,true>> $suggested
	 */
	private function assemble( array $groups, array $suggested ): void {
		$where = [];
		foreach ( $groups as $engineId => $group ) {
			foreach ( $group->members as $member ) {
				$where[$member] = (string)$engineId;
			}
		}
		// The group of the new result that holds more than half of the proposals of each old group that is not kept.
		$heirs = [];
		$position = [];
		foreach ( $this->was->getGroups() as $index => $group ) {
			$id = (string)$group->id;
			$position[$id] = $index;
			if ( isset( $this->kept[$id] ) || in_array( $id, $this->removed, true ) ) {
				continue;
			}
			$members = array_values( array_filter(
				$group->members, fn ( string $member ) => isset( $this->placed[$member] )
			) );
			$counts = array_count_values( array_values( array_filter( array_map(
				static fn ( string $member ) => $where[$member] ?? null, $members
			) ) ) );
			$heir = null;
			foreach ( $counts as $engineId => $count ) {
				if ( $count * 2 > count( $members ) ) {
					$heir = (string)$engineId;
				}
			}
			if ( $heir !== null ) {
				$heirs[$heir][] = $group;
			} elseif ( self::hasDecisions( $group ) ) {
				$this->listGroup( $group, $members );
			}
		}
		$ids = [];
		foreach ( $groups as $engineId => $group ) {
			$olds = $heirs[$engineId] ?? [];
			$decided = array_values( array_filter( $olds, [ self::class, 'hasDecisions' ] ) );
			if ( count( $decided ) === 1 ) {
				$from = $decided[0];
				$this->takeDecisions( $group, $from );
				$this->carried[] = (string)$from->id;
			} else {
				// Decisions of two groups are not guessed between; the id of a group without any is free to take.
				foreach ( $decided as $old ) {
					$this->listGroup( $old, array_values( array_filter(
						$old->members, fn ( string $member ) => isset( $this->placed[$member] )
					) ) );
				}
				$undecided = array_values( array_filter(
					$olds, static fn ( stdClass $old ) => !self::hasDecisions( $old )
				) );
				$from = $undecided[0] ?? null;
			}
			$this->setDeclined( $group, $olds );
			$ids[(string)$engineId] = $from ? (string)$from->id : null;
		}
		$next = $this->highestId() + 1;
		$order = [];
		$count = count( $position );
		foreach ( $groups as $engineId => $group ) {
			$id = $ids[(string)$engineId] ?? null;
			if ( $id === null ) {
				$id = 'g' . $next++;
				$ids[(string)$engineId] = $id;
			}
			$group->id = $id;
			$order[] = [ $position[$id] ?? $count + count( $order ), $group ];
		}
		foreach ( $this->kept as $id => $group ) {
			unset( $group->curation->suggested );
			$offered = array_keys( $suggested[$id] ?? [] );
			if ( $offered ) {
				$group->curation->suggested = array_map( 'strval', $offered );
			}
			$this->setDeclined( $group, [ $group ] );
			$order[] = [ $position[$id], $group ];
		}
		usort( $order, static fn ( array $a, array $b ) => $a[0] <=> $b[0] );
		$this->data->groups = array_column( $order, 1 );
		foreach ( $this->data->unique as $excerpt ) {
			$closest = $excerpt->closest_group->id ?? null;
			if ( $closest === null ) {
				continue;
			}
			if ( isset( $ids[$closest] ) ) {
				$excerpt->closest_group->id = $ids[$closest];
			} else {
				unset( $excerpt->closest_group );
			}
		}
		$grouped = 0;
		foreach ( $this->data->groups as $group ) {
			$grouped += count( $group->members );
		}
		$this->data->summary->responses_grouped = $grouped;
		$this->data->summary->responses_unique = count( $this->data->unique );
		$this->setCuration();
	}

	/**
	 * The curation of the result as a whole: the record of moves, the
	 * proposals new since the last import, and the list of decisions.
	 */
	private function setCuration(): void {
		$curation = new stdClass();
		if ( $this->moved ) {
			$curation->moved = (object)$this->moved;
		}
		$new = [];
		foreach ( $this->data->groups as $group ) {
			foreach ( $group->members as $member ) {
				if ( $this->was->getPlace( $member ) === null ) {
					$new[] = $member;
				}
			}
		}
		foreach ( $this->data->unique as $excerpt ) {
			if ( $this->was->getPlace( (string)$excerpt->response_id ) === null ) {
				$new[] = (string)$excerpt->response_id;
			}
		}
		if ( $new ) {
			$curation->new = $new;
		}
		$list = [];
		foreach ( $this->was->getUncarried() as $entry ) {
			$entry = self::copy( $entry );
			$entry->proposals = array_values( array_filter(
				$entry->proposals ?? [], fn ( $member ) => isset( $this->placed[$member] )
			) );
			$list[] = $entry;
		}
		array_push( $list, ...$this->listed );
		if ( $list ) {
			$curation->uncarried = $list;
		}
		unset( $this->data->curation );
		if ( get_object_vars( $curation ) ) {
			$this->data->curation = $curation;
		}
	}

	/**
	 * @param array<string,array<string,true>> $suggested
	 * @return Carried
	 */
	private function report( array $suggested ): Carried {
		$withdrawn = 0;
		foreach ( $this->was->getGroups() as $group ) {
			foreach ( $group->members as $member ) {
				$withdrawn += isset( $this->placed[$member] ) ? 0 : 1;
			}
		}
		foreach ( $this->was->getUnique() as $excerpt ) {
			$withdrawn += isset( $this->placed[(string)$excerpt->response_id] ) ? 0 : 1;
		}
		$suggestions = 0;
		foreach ( $this->kept as $id => $group ) {
			$suggestions += count( $suggested[$id] ?? [] );
		}
		return new Carried(
			$this->data,
			array_map( 'strval', array_keys( $this->kept ) ),
			count( $this->moved ),
			$this->carried,
			array_map( static fn ( stdClass $entry ) => (string)$entry->group, $this->listed ),
			$this->removed,
			$suggestions,
			count( $this->data->curation->new ?? [] ),
			$withdrawn
		);
	}

	/**
	 * Put the decisions of a group on the list for curators.
	 *
	 * @param stdClass $group
	 * @param string[] $members Its proposals that the new result places
	 */
	private function listGroup( stdClass $group, array $members ): void {
		$entry = (object)[ 'group' => (string)$group->id ];
		$status = ClustersDocument::getStatus( $group );
		if ( $status === 'confirmed' || $status === 'rejected' ) {
			$entry->status = $status;
		}
		if ( ClustersDocument::isCuratorLabel( $group ) && ClustersDocument::getLabels( $group ) ) {
			$entry->label = self::copy( $group->label->text );
		}
		$note = ClustersDocument::getNote( $group );
		if ( $note !== '' ) {
			$entry->note = $note;
		}
		if ( ( $group->curation->priority ?? false ) === true ) {
			$entry->priority = true;
		}
		$entry->proposals = array_values( array_map( 'strval', $members ) );
		$this->listed[] = $entry;
	}

	/**
	 * @param stdClass $group A group of the new result
	 * @param stdClass $from The old group whose decisions it takes
	 */
	private function takeDecisions( stdClass $group, stdClass $from ): void {
		if ( ClustersDocument::isCuratorLabel( $from ) ) {
			$group->label = self::copy( $from->label );
		}
		$note = ClustersDocument::getNote( $from );
		if ( $note !== '' ) {
			$group->curation->note = $note;
		}
		if ( ( $from->curation->priority ?? false ) === true ) {
			$group->curation->priority = true;
		}
	}

	/**
	 * Keep the record of what curators turned down for a group, and for others
	 * whose place it takes: the proposals that the result places elsewhere.
	 *
	 * @param stdClass $group
	 * @param stdClass[] $from The groups they were turned down for
	 */
	private function setDeclined( stdClass $group, array $from ): void {
		$own = array_flip( $group->members );
		$declined = array_values( array_unique( array_filter(
			array_merge( ...array_map( [ ClustersDocument::class, 'getDeclined' ], $from ) ),
			fn ( string $member ) => isset( $this->placed[$member] ) && !isset( $own[$member] )
		) ) );
		unset( $group->curation->declined );
		if ( $declined ) {
			$group->curation->declined = $declined;
		}
	}

	/**
	 * Give a group other proposals, with what depends on them: its size and
	 * languages, its member details and its quoted proposals. The marks that
	 * describe the group as the engine drew it go.
	 *
	 * @param stdClass $group
	 * @param string[] $members
	 */
	private function setMembers( stdClass $group, array $members ): void {
		$group->members = array_values( $members );
		$group->size = count( $members );
		$in = array_flip( $members );
		if ( isset( $group->member_details ) && $group->member_details instanceof stdClass ) {
			foreach ( array_keys( get_object_vars( $group->member_details ) ) as $responseId ) {
				if ( !isset( $in[$responseId] ) ) {
					unset( $group->member_details->$responseId );
				}
			}
			foreach ( $members as $member ) {
				if ( !isset( $group->member_details->$member ) && isset( $this->langs[$member] ) ) {
					$group->member_details->$member = (object)[ 'lang' => $this->langs[$member] ];
				}
			}
		}
		$quoted = array_values( array_filter(
			$group->representatives, static fn ( stdClass $excerpt ) => isset( $in[$excerpt->response_id] )
		) );
		// A group left without proposals is removed later; it quotes none until then.
		$group->representatives = $quoted ?: ( $members ? [ $this->representative( $members ) ] : [] );
		unset( $group->cohesion, $group->borderline );
		$this->setLanguages( $group );
	}

	/**
	 * Give a group's proposals the languages of the new result: an author can
	 * correct the language of a proposal, also of one that stays in its group.
	 *
	 * @param stdClass $group
	 */
	private function setLanguages( stdClass $group ): void {
		$counts = [];
		foreach ( $group->members as $member ) {
			$lang = $this->langs[$member] ?? null;
			if ( $lang === null ) {
				continue;
			}
			$counts[$lang] = ( $counts[$lang] ?? 0 ) + 1;
			if ( isset( $group->member_details->$member ) ) {
				$group->member_details->$member->lang = $lang;
			}
		}
		foreach ( $group->representatives as $excerpt ) {
			$excerpt->lang = $this->langs[$excerpt->response_id] ?? $excerpt->lang;
		}
		if ( $counts != (array)$group->languages ) {
			// Largest first, as the engine writes them; ties keep their order.
			$order = array_flip( array_keys( $counts ) );
			uksort( $counts, static fn ( $a, $b ) => [ $counts[$b], $order[$a] ] <=> [ $counts[$a], $order[$b] ] );
			$group->languages = (object)$counts;
		}
	}

	/**
	 * An excerpt that quotes a proposal: the new result's own, when it has one.
	 *
	 * @param string $responseId
	 * @param bool $quoted Whether it is for a group's quoted proposals, which name no closest group
	 * @return stdClass
	 */
	private function excerpt( string $responseId, bool $quoted ): stdClass {
		$excerpt = self::copy( $this->excerpts[$responseId] ?? (object)[ 'response_id' => $responseId ] );
		$excerpt->lang = $this->langs[$responseId] ?? 'und';
		// Only the new result's unique voices name the closest group, and by the engine's ids.
		if ( $quoted || ( $this->placed[$responseId] ?? null ) !== ClustersDocument::UNIQUE ) {
			unset( $excerpt->closest_group );
		}
		return $excerpt;
	}

	/**
	 * @param string[] $members
	 * @return stdClass An excerpt for a group that has none left
	 */
	private function representative( array $members ): stdClass {
		$chosen = $this->now->pickRepresentative( $members, $this->langs );
		return $chosen ?? $this->excerpt( $members[0], true );
	}

	/**
	 * @param string $id A kept group
	 * @return string The kept group it shows in: itself, or the group it is merged into
	 */
	private function topOf( string $id ): string {
		$group = $this->kept[$id];
		$target = (string)( $group->curation->merged_into ?? '' );
		return ClustersDocument::getStatus( $group ) === 'merged' && isset( $this->kept[$target] ) ? $target : $id;
	}

	/**
	 * @return int The highest number in a group id that the result on the wiki has used, its list included
	 */
	private function highestId(): int {
		$ids = [];
		foreach ( $this->was->getGroups() as $group ) {
			$ids[] = (string)$group->id;
		}
		foreach ( $this->was->getUncarried() as $entry ) {
			$ids[] = (string)( $entry->group ?? '' );
		}
		$highest = 0;
		foreach ( $ids as $id ) {
			if ( preg_match( '/^g(\d+)$/D', $id, $m ) ) {
				$highest = max( $highest, (int)$m[1] );
			}
		}
		return $highest;
	}

	/**
	 * @param stdClass $group
	 * @return bool Whether curators named it, wrote a note on it or marked it as priority
	 */
	public static function hasDecisions( stdClass $group ): bool {
		return ( ClustersDocument::isCuratorLabel( $group ) && ClustersDocument::getLabels( $group ) )
			|| ClustersDocument::getNote( $group ) !== ''
			|| ( $group->curation->priority ?? false ) === true;
	}

	/**
	 * @param mixed $value
	 * @return mixed A deep copy
	 */
	private static function copy( $value ) {
		return json_decode( json_encode( $value, JSON_THROW_ON_ERROR ), false, 512, JSON_THROW_ON_ERROR );
	}
}
