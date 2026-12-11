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
 *
 * This class has no MediaWiki dependencies, so it can be unit tested on its own.
 */
class LiveExcerpt {

	/** The language of the author's own version that is shown as a reading aid. */
	public const GLOSS_LANGUAGE = 'id';

	/** Languages taken as the original only when no local language has text. */
	private const NATIONAL = [ 'id', 'en' ];

	/**
	 * @param string $lang Language of the original
	 * @param string $text The original words
	 * @param string|null $gloss The author's own text in GLOSS_LANGUAGE, when it is a reading aid
	 */
	public function __construct(
		public readonly string $lang,
		public readonly string $text,
		public readonly ?string $gloss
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
			$text = trim( $text );
			if ( $text !== '' ) {
				$present[(string)$code] = $text;
			}
		}
		$original = isset( $present[$lang] ) ? $lang : self::originalLanguage( $present );
		if ( $original === null ) {
			return null;
		}
		$gloss = $original === self::GLOSS_LANGUAGE ? null : ( $present[self::GLOSS_LANGUAGE] ?? null );
		return new self( $original, $present[$original], $gloss );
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
