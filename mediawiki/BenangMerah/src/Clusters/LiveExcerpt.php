<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Clusters;

/**
 * The words one excerpt shows, read from the proposal's page each time a view
 * is made, never from the result page.
 *
 * The choice is the engine's (excerpt() in engine/src/benang_merah/pipeline.py):
 * the original first, then the author's own Indonesian as a reading aid when
 * the original is in another language. The original is in the language the
 * result names, while the page still has text in it; otherwise it is the first
 * local language with text, then Indonesian, then English, as the engine picks.
 * A long text stops after MAX_CHARS characters, as the engine's quotes do.
 *
 * Direction controls (see DirectionControls) are left out of the original and
 * the reading aid before they are cut, as the engine leaves them out of its
 * quotes, so that a quote shows its characters in the order the page stores
 * them: a right to left override cannot show a word or a number backwards. A
 * text of nothing but such controls counts as no text.
 *
 * This class has no MediaWiki dependencies, so it can be unit tested on its own.
 */
class LiveExcerpt {

	/** The language of the author's own version that is shown as a reading aid. */
	public const GLOSS_LANGUAGE = 'id';

	/** Languages taken as the original only when no local language has text. */
	private const NATIONAL = [ 'id', 'en' ];

	/**
	 * A quote stops after this many characters, like EXCERPT_CHARS in the
	 * engine: the model reads only the start of a long text, so text it never
	 * read cannot ride into a quote.
	 */
	public const MAX_CHARS = 1000;

	/**
	 * @param string $lang Language of the original
	 * @param string $text The original words
	 * @param string|null $gloss The author's own text in GLOSS_LANGUAGE, when it is a reading aid
	 * @param bool $truncated Whether the text or the reading aid was cut after MAX_CHARS characters
	 */
	public function __construct(
		public readonly string $lang,
		public readonly string $text,
		public readonly ?string $gloss,
		public readonly bool $truncated = false
	) {
	}

	/**
	 * @param string $lang The language the result names for the excerpt
	 * @param array<string,string> $texts The proposal's text per language, in the
	 *  order of the field map, as an export reads it
	 * @return self|null Null when the proposal has no words in any language
	 */
	public static function fromTexts( string $lang, array $texts ): ?self {
		$present = [];
		foreach ( $texts as $code => $text ) {
			$text = trim( DirectionControls::strip( $text ) );
			if ( $text !== '' ) {
				$present[(string)$code] = $text;
			}
		}
		$original = isset( $present[$lang] ) ? $lang : self::originalLanguage( $present );
		if ( $original === null ) {
			return null;
		}
		$gloss = $original === self::GLOSS_LANGUAGE ? null : ( $present[self::GLOSS_LANGUAGE] ?? null );
		[ $text, $cut ] = self::cap( $present[$original] );
		if ( $gloss !== null ) {
			[ $gloss, $glossCut ] = self::cap( $gloss );
			$cut = $cut || $glossCut;
		}
		return new self( $original, $text, $gloss, $cut );
	}

	/**
	 * Cut a text as the engine cuts its quotes: after MAX_CHARS characters, at
	 * the last space or line break past half of that, then an ellipsis.
	 *
	 * @param string $text
	 * @param int $max How many characters to keep at most, before the ellipsis
	 * @return array{0:string,1:bool} The text to show, and whether it was cut
	 */
	public static function cap( string $text, int $max = self::MAX_CHARS ): array {
		if ( mb_strlen( $text ) <= $max ) {
			return [ $text, false ];
		}
		$cut = mb_substr( $text, 0, $max );
		$space = max( (int)mb_strrpos( $cut, ' ' ), (int)mb_strrpos( $cut, "\n" ) );
		if ( $space > intdiv( $max, 2 ) ) {
			$cut = mb_substr( $cut, 0, $space );
		}
		return [ rtrim( $cut ) . "\u{2026}", true ];
	}

	/**
	 * @param array<string,string> $present Text per language, all non-empty
	 * @return string|null The first local language, then Indonesian, then English
	 */
	private static function originalLanguage( array $present ): ?string {
		foreach ( array_keys( $present ) as $code ) {
			if ( !in_array( $code, self::NATIONAL, true ) ) {
				return $code;
			}
		}
		foreach ( self::NATIONAL as $code ) {
			if ( isset( $present[$code] ) ) {
				return $code;
			}
		}
		return null;
	}
}
