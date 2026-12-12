<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Consent;

use Wikimedia\Rdbms\IConnectionProvider;

/**
 * What each revision of a proposal page answered when it was saved: whether
 * it put its page in the consent category and in the opt-out category. A
 * revision's answer is recorded once, as its save renders it (see
 * AnswerRecorder), and never changes after, so a later change to a template
 * cannot change what an old revision said.
 *
 * Answers are kept in the benangmerah_answer table, one row for each revision
 * and category, by the category's name: when a setting names another
 * category, the answers recorded for the old one do not count for it.
 *
 * update.php makes the table and notes the newest revision the wiki had then
 * (see SchemaHooks). Every revision after it is recorded when it is saved; a
 * revision up to it was saved before Benang Merah recorded anything, so only
 * for those is the answer read with the templates as they are now, unless
 * recordConsentAnswers.php filled it in. Until update.php has run, nothing is
 * recorded and every revision counts as saved before.
 */
class RevisionAnswers {

	public const TABLE = 'benangmerah_answer';

	/** The key in the updatelog table under which update.php notes the newest revision it saw. */
	public const START_KEY = 'BenangMerah-answers-start';

	private IConnectionProvider $dbProvider;

	/** @var int|null|false The newest revision saved before answers were recorded; false until read */
	private $start = false;

	/** @var array<int,array<string,bool>> Answers read so far, by revision id and category */
	private array $read = [];

	/** @var array<int,array<string,true>> What was asked and found missing, by revision id and category */
	private array $missing = [];

	/**
	 * @param IConnectionProvider $dbProvider
	 */
	public function __construct( IConnectionProvider $dbProvider ) {
		$this->dbProvider = $dbProvider;
	}

	/**
	 * @return int|null The newest revision the wiki had when update.php made the table, or
	 *  null when update.php has not made it yet
	 */
	public function getStart(): ?int {
		if ( $this->start === false ) {
			$row = $this->dbProvider->getReplicaDatabase()->newSelectQueryBuilder()
				->select( 'ul_value' )
				->from( 'updatelog' )
				->where( [ 'ul_key' => self::START_KEY ] )
				->caller( __METHOD__ )
				->fetchRow();
			$this->start = $row ? (int)$row->ul_value : null;
		}
		return $this->start;
	}

	/**
	 * @param int $revId
	 * @return bool Whether the revision was saved before Benang Merah recorded answers,
	 *  so that its answer may be read with the templates as they are now
	 */
	public function savedBefore( int $revId ): bool {
		$start = $this->getStart();
		return $start === null || $revId <= $start;
	}

	/**
	 * @param int[] $revIds
	 * @param string[] $categories DB keys of categories, without the namespace
	 * @return array<int,array<string,bool>> The recorded answers among these, by revision
	 *  id and category: whether the revision put its page in the category
	 */
	public function get( array $revIds, array $categories ): array {
		$categories = array_values( array_unique( array_filter( array_map( 'strval', $categories ) ) ) );
		$revIds = array_values( array_unique( array_filter( array_map( 'intval', $revIds ) ) ) );
		if ( !$categories || !$revIds || $this->getStart() === null ) {
			return [];
		}
		$unread = [];
		foreach ( $revIds as $revId ) {
			foreach ( $categories as $category ) {
				if ( !isset( $this->read[$revId][$category] ) && !isset( $this->missing[$revId][$category] ) ) {
					$unread[$revId] = $revId;
				}
			}
		}
		if ( $unread ) {
			$dbr = $this->dbProvider->getReplicaDatabase();
			foreach ( array_chunk( array_values( $unread ), 500 ) as $chunk ) {
				$rows = $dbr->newSelectQueryBuilder()
					->select( [ 'bma_rev', 'bma_category', 'bma_member' ] )
					->from( self::TABLE )
					->where( [ 'bma_rev' => $chunk, 'bma_category' => $categories ] )
					->caller( __METHOD__ )
					->fetchResultSet();
				foreach ( $rows as $row ) {
					$this->read[(int)$row->bma_rev][(string)$row->bma_category] = (bool)(int)$row->bma_member;
				}
			}
			foreach ( $unread as $revId ) {
				foreach ( $categories as $category ) {
					if ( !isset( $this->read[$revId][$category] ) ) {
						$this->missing[$revId][$category] = true;
					}
				}
			}
		}
		$answers = [];
		foreach ( $revIds as $revId ) {
			foreach ( $categories as $category ) {
				if ( isset( $this->read[$revId][$category] ) ) {
					$answers[$revId][$category] = $this->read[$revId][$category];
				}
			}
		}
		return $answers;
	}

	/**
	 * @param int[] $revIds
	 * @param string[] $categories DB keys of categories, without the namespace
	 * @return int[] Those of the revisions that miss an answer for any of the categories,
	 *  read from the database each time, for recordConsentAnswers.php
	 */
	public function unrecorded( array $revIds, array $categories ): array {
		$categories = array_values( array_unique( array_filter( array_map( 'strval', $categories ) ) ) );
		$revIds = array_values( array_unique( array_filter( array_map( 'intval', $revIds ) ) ) );
		if ( !$categories || !$revIds || $this->getStart() === null ) {
			return $revIds;
		}
		$found = [];
		$rows = $this->dbProvider->getReplicaDatabase()->newSelectQueryBuilder()
			->select( [ 'bma_rev', 'bma_category' ] )
			->from( self::TABLE )
			->where( [ 'bma_rev' => $revIds, 'bma_category' => $categories ] )
			->caller( __METHOD__ )
			->fetchResultSet();
		foreach ( $rows as $row ) {
			$found[(int)$row->bma_rev][(string)$row->bma_category] = true;
		}
		return array_values( array_filter(
			$revIds,
			static fn ( int $revId ) => count( $found[$revId] ?? [] ) < count( $categories )
		) );
	}

	/**
	 * Record what a revision answered. An answer already recorded is kept: the
	 * first one is the revision's own, from when it was saved.
	 *
	 * @param int $revId
	 * @param array<string,bool> $answers By category DB key: whether the revision put its
	 *  page in the category
	 */
	public function record( int $revId, array $answers ): void {
		if ( $revId <= 0 || !$answers || $this->getStart() === null ) {
			return;
		}
		$rows = [];
		foreach ( $answers as $category => $member ) {
			$rows[] = [ 'bma_rev' => $revId, 'bma_category' => (string)$category, 'bma_member' => $member ? 1 : 0 ];
		}
		$this->dbProvider->getPrimaryDatabase()->newInsertQueryBuilder()
			->insertInto( self::TABLE )
			->ignore()
			->rows( $rows )
			->caller( __METHOD__ )
			->execute();
		// The next read goes to the database again, which now holds the first answer.
		unset( $this->read[$revId], $this->missing[$revId] );
	}

	/**
	 * @param string[] $names DB keys of the categories a revision puts its page in
	 * @param string[] $categories DB keys of the categories to answer for
	 * @return array<string,bool> For each of $categories, whether it is among $names
	 */
	public static function membership( array $names, array $categories ): array {
		$names = array_flip( array_map( 'strval', $names ) );
		$answers = [];
		foreach ( $categories as $category ) {
			$category = (string)$category;
			if ( $category !== '' ) {
				$answers[$category] = isset( $names[$category] );
			}
		}
		return $answers;
	}
}
