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

	public function testLimitIsAtLeastOne() {
		$slice = new Slice( 3, 1, 0 );
		$this->assertSame( 1, $slice->limit );
		$this->assertSame( [ 2, 2 ], [ $slice->first(), $slice->last() ] );
	}
}
