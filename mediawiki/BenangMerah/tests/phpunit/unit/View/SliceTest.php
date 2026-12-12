<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\Unit\View;

use MediaWiki\Extension\BenangMerah\View\Slice;
use PHPUnit\Framework\TestCase;

/**
 * @covers \MediaWiki\Extension\BenangMerah\View\Slice
 */
class SliceTest extends TestCase {

	/**
	 * @param Slice $slice
	 * @return array What a pager shows of the slice
	 */
	private static function shown( Slice $slice ): array {
		return [
			'first' => $slice->first(),
			'last' => $slice->last(),
			'count' => $slice->count(),
			'paged' => $slice->isPaged(),
			'previous' => $slice->previousOffset(),
			'previousCount' => $slice->previousCount(),
			'next' => $slice->nextOffset(),
			'nextCount' => $slice->nextCount(),
		];
	}

	public static function provideSlices(): array {
		return [
			'first page' => [ 120, 0, [
				'first' => 1, 'last' => 50, 'count' => 50, 'paged' => true,
				'previous' => null, 'previousCount' => 0, 'next' => 50, 'nextCount' => 50,
			] ],
			'middle page' => [ 120, 50, [
				'first' => 51, 'last' => 100, 'count' => 50, 'paged' => true,
				'previous' => 0, 'previousCount' => 50, 'next' => 100, 'nextCount' => 20,
			] ],
			'last page, shorter' => [ 120, 100, [
				'first' => 101, 'last' => 120, 'count' => 20, 'paged' => true,
				'previous' => 50, 'previousCount' => 50, 'next' => null, 'nextCount' => 0,
			] ],
			'an offset between pages' => [ 120, 30, [
				'first' => 31, 'last' => 80, 'count' => 50, 'paged' => true,
				'previous' => 0, 'previousCount' => 30, 'next' => 80, 'nextCount' => 40,
			] ],
			'past the end: the last page' => [ 120, 500, [
				'first' => 101, 'last' => 120, 'count' => 20, 'paged' => true,
				'previous' => 50, 'previousCount' => 50, 'next' => null, 'nextCount' => 0,
			] ],
			'below 0: the first page' => [ 120, -7, [
				'first' => 1, 'last' => 50, 'count' => 50, 'paged' => true,
				'previous' => null, 'previousCount' => 0, 'next' => 50, 'nextCount' => 50,
			] ],
			'exactly one page' => [ 50, 0, [
				'first' => 1, 'last' => 50, 'count' => 50, 'paged' => false,
				'previous' => null, 'previousCount' => 0, 'next' => null, 'nextCount' => 0,
			] ],
			'one more than a page' => [ 51, 50, [
				'first' => 51, 'last' => 51, 'count' => 1, 'paged' => true,
				'previous' => 0, 'previousCount' => 50, 'next' => null, 'nextCount' => 0,
			] ],
			'empty list' => [ 0, 0, [
				'first' => 0, 'last' => 0, 'count' => 0, 'paged' => false,
				'previous' => null, 'previousCount' => 0, 'next' => null, 'nextCount' => 0,
			] ],
		];
	}

	/**
	 * @dataProvider provideSlices
	 */
	public function testSlices( int $total, int $offset, array $expected ) {
		$this->assertSame( $expected, self::shown( new Slice( $total, $offset, 50 ) ) );
	}

	public function testItems() {
		$list = range( 1, 120 );
		$this->assertSame( range( 51, 100 ), ( new Slice( 120, 50, 50 ) )->items( $list ) );
		$this->assertSame( range( 101, 120 ), ( new Slice( 120, 999, 50 ) )->items( $list ) );
		$this->assertSame( [], ( new Slice( 0, 0, 50 ) )->items( [] ) );
		$this->assertSame(
			[ 'b' ], ( new Slice( 2, 1, 1 ) )->items( [ 'x' => 'a', 'y' => 'b' ] ), 'keys do not matter'
		);
	}

	public function testContaining() {
		$this->assertSame( 50, Slice::containing( 120, 73, 50 )->offset );
		$this->assertSame( 0, Slice::containing( 120, 49, 50 )->offset );
		$this->assertSame( 100, Slice::containing( 120, 119, 50 )->offset );
		$this->assertSame( 100, Slice::containing( 120, 400, 50 )->offset, 'an index past the end: the last page' );
	}

	public function testBySize() {
		// Ten items of 3, then two of 9 and five of 1, in pages of 4 items at most and 10 in size:
		// 1 to 3, 4 to 6, 7 to 9, 10, 11, 12 and 13, then 14 to 17.
		$sizes = [ ...array_fill( 0, 10, 3 ), 9, 9, ...array_fill( 0, 5, 1 ) ];
		$this->assertSame( [
			'first' => 1, 'last' => 3, 'count' => 3, 'paged' => true,
			'previous' => null, 'previousCount' => 0, 'next' => 3, 'nextCount' => 3,
		], self::shown( Slice::bySize( $sizes, 0, 4, 10 ) ), 'three of 3 fit in 10, a fourth does not' );
		$this->assertSame( [
			'first' => 10, 'last' => 10, 'count' => 1, 'paged' => true,
			'previous' => 6, 'previousCount' => 3, 'next' => 10, 'nextCount' => 1,
		], self::shown( Slice::bySize( $sizes, 9, 4, 10 ) ), 'the last item of 3 alone, as one of 9 does not fit' );
		$this->assertSame( [
			'first' => 11, 'last' => 11, 'count' => 1, 'paged' => true,
			'previous' => 9, 'previousCount' => 1, 'next' => 11, 'nextCount' => 2,
		], self::shown( Slice::bySize( $sizes, 10, 4, 10 ) ), 'an item of 9 alone, as the next one of 9 does not fit' );
		$last = [
			'first' => 14, 'last' => 17, 'count' => 4, 'paged' => true,
			'previous' => 11, 'previousCount' => 2, 'next' => null, 'nextCount' => 0,
		];
		$this->assertSame( $last, self::shown( Slice::bySize( $sizes, 15, 4, 10 ) ), 'the page that holds an item' );
		$this->assertSame( $last, self::shown( Slice::bySize( $sizes, 999, 4, 10 ) ), 'past the end: the last page' );
		$this->assertSame( [ 3, 3, 3 ], Slice::bySize( $sizes, 4, 4, 10 )->items( $sizes ) );
		$this->assertSame( [ 9 ], Slice::bySize( [ 9 ], 0, 4, 1 )->items( [ 9 ] ), 'an item larger than the budget' );
	}

	public function testBySizeMatchesFixedPagesForSmallItems() {
		$sizes = array_fill( 0, 120, 1 );
		foreach ( [ 0, 50, 73, 119, 999 ] as $offset ) {
			$this->assertSame(
				self::shown( Slice::containing( 120, $offset, 50 ) ),
				self::shown( Slice::bySize( $sizes, $offset, 50, 1000 ) ),
				"offset $offset"
			);
		}
		$this->assertSame( [
			'first' => 0, 'last' => 0, 'count' => 0, 'paged' => false,
			'previous' => null, 'previousCount' => 0, 'next' => null, 'nextCount' => 0,
		], self::shown( Slice::bySize( [], 0, 50, 1000 ) ), 'an empty list' );
	}

	public function testLimitIsAtLeastOne() {
		$slice = new Slice( 3, 1, 0 );
		$this->assertSame( 1, $slice->limit );
		$this->assertSame( [ 2, 2 ], [ $slice->first(), $slice->last() ] );
	}
}
