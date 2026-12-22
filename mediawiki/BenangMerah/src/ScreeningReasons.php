<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Json\FormatJson;
use stdClass;
use Wikimedia\Rdbms\IConnectionProvider;

/**
 * Why the engine held proposals back from quotes, kept only for users with
 * the benangmerah-consent right (see Rights).
 *
 * The engine flags a proposal that seems to hold personal data or a link, has
 * a word from the community's needs_care list, or is in a script it cannot
 * check word by word, so that a person reads it before anyone quotes it. A
 * wiki's copy of a result says only read_first in place of those reasons (see
 * ClustersDocument::withoutReasons()): a page can be read by anyone who may
 * read the wiki, through action=raw, the API, its old revisions, search and
 * dumps, and a list of where such words are is not for everyone. The reasons,
 * with the engine's note, are kept here instead, in the benangmerah_screening
 * table: one row for each result page, which no page, revision, log, search
 * index or XML dump holds, and only their view of a result reads.
 *
 * importClusters.php writes the reasons of each result it imports, and a save
 * of a result that still carries them, such as one imported before the wiki
 * kept them apart, moves them here. They go when the result page is deleted.
 */
class ScreeningReasons {

	public const TABLE = 'benangmerah_screening';

	private IConnectionProvider $dbProvider;

	/**
	 * @param IConnectionProvider $dbProvider
	 */
	public function __construct( IConnectionProvider $dbProvider ) {
		$this->dbProvider = $dbProvider;
	}

	/**
	 * Keep the reasons of a result page, in place of those kept before.
	 *
	 * @param int $resultPageId
	 * @param array<string,stdClass> $reasons As ClustersDocument::getScreeningReasons()
	 *  gives them; none forgets those kept before
	 */
	public function record( int $resultPageId, array $reasons ): void {
		if ( $resultPageId <= 0 ) {
			return;
		}
		if ( !$reasons ) {
			$this->forget( $resultPageId );
			return;
		}
		$this->dbProvider->getPrimaryDatabase()->newReplaceQueryBuilder()
			->replaceInto( self::TABLE )
			->uniqueIndexFields( [ 'bms_page' ] )
			->row( [
				'bms_page' => $resultPageId,
				'bms_flags' => FormatJson::encode( (object)$reasons, false, FormatJson::UTF8_OK ),
			] )
			->caller( __METHOD__ )
			->execute();
	}

	/**
	 * @param int $resultPageId
	 * @return array<string,stdClass> The reasons kept for the result page, by response
	 *  id: objects with reasons, a list of strings, and detail, the engine's note, when
	 *  it wrote one; empty when none are kept
	 */
	public function get( int $resultPageId ): array {
		if ( $resultPageId <= 0 ) {
			return [];
		}
		$blob = $this->dbProvider->getReplicaDatabase()->newSelectQueryBuilder()
			->select( 'bms_flags' )
			->from( self::TABLE )
			->where( [ 'bms_page' => $resultPageId ] )
			->caller( __METHOD__ )
			->fetchField();
		$data = is_string( $blob ) ? json_decode( $blob ) : null;
		$out = [];
		foreach ( $data instanceof stdClass ? get_object_vars( $data ) : [] as $responseId => $found ) {
			$reasons = $found instanceof stdClass && is_array( $found->reasons ?? null )
				? array_values( array_filter( $found->reasons, 'is_string' ) )
				: [];
			if ( !$reasons ) {
				continue;
			}
			$kept = (object)[ 'reasons' => $reasons ];
			if ( is_string( $found->detail ?? null ) ) {
				$kept->detail = $found->detail;
			}
			$out[(string)$responseId] = $kept;
		}
		return $out;
	}

	/**
	 * @param int $resultPageId
	 */
	public function forget( int $resultPageId ): void {
		$this->dbProvider->getPrimaryDatabase()->newDeleteQueryBuilder()
			->deleteFrom( self::TABLE )
			->where( [ 'bms_page' => $resultPageId ] )
			->caller( __METHOD__ )
			->execute();
	}
}
