<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\CuratorsWork;

use stdClass;

/**
 * An engine for the random test: between two of its results proposals arrive, are
 * withdrawn, come back, change language and are grouped differently, and groups
 * change their ids, as they do when the real engine runs again.
 *
 * A result is first a plan, an array that a shortened sequence can leave
 * proposals out of: groups (letters by id), unique, empty (proposals flagged as
 * without text) and langs (the language of each proposal). make() turns it into
 * a result as the engine writes it.
 */
final class Engine {

	/** Every proposal there can be, in the order they are written */
	public const NAMES = 'AB7CDEFGHIJKLMN';

	private Chance $chance;

	/** @var array<string,int> The idea each proposal shares, or 0 for none; a withdrawn one is not in it */
	private array $ideas = [];

	/** @var array<string,string> */
	private array $langs = [];

	/** @var string[] Proposals that were withdrawn, which may come back */
	private array $gone = [];

	private int $written = 0;

	private int $lastIdea = 0;

	public function __construct( Chance $chance ) {
		$this->chance = $chance;
		$names = 6 + $chance->below( 5 );
		$this->lastIdea = 2 + $chance->below( 3 );
		while ( $names-- ) {
			$this->write();
		}
	}

	/** A proposal is written, about an idea there is or one of its own. */
	private function write(): void {
		if ( $this->written < strlen( self::NAMES ) ) {
			$letter = self::NAMES[$this->written++];
			$this->ideas[$letter] = $this->idea();
			$this->langs[$letter] = $this->chance->pick( [ 'id', 'jv', 'en' ] );
		}
	}

	private function idea(): int {
		return $this->chance->percent( 25 ) ? 0 : 1 + $this->chance->below( $this->lastIdea );
	}

	/**
	 * What happens until the engine runs again.
	 *
	 * @return array The plan of its next result
	 */
	public function next(): array {
		$changes = $this->chance->below( 5 );
		while ( $changes-- ) {
			$this->change( $this->chance->weighted( [
				'write' => 4, 'withdraw' => 4, 'return' => 1, 'regroup' => 5,
				'divide' => 2, 'join' => 3, 'language' => 3,
			] ) );
		}
		return $this->plan();
	}

	private function change( string $what ): void {
		$letters = array_map( 'strval', array_keys( $this->ideas ) );
		if ( $what === 'write' ) {
			$this->write();
		} elseif ( $what === 'return' && $this->gone ) {
			$letter = array_shift( $this->gone );
			$this->ideas[$letter] = $this->idea();
		} elseif ( count( $letters ) < 4 ) {
			// Enough is left to work with.
			$this->write();
		} elseif ( $what === 'withdraw' ) {
			$gone = [ $this->chance->pick( $letters ) ];
			if ( $this->chance->percent( 30 ) ) {
				// Others about the same idea go with it, as when a class withdraws together.
				$others = array_map( 'strval', array_keys( $this->ideas, $this->ideas[$gone[0]], true ) );
				$gone = array_unique( [ ...$gone, ...$others ] );
			}
			foreach ( array_slice( $gone, 0, count( $letters ) - 3 ) as $letter ) {
				unset( $this->ideas[$letter] );
				$this->gone[] = $letter;
			}
		} elseif ( $what === 'regroup' ) {
			$this->ideas[$this->chance->pick( $letters )] = $this->idea();
		} elseif ( $what === 'language' ) {
			$this->langs[$this->chance->pick( $letters )] = $this->chance->pick( [ 'id', 'jv', 'en' ] );
		} elseif ( $what === 'divide' ) {
			$from = 1 + $this->chance->below( $this->lastIdea++ );
			foreach ( $this->ideas as $letter => $idea ) {
				if ( $idea === $from && $this->chance->percent( 50 ) ) {
					$this->ideas[$letter] = $this->lastIdea;
				}
			}
		} elseif ( $what === 'join' ) {
			$from = 1 + $this->chance->below( $this->lastIdea );
			$into = 1 + $this->chance->below( $this->lastIdea );
			$this->ideas = array_map( static fn ( int $idea ) => $idea === $from ? $into : $idea, $this->ideas );
		}
	}

	private function plan(): array {
		$groups = [];
		$unique = [];
		foreach ( $this->ideas as $letter => $idea ) {
			if ( $idea ) {
				$groups[$idea][] = (string)$letter;
			} else {
				$unique[] = (string)$letter;
			}
		}
		foreach ( $groups as $idea => $letters ) {
			if ( count( $letters ) < 2 ) {
				array_push( $unique, ...$letters );
				unset( $groups[$idea] );
			}
		}
		// The engine numbers its groups anew each time, so an id says nothing about the last result's.
		$groups = $this->chance->percent( 50 ) ? $this->chance->shuffle( $groups ) : array_values( $groups );
		$plan = [ 'groups' => [], 'unique' => Page::set( $unique ), 'empty' => '', 'langs' => [] ];
		foreach ( $groups as $index => $letters ) {
			$plan['groups']['g' . ( $index + 1 )] = Page::set( $letters );
		}
		foreach ( array_keys( $this->ideas ) as $letter ) {
			$plan['langs'][$letter] = $this->langs[$letter];
		}
		// One that was withdrawn may only have lost its text: the engine still names it then, in a flag.
		if ( $this->gone && $this->chance->percent( 30 ) ) {
			$plan['empty'] = (string)end( $this->gone );
		}
		return $plan;
	}

	/**
	 * @param array $plan
	 * @param string $letter
	 * @return array The plan without a proposal; a group left with one is no group
	 */
	public static function planWithout( array $plan, string $letter ): array {
		unset( $plan['langs'][$letter] );
		$plan['unique'] = Page::without( $plan['unique'], $letter );
		$plan['empty'] = Page::without( $plan['empty'], $letter );
		foreach ( $plan['groups'] as $id => $letters ) {
			$plan['groups'][$id] = Page::without( $letters, $letter );
			if ( strlen( $plan['groups'][$id] ) < 2 ) {
				$plan['unique'] = Page::union( $plan['unique'], $plan['groups'][$id] );
				unset( $plan['groups'][$id] );
			}
		}
		return $plan;
	}

	/**
	 * @param array $plan
	 * @return stdClass The result as the engine writes it, words and screening reasons included
	 */
	public static function make( array $plan ): stdClass {
		$langs = $plan['langs'];
		$counts = [];
		$groups = [];
		$excerpt = static fn ( string $letter ) => (object)[
			'response_id' => Page::id( $letter ),
			'lang' => $langs[$letter],
			'text' => "Kalimat sintetis $letter.",
		];
		foreach ( $plan['groups'] as $id => $letters ) {
			$members = Page::each( $letters );
			$details = new stdClass();
			$own = [];
			foreach ( $members as $letter ) {
				$own[$langs[$letter]] = ( $own[$langs[$letter]] ?? 0 ) + 1;
				$details->{Page::id( $letter )} = (object)[ 'lang' => $langs[$letter], 'similarity' => 0.5 ];
			}
			arsort( $own );
			$groups[] = (object)[
				'id' => $id,
				// As the engine does: a label only for three or more, from words the members share.
				'label' => (object)[
					'text' => count( $members ) > 2 ? (object)[ 'id' => "kata dari $letters" ] : new stdClass(),
					'source' => 'auto',
				],
				'keywords' => [ "kata dari $letters" ],
				'keyword_langs' => [ $langs[$members[0]] ],
				'size' => count( $members ),
				'languages' => (object)$own,
				'cohesion' => 0.5,
				'borderline' => (object)[ 'split' => true, 'join' => false ],
				'representatives' => array_map( $excerpt, array_slice( $members, 0, 2 ) ),
				'members' => Page::ids( $letters ),
				'member_details' => $details,
				'curation' => (object)[ 'status' => 'auto' ],
			];
		}
		$unique = array_map( $excerpt, Page::each( $plan['unique'] ) );
		foreach ( $unique as $voice ) {
			if ( $groups ) {
				$voice->closest_group = (object)[ 'id' => $groups[0]->id, 'similarity' => 0.2 ];
			}
		}
		foreach ( $langs as $lang ) {
			$counts[$lang] = ( $counts[$lang] ?? 0 ) + 1;
		}
		$flags = array_map( static fn ( string $letter ) => (object)[
			'response_id' => Page::id( $letter ), 'reasons' => [ 'empty' ],
		], Page::each( $plan['empty'] ) );
		// B always holds what a person should read first.
		if ( isset( $langs['B'] ) ) {
			$flags[] = (object)[
				'response_id' => Page::id( 'B' ), 'reasons' => [ 'personal_data' ], 'detail' => 'Sintetis.',
			];
		}
		$grouped = strlen( implode( '', $plan['groups'] ) );
		return (object)[
			'schema_version' => '1.1',
			'generated_at' => '2026-12-01T00:00:00Z',
			'generator' => (object)[
				'name' => 'benang-merah',
				'version' => '0.3.1',
				'embedding' => 'hash',
				'settings' => (object)[ 'threshold' => (object)[ 'mode' => 'auto', 'value' => 0.28 ] ],
			],
			'wikithon' => (object)[
				'id' => 'Wikithon:Uji_Acak',
				'question' => (object)[ 'id' => 'Pertanyaan sintetis untuk tes acak.' ],
				'source' => 'synthetic',
			],
			'summary' => (object)[
				'responses_total' => count( $langs ) + strlen( $plan['empty'] ),
				'responses_grouped' => $grouped,
				'responses_unique' => count( $unique ),
				'responses_flagged' => count( $flags ),
				'languages' => (object)$counts,
			],
			'groups' => $groups,
			'unique' => $unique,
			'flags' => $flags,
		];
	}
}
