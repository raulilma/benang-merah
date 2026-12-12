<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Clusters;

/**
 * A list given to a message, such as the labels of a group in an edit
 * summary. Each language joins a list its own way, with its own commas or
 * semicolons; this class only says which kind of list it is, so that
 * Curation needs no MediaWiki classes. The kinds have the values of
 * Wikimedia\Message\ListType.
 */
class TextList {

	/** Joined with the language's commas, as in "g2, g3". */
	public const COMMA = 'comma';

	/** Joined with the language's semicolons, for items that may hold commas themselves. */
	public const SEMICOLON = 'semicolon';

	/**
	 * @param string $type self::COMMA or self::SEMICOLON
	 * @param string[] $items
	 */
	public function __construct(
		public readonly string $type,
		public readonly array $items
	) {
	}
}
