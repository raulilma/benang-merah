<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\CuratorsWork;

/**
 * Chance with a seed: the same seed makes the same choices on every version of
 * PHP and every machine, and leaves PHP's own generators alone.
 */
final class Chance {

	private int $state;

	public function __construct( int $seed ) {
		// Seeds next to each other would begin alike without this.
		$this->state = crc32( "benang merah $seed" );
	}

	/**
	 * @param int $sides
	 * @return int From 0 up to, but not including, $sides
	 */
	public function below( int $sides ): int {
		$this->state = ( $this->state * 1103515245 + 12345 ) & 0x7fffffff;
		return ( $this->state >> 8 ) % $sides;
	}

	public function percent( int $share ): bool {
		return $this->below( 100 ) < $share;
	}

	/**
	 * @param array $from Not empty
	 * @return mixed One of them
	 */
	public function pick( array $from ) {
		return array_values( $from )[$this->below( count( $from ) )];
	}

	/**
	 * @param array<string,int> $weights
	 * @return string One of the keys, the more often the higher its weight
	 */
	public function weighted( array $weights ): string {
		$at = $this->below( array_sum( $weights ) );
		foreach ( $weights as $key => $weight ) {
			$at -= $weight;
			if ( $at < 0 ) {
				return (string)$key;
			}
		}
		return (string)array_key_last( $weights );
	}

	/**
	 * @param array $list
	 * @return array The same, in another order
	 */
	public function shuffle( array $list ): array {
		$list = array_values( $list );
		for ( $i = count( $list ) - 1; $i > 0; $i-- ) {
			$j = $this->below( $i + 1 );
			[ $list[$i], $list[$j] ] = [ $list[$j], $list[$i] ];
		}
		return $list;
	}

	/**
	 * @param string $letters
	 * @param int $least
	 * @param int $most
	 * @return string From $least to $most of them, or all where there are fewer, as a set
	 */
	public function some( string $letters, int $least, int $most ): string {
		return Page::set( array_slice(
			$this->shuffle( Page::each( $letters ) ), 0, $least + $this->below( $most - $least + 1 )
		) );
	}
}
