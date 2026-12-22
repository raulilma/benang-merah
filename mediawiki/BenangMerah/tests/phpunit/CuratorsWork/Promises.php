<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\CuratorsWork;

use MediaWiki\Extension\BenangMerah\Clusters\Carried;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersValidator;
use stdClass;

/**
 * What mediawiki/README.md promises curators, under "Review the groups" and
 * "When the engine runs again", as things that must hold after every import
 * and every action of a curator, whatever came before. Each is worked out from
 * the README, in sets of proposals, and not from the code it checks.
 */
final class Promises {

	public const ONE_PLACE = 'Every proposal of the new result is in exactly one place, none lost and none twice.';
	public const VALID = 'Every result passes the checks the extension makes before it saves one.';
	public const COUNTS = 'Sizes and counts per language match the proposals.';
	public const REPLACED = 'An import replaces a page as it is only where no curator worked on it.';
	public const KEPT = 'A kept group keeps its id, its proposals and every decision about it.';
	public const MOVED = 'A proposal a curator moved stays where they put it.';
	public const MERGED = 'Merged groups stay merged, and undoing a merge gives back the group that was merged.';
	public const SUGGESTED = 'What the engine now puts with a kept group comes only as a suggestion.';
	public const TURNED_DOWN = 'A suggestion that was turned down does not return.';
	public const DECISIONS = 'A label, note or priority follows a group or goes on the list, and never disappears.';
	public const ENGINE = 'Every other proposal goes where the engine puts it.';
	public const IDS = 'A group with more than half of an old group takes its id; every other group gets a new one.';
	public const NEW = 'The proposals marked as new are those the result did not place before.';
	public const WITHDRAWN = 'A withdrawn proposal is gone from everything, with the words the engine took from it.';
	public const AGAIN = 'Importing the same result again changes only the marks of new proposals.';
	public const SUMMARY = 'What the edit summary of an import says is what it did.';
	public const ACTION = 'An action of a curator changes what it says and nothing else.';
	public const OLD_PAGE = 'An action on an older page overwrites no decision saved since.';

	public function __construct( private ClustersValidator $validator ) {
	}

	private static function check( string $promise, bool $holds, string $otherwise ): void {
		if ( !$holds ) {
			throw new BrokenPromise( $promise, $otherwise );
		}
	}

	/**
	 * @param string $promise
	 * @param string $what
	 * @param string|int|bool|null $expected
	 * @param string|int|bool|null $actual
	 */
	private static function same( string $promise, string $what, $expected, $actual ): void {
		$say = static fn ( $value ) => is_string( $value ) && $value !== '' ? $value : json_encode( $value );
		self::check( $promise, $expected === $actual, "$what: expected {$say( $expected )}, found {$say( $actual )}" );
	}

	/** The same, for ids in any order. */
	private static function sameIds( string $promise, string $what, array $expected, array $actual ): void {
		sort( $expected );
		sort( $actual );
		self::same( $promise, $what, implode( ' ', $expected ), implode( ' ', $actual ) );
	}

	/**
	 * What holds for every result on the wiki, however it came to be.
	 *
	 * @param stdClass $data
	 * @param array $plan The plan of the engine's latest result
	 */
	public function always( stdClass $data, array $plan ): void {
		self::sameIds( self::ONE_PLACE, 'the proposals placed', Page::ids( Page::set( array_keys( $plan['langs'] ) ) ),
			array_merge( array_column( $data->unique, 'response_id' ), ...array_column( $data->groups, 'members' ) ) );

		$doc = new ClustersDocument( $data );
		$errors = [
			...$this->validator->validate( $data ),
			...ClustersValidator::wordErrors( $doc ),
			...ClustersValidator::reasonErrors( $doc ),
		];
		self::check( self::VALID, !$errors, 'the validator says ' . json_encode( $errors ) );

		$page = new Page( $data );
		foreach ( $page->langs as $letter => $lang ) {
			self::same( self::COUNTS, "the language of $letter", $plan['langs'][$letter], $lang );
		}
		foreach ( $data->groups as $group ) {
			$langs = array_map( static fn ( $letter ) => $plan['langs'][$letter],
				Page::each( $page->groups[$group->id]['members'] ) );
			$counts = array_count_values( $langs );
			$found = (array)$group->languages;
			ksort( $counts );
			ksort( $found );
			self::same( self::COUNTS, "the languages of $group->id", json_encode( $counts ), json_encode( $found ) );
			self::same( self::COUNTS, "the size of $group->id", count( $langs ), $group->size );
		}
	}

	/**
	 * What holds before an import that replaces the page with the engine's
	 * result as it is.
	 *
	 * @param stdClass $wasData The result on the wiki
	 */
	public function replaced( stdClass $wasData ): void {
		$was = new Page( $wasData );
		self::check( self::REPLACED, !$was->moved, 'curators moved proposals' );
		self::check( self::REPLACED, !$was->list, 'decisions are on the list' );
		foreach ( $was->groups as $id => $group ) {
			self::check( self::REPLACED,
				$group['status'] === 'auto' && !Page::isDecided( $group ) && $group['declined'] === '',
				"curators worked on $id" );
		}
	}

	/**
	 * What holds after an import that carried the curators' work over.
	 *
	 * @param stdClass $wasData The result on the wiki
	 * @param stdClass $newData The engine's new result, as the wiki would keep it
	 * @param Carried $carried
	 */
	public function import( stdClass $wasData, stdClass $newData, Carried $carried ): void {
		$was = new Page( $wasData );
		$engine = new Page( $newData );
		$now = new Page( $carried->data );
		$gone = Page::without( $was->placed(), $engine->placed() );

		// "Withdrawn proposals": what each group and the record of moves have left.
		$groups = $was->groups;
		foreach ( $groups as $id => $group ) {
			$groups[$id]['left'] = $groups[$id]['members'] = Page::without( $group['members'], $gone );
		}
		$moved = array_diff_key( $was->moved, array_flip( Page::each( $gone ) ) );

		// "Kept groups". One left with one proposal is removed: first those merged into another, whose
		// last proposal joins that one, as what was turned down for the group does.
		$kept = array_filter( $groups, static fn ( array $group, string $id ) =>
			$group['status'] !== 'auto' || $was->mergedInto( $id ) || in_array( $id, $was->moved, true ),
			ARRAY_FILTER_USE_BOTH );
		$removed = [];
		foreach ( [ true, false ] as $merged ) {
			foreach ( array_keys( $kept ) as $id ) {
				$group = $kept[$id];
				if ( ( $group['status'] === 'merged' ) !== $merged || strlen( $group['members'] ) > 1 ) {
					continue;
				}
				$removed[$id] = $group;
				unset( $moved[$group['members']], $kept[$id] );
				if ( $merged ) {
					$into = &$kept[$group['into']];
					$into['members'] = Page::union( $into['members'], $group['members'] );
					$into['declined'] = Page::union( $into['declined'], $group['declined'] );
					unset( $into );
					$moved += array_fill_keys( Page::each( $group['members'] ), $group['into'] );
				}
				foreach ( array_intersect( $was->mergedInto( $id ), array_keys( $kept ) ) as $other ) {
					$kept[$other] = [ 'status' => 'auto', 'into' => null ] + $kept[$other];
				}
			}
		}
		// One kept only because of a removed group, or of a moved proposal that is gone, is kept no longer.
		$kept = array_filter( $kept, static fn ( array $group, string $id ) =>
			$group['status'] !== 'auto' || in_array( $id, $moved, true )
				|| in_array( $id, array_column( $kept, 'into' ), true ),
			ARRAY_FILTER_USE_BOTH );

		$stays = array_filter( $moved, static fn ( string $place ) => $place === 'unique' );
		foreach ( $kept as $id => $group ) {
			$stays += array_fill_keys( Page::each( $group['members'] ), $id );
			self::check( self::KEPT, isset( $now->groups[$id] ), "$id is kept, but the page has no such group" );
			self::same( self::MERGED, "what $id is merged into", $group['into'], $now->groups[$id]['into'] );
			foreach ( [ 'members', 'status', 'label', 'note', 'priority' ] as $field ) {
				self::same( self::KEPT, "the $field of $id", $group[$field], $now->groups[$id][$field] );
			}
		}
		foreach ( $moved as $letter => $place ) {
			if ( $place === 'unique' || isset( $kept[$place] ) ) {
				self::same( self::MOVED, "the place of $letter", $place, $now->place[$letter] );
			}
		}
		ksort( $moved );
		ksort( $now->moved );
		self::same( self::MOVED, 'the record of moves', json_encode( $moved ), json_encode( $now->moved ) );

		// "The engine's groups": those of their proposals that are not kept elsewhere stay together.
		$free = [];
		$suggested = [];
		foreach ( $engine->groups as $group ) {
			$letters = Page::without( $group['members'], Page::set( array_keys( $stays ) ) );
			$place = strlen( $letters ) > 1 ? $now->place[$letters[0]] : 'unique';
			foreach ( Page::each( $letters ) as $letter ) {
				self::same( self::ENGINE, "the place of $letter", $place, $now->place[$letter] );
			}
			if ( strlen( $letters ) > 1 ) {
				self::check( self::ENGINE, $place !== 'unique', "the engine groups $letters, the page does not" );
				self::same( self::ENGINE, "the proposals of $place", $letters, $now->groups[$place]['members'] );
				$free[$place] = $letters;
			}
			foreach ( array_intersect_key( $stays, array_flip( Page::each( $group['members'] ) ) ) as $place ) {
				if ( $place !== 'unique' ) {
					$top = $now->top( $place );
					$suggested[$top] = Page::union( $suggested[$top] ?? '', $letters );
				}
			}
		}
		foreach ( array_keys( $engine->place, 'unique', true ) as $letter ) {
			self::same( self::ENGINE, "the place of $letter", $stays[$letter] ?? 'unique', $now->place[$letter] );
		}
		self::sameIds( self::ENGINE, 'the groups', array_keys( $kept + $free ), array_keys( $now->groups ) );

		$declined = array_map( static fn ( array $group ) => $group['declined'], $kept )
			+ $this->decisions( $was, $now, $groups, $kept, $removed, $free );
		foreach ( $declined as $id => $letters ) {
			// One the group has now, or that is withdrawn, is turned down no more.
			$declined[$id] = Page::without( $letters, $gone . $now->groups[$id]['members'] );
		}
		foreach ( $now->groups as $id => $group ) {
			$down = implode( '', array_intersect_key( $declined, array_flip( [ $id, ...$now->mergedInto( $id ) ] ) ) );
			$back = Page::both( $group['suggested'], $down );
			self::check( self::TURNED_DOWN, $back === '', "$back is suggested for $id again" );
			$takesNone = !isset( $kept[$id] ) || in_array( $group['status'], [ 'merged', 'rejected' ], true );
			self::same( self::SUGGESTED, "the proposals suggested for $id",
				$takesNone ? '' : Page::without( $suggested[$id] ?? '', $down ), $group['suggested'] );
			self::same( self::TURNED_DOWN, "the proposals turned down for $id", $declined[$id], $group['declined'] );
		}

		self::same( self::NEW, 'the proposals marked as new',
			Page::without( $engine->placed(), $was->placed() ), $now->new );

		// A flag may still name a proposal that has no text left; nothing else may.
		$json = json_encode( array_diff_key( (array)$carried->data, [ 'flags' => 0 ] ) );
		foreach ( Page::each( $gone ) as $letter ) {
			self::check( self::WITHDRAWN, !str_contains( $json, json_encode( Page::id( $letter ) ) ),
				"the page still names $letter" );
		}
		foreach ( $kept as $id => $group ) {
			$words = $group['words'];
			if ( $group['left'] !== $was->groups[$id]['members'] ) {
				$words = Page::NO_WORDS;
				foreach ( $engine->groups as $other ) {
					$words = $other['members'] === $group['members'] ? $other['words'] : $words;
				}
			}
			$words = $group['label'] === null ? $words : [ 'label' => null ] + $words;
			self::same( self::WITHDRAWN, "the engine's words for $id",
				json_encode( $words ), json_encode( $now->groups[$id]['words'] ) );
		}

		self::sameIds( self::SUMMARY, 'the groups kept', array_keys( $kept ), $carried->kept );
		self::sameIds( self::SUMMARY, 'the groups removed', array_keys( $removed ), $carried->removed );
		$listed = array_diff_key( $now->list, $was->list );
		self::sameIds( self::SUMMARY, 'the groups put on the list', array_keys( $listed ), $carried->listed );
		$decided = array_filter( $was->groups, [ Page::class, 'isDecided' ] );
		self::sameIds( self::SUMMARY, 'the groups whose decisions followed them',
			array_keys( array_diff_key( $decided, $kept, $removed, $listed ) ), $carried->carried );
		self::same( self::SUMMARY, 'the moves', count( $moved ), $carried->moves );
		self::same( self::SUMMARY, 'the suggestions',
			strlen( implode( '', array_column( $now->groups, 'suggested' ) ) ), $carried->suggestions );
		self::same( self::SUMMARY, 'the new proposals', strlen( $now->new ), $carried->new );
		self::same( self::SUMMARY, 'the withdrawn proposals', strlen( $gone ), $carried->withdrawn );
	}

	/**
	 * "Labels, notes and priority", with the ids that go with them and the list.
	 *
	 * @param Page $was
	 * @param Page $now
	 * @param array<string,array> $groups The groups before, without the withdrawn proposals
	 * @param array<string,array> $kept
	 * @param array<string,array> $removed The kept groups that were removed, as they were then
	 * @param array<string,string> $free The proposals of each group that is not kept, by its id now
	 * @return array<string,string> What was turned down before for the groups that each group not
	 *  kept holds most of
	 */
	private function decisions(
		Page $was, Page $now, array $groups, array $kept, array $removed, array $free
	): array {
		$list = $was->list;
		foreach ( $list as $id => $entry ) {
			$list[$id]['members'] = Page::both( $entry['members'], $now->placed() );
		}
		$groups = $removed + $groups;
		$onList = static function ( string $id ) use ( $groups, &$list ) {
			$status = $groups[$id]['status'];
			$list[$id] = [ 'status' => in_array( $status, [ 'confirmed', 'rejected' ], true ) ? $status : null ]
				+ array_intersect_key( $groups[$id], Page::ENTRY );
		};
		$from = array_fill_keys( array_keys( $free ), [] );
		foreach ( array_diff_key( $groups, $kept ) as $id => $group ) {
			$holders = array_filter( $free, static fn ( string $letters ) =>
				2 * strlen( Page::both( $letters, $group['members'] ) ) > strlen( $group['members'] ) );
			if ( isset( $removed[$id] ) ) {
				if ( Page::isDecided( $group ) || in_array( $group['status'], [ 'confirmed', 'rejected' ], true ) ) {
					$onList( $id );
				}
			} elseif ( $holders ) {
				$from[array_key_first( $holders )][$id] = $group;
			} elseif ( Page::isDecided( $group ) ) {
				$onList( $id );
			}
		}
		$highest = max( [ 0, ...array_map( static fn ( string $id ) => (int)substr( $id, 1 ),
			[ ...array_keys( $was->groups ), ...array_keys( $was->list ) ] ) ] );
		$declined = [];
		foreach ( $from as $id => $olds ) {
			$group = $now->groups[$id];
			$decided = array_filter( $olds, [ Page::class, 'isDecided' ] );
			$others = array_diff_key( $olds, $decided );
			if ( count( $decided ) === 1 ) {
				$old = (string)array_key_first( $decided );
				self::same( self::IDS, "the id of the group with most of $old", $old, $id );
			} else {
				array_map( $onList, array_keys( $decided ) );
				$mostOf = implode( ' and ', array_keys( $others ) ) ?: 'no group without decisions';
				self::check( self::IDS, $others ? isset( $others[$id] ) : (int)substr( $id, 1 ) > $highest,
					"$id holds most of $mostOf" );
				$old = null;
			}
			foreach ( [ 'label' => null, 'note' => '', 'priority' => false ] as $field => $none ) {
				self::same( self::DECISIONS, "the $field of $id", $decided[$old][$field] ?? $none, $group[$field] );
			}
			self::same( self::ENGINE, "the status of $id", 'auto', $group['status'] );
			$declined[$id] = implode( '', array_column( $olds, 'declined' ) );
		}
		self::sameIds( self::DECISIONS, 'the groups on the list', array_keys( $list ), array_keys( $now->list ) );
		foreach ( $list as $id => $entry ) {
			foreach ( $entry as $field => $value ) {
				self::same( self::DECISIONS, "the $field of $id on the list", $value, $now->list[$id][$field] );
			}
		}
		return $declined;
	}

	/**
	 * @param stdClass $first The page after an import
	 * @param stdClass $second The page after the same result was imported once more
	 */
	public function again( stdClass $first, stdClass $second ): void {
		self::check( self::AGAIN, json_encode( Page::withoutNewMarks( $first ) ) ===
			json_encode( Page::withoutNewMarks( $second ) ), "it became\n" . new Page( $second ) );
		self::same( self::NEW, 'the proposals marked as new the second time', '', ( new Page( $second ) )->new );
	}

	/**
	 * What holds after an action of a curator, as "Review the groups" and "When
	 * the engine runs again" describe each.
	 *
	 * @param stdClass $wasData The page the action was made on
	 * @param stdClass $nowData The page after it
	 * @param string $op
	 * @param string $id The group acted on
	 * @param array{into?:string,lang?:string,label?:string,note?:string,proposals?:string} $args With letters
	 */
	public function action( stdClass $wasData, stdClass $nowData, string $op, string $id, array $args ): void {
		$expected = new Page( $wasData );
		$now = new Page( $nowData );
		$group = &$expected->groups[$id];
		$letters = $args['proposals'] ?? '';
		$promise = self::ACTION;
		switch ( $op ) {
			case 'confirm':
			case 'reject':
				$group['status'] = $op . 'ed';
				break;
			case 'setpriority':
			case 'clearpriority':
				$group['priority'] = $op === 'setpriority';
				break;
			case 'note':
				$group['note'] = $args['note'];
				break;
			case 'rename':
				// The engine's suggestion becomes the curator's label, in the other languages too.
				$labels = json_decode( $group['label'] ?? $group['words']['label'], true );
				$labels[$args['lang']] = $args['label'];
				ksort( $labels );
				$group['label'] = json_encode( $labels );
				$group['words']['label'] = null;
				break;
			case 'merge':
				foreach ( [ ...$expected->mergedInto( $id ), $id ] as $merged ) {
					$expected->groups[$merged]['status'] = 'merged';
					$expected->groups[$merged]['into'] = $args['into'];
				}
				break;
			case 'unmerge':
				$promise = self::MERGED;
				// The README does not say that a Confirm or Reject made before the merge comes back.
				$group['status'] = 'auto';
				$group['into'] = null;
				break;
			case 'give':
				$promise = self::DECISIONS;
				$entry = $expected->list[$id];
				$into = &$expected->groups[$args['into']];
				if ( $entry['label'] !== null ) {
					$into['label'] = $entry['label'];
					$into['words']['label'] = null;
				}
				$into['note'] = $entry['note'] ?: $into['note'];
				$into['status'] = $entry['status'] ?? $into['status'];
				$into['priority'] = $entry['priority'] || $into['priority'];
				unset( $into, $expected->list[$id] );
				break;
			case 'dismiss':
				unset( $expected->list[$id] );
				break;
			case 'decline':
				$group['suggested'] = Page::without( $group['suggested'], $letters );
				$group['declined'] = Page::union( $group['declined'], $letters );
				break;
			case 'undecline':
				// Each leaves the record of the group that holds it, the group's own first.
				foreach ( [ $id, ...$expected->mergedInto( $id ) ] as $holder ) {
					$record = $expected->groups[$holder]['declined'];
					$expected->groups[$holder]['declined'] = Page::without( $record, $letters );
					$letters = Page::without( $letters, $record );
				}
				break;
			case 'split':
				$new = array_keys( array_diff_key( $now->groups, $expected->groups ) );
				self::check( $promise, count( $new ) === 1, 'a new group makes one group' );
				self::check( self::IDS, !isset( $expected->list[$new[0]] ), "$new[0] is on the list" );
				$expected->groups[$new[0]] = Page::NO_GROUP;
				$expected->move( $letters, $new[0] );
				break;
			case 'move':
			case 'take':
				$expected->move( $letters, $op === 'take' ? $id : $args['into'] );
				break;
		}
		unset( $group );
		$expected->groups = array_filter( $expected->groups );
		self::sameIds( $promise, 'the groups', array_keys( $expected->groups ), array_keys( $now->groups ) );
		foreach ( $expected->groups as $id => $group ) {
			foreach ( $group as $field => $value ) {
				self::same( $field === 'declined' ? self::TURNED_DOWN : $promise, "the $field of $id",
					is_array( $value ) ? json_encode( $value ) : $value,
					is_array( $value ) ? json_encode( $now->groups[$id][$field] ) : $now->groups[$id][$field] );
			}
		}
		ksort( $expected->moved );
		ksort( $now->moved );
		self::same( self::MOVED, 'the record of moves', json_encode( $expected->moved ), json_encode( $now->moved ) );
		self::same( $promise, 'the proposals marked as new', $expected->new, $now->new );
		self::same( $promise, 'the list', json_encode( $expected->list ), json_encode( $now->list ) );
	}

	/**
	 * What holds after an action of a curator who opened the page earlier: what
	 * it replaced or took away was there when they opened it, and so was all that
	 * the README says an action is refused for when it changed since.
	 *
	 * @param stdClass $seenData The page the curator opened
	 * @param stdClass $wasData The page the action was then made on
	 * @param stdClass $nowData The page after it
	 * @param string $op
	 * @param string $id
	 * @param array $args
	 */
	public function olderPage(
		stdClass $seenData, stdClass $wasData, stdClass $nowData, string $op, string $id, array $args
	): void {
		$seen = new Page( $seenData );
		$was = new Page( $wasData );
		$now = new Page( $nowData );
		foreach ( $was->groups as $groupId => $group ) {
			foreach ( [ 'status', 'into', 'label', 'note', 'priority', 'declined' ] as $field ) {
				if ( $group[$field] !== Page::NO_GROUP[$field]
					&& $group[$field] !== ( $now->groups[$groupId][$field] ?? null )
				) {
					self::same( self::OLD_PAGE, "the $field of $groupId, which was replaced, as the curator saw it",
						$group[$field], $seen->groups[$groupId][$field] ?? null );
				}
			}
		}
		$acts = [ $id, $args['into'] ?? 'unique' ];
		if ( in_array( $op, [ 'merge', 'move', 'split', 'undecline' ], true ) ) {
			array_push( $acts, ...$seen->mergedInto( $id ), ...$was->mergedInto( $id ) );
		}
		if ( in_array( $op, [ 'move', 'split', 'take' ], true ) ) {
			foreach ( Page::each( $args['proposals'] ) as $letter ) {
				array_push( $acts, $seen->place[$letter] ?? 'nowhere', $was->place[$letter] );
			}
		}
		foreach ( array_unique( $acts ) as $groupId ) {
			$what = static fn ( Page $page ) =>
				json_encode( [ $page->groups[$groupId] ?? null, $page->list[$groupId] ?? null ] );
			self::same( self::OLD_PAGE, "$groupId, which the action acts on, as the curator saw it",
				$what( $was ), $what( $seen ) );
		}
	}
}
