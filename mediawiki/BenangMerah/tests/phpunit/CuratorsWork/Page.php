<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\CuratorsWork;

use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use stdClass;

/**
 * What a result page says about its proposals and the curators' work, in a form
 * that is easy to compare and to read. A proposal is one character here: A
 * stands for WikithonResponse:Uji_A, and 7 for a page whose whole title is 7,
 * as PHP's arrays treat a number for a name in a way of their own. A set of
 * proposals is a string of them in order, such as "ABC".
 */
final class Page {

	private const PREFIX = 'WikithonResponse:Uji_';

	/** What the engine takes from proposals, for a group it took nothing for. */
	public const NO_WORDS = [ 'label' => '{}', 'keywords' => '[]', 'keyword_langs' => 'null' ];

	/** What a group says that nobody worked on, and that has no proposals yet. */
	public const NO_GROUP = [
		'members' => '', 'status' => 'auto', 'into' => null, 'label' => null, 'note' => '', 'priority' => false,
		'suggested' => '', 'declined' => '', 'words' => self::NO_WORDS,
	];

	/** What an entry on the list of decisions says. */
	public const ENTRY = [ 'members' => '', 'status' => null, 'label' => null, 'note' => '', 'priority' => false ];

	/**
	 * @var array<string,array> The groups by id, each with the fields of NO_GROUP: the group it is merged
	 *  into, a curator's label, and the words the engine took from its proposals
	 */
	public array $groups = [];

	/** @var array<string,string> The group each proposal is in, or 'unique' */
	public array $place = [];

	/** @var array<string,string> Where curators moved proposals */
	public array $moved = [];

	/** The proposals marked as new */
	public string $new = '';

	/** @var array<string,array> The list of decisions, by group, each with the fields of ENTRY */
	public array $list = [];

	/** @var array<string,string> The language the page gives each proposal */
	public array $langs = [];

	public function __construct( stdClass $data ) {
		$doc = new ClustersDocument( $data );
		foreach ( $doc->getGroups() as $group ) {
			$byCurator = ClustersDocument::isCuratorLabel( $group );
			$this->groups[$group->id] = [
				'members' => self::letters( $group->members ),
				'status' => ClustersDocument::getStatus( $group ),
				'into' => $group->curation->merged_into ?? null,
				'label' => $byCurator ? self::label( $group->label->text ) : null,
				'note' => ClustersDocument::getNote( $group ),
				'priority' => ( $group->curation->priority ?? false ) === true,
				'suggested' => self::letters( ClustersDocument::getSuggested( $group ) ),
				'declined' => self::letters( ClustersDocument::getDeclined( $group ) ),
				'words' => [
					'label' => $byCurator ? null : self::label( $group->label->text ),
					'keywords' => json_encode( $group->keywords ),
					'keyword_langs' => json_encode( $group->keyword_langs ?? null ),
				],
			];
			$this->place += array_fill_keys( self::each( $this->groups[$group->id]['members'] ), $group->id );
		}
		foreach ( $doc->getUnique() as $excerpt ) {
			$this->place[self::letters( [ $excerpt->response_id ] )] = ClustersDocument::UNIQUE;
		}
		foreach ( $doc->getMoved() as $responseId => $place ) {
			$this->moved[self::letters( [ $responseId ] )] = $place;
		}
		$this->new = self::letters( $doc->getNew() );
		foreach ( $doc->getUncarried() as $entry ) {
			$this->list[$entry->group] = [
				'members' => self::letters( $entry->proposals ),
				'status' => $entry->status ?? null,
				'label' => isset( $entry->label ) ? self::label( $entry->label ) : null,
				'note' => $entry->note ?? '',
				'priority' => $entry->priority ?? false,
			];
		}
		foreach ( $doc->getLanguages() as $responseId => $lang ) {
			$this->langs[self::letters( [ $responseId ] )] = $lang;
		}
	}

	private static function label( stdClass $text ): string {
		$labels = (array)$text;
		ksort( $labels );
		return json_encode( (object)$labels );
	}

	/**
	 * @param string $letter
	 * @return string The proposal's id in a result
	 */
	public static function id( string $letter ): string {
		return ctype_digit( $letter ) ? $letter : self::PREFIX . $letter;
	}

	/**
	 * @param string $letters
	 * @return string[]
	 */
	public static function ids( string $letters ): array {
		return array_map( [ self::class, 'id' ], self::each( $letters ) );
	}

	/**
	 * @param string $letters
	 * @return string[] Each of them
	 */
	public static function each( string $letters ): array {
		return $letters === '' ? [] : str_split( $letters );
	}

	private static function letters( array $responseIds ): string {
		return self::set( str_replace( self::PREFIX, '', $responseIds ) );
	}

	/**
	 * @param array $letters
	 * @return string Them as a set: in order, and one given twice still twice, so that it shows
	 */
	public static function set( array $letters ): string {
		sort( $letters, SORT_STRING );
		return implode( '', $letters );
	}

	public static function both( string $some, string $others ): string {
		return implode( '', array_intersect( self::each( $some ), self::each( $others ) ) );
	}

	public static function without( string $some, string $others ): string {
		return implode( '', array_diff( self::each( $some ), self::each( $others ) ) );
	}

	public static function union( string $some, string $others ): string {
		return self::set( array_unique( self::each( $some . $others ) ) );
	}

	/**
	 * @return string Every proposal the page places
	 */
	public function placed(): string {
		return self::set( array_keys( $this->place ) );
	}

	/**
	 * @param string $id
	 * @return string[] The groups merged into the given one
	 */
	public function mergedInto( string $id ): array {
		return array_keys( array_filter( $this->groups,
			static fn ( ?array $group ) => ( $group['into'] ?? null ) === $id ) );
	}

	/**
	 * @param string $id
	 * @return string The group itself, or the one it is merged into
	 */
	public function top( string $id ): string {
		return $this->groups[$id]['into'] ?? $id;
	}

	/**
	 * @param string $id A group, or 'unique'
	 * @return string The proposals listed under it, those of the groups merged into it included
	 */
	public function shownIn( string $id ): string {
		return self::set( array_keys( array_filter( $this->place,
			fn ( string $place ) => $place === $id || ( $this->groups[$place]['into'] ?? null ) === $id ) ) );
	}

	/**
	 * @param array $group A group, or an entry on the list
	 * @return bool Whether curators named it, wrote a note on it or marked it as priority
	 */
	public static function isDecided( array $group ): bool {
		return $group['label'] !== null || $group['note'] !== '' || $group['priority'];
	}

	/**
	 * Move proposals as the README says a curator's move does. A group left with
	 * one is removed: that proposal joins the unique voices, or the group its
	 * group was merged into, as what was turned down for the removed group does.
	 *
	 * @param string $letters
	 * @param string $into A group, or 'unique'
	 */
	public function move( string $letters, string $into ): void {
		$from = [];
		foreach ( self::each( $letters ) as $letter ) {
			$from[$this->place[$letter]] = true;
			$this->put( $letter, $into );
			$this->moved[$letter] = $into;
		}
		unset( $from['unique'] );
		foreach ( [ true, false ] as $merged ) {
			foreach ( array_keys( $from ) as $id ) {
				$group = $this->groups[$id] ?? null;
				if ( !$group || ( $group['into'] !== null ) !== $merged || strlen( $group['members'] ) > 1 ) {
					continue;
				}
				if ( $merged ) {
					$other = &$this->groups[$group['into']];
					$other['declined'] = self::without(
						self::union( $other['declined'], $group['declined'] ), $other['members'] );
					$other['suggested'] = self::without( $other['suggested'], $other['declined'] );
					unset( $other );
				}
				if ( $group['members'] !== '' ) {
					$this->put( $group['members'], $group['into'] ?? 'unique' );
					unset( $this->moved[$group['members']] );
				}
				unset( $this->groups[$id] );
			}
		}
	}

	private function put( string $letter, string $into ): void {
		$from = $this->place[$letter];
		if ( $from !== 'unique' ) {
			$this->groups[$from]['members'] = self::without( $this->groups[$from]['members'], $letter );
		}
		$this->place[$letter] = $into;
		if ( $into !== 'unique' ) {
			$group = &$this->groups[$into];
			$group['members'] = self::union( $group['members'], $letter );
			$group['suggested'] = self::without( $group['suggested'], $letter );
			$group['declined'] = self::without( $group['declined'], $letter );
		}
	}

	/**
	 * @param stdClass $data
	 * @return stdClass The result without the marks of new proposals, which only last until the next import
	 */
	public static function withoutNewMarks( stdClass $data ): stdClass {
		$copy = clone $data;
		$curation = $data->curation ?? new stdClass();
		$copy->curation = clone $curation;
		unset( $copy->curation->new );
		return $copy;
	}

	/**
	 * @return string The page in one line for each group, for a person to read
	 */
	public function __toString(): string {
		$lines = [];
		foreach ( $this->groups as $id => $group ) {
			$lines[] = "$id: " . self::spaced( $group['members'] ) . self::describe( $group );
		}
		$lines[] = 'unique voices: ' . self::spaced( $this->shownIn( 'unique' ) );
		if ( $this->moved ) {
			$lines[] = 'moved by curators: ' . implode( ', ', array_map(
				static fn ( $letter, $place ) => "$letter to $place", array_keys( $this->moved ), $this->moved
			) );
		}
		if ( $this->new !== '' ) {
			$lines[] = 'marked as new: ' . self::spaced( $this->new );
		}
		foreach ( $this->list as $id => $entry ) {
			$lines[] = "on the list, $id: " . self::spaced( $entry['members'] ) . self::describe( $entry );
		}
		return implode( "\n", $lines );
	}

	public static function spaced( string $letters ): string {
		return $letters === '' ? 'none' : implode( ' ', self::each( $letters ) );
	}

	private static function describe( array $group ): string {
		$status = str_replace( 'auto', '', $group['status'] ?? '' );
		$facts = array_filter( [
			isset( $group['into'] ) ? "merged into {$group['into']}" : $status,
			$group['label'] === null ? '' : 'label ' . $group['label'],
			$group['note'] === '' ? '' : "note \"{$group['note']}\"",
			$group['priority'] ? 'priority' : '',
			( $group['suggested'] ?? '' ) === '' ? '' : 'suggested ' . self::spaced( $group['suggested'] ),
			( $group['declined'] ?? '' ) === '' ? '' : 'turned down ' . self::spaced( $group['declined'] ),
		] );
		return $facts ? ' (' . implode( '; ', $facts ) . ')' : '';
	}
}
