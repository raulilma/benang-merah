<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Export;

use InvalidArgumentException;

/**
 * $wgBenangMerahFieldMap, checked: which Semantic MediaWiki property holds
 * each field of an exported response.
 *
 * - wikithon: the property that links a response to its Wikithon (required)
 * - created: the date property, or null to leave dates out
 * - title, text: language code => property; null drops a language
 * - meta: key => property; empty unless a wiki asks for more context
 * - question: language code => property of the Wikithon page itself that
 *   holds its question, for the question file the export can write; it may be
 *   empty
 *
 * Kept free of MediaWiki classes so it can be tested on its own.
 */
class FieldMap {

	/**
	 * Language codes as the responses schema accepts them: two or three lowercase
	 * letters, optionally a script of four as MediaWiki writes it, such as ban-bali.
	 */
	public const LANGUAGE_PATTERN = '/^[a-z]{2,3}(-[a-z]{4})?$/D';

	private const KEYS = [ 'wikithon', 'created', 'title', 'text', 'meta', 'question' ];

	private string $wikithon;

	private ?string $created;

	/** @var array<string,string> */
	private array $title;

	/** @var array<string,string> */
	private array $text;

	/** @var array<string,string> */
	private array $meta;

	/** @var array<string,string> */
	private array $question;

	/**
	 * @param array $config The value of $wgBenangMerahFieldMap
	 * @throws InvalidArgumentException With a message that names the bad entry
	 */
	public function __construct( array $config ) {
		$unknown = array_diff( array_keys( $config ), self::KEYS );
		if ( $unknown ) {
			throw new InvalidArgumentException( 'Unknown key "' . reset( $unknown ) . '"; the keys are ' .
				implode( ', ', self::KEYS ) . '.' );
		}
		$wikithon = self::property( $config['wikithon'] ?? null, 'wikithon' );
		if ( $wikithon === null ) {
			throw new InvalidArgumentException( '"wikithon" must name the property that links a response ' .
				'to its Wikithon.' );
		}
		$this->wikithon = $wikithon;
		$this->created = self::property( $config['created'] ?? null, 'created' );
		$this->title = self::languageMap( $config['title'] ?? [], 'title' );
		$this->text = self::languageMap( $config['text'] ?? [], 'text' );
		if ( !$this->text ) {
			throw new InvalidArgumentException( '"text" must map at least one language code to a property.' );
		}
		$this->meta = self::map( $config['meta'] ?? [], 'meta' );
		$this->question = self::languageMap( $config['question'] ?? [], 'question' );
	}

	public function getWikithonProperty(): string {
		return $this->wikithon;
	}

	public function getCreatedProperty(): ?string {
		return $this->created;
	}

	/**
	 * @return array<string,string> Language code => property
	 */
	public function getTitleProperties(): array {
		return $this->title;
	}

	/**
	 * @return array<string,string> Language code => property
	 */
	public function getTextProperties(): array {
		return $this->text;
	}

	/**
	 * @return array<string,string> Key => property
	 */
	public function getMetaProperties(): array {
		return $this->meta;
	}

	/**
	 * @return array<string,string> Language code => property of the Wikithon page
	 */
	public function getQuestionProperties(): array {
		return $this->question;
	}

	/**
	 * @param mixed $value
	 * @param string $where
	 * @return string|null The property name, or null when the field is turned off
	 */
	private static function property( $value, string $where ): ?string {
		if ( $value === null ) {
			return null;
		}
		if ( !is_string( $value ) || trim( $value ) === '' ) {
			throw new InvalidArgumentException( "\"$where\" must be a property name or null." );
		}
		return trim( $value );
	}

	/**
	 * @param mixed $value
	 * @param string $where
	 * @return array<string,string>
	 */
	private static function map( $value, string $where ): array {
		if ( !is_array( $value ) ) {
			throw new InvalidArgumentException( "\"$where\" must be an array of property names." );
		}
		$map = [];
		foreach ( $value as $key => $property ) {
			$key = (string)$key;
			if ( trim( $key ) === '' ) {
				throw new InvalidArgumentException( "\"$where\" has an empty key." );
			}
			$property = self::property( $property, "$where.$key" );
			if ( $property !== null ) {
				$map[$key] = $property;
			}
		}
		return $map;
	}

	/**
	 * @param mixed $value
	 * @param string $where
	 * @return array<string,string>
	 */
	private static function languageMap( $value, string $where ): array {
		$map = self::map( $value, $where );
		foreach ( array_keys( $map ) as $language ) {
			if ( !preg_match( self::LANGUAGE_PATTERN, $language ) ) {
				throw new InvalidArgumentException( "\"$where\" uses \"$language\", which is not a language " .
					'code of two or three lowercase letters, with a script of four after a hyphen if any, ' .
					'such as ban-bali.' );
			}
		}
		return $map;
	}
}
