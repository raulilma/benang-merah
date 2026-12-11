<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\View;

/**
 * One page of a long list: which items it shows, and where the pages before
 * and after it start. Views show long lists a page at a time, so that a view
 * costs about the same however long the list is.
 *
 * This class has no MediaWiki dependencies, so it can be unit tested on its own.
 */
class Slice {

	/** How many items the list has. */
	public readonly int $total;

	/** Index of the first item shown, counted from 0. */
	public readonly int $offset;

	/** How many items a page shows at most. */
	public readonly int $limit;

	/**
	 * @param int $total How many items the list has
	 * @param int $offset Index of the first item to show, counted from 0. One past
	 *  the end shows the last page; one below 0 shows the first.
	 * @param int $limit How many items a page shows at most; at least 1
	 */
	public function __construct( int $total, int $offset, int $limit ) {
		$this->total = max( 0, $total );
		$this->limit = max( 1, $limit );
		$last = intdiv( max( $this->total - 1, 0 ), $this->limit ) * $this->limit;
		$this->offset = min( max( 0, $offset ), $last );
	}

	/**
	 * @param int $total
	 * @param int $index Index of an item, counted from 0
	 * @param int $limit
	 * @return self The page that shows the given item
	 */
	public static function containing( int $total, int $index, int $limit ): self {
		$limit = max( 1, $limit );
		return new self( $total, intdiv( max( 0, $index ), $limit ) * $limit, $limit );
	}

	/**
	 * @template T
	 * @param T[] $list The whole list, with $total items
	 * @return T[] The items this page shows
	 */
	public function items( array $list ): array {
		return array_slice( array_values( $list ), $this->offset, $this->limit );
	}

	/**
	 * @return int How many items this page shows
	 */
	public function count(): int {
		return max( 0, min( $this->limit, $this->total - $this->offset ) );
	}

	/**
	 * @return int Position of the first item shown, counted from 1; 0 for an empty list
	 */
	public function first(): int {
		return $this->count() ? $this->offset + 1 : 0;
	}

	/**
	 * @return int Position of the last item shown, counted from 1; 0 for an empty list
	 */
	public function last(): int {
		return $this->offset + $this->count();
	}

	/**
	 * @return bool Whether the list needs more than one page
	 */
	public function isPaged(): bool {
		return $this->total > $this->limit;
	}

	/**
	 * @return int|null Where the page before this one starts, or null on the first page
	 */
	public function previousOffset(): ?int {
		return $this->offset > 0 ? max( 0, $this->offset - $this->limit ) : null;
	}

	/**
	 * @return int|null Where the page after this one starts, or null on the last page
	 */
	public function nextOffset(): ?int {
		return $this->offset + $this->limit < $this->total ? $this->offset + $this->limit : null;
	}

	/**
	 * @return int How many items the page before this one shows
	 */
	public function previousCount(): int {
		$previous = $this->previousOffset();
		return $previous === null ? 0 : $this->offset - $previous;
	}

	/**
	 * @return int How many items the page after this one shows
	 */
	public function nextCount(): int {
		$next = $this->nextOffset();
		return $next === null ? 0 : min( $this->limit, $this->total - $next );
	}
}
