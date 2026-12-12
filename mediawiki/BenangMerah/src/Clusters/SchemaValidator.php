<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Clusters;

use JsonSchema\Validator;
use LogicException;
use RuntimeException;
use stdClass;

/**
 * Validate data against one of the project's JSON Schemas (draft 2020-12) with
 * the justinrainbow/json-schema library that MediaWiki core already ships.
 *
 * That library implements draft 4. The project's schemas use three later
 * keywords, and all have exact draft 4 equivalents, so the schema is rewritten
 * once when it is loaded:
 *
 * - "const": X becomes "enum": [X];
 * - "propertyNames": {"pattern": P} next to "additionalProperties": S becomes
 *   "patternProperties": {P: S} with "additionalProperties": false.
 * - "dependentRequired": {A: [B]} becomes "dependencies": {A: [B]}, which draft 4
 *   reads the same way when the value is a list of names.
 *
 * Any other keyword the library would silently ignore makes loading fail, so a
 * future change to the schema cannot quietly weaken validation.
 *
 * This class has no MediaWiki dependencies, so it can be unit tested on its own.
 */
class SchemaValidator {

	/** Keywords that draft 4 validates as the schema intends, or that only annotate. */
	private const SUPPORTED = [
		'$schema', '$id', '$defs', '$ref', '$comment', 'title', 'description', 'default', 'examples',
		'type', 'enum', 'const', 'format', 'pattern', 'minLength', 'maxLength', 'minimum', 'maximum',
		'properties', 'required', 'additionalProperties', 'propertyNames', 'items', 'minItems', 'maxItems',
		'dependentRequired',
	];

	/** Keywords allowed next to "$ref", which draft 4 ignores there. */
	private const ANNOTATIONS = [ '$ref', '$comment', 'title', 'description', 'default', 'examples' ];

	private string $path;

	private ?stdClass $schema = null;

	private ?string $hash = null;

	/**
	 * @param string $path Path to a JSON Schema file
	 */
	public function __construct( string $path ) {
		$this->path = $path;
	}

	/**
	 * @param mixed $data Decoded JSON, with objects as stdClass
	 * @return array<int,array{0:string,1:string}> Problems as [ JSON path, message ]; empty when valid
	 */
	public function validate( $data ): array {
		$schema = $this->getSchema();
		$validator = new Validator();
		// The library takes the value by reference; give it a copy.
		$value = $data;
		$validator->validate( $value, $schema );
		$errors = [];
		foreach ( $validator->getErrors() as $error ) {
			$errors[] = [ $error['property'] === '' ? '(root)' : $error['property'], $error['message'] ];
		}
		return $errors;
	}

	/**
	 * @return string A hash of the schema file, which changes with the schema
	 */
	public function getHash(): string {
		if ( $this->hash === null ) {
			$hash = is_readable( $this->path ) ? md5_file( $this->path ) : false;
			if ( $hash === false ) {
				throw new RuntimeException( "Cannot read the schema at {$this->path}" );
			}
			$this->hash = $hash;
		}
		return $this->hash;
	}

	/**
	 * @return stdClass The rewritten schema
	 */
	public function getSchema(): stdClass {
		if ( $this->schema === null ) {
			$text = is_readable( $this->path ) ? file_get_contents( $this->path ) : false;
			if ( $text === false ) {
				throw new RuntimeException( "Cannot read the schema at {$this->path}" );
			}
			$schema = json_decode( $text, false, 512, JSON_THROW_ON_ERROR );
			if ( !$schema instanceof stdClass ) {
				throw new RuntimeException( "The schema at {$this->path} is not a JSON object" );
			}
			$this->schema = self::rewrite( $schema, '#' );
		}
		return $this->schema;
	}

	/**
	 * Rewrite a draft 2020-12 schema node into its draft 4 equivalent.
	 *
	 * @param mixed $node
	 * @param string $where Location in the schema, for error messages
	 * @return mixed
	 * @throws LogicException When the schema uses a keyword this class cannot map exactly
	 */
	public static function rewrite( $node, string $where ) {
		if ( is_array( $node ) ) {
			$out = [];
			foreach ( $node as $i => $item ) {
				$out[] = self::rewrite( $item, "$where/$i" );
			}
			return $out;
		}
		if ( !$node instanceof stdClass ) {
			return $node;
		}
		$keys = array_keys( get_object_vars( $node ) );
		$unsupported = array_diff( $keys, self::SUPPORTED );
		if ( $unsupported ) {
			throw new LogicException( "Unsupported schema keyword at $where: " . implode( ', ', $unsupported ) );
		}
		if ( property_exists( $node, '$ref' ) && array_diff( $keys, self::ANNOTATIONS ) ) {
			throw new LogicException( "Keywords next to \$ref are ignored by draft 4, at $where" );
		}
		$out = new stdClass();
		foreach ( $keys as $key ) {
			$value = $node->$key;
			if ( $key === 'properties' || $key === '$defs' ) {
				// Maps from a name to a schema: rewrite the schemas, keep the names.
				$map = new stdClass();
				foreach ( get_object_vars( $value ) as $name => $child ) {
					$map->$name = self::rewrite( $child, "$where/$key/$name" );
				}
				$out->$key = $map;
			} elseif ( in_array( $key, [ 'additionalProperties', 'items', 'propertyNames' ], true ) ) {
				$out->$key = self::rewrite( $value, "$where/$key" );
			} else {
				// enum, const, required, examples and the like hold data, not schemas.
				$out->$key = $value;
			}
		}
		// The schema's own identifiers would make the library resolve references remotely.
		unset( $out->{'$schema'}, $out->{'$id'} );
		if ( property_exists( $out, 'const' ) ) {
			$out->enum = [ $out->const ];
			unset( $out->const );
		}
		if ( property_exists( $out, 'dependentRequired' ) ) {
			$out->dependencies = $out->dependentRequired;
			unset( $out->dependentRequired );
		}
		if ( property_exists( $out, 'propertyNames' ) ) {
			$names = $out->propertyNames;
			if ( !$names instanceof stdClass || array_keys( get_object_vars( $names ) ) !== [ 'pattern' ]
				|| property_exists( $out, 'properties' )
			) {
				throw new LogicException( "Only a lone propertyNames pattern can be mapped, at $where" );
			}
			$out->patternProperties = (object)[ $names->pattern => $out->additionalProperties ?? new stdClass() ];
			$out->additionalProperties = false;
			unset( $out->propertyNames );
		}
		return $out;
	}
}
