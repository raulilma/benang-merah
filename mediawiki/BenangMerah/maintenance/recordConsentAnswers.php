<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Maintenance;

use MediaWiki\Extension\BenangMerah\Consent\AgeBands;
use MediaWiki\Extension\BenangMerah\Consent\ConsentHistory;
use MediaWiki\Extension\BenangMerah\Consent\RevisionAnswers;
use MediaWiki\Extension\BenangMerah\ProposalPolicy;
use MediaWiki\Extension\BenangMerah\ProposalRule;
use MediaWiki\Maintenance\Maintenance;
use MediaWiki\Revision\RevisionRecord;
use MediaWiki\Title\Title;

// @codeCoverageIgnoreStart
$IP = getenv( 'MW_INSTALL_PATH' );
if ( $IP === false ) {
	$IP = __DIR__ . '/../../..';
}
require_once "$IP/maintenance/Maintenance.php";
// @codeCoverageIgnoreEnd

/**
 * Record what each revision of the proposal pages answered, for the revisions
 * that have no answer yet (see RevisionAnswers): whether it put its page in the
 * consent and opt-out categories, and whether the age band it gave was 18 or
 * over. Benang Merah records every revision as it is saved; this is for what
 * that could not record.
 *
 * By default it reads, with the templates as they are now, only what nothing
 * else can tell: the answers of the revisions saved before update.php made the
 * table for them, and the age band of the revisions recorded before Benang
 * Merah recorded age bands. Each answer is kept from then on, so run this right
 * after update.php, before anyone changes the response template. A revision
 * saved since that has no answer, as when its update failed, is left without
 * one, unless it holds what the revision before it held, such as the one
 * MediaWiki adds when a page is protected, which gets that revision's answer:
 * reading it now would let a template changed since then answer for it, so
 * the views count it as unreadable, and so does this script.
 *
 * The pages of an XML import, or of a namespace newly added to
 * $wgBenangMerahProposalNamespaces, can have revisions saved since then that
 * never got an answer. Name them with --pages or --revisions, right after the
 * import or the change of setting, before anyone changes a template: their
 * revisions without an answer are read with the templates as they are now,
 * after a warning that says so, and keep that answer.
 *
 * An answer already recorded is never changed. A revision whose text is
 * hidden, or that was suppressed, is never read: it keeps no answer, and a yes
 * that depends on it is not confirmed.
 *
 * Usage: php maintenance/run.php BenangMerah:recordConsentAnswers [--batch-size 100]
 *   [--pages FILE] [--revisions ID,ID,...]
 */
class RecordConsentAnswers extends Maintenance {

	private RevisionAnswers $answers;

	private ConsentHistory $history;

	private AgeBands $ageBands;

	/** @var string[] DB keys of the consent and opt-out categories */
	private array $categories = [];

	/** @var array<int,array{answers:array<string,bool>,adult:?bool}> What was recorded for the page, by revision id */
	private array $done = [];

	/** @var array<string,int> What this run did, by kind */
	private array $counts = [
		'pages' => 0,
		'recorded' => 0,
		'hidden' => 0,
		'unreadable' => 0,
		'newer' => 0,
		'read-now' => 0,
	];

	public function __construct() {
		parent::__construct();
		$this->addDescription(
			'Record whether each revision of the proposal pages was in the consent and opt-out categories, ' .
			'and whether the age band it gave was 18 or over, where Benang Merah could not record that as ' .
			'it was saved. By default only revisions saved before it recorded answers are read, with the ' .
			'templates as they are now, so run this right after update.php.'
		);
		$this->addOption(
			'pages',
			'A file with the title of one page per line, such as the pages of an XML import or of a newly ' .
				'added proposal namespace: every revision of them without an answer is read with the templates ' .
				'as they are now, even one saved after Benang Merah began recording answers.',
			false,
			true
		);
		$this->addOption(
			'revisions',
			'Revision ids, separated by commas, to read the same way.',
			false,
			true
		);
		$this->setBatchSize( 100 );
		$this->requireExtension( 'BenangMerah' );
	}

	/** @inheritDoc */
	public function execute() {
		$services = $this->getServiceContainer();
		$this->answers = $services->get( 'BenangMerah.RevisionAnswers' );
		if ( $this->answers->getStart() === null ) {
			$this->fatalError( 'Run update.php first: it makes the table where the answers are kept.' );
		}
		/** @var ProposalPolicy $policy */
		$policy = $services->get( 'BenangMerah.ProposalPolicy' );
		$problems = array_merge( $policy->getPages()->getProblems(), $policy->getConsent()->getProblems() );
		if ( $problems ) {
			$why = [ 'A setting is not usable, so nothing was recorded:' ];
			foreach ( $problems as $problem ) {
				$why[] = wfMessage( $problem )->text();
			}
			$this->fatalError( implode( "\n", $why ) );
		}
		$consent = $policy->getConsent();
		$this->categories = array_map(
			static fn ( Title $category ) => $category->getDBkey(),
			array_filter( [ $consent->getConsentCategory(), $consent->getOptOutCategory() ] )
		);
		$this->history = $services->get( 'BenangMerah.ConsentHistory' );
		$this->ageBands = $services->get( 'BenangMerah.AgeBands' );
		$namespaces = $policy->getPages()->getNamespaces();
		$batchSize = max( 1, (int)$this->getBatchSize() );

		$listed = $this->hasOption( 'pages' ) || $this->hasOption( 'revisions' );
		if ( $listed ) {
			$this->output( "Warning: the revisions named that have no answer are read with the templates as they " .
				"are now, even those saved after Benang Merah began recording answers, and keep that answer " .
				"for good. Name only revisions whose answers were never recorded, as after an XML import or " .
				"once a namespace is added to the proposal namespaces, and only while the response template, " .
				"and the templates it uses, are as they were when those revisions were saved.\n" );
			foreach ( array_chunk( $this->listed( $namespaces ), $batchSize, true ) as $batch ) {
				foreach ( $batch as $pageId => $revIds ) {
					$this->recordPage( $pageId, $revIds, true, $batchSize );
				}
				$this->waitForReplication();
			}
		} else {
			$lastPage = 0;
			$dbr = $services->getConnectionProvider()->getReplicaDatabase();
			do {
				$pageIds = array_map( 'intval', $dbr->newSelectQueryBuilder()
					->select( 'page_id' )
					->from( 'page' )
					->where( [ 'page_namespace' => $namespaces ] )
					->andWhere( $dbr->expr( 'page_id', '>', $lastPage ) )
					->orderBy( 'page_id' )
					->limit( $batchSize )
					->caller( __METHOD__ )
					->fetchFieldValues() );
				foreach ( $pageIds as $pageId ) {
					$lastPage = $pageId;
					$this->recordPage( $pageId, null, false, $batchSize );
				}
				$this->waitForReplication();
				if ( $pageIds ) {
					$this->output( "Pages read so far: {$this->counts['pages']}; " .
						"revisions recorded: {$this->counts['recorded']}\n" );
				}
			} while ( count( $pageIds ) === $batchSize );
		}

		$counts = $this->counts;
		$this->output( "Done. Pages: {$counts['pages']}. Revisions recorded: {$counts['recorded']}. " .
			"Skipped, hidden or suppressed: {$counts['hidden']}. " .
			"Skipped, saved since Benang Merah records answers, without one: {$counts['newer']}. " .
			"Skipped, could not be read: {$counts['unreadable']}.\n" );
		if ( $counts['read-now'] ) {
			$this->output( "Read with the templates as they are now, though saved since Benang Merah records " .
				"answers: {$counts['read-now']}.\n" );
		}
		if ( $counts['newer'] ) {
			$this->output( 'A revision saved since Benang Merah records answers that has none counts as ' .
				'unreadable, as in the views: its yes is not confirmed and its age band counts as none. If its ' .
				'answer was never recorded, as after an XML import or once a namespace is added to the proposal ' .
				"namespaces, name its page with --pages or the revision with --revisions.\n" );
		}
		if ( $counts['unreadable'] ) {
			$this->output( 'The log of the BenangMerah channel says why each could not be read; ' .
				"run this again once that is fixed.\n" );
		}
	}

	/**
	 * The pages and revisions named with --pages and --revisions. Names that are
	 * not a proposal page, or a revision of one, are said and left out.
	 *
	 * @param int[] $namespaces The proposal namespaces
	 * @return array<int,int[]|null> By page id: the revisions named, or null for every one
	 */
	private function listed( array $namespaces ): array {
		$services = $this->getServiceContainer();
		$listed = [];
		$wrong = [];
		if ( $this->hasOption( 'pages' ) ) {
			$path = (string)$this->getOption( 'pages' );
			$lines = is_readable( $path ) ? file( $path, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES ) : false;
			if ( $lines === false ) {
				$this->fatalError( "Cannot read $path." );
			}
			foreach ( $lines as $line ) {
				$line = trim( $line );
				if ( $line === '' ) {
					continue;
				}
				$page = $services->getTitleFactory()->newFromText( $line );
				if ( !$page || !$page->exists() || !in_array( $page->getNamespace(), $namespaces, true ) ) {
					$wrong[] = $line;
					continue;
				}
				$listed[$page->getArticleID()] = null;
			}
		}
		if ( $this->hasOption( 'revisions' ) ) {
			$revisionLookup = $services->getRevisionLookup();
			foreach ( explode( ',', (string)$this->getOption( 'revisions' ) ) as $id ) {
				$id = trim( $id );
				if ( $id === '' ) {
					continue;
				}
				$revision = ctype_digit( $id ) ? $revisionLookup->getRevisionById( (int)$id ) : null;
				$page = $revision ? $services->getTitleFactory()->newFromPageIdentity( $revision->getPage() ) : null;
				if ( !$page || !in_array( $page->getNamespace(), $namespaces, true ) ) {
					$wrong[] = $id;
					continue;
				}
				$pageId = $page->getArticleID();
				if ( !array_key_exists( $pageId, $listed ) || $listed[$pageId] !== null ) {
					$listed[$pageId][] = (int)$id;
				}
			}
		}
		if ( $wrong ) {
			$this->output( 'Left out, since each names no page in the proposal namespaces, or no revision of one: ' .
				implode( ', ', $wrong ) . "\n" );
		}
		return $listed;
	}

	/**
	 * Record what is missing for the revisions of one page.
	 *
	 * @param int $pageId
	 * @param int[]|null $revIds The revisions to record, or null for every one
	 * @param bool $named Whether the page or the revisions were named, so that a revision
	 *  saved since Benang Merah records answers may be read now
	 * @param int $batchSize
	 */
	private function recordPage( int $pageId, ?array $revIds, bool $named, int $batchSize ): void {
		$this->counts['pages']++;
		$this->done = [];
		if ( $revIds === null ) {
			$revIds = array_map( 'intval', $this->getServiceContainer()->getConnectionProvider()
				->getReplicaDatabase()->newSelectQueryBuilder()
				->select( 'rev_id' )
				->from( 'revision' )
				->where( [ 'rev_page' => $pageId ] )
				->orderBy( 'rev_id' )
				->caller( __METHOD__ )
				->fetchFieldValues() );
		}
		sort( $revIds );
		$revisionLookup = $this->getServiceContainer()->getRevisionLookup();
		foreach ( array_chunk( array_values( array_unique( $revIds ) ), $batchSize ) as $chunk ) {
			foreach ( $this->answers->unrecorded( $chunk, $this->categories ) as $revId => $missing ) {
				$revision = $revisionLookup->getRevisionById( $revId );
				if ( !$revision || ProposalRule::isHidden( $revision->getVisibility() ) ) {
					$this->counts['hidden']++;
					continue;
				}
				$this->recordRevision( $revision, $missing, $named );
			}
		}
	}

	/**
	 * @param RevisionRecord $revision A revision that may be read
	 * @param array{answers:bool,adult:bool,rows:bool} $missing What it misses (see
	 *  RevisionAnswers::unrecorded())
	 * @param bool $named Whether it was named, so that it may be read now even when saved
	 *  since Benang Merah records answers
	 */
	private function recordRevision( RevisionRecord $revision, array $missing, bool $named ): void {
		$revId = (int)$revision->getId();
		$savedBefore = $this->answers->savedBefore( $revId );
		$answers = null;
		$adult = $missing['adult'] ? null : $this->answers->getAdult( [ $revId ] )[$revId] ?? null;
		if ( $adult === null && !$this->ageBands->isRead() ) {
			// With no age band to read, each revision gives none, as when it is saved.
			$adult = false;
		}

		// Since answers are recorded, a revision without one that holds what the revision
		// before it held, as when a page is protected, says what that one said.
		$before = $savedBefore ? null : $this->history->sameContentBefore( $revision );
		if ( $before ) {
			$beforeId = (int)$before->getId();
			$copied = $this->done[$beforeId] ?? [
				'answers' => $this->answers->get( [ $beforeId ], $this->categories )[$beforeId] ?? [],
				'adult' => $this->answers->getAdult( [ $beforeId ] )[$beforeId] ?? null,
			];
			if ( count( $copied['answers'] ) === count( $this->categories ) ) {
				$answers = $copied['answers'];
			}
			$adult ??= $copied['adult'];
		}

		$read = RevisionAnswers::toRead( $missing, $savedBefore, $named, $answers !== null, $adult !== null );
		if ( $read['skipped'] ) {
			$this->counts['newer']++;
		}
		if ( $read['answers'] || $read['adult'] ) {
			$output = $this->history->render( $revision );
			if ( !$output ) {
				$this->counts['unreadable']++;
				return;
			}
			if ( $read['answers'] ) {
				$answers = RevisionAnswers::membership(
					array_map( 'strval', $output->getCategoryNames() ),
					$this->categories
				);
			}
			if ( $read['adult'] ) {
				$page = $this->getServiceContainer()->getTitleFactory()
					->newFromPageIdentity( $revision->getPage() );
				$adult = $this->ageBands->isAdultOutput( $page, $output );
			}
			if ( !$savedBefore && ( $read['answers'] || !$missing['rows'] ) ) {
				// Read now only because it was named.
				$this->counts['read-now']++;
			}
		}

		$recorded = false;
		if ( $missing['answers'] && $answers !== null && $adult !== null ) {
			$this->answers->record( $revId, $answers, $adult );
			$recorded = true;
		}
		if ( $missing['adult'] && $missing['rows'] && $adult !== null ) {
			$this->answers->recordAdult( $revId, $adult );
			$recorded = true;
		}
		if ( $recorded ) {
			$this->done[$revId] = [
				'answers' => $answers ?? $this->answers->get( [ $revId ], $this->categories )[$revId] ?? [],
				'adult' => $adult,
			];
			$this->counts['recorded']++;
		}
	}
}

// @codeCoverageIgnoreStart
$maintClass = RecordConsentAnswers::class;
require_once RUN_MAINTENANCE_IF_MAIN;
// @codeCoverageIgnoreEnd
