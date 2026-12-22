<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\CuratorsWork;

use MediaWiki\Extension\BenangMerah\Clusters\Carry;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersValidator;
use MediaWiki\Extension\BenangMerah\Clusters\Curation;
use MediaWiki\Extension\BenangMerah\Clusters\CurationException;
use stdClass;
use Throwable;

/**
 * What happens to one result page: imports of the engine's results and actions
 * of curators, one after the other, with every promise checked after each.
 *
 * A step is an array, so that a sequence can be played again without some of
 * its steps or proposals. An import is [ 'import' => a plan of Engine ]. An
 * action is [ 'op' => one of Curation::OPERATIONS, 'group' => id, 'args' => its
 * arguments, with proposals as letters, 'ago' => how many steps ago the curator
 * opened the page ].
 */
final class Sequence {

	/** What curators do, with how often. Each sequence leaves some lines out, so that the others meet more often. */
	private const ACTIONS = [
		[ 'rename' => 2, 'note' => 2, 'setpriority' => 1, 'clearpriority' => 1 ],
		[ 'confirm' => 2, 'reject' => 1 ],
		[ 'merge' => 6, 'unmerge' => 6 ],
		[ 'move' => 7, 'split' => 3 ],
		[ 'give' => 12, 'dismiss' => 4 ],
		[ 'take' => 4, 'decline' => 24, 'undecline' => 4 ],
	];

	/** @var array[] The steps made */
	public array $steps = [];

	/** @var array<string,int> How often each kind of step was made, or refused and why */
	public array $made = [];

	/** @var stdClass[] The page after each step */
	private array $pages = [];

	/** @var array The plan of the engine's latest result */
	private array $plan = [];

	private Promises $promises;

	/**
	 * @param ClustersValidator $validator
	 * @param callable|null $spoil Changes each result that an import carried the curators' work
	 *  over to, to see that the promises notice
	 */
	public function __construct( private ClustersValidator $validator, private $spoil = null ) {
		$this->promises = new Promises( $validator );
	}

	/**
	 * @param int $seed
	 * @param int $length How many steps
	 * @throws BrokenPromise
	 */
	public function random( int $seed, int $length ): void {
		$chance = new Chance( $seed );
		$engine = new Engine( $chance );
		$actions = array_merge( ...array_filter( self::ACTIONS, static fn () => $chance->percent( 65 ) ) );
		$imports = 10 + $chance->below( 30 );
		$this->step( [ 'import' => $engine->next() ] );
		while ( count( $this->steps ) < $length ) {
			$action = $chance->percent( $imports ) ? null : $this->choose( $chance, $actions );
			$this->step( $action ?? [ 'import' => $engine->next() ] );
		}
	}

	/**
	 * @param array[] $steps
	 * @return BrokenPromise|null The promise that they break
	 */
	private function play( array $steps ): ?BrokenPromise {
		try {
			foreach ( $steps as $step ) {
				$this->step( $this->fitted( $step ) );
			}
		} catch ( BrokenPromise $e ) {
			return $e;
		}
		return null;
	}

	/**
	 * An action for a sequence that may lack the step that made its group: it
	 * then acts on the last group there is.
	 */
	private function fitted( array $step ): array {
		if ( isset( $step['import'] ) || !end( $this->pages ) ) {
			return $step;
		}
		$pages = array_values( array_filter( $this->pages ) );
		$step['ago'] = min( $step['ago'], count( $pages ) - 1 );
		$page = new Page( $pages[count( $pages ) - 1 - $step['ago']] );
		$on = in_array( $step['op'], [ 'give', 'dismiss' ], true ) ? $page->list : $page->groups;
		if ( $on && $step['group'] !== 'unique' && !isset( $on[$step['group']] ) ) {
			$step['group'] = array_key_last( $on );
		}
		$into = $step['args']['into'] ?? 'unique';
		if ( $page->groups && $into !== 'unique' && !isset( $page->groups[$into] ) ) {
			$step['args']['into'] = array_key_last( $page->groups );
		}
		return $step;
	}

	private function step( array $step ): void {
		$this->steps[] = $step;
		$was = end( $this->pages ) ?: null;
		if ( isset( $step['import'] ) ) {
			$this->import( $was, $step['import'] );
		} else {
			$this->act( $was, $step );
		}
		$now = end( $this->pages );
		if ( $now && $now !== $was ) {
			$this->promises->always( $now, $this->plan );
		}
	}

	/**
	 * As importClusters.php does: carry the curators' work over, where there is
	 * any, and save nothing where only the marks of new proposals would change.
	 */
	private function import( ?stdClass $was, array $plan ): void {
		$new = self::saved( Engine::make( $plan ) );
		$this->plan = $plan;
		if ( !$was || !( new ClustersDocument( $was ) )->hasCuration() ) {
			$this->pages[] = $new;
			if ( $was ) {
				$this->count( 'import that replaces the page' );
				$this->promises->replaced( $was );
			}
			return;
		}
		$this->count( 'import' );
		$carried = $this->code( static fn () => Carry::carry( $was, $new ) );
		if ( $this->spoil ) {
			( $this->spoil )( $carried->data );
		}
		$now = self::saved( $carried->data );
		$same = json_encode( Page::withoutNewMarks( $was ) ) === json_encode( Page::withoutNewMarks( $now ) );
		$this->pages[] = $same ? $was : $now;
		$this->promises->import( $was, $new, $carried );
		$this->promises->again( $now, self::saved( $this->code( static fn () => Carry::carry( $now, $new ) )->data ) );
	}

	/**
	 * As CurationService does: refuse the action where what it acts on changed
	 * since the curator opened the page, else make it on the page as it is now.
	 */
	private function act( ?stdClass $was, array $step ): void {
		[ 'op' => $op, 'group' => $id, 'args' => $args, 'ago' => $ago ] = $step;
		if ( isset( $args['proposals'] ) ) {
			$args['proposals'] = Page::ids( $args['proposals'] );
		}
		$seen = $this->pages[count( $this->pages ) - 1 - $ago] ?? null;
		$refused = null;
		if ( !$was || !$seen ) {
			$refused = 'nothing to act on';
		} elseif ( $ago && $this->code( static fn () => Curation::changedGroups(
			new ClustersDocument( $seen ), new ClustersDocument( $was ), $op, $id, $args
		) ) ) {
			$refused = 'what it acts on changed';
		} else {
			try {
				$change = $this->code( static fn () => Curation::apply( $was, $op, $id, $args ) );
			} catch ( CurationException $e ) {
				$refused = $e->getMessageKey();
			}
		}
		$this->count( $refused ? "$op refused: $refused" : $op );
		if ( $refused ) {
			$this->pages[] = $was;
			return;
		}
		$now = self::saved( $change->data );
		$this->pages[] = $now;
		$this->promises->action( $was, $now, $op, $id, $step['args'] );
		if ( $ago ) {
			$this->promises->olderPage( $seen, $was, $now, $op, $id, $step['args'] );
		}
	}

	/** The result as the wiki saves it and reads it again. */
	private static function saved( stdClass $data ): stdClass {
		$kept = ClustersDocument::withoutReasons( ClustersDocument::withoutWords( $data ) );
		return json_decode( json_encode( $kept ) );
	}

	/**
	 * An error in the code breaks a promise too.
	 *
	 * @param callable $call
	 * @return mixed
	 */
	private function code( callable $call ) {
		try {
			return $call();
		} catch ( CurationException $e ) {
			throw $e;
		} catch ( Throwable $e ) {
			throw new BrokenPromise( Promises::VALID,
				get_class( $e ) . ": {$e->getMessage()} at " . basename( $e->getFile() ) . ':' . $e->getLine() );
		}
	}

	private function count( string $what ): void {
		$this->made[$what] = ( $this->made[$what] ?? 0 ) + 1;
	}

	/**
	 * An action that a curator can choose on the page, as it is or as it was
	 * when they opened it a few steps ago. Most fit; a few the page refuses.
	 *
	 * @param Chance $chance
	 * @param array<string,int> $actions The actions of this sequence, with how often each is chosen
	 * @return array|null
	 */
	private function choose( Chance $chance, array $actions ): ?array {
		$ago = $chance->percent( 25 ) ? min( 1 + $chance->below( 4 ), count( $this->pages ) - 1 ) : 0;
		$page = new Page( $this->pages[count( $this->pages ) - 1 - $ago] );
		$with = static fn ( callable $has ) => array_keys( array_filter( $page->groups, $has ) );
		$ids = array_keys( $page->groups );
		$open = $with( static fn ( $group ) => !in_array( $group['status'], [ 'merged', 'rejected' ], true ) );
		$merged = $with( static fn ( $group ) => $group['into'] !== null );
		$suggesting = $with( static fn ( $group ) => $group['suggested'] !== '' && $group['into'] === null );
		$declining = $with( static fn ( $group ) => $group['declined'] !== '' );
		$listed = array_keys( $page->list );
		// The groups that each action can be chosen for.
		$groups = array_filter( [
			'unmerge' => $merged, 'give' => $open ? $listed : [], 'dismiss' => $listed,
			'take' => $suggesting, 'decline' => $suggesting, 'undecline' => $declining,
			'merge' => count( $open ) > 1 ? $with( static fn ( $group ) => $group['into'] === null ) : [],
			'split' => array_filter( [ ...$ids, 'unique' ], static fn ( $id ) => strlen( $page->shownIn( $id ) ) > 2 ),
			'move' => $page->shownIn( 'unique' ) === '' || !$open ? $ids : [ ...$ids, 'unique', 'unique' ],
		] + array_fill_keys( array_keys( $actions ), $ids ) );
		$actions = array_intersect_key( $actions, $groups );
		if ( !$actions ) {
			return null;
		}
		$op = $chance->weighted( $actions );
		// Curators come back to the groups they worked on.
		$worked = array_intersect( $groups[$op], [ ...$merged, ...$declining ] );
		$id = $chance->pick( $worked && $chance->percent( 50 ) ? $worked : $groups[$op] );
		$number = count( $this->steps );
		$args = match ( $op ) {
			'rename' => [ 'lang' => $chance->pick( [ 'id', 'id', 'en' ] ), 'label' => "Label $number" ],
			'note' => [ 'note' => $chance->percent( 90 ) ? "Note $number" : '' ],
			'merge' => [ 'into' => $chance->pick( array_diff( $open, [ $id ] ) ) ],
			'give' => [ 'into' => $chance->pick( $open ) ],
			'take', 'decline' => [ 'proposals' => $chance->some( $page->groups[$id]['suggested'], 1, 2 ) ],
			'undecline' => [ 'proposals' => $chance->some( $page->groups[$id]['declined'], 1, 2 ) ],
			'move' => [
				'proposals' => $chance->some( $page->shownIn( $id ), 1, 2 ),
				'into' => $chance->pick( $id === 'unique' ? $open : [ ...array_diff( $open, [ $id ] ), 'unique' ] ),
			],
			'split' => [ 'proposals' => $chance->some( $page->shownIn( $id ), 2, 3 ) ],
			default => [],
		};
		if ( $op === 'undecline' ) {
			// Curators take a decline back on the page of the group that the holder is merged into.
			$id = $page->groups[$id]['into'] ?? $id;
		}
		return [ 'op' => $op, 'group' => $id, 'args' => $args, 'ago' => $ago ];
	}

	/**
	 * Leave out every step and every proposal that a broken promise does not need.
	 *
	 * @param BrokenPromise $broken What the steps made broke
	 * @param int $seed
	 * @return string The promise and a short sequence that breaks it, for a person to follow
	 */
	public function shortened( BrokenPromise $broken, int $seed ): string {
		$shortest = $this;
		$try = function ( array $steps ) use ( &$shortest, &$broken ) {
			$sequence = new self( $this->validator, $this->spoil );
			$breaks = $sequence->play( $steps );
			if ( $breaks?->promise === $broken->promise ) {
				[ $shortest, $broken ] = [ $sequence, $breaks ];
			}
		};
		do {
			$before = $shortest->steps;
			// Several steps in a row first, as one can need what the one before it made.
			foreach ( [ 8, 4, 2, 1 ] as $many ) {
				for ( $i = count( $shortest->steps ) - $many; $i >= 0; $i-- ) {
					$steps = $shortest->steps;
					array_splice( $steps, $i, $many );
					$try( $steps );
				}
			}
			foreach ( Page::each( Engine::NAMES ) as $letter ) {
				$try( array_map( static function ( array $step ) use ( $letter ) {
					if ( isset( $step['import'] ) ) {
						$step['import'] = Engine::planWithout( $step['import'], $letter );
					} elseif ( isset( $step['args']['proposals'] ) ) {
						$step['args']['proposals'] = Page::without( $step['args']['proposals'], $letter );
					}
					return $step;
				}, $shortest->steps ) );
			}
			foreach ( $shortest->steps as $i => $step ) {
				if ( $step['ago'] ?? 0 ) {
					$try( array_replace( $shortest->steps, [ $i => [ 'ago' => 0 ] + $step ] ) );
				}
			}
		} while ( $shortest->steps !== $before );
		return "This promise broke: $broken->promise\nWhat happened: {$broken->getMessage()}.\n\n" .
			"The steps to it, with what the page then says. Proposals are letters.\n$shortest\n\n" .
			'Shortened from ' . count( $this->steps ) . " steps. To play them again, set BENANG_MERAH_SEED=$seed.\n";
	}

	/**
	 * @return string The steps with the page after each, for a person to follow
	 */
	public function __toString(): string {
		$out = [];
		foreach ( $this->steps as $i => $step ) {
			$out[] = ( $i + 1 ) . '. ' . self::say( $step );
			// The last step has no page when the code stopped with an error.
			if ( isset( $this->pages[$i] ) ) {
				$out[] = '     ' . str_replace( "\n", "\n     ", (string)new Page( $this->pages[$i] ) );
			}
		}
		return implode( "\n", $out );
	}

	private static function say( array $step ): string {
		$words = static fn ( array $facts, string $with ) => array_map(
			static fn ( $name, $value ) => "$name$with$value", array_keys( $facts ), $facts );
		if ( isset( $step['import'] ) ) {
			$groups = array_map( [ Page::class, 'spaced' ], $step['import']['groups'] )
				+ [ 'unique voices' => Page::spaced( $step['import']['unique'] ) ];
			return 'An import. The engine says ' . implode( '; ', $words( $groups, ': ' ) ) .
				'. Languages: ' . implode( ', ', $words( $step['import']['langs'], ' ' ) );
		}
		$args = $step['args'];
		foreach ( $args as $name => $value ) {
			if ( $name === 'proposals' ) {
				$args[$name] = Page::spaced( $value );
			} elseif ( $name === 'label' || $name === 'note' ) {
				$args[$name] = "\"$value\"";
			}
		}
		return 'A curator' . ( $step['ago'] ? " who opened the page {$step['ago']} step(s) earlier" : '' ) .
			": {$step['op']} {$step['group']}" . ( $args ? ', ' . implode( ', ', $words( $args, ' ' ) ) : '' );
	}
}
