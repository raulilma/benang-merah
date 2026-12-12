<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Clusters;

use stdClass;

/**
 * The outcome of one curator action: the new result, and what to say about it
 * in the edit summary.
 */
class CurationChange {

	/**
	 * @param stdClass $data The result after the action
	 * @param bool $changed False when the action left the result as it was
	 * @param string $summaryKey Key of the edit summary message
	 * @param array<int,string|int|TextList> $summaryParams Its parameters: a number
	 *  as an int, so the summary writes it the way its language writes numbers
	 * @param array<int,array{0:string,1:array<int,string|int|TextList>}> $more Further parts
	 *  of the edit summary, each a message key and its parameters, such as a group a move removed
	 */
	public function __construct(
		public readonly stdClass $data,
		public readonly bool $changed,
		public readonly string $summaryKey,
		public readonly array $summaryParams,
		public readonly array $more = []
	) {
	}
}
