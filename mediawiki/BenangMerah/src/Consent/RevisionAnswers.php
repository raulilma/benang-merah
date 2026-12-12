<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Consent;

use MediaWiki\Extension\BenangMerah\DecisionCache;
use Wikimedia\Rdbms\IConnectionProvider;

/**
 * What each revision of a proposal page answered when it was saved: whether
 * it put its page in the consent category and in the opt-out category, and
 * whether the age band it gave was 18 or over (see AgeBands). A revision's
 * answer is recorded once, as its save renders it (see AnswerRecorder), and
 * never changes after, so a later change to a template cannot change what an
 * old revision said.
 *
 * Answers are kept in the benangmerah_answer table, one row for each revision
 * and category, by the category's name: when a setting names another
 * category, the answers recorded for the old one do not count for it. The age
 * band's answer is the same on each row of a revision: only whether it was 18
 * or over is kept, never the band itself. A row recorded before Benang Merah
 * recorded age bands has none, and recordConsentAnswers.php fills it in.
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

	/** @var array<int,bool|null> Age band answers read so far, by revision id; null when there is none */
	private array $adult = [];

	private ?DecisionCache $decisions;

	/**
	 * @param IConnectionProvider $dbProvider
	 * @param DecisionCache|null $decisions What the views keep of the results, which an
	 *  answer recorded here may change
	 */
	public function __construct( IConnectionProvider $dbProvider, ?DecisionCache $decisions = null ) {
		$this->dbProvider = $dbProvider;
		$this->decisions = $decisions;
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
	 * @return array<int,bool> The recorded age band answers among these, by revision id:
	 *  whether the revision gave an age band of 18 or over when it was saved. A
	 *  revision without one, as one recorded before Benang Merah recorded age bands,
	 *  is not among them.
	 */
	public function getAdult( array $revIds ): array {
		$revIds = array_values( array_unique( array_filter( array_map( 'intval', $revIds ) ) ) );
		if ( !$revIds || $this->getStart() === null ) {
			return [];
		}
		$unread = array_values( array_filter(
			$revIds,
			fn ( int $revId ) => !array_key_exists( $revId, $this->adult )
		) );
		if ( $unread ) {
			$dbr = $this->dbProvider->getReplicaDatabase();
			foreach ( array_chunk( $unread, 500 ) as $chunk ) {
				foreach ( $chunk as $revId ) {
					$this->adult[$revId] = null;
				}
				$rows = $dbr->newSelectQueryBuilder()
					->select( [ 'bma_rev', 'bma_adult' ] )
					->from( self::TABLE )
					->where( [ 'bma_rev' => $chunk ] )
					->andWhere( $dbr->expr( 'bma_adult', '!=', null ) )
					->caller( __METHOD__ )
					->fetchResultSet();
				foreach ( $rows as $row ) {
					// Each row of a revision holds the same answer; should two ever differ,
					// the one that asks for a guardian's record wins.
					$revId = (int)$row->bma_rev;
					$this->adult[$revId] = ( $this->adult[$revId] ?? true ) && (bool)(int)$row->bma_adult;
				}
			}
		}
		$answers = [];
		foreach ( $revIds as $revId ) {
			if ( $this->adult[$revId] !== null ) {
				$answers[$revId] = $this->adult[$revId];
			}
		}
		return $answers;
	}

	/**
	 * What is missing for each of these revisions, read from the database each
	 * time, for recordConsentAnswers.php.
	 *
	 * @param int[] $revIds
	 * @param string[] $categories DB keys of categories, without the namespace
	 * @return array<int,array{answers:bool,adult:bool,rows:bool}> For each revision that
	 *  misses anything, by revision id: whether it misses an answer for any of the
	 *  categories, whether it misses the age band's answer, and whether anything at
	 *  all is recorded for it
	 */
	public function unrecorded( array $revIds, array $categories ): array {
		$categories = array_values( array_unique( array_filter( array_map( 'strval', $categories ) ) ) );
		$revIds = array_values( array_unique( array_filter( array_map( 'intval', $revIds ) ) ) );
		$found = [];
		$adult = [];
		if ( $revIds && $this->getStart() !== null ) {
			$rows = $this->dbProvider->getReplicaDatabase()->newSelectQueryBuilder()
				->select( [ 'bma_rev', 'bma_category', 'bma_adult' ] )
				->from( self::TABLE )
				->where( [ 'bma_rev' => $revIds ] )
				->caller( __METHOD__ )
				->fetchResultSet();
			foreach ( $rows as $row ) {
				$found[(int)$row->bma_rev][(string)$row->bma_category] = true;
				if ( $row->bma_adult !== null ) {
					$adult[(int)$row->bma_rev] = true;
				}
			}
		}
		$missing = [];
		foreach ( $revIds as $revId ) {
			$answers = count( array_intersect_key( $found[$revId] ?? [], array_flip( $categories ) ) )
				< count( $categories );
			if ( $answers || !isset( $adult[$revId] ) ) {
				$missing[$revId] = [
					'answers' => $answers,
					'adult' => !isset( $adult[$revId] ),
					'rows' => isset( $found[$revId] ),
				];
			}
		}
		return $missing;
	}

	/**
	 * What recordConsentAnswers.php reads, with the templates as they are now,
	 * for a revision that misses something: only what nothing else can tell,
	 * which is the answers of a revision saved before Benang Merah recorded
	 * them and the age band of one recorded before it recorded age bands, and
	 * anything of a revision that was named. A revision saved since answers are
	 * recorded that has no answer otherwise is skipped: the views count it as
	 * unreadable, and reading it now would let a template changed since answer
	 * for it.
	 *
	 * @param array{answers:bool,adult:bool,rows:bool} $missing What it misses (see unrecorded())
	 * @param bool $savedBefore Whether it was saved before Benang Merah recorded answers
	 * @param bool $named Whether it, or its page, was named to be read now
	 * @param bool $hasAnswers Whether its answers are known without reading it, from the
	 *  revision before it when it holds what that one held
	 * @param bool $hasAdult Whether its age band's answer is known without reading it
	 * @return array{answers:bool,adult:bool,skipped:bool} Whether to read its answers, and
	 *  its age band's answer, and whether it lacks an answer that may not be read now
	 */
	public static function toRead(
		array $missing, bool $savedBefore, bool $named, bool $hasAnswers, bool $hasAdult
	): array {
		$answers = $missing['answers'] && !$hasAnswers;
		$adult = !$hasAdult;
		$skipped = !$savedBefore && !$named && ( $answers || ( $adult && !$missing['rows'] ) );
		if ( $skipped ) {
			// A revision with nothing recorded gets its answers all at once, or none of
			// them; the rows of one recorded before age bands were still get the age band.
			$answers = false;
			$adult = $adult && $missing['rows'];
		}
		return [ 'answers' => $answers, 'adult' => $adult, 'skipped' => $skipped ];
	}

	/**
	 * Record what a revision answered. An answer already recorded is kept: the
	 * first one is the revision's own, from when it was saved.
	 *
	 * @param int $revId
	 * @param array<string,bool> $answers By category DB key: whether the revision put its
	 *  page in the category
	 * @param bool $adult Whether the revision gave an age band of 18 or over, which goes on
	 *  each row recorded here
	 */
	public function record( int $revId, array $answers, bool $adult ): void {
		if ( $revId <= 0 || !$answers || $this->getStart() === null ) {
			return;
		}
		$rows = [];
		foreach ( $answers as $category => $member ) {
			$rows[] = [
				'bma_rev' => $revId,
				'bma_category' => (string)$category,
				'bma_member' => $member ? 1 : 0,
				'bma_adult' => $adult ? 1 : 0,
			];
		}
		$this->dbProvider->getPrimaryDatabase()->newInsertQueryBuilder()
			->insertInto( self::TABLE )
			->ignore()
			->rows( $rows )
			->caller( __METHOD__ )
			->execute();
		// The next read goes to the database again, which now holds the first answer.
		unset( $this->read[$revId], $this->missing[$revId], $this->adult[$revId] );
		$this->purge( $revId );
	}

	/**
	 * Record the age band's answer on the rows of a revision recorded before
	 * Benang Merah recorded age bands, for recordConsentAnswers.php. A row that
	 * has one keeps it.
	 *
	 * @param int $revId
	 * @param bool $adult Whether the revision gave an age band of 18 or over
	 */
	public function recordAdult( int $revId, bool $adult ): void {
		if ( $revId <= 0 || $this->getStart() === null ) {
			return;
		}
		$this->dbProvider->getPrimaryDatabase()->newUpdateQueryBuilder()
			->update( self::TABLE )
			->set( [ 'bma_adult' => $adult ? 1 : 0 ] )
			->where( [ 'bma_rev' => $revId, 'bma_adult' => null ] )
			->caller( __METHOD__ )
			->execute();
		unset( $this->adult[$revId] );
		$this->purge( $revId );
	}

	/**
	 * What the views keep of the results that name the revision's page goes, since
	 * its answers may change whether that proposal is used.
	 *
	 * @param int $revId
	 */
	private function purge( int $revId ): void {
		if ( !$this->decisions ) {
			return;
		}
		$pageId = $this->dbProvider->getPrimaryDatabase()->newSelectQueryBuilder()
			->select( 'rev_page' )
			->from( 'revision' )
			->where( [ 'rev_id' => $revId ] )
			->caller( __METHOD__ )
			->fetchField();
		if ( $pageId ) {
			$this->decisions->purgePages( [ (int)$pageId ] );
		}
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
