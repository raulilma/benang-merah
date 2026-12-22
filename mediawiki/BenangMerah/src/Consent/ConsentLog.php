<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Consent;

use ManualLogEntry;
use MediaWiki\Extension\BenangMerah\DecisionCache;
use MediaWiki\Title\Title;
use MediaWiki\User\UserIdentity;
use Wikimedia\Rdbms\IConnectionProvider;
use Wikimedia\Timestamp\ConvertibleTimestamp;

/**
 * The curators' records of consent given outside the wiki, such as a parent's
 * or guardian's, of consent withdrawn, and that a writer is 18 or over. Each
 * record is an entry in the Benang Merah log, with the curator's reason. Only
 * users with the benangmerah-consent right can read that log
 * ($wgLogRestrictions; see Rights), since a guardian's consent says that a
 * writer is under 18, and the record of 18 or over says that a writer is not.
 *
 * Records are kept by page id, so they stay with a proposal whose page is
 * moved. The latest record for a page is the one that counts, and a no that
 * the page says later ends a record of consent (see ConsentRule::endsRecord()).
 */
class ConsentLog {

	public const TYPE = 'benangmerah';

	private IConnectionProvider $dbProvider;

	private ?DecisionCache $decisions;

	/**
	 * @param IConnectionProvider $dbProvider
	 * @param DecisionCache|null $decisions What the views keep of the results, which a
	 *  record changes
	 */
	public function __construct( IConnectionProvider $dbProvider, ?DecisionCache $decisions = null ) {
		$this->dbProvider = $dbProvider;
		$this->decisions = $decisions;
	}

	/**
	 * Write a record. It is not sent to recent changes, so only the log,
	 * which only users with the benangmerah-consent right can read, shows it. What the views keep of the results
	 * that name the page goes, so that their counts follow the record at once.
	 *
	 * @param UserIdentity $curator Who records it
	 * @param Title $page The proposal's page
	 * @param string $record ConsentRule::RECORD_CONSENT, ConsentRule::RECORD_WITHDRAW,
	 *  GuardianRecord::RECORD, GuardianRecord::RECORD_ADULT or
	 *  GuardianRecord::RECORD_WITHDRAW
	 * @param string $reason The curator's reason
	 * @return int The id of the log entry
	 */
	public function record( UserIdentity $curator, Title $page, string $record, string $reason ): int {
		$entry = new ManualLogEntry( self::TYPE, $record );
		$entry->setPerformer( $curator );
		$entry->setTarget( $page );
		$entry->setComment( $reason );
		$id = $entry->insert();
		$this->decisions?->purgePages( [ $page->getArticleID() ] );
		return $id;
	}

	/**
	 * @param int[] $pageIds
	 * @return array<int,array{0:string,1:string}> The latest record of each page that has
	 *  one, by page id: ConsentRule::RECORD_CONSENT or ConsentRule::RECORD_WITHDRAW, and
	 *  when it was made, in 14 digits. Hiding a record in the log does not change what it
	 *  says; a curator records the opposite instead.
	 */
	public function getLatest( array $pageIds ): array {
		return $this->latest( $pageIds, [ ConsentRule::RECORD_CONSENT, ConsentRule::RECORD_WITHDRAW ] );
	}

	/**
	 * @param int[] $pageIds
	 * @return array<int,string> The latest record of each page that has one, by page id,
	 *  among those that answer whether it needs a guardian's agreement:
	 *  GuardianRecord::RECORD, GuardianRecord::RECORD_ADULT or
	 *  GuardianRecord::RECORD_WITHDRAW, which takes back either of the others
	 */
	public function getLatestGuardian( array $pageIds ): array {
		return array_map( static fn ( array $record ) => $record[0], $this->latest(
			$pageIds,
			[ GuardianRecord::RECORD, GuardianRecord::RECORD_ADULT, GuardianRecord::RECORD_WITHDRAW ]
		) );
	}

	/**
	 * @param int[] $pageIds
	 * @param string[] $actions
	 * @return array<int,array{0:string,1:string}> The latest of these records for each
	 *  page, by page id, and when it was made, in 14 digits
	 */
	private function latest( array $pageIds, array $actions ): array {
		$pageIds = array_values( array_unique( array_filter( $pageIds ) ) );
		if ( !$pageIds ) {
			return [];
		}
		$rows = $this->dbProvider->getReplicaDatabase()->newSelectQueryBuilder()
			->select( [ 'log_page', 'log_action', 'log_timestamp' ] )
			->from( 'logging' )
			->where( [
				'log_type' => self::TYPE,
				'log_action' => $actions,
				'log_page' => $pageIds,
			] )
			->orderBy( [ 'log_timestamp', 'log_id' ] )
			->caller( __METHOD__ )
			->fetchResultSet();
		$latest = [];
		foreach ( $rows as $row ) {
			$latest[(int)$row->log_page] = [
				(string)$row->log_action,
				(string)ConvertibleTimestamp::convert( TS_MW, $row->log_timestamp ),
			];
		}
		return $latest;
	}
}
