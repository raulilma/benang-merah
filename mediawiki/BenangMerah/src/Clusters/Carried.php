<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Clusters;

use stdClass;

/**
 * The engine's new result with the curators' work carried over (see Carry),
 * and what the import did, for its edit summary.
 */
final class Carried {

	/**
	 * @param stdClass $data The result to save
	 * @param string[] $kept The groups kept as curators left them
	 * @param int $moves The proposals that stay where curators moved them
	 * @param string[] $carried The groups whose label, note or priority a group
	 *  of the new result took over, along with the id
	 * @param string[] $listed The groups whose decisions went on the list for curators
	 * @param string[] $removed The kept groups removed, with fewer than two of their proposals left
	 * @param int $suggestions The proposals suggested for kept groups
	 * @param int $new The proposals new since the last import
	 * @param int $withdrawn The proposals of the result on the wiki that the new result does not place
	 */
	public function __construct(
		public readonly stdClass $data,
		public readonly array $kept,
		public readonly int $moves,
		public readonly array $carried,
		public readonly array $listed,
		public readonly array $removed,
		public readonly int $suggestions,
		public readonly int $new,
		public readonly int $withdrawn
	) {
	}
}
