<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Clusters;

/**
 * The characters Unicode lists as bidirectional controls: the marks U+061C,
 * U+200E and U+200F, the embeddings and overrides U+202A to U+202E, and the
 * isolates U+2066 to U+2069. They change the order in which a text is shown,
 * not what it says: after U+202E (right to left override) a word or a number
 * is shown backwards.
 *
 * The engine leaves them out of every quote (DIRECTION_CONTROLS in
 * engine/src/benang_merah/textutil.py). The extension leaves them out of
 * every text it shows from a proposal's page or from a result, so that each
 * text shows in the order it is stored.
 *
 * This class has no MediaWiki dependencies, so it can be unit tested on its own.
 */
class DirectionControls {

	/** The twelve controls, in the order of their code points. */
	public const CHARACTERS = [
		"\u{061C}",
		"\u{200E}",
		"\u{200F}",
		"\u{202A}",
		"\u{202B}",
		"\u{202C}",
		"\u{202D}",
		"\u{202E}",
		"\u{2066}",
		"\u{2067}",
		"\u{2068}",
		"\u{2069}",
	];

	/**
	 * @param string $text
	 * @return string The text without direction controls, so that it shows in
	 *  the order it is stored. Every other character stays as it is.
	 */
	public static function strip( string $text ): string {
		return str_replace( self::CHARACTERS, '', $text );
	}

	/**
	 * @param string[] $texts
	 * @return string[] The same texts, with the same keys, each without direction controls
	 */
	public static function stripAll( array $texts ): array {
		return array_map( [ self::class, 'strip' ], $texts );
	}
}
