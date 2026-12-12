<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Clusters;

use stdClass;

/**
 * Check a grouping result before it is saved: first against the clusters
 * schema, then against the rules the schema cannot express.
 *
 * The accounting rule is the one in docs/data-format.md, checked the same way
 * as tools/validate_json.py: every response is a member of one group, a unique
 * voice, or flagged empty, exactly once, and the summary counts agree, and the
 * closest proposals in other languages point only to proposals placed that way,
 * never to the proposal itself, and to each one once. A group that gives the
 * languages of its keywords gives one per keyword. On top of that, merges
 * must point at a group that can take members, so curator edits can never leave
 * a result that readers cannot show. A flag that says read_first, which a
 * wiki keeps in place of the screening reasons, gives neither those reasons
 * nor the engine's note. wordErrors() and reasonErrors() add the rules for
 * results kept on the wiki: excerpts point to proposals without their words,
 * and the result says nothing of what the engine's screening found.
 *
 * The format version comes before everything else: a result in a version that
 * the schema does not list is refused with a message that says which versions
 * this wiki reads, rather than with the schema's own words for a value that is
 * not on a list.
 *
 * This class has no MediaWiki dependencies, so it can be unit tested on its own.
 */
class ClustersValidator {

	/** Stop listing schema problems after this many; one is enough to refuse a save. */
	public const MAX_SCHEMA_ERRORS = 10;

	/**
	 * Raise this with any change to the rules in this class, so that the answers
	 * kept in an object cache (see getFingerprint()) are made again.
	 */
	private const RULES_VERSION = 5;

	private SchemaValidator $schema;

	/**
	 * @param SchemaValidator $schema Validator for clusters.schema.json
	 */
	public function __construct( SchemaValidator $schema ) {
		$this->schema = $schema;
	}

	/**
	 * @param mixed $data Decoded JSON, with objects as stdClass
	 * @return array<int,array{0:string,1:array<int,string|int>}> Problems as [ message key, params ];
	 *  empty when the result is valid
	 */
	public function validate( $data ): array {
		$version = $data instanceof stdClass ? ( $data->schema_version ?? null ) : null;
		$versions = $this->getVersions();
		if ( is_string( $version ) && !in_array( $version, $versions, true ) ) {
			return [ [ 'benangmerah-validation-version', [ $version, implode( ', ', $versions ) ] ] ];
		}
		$errors = [];
		foreach ( $this->schema->validate( $data ) as [ $path, $message ] ) {
			$errors[] = [ 'benangmerah-validation-schema', [ $path, $message ] ];
			if ( count( $errors ) >= self::MAX_SCHEMA_ERRORS ) {
				break;
			}
		}
		if ( $errors || !$data instanceof stdClass ) {
			// The other rules assume the structure is right.
			return $errors;
		}
		return self::ruleErrors( new ClustersDocument( $data ) );
	}

	/**
	 * @return string[] The format versions this wiki reads: the values of
	 *  schema_version that the schema allows, such as 1.0 and 1.1
	 */
	public function getVersions(): array {
		$enum = $this->schema->getSchema()->properties->schema_version->enum ?? [];
		return array_values( array_filter( (array)$enum, 'is_string' ) );
	}

	/**
	 * @return string Changes whenever validate() may answer differently for the
	 *  same data: with the schema file, and with the rules of this class
	 */
	public function getFingerprint(): string {
		return self::RULES_VERSION . '-' . $this->schema->getHash();
	}

	/**
	 * A result saved on the wiki points to proposals and never carries their
	 * words, so that a proposal that is withdrawn leaves no copy of its words in
	 * the page history. The engine's file does carry them; importClusters.php
	 * leaves them out before it saves.
	 *
	 * @param ClustersDocument $doc
	 * @return array<int,array{0:string,1:array<int,string|int>}> One problem, or none
	 */
	public static function wordErrors( ClustersDocument $doc ): array {
		$paths = $doc->getWordPaths();
		return $paths ? [ [ 'benangmerah-validation-words', [ count( $paths ), $paths[0] ] ] ] : [];
	}

	/**
	 * A result saved on the wiki says why the engine held a proposal back from
	 * quotes in no more words than read_first, since anyone who may read the
	 * wiki may read the page, its history and the API; the reasons are kept for
	 * curators apart from it. importClusters.php puts read_first in their place
	 * before it saves (see ClustersDocument::withoutReasons()).
	 *
	 * @param ClustersDocument $doc
	 * @return array<int,array{0:string,1:array<int,string|int>}> One problem, or none
	 */
	public static function reasonErrors( ClustersDocument $doc ): array {
		$paths = $doc->getReasonPaths();
		return $paths ? [ [ 'benangmerah-validation-reasons', [ count( $paths ), $paths[0] ] ] ] : [];
	}

	/**
	 * Rules beyond the schema. Assumes the result already matches the schema.
	 *
	 * @param ClustersDocument $doc
	 * @return array<int,array{0:string,1:array<int,string|int>}>
	 */
	public static function ruleErrors( ClustersDocument $doc ): array {
		$errors = [];
		$groupIds = [];
		$seen = [];
		$grouped = 0;
		foreach ( $doc->getGroups() as $group ) {
			$id = (string)$group->id;
			if ( isset( $groupIds[$id] ) ) {
				$errors[] = [ 'benangmerah-validation-group-id', [ $id ] ];
			}
			$groupIds[$id] = true;
			$members = $group->members;
			$grouped += count( $members );
			if ( $group->size !== count( $members ) ) {
				$errors[] = [ 'benangmerah-validation-size', [ $id, $group->size, count( $members ) ] ];
			}
			if ( isset( $group->keyword_langs ) && count( $group->keyword_langs ) !== count( $group->keywords ) ) {
				$errors[] = [ 'benangmerah-validation-keyword-langs',
					[ $id, count( $group->keywords ), count( $group->keyword_langs ) ] ];
			}
			foreach ( $members as $responseId ) {
				if ( isset( $seen[$responseId] ) ) {
					$errors[] = [ 'benangmerah-validation-repeated', [ $responseId ] ];
				}
				$seen[$responseId] = true;
			}
		}
		$unique = $doc->getUnique();
		foreach ( $unique as $excerpt ) {
			if ( isset( $seen[$excerpt->response_id] ) ) {
				$errors[] = [ 'benangmerah-validation-repeated', [ $excerpt->response_id ] ];
			}
			$seen[$excerpt->response_id] = true;
			$closest = $excerpt->closest_group->id ?? null;
			if ( $closest !== null && !isset( $groupIds[$closest] ) ) {
				$errors[] = [ 'benangmerah-validation-closest-unknown', [ $excerpt->response_id, $closest ] ];
			}
		}
		foreach ( $doc->getMoved() as $responseId => $place ) {
			if ( $doc->getPlace( (string)$responseId ) !== $place ) {
				$errors[] = [ 'benangmerah-validation-moved', [ (string)$responseId, $place ] ];
			}
		}
		foreach ( $doc->getNew() as $responseId ) {
			if ( $doc->getPlace( $responseId ) === null ) {
				$errors[] = [ 'benangmerah-validation-new', [ $responseId ] ];
			}
		}
		foreach ( $doc->getGroups() as $group ) {
			$suggested = ClustersDocument::getSuggested( $group );
			foreach ( $suggested as $responseId ) {
				$place = $doc->getPlace( $responseId );
				if ( $place === null || $place === (string)$group->id ) {
					$errors[] = [ 'benangmerah-validation-suggested', [ (string)$group->id, $responseId ] ];
				}
			}
			foreach ( ClustersDocument::getDeclined( $group ) as $responseId ) {
				$place = $doc->getPlace( $responseId );
				if ( $place === null || $place === (string)$group->id || in_array( $responseId, $suggested, true ) ) {
					$errors[] = [ 'benangmerah-validation-declined', [ (string)$group->id, $responseId ] ];
				}
			}
		}
		$listed = [];
		foreach ( $doc->getUncarried() as $entry ) {
			$id = (string)$entry->group;
			if ( $doc->getGroup( $id ) ) {
				$errors[] = [ 'benangmerah-validation-uncarried-group', [ $id ] ];
			}
			if ( isset( $listed[$id] ) ) {
				$errors[] = [ 'benangmerah-validation-uncarried-repeated', [ $id ] ];
			}
			$listed[$id] = true;
			foreach ( is_array( $entry->proposals ?? null ) ? $entry->proposals : [] as $responseId ) {
				if ( is_string( $responseId ) && $doc->getPlace( $responseId ) === null ) {
					$errors[] = [ 'benangmerah-validation-uncarried-proposal', [ $id, $responseId ] ];
				}
			}
		}
		foreach ( $doc->getGroups() as $group ) {
			foreach ( $group->representatives as $excerpt ) {
				if ( isset( $excerpt->closest_group ) ) {
					$errors[] = [
						'benangmerah-validation-closest-quoted', [ $excerpt->response_id, (string)$group->id ],
					];
				}
			}
			if ( isset( $group->member_details ) ) {
				$named = array_map( 'strval', array_keys( get_object_vars( $group->member_details ) ) );
				if ( count( $named ) !== count( $group->members )
					|| array_diff( $named, $group->members ) || array_diff( $group->members, $named )
				) {
					$errors[] = [ 'benangmerah-validation-member-details', [ (string)$group->id ] ];
				}
			}
		}
		$empty = [];
		$flagged = [];
		foreach ( $doc->getFlags() as $flag ) {
			$flagged[$flag->response_id] = true;
			if ( in_array( 'empty', $flag->reasons, true ) ) {
				$empty[$flag->response_id] = true;
			}
			if ( in_array( ClustersDocument::READ_FIRST, $flag->reasons, true )
				&& ( array_intersect( ClustersDocument::SCREENING, $flag->reasons ) || isset( $flag->detail ) )
			) {
				$errors[] = [ 'benangmerah-validation-read-first', [ (string)$flag->response_id ] ];
			}
		}
		foreach ( array_keys( $empty ) as $responseId ) {
			if ( isset( $seen[$responseId] ) ) {
				$errors[] = [ 'benangmerah-validation-empty-listed', [ (string)$responseId ] ];
			}
		}

		$expected = [
			'responses_grouped' => $grouped,
			'responses_unique' => count( $unique ),
			'responses_total' => $grouped + count( $unique ) + count( $empty ),
			'responses_flagged' => count( $flagged ),
		];
		foreach ( $expected as $field => $count ) {
			if ( $doc->getCount( $field ) !== $count ) {
				$errors[] = [ 'benangmerah-validation-summary', [ $field, $doc->getCount( $field ), $count ] ];
			}
		}

		foreach ( $doc->getNeighbours() as $responseId => $pointers ) {
			$responseId = (string)$responseId;
			if ( !isset( $seen[$responseId] ) ) {
				$errors[] = [ 'benangmerah-validation-neighbours-unplaced', [ $responseId ] ];
			}
			$named = [];
			foreach ( $pointers as $pointer ) {
				$other = (string)$pointer->response_id;
				if ( $other === $responseId ) {
					$errors[] = [ 'benangmerah-validation-neighbours-self', [ $responseId ] ];
				} elseif ( !isset( $seen[$other] ) ) {
					$errors[] = [ 'benangmerah-validation-neighbours-unknown', [ $responseId, $other ] ];
				} elseif ( isset( $named[$other] ) ) {
					$errors[] = [ 'benangmerah-validation-neighbours-repeated', [ $responseId, $other ] ];
				}
				$named[$other] = true;
			}
		}

		foreach ( $doc->getGroups() as $group ) {
			$id = (string)$group->id;
			$status = ClustersDocument::getStatus( $group );
			$into = $group->curation->merged_into ?? null;
			if ( $status === 'merged' && $into === null ) {
				$errors[] = [ 'benangmerah-validation-merge-missing', [ $id ] ];
			} elseif ( $status !== 'merged' && $into !== null ) {
				$errors[] = [ 'benangmerah-validation-merge-unexpected', [ $id, $status ] ];
			} elseif ( $status === 'merged' ) {
				$target = $doc->getGroup( $into );
				if ( !$target || $into === $id || ClustersDocument::getStatus( $target ) === 'merged' ) {
					$errors[] = [ 'benangmerah-validation-merge-target', [ $id, $into ] ];
				}
			}
		}
		return $errors;
	}
}
