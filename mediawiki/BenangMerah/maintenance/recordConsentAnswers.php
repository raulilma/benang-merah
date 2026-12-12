<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Maintenance;

use MediaWiki\Extension\BenangMerah\Consent\ConsentHistory;
use MediaWiki\Extension\BenangMerah\Consent\RevisionAnswers;
use MediaWiki\Extension\BenangMerah\ProposalPolicy;
use MediaWiki\Extension\BenangMerah\ProposalRule;
use MediaWiki\Maintenance\Maintenance;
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
 * that have no answer yet: those saved before update.php made the table for
 * it, since Benang Merah records every later revision as it is saved (see
 * RevisionAnswers). Without this, Benang Merah reads such a revision again
 * whenever it needs its answer, with the templates as they are then.
 *
 * Each revision is read with the templates as they are now, and its answer is
 * kept from then on, so run this right after update.php, before anyone
 * changes the response template. An answer already recorded is never changed.
 * A revision whose text is hidden, or that was suppressed, is never read: it
 * keeps no answer, and a yes that depends on it is not confirmed.
 *
 * The pages are those in $wgBenangMerahProposalNamespaces. A page that came
 * in some other way, such as with an XML import of its whole history, gets
 * its older revisions recorded here too. A revision saved since then that has
 * no answer, as when its update failed, is read the same way, except one that
 * holds what the revision before it held, such as the one MediaWiki adds when
 * a page is protected, which gets that revision's answer.
 *
 * Usage: php maintenance/run.php BenangMerah:recordConsentAnswers [--batch-size 100]
 */
class RecordConsentAnswers extends Maintenance {

	public function __construct() {
		parent::__construct();
		$this->addDescription(
			'Record whether each revision of the proposal pages was in the consent and opt-out categories, ' .
			'for the revisions saved before Benang Merah recorded that as each was saved. Each is read with ' .
			'the templates as they are now, so run this right after update.php.'
		);
		$this->setBatchSize( 100 );
		$this->requireExtension( 'BenangMerah' );
	}

	/** @inheritDoc */
	public function execute() {
		$services = $this->getServiceContainer();
		/** @var RevisionAnswers $answers */
		$answers = $services->get( 'BenangMerah.RevisionAnswers' );
		if ( $answers->getStart() === null ) {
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
		$categories = array_map(
			static fn ( Title $category ) => $category->getDBkey(),
			array_filter( [ $consent->getConsentCategory(), $consent->getOptOutCategory() ] )
		);
		/** @var ConsentHistory $history */
		$history = $services->get( 'BenangMerah.ConsentHistory' );
		$revisionLookup = $services->getRevisionLookup();
		$dbr = $services->getConnectionProvider()->getReplicaDatabase();
		$batchSize = max( 1, (int)$this->getBatchSize() );

		$pages = 0;
		$recorded = 0;
		$hidden = 0;
		$unreadable = 0;
		$lastPage = 0;
		do {
			$pageIds = array_map( 'intval', $dbr->newSelectQueryBuilder()
				->select( 'page_id' )
				->from( 'page' )
				->where( [ 'page_namespace' => $policy->getPages()->getNamespaces() ] )
				->andWhere( $dbr->expr( 'page_id', '>', $lastPage ) )
				->orderBy( 'page_id' )
				->limit( $batchSize )
				->caller( __METHOD__ )
				->fetchFieldValues() );
			foreach ( $pageIds as $pageId ) {
				$lastPage = $pageId;
				$pages++;
				$revIds = array_map( 'intval', $dbr->newSelectQueryBuilder()
					->select( 'rev_id' )
					->from( 'revision' )
					->where( [ 'rev_page' => $pageId ] )
					->orderBy( 'rev_id' )
					->caller( __METHOD__ )
					->fetchFieldValues() );
				// What this run recorded for the page, by revision id.
				$done = [];
				foreach ( array_chunk( $revIds, $batchSize ) as $chunk ) {
					foreach ( $answers->unrecorded( $chunk, $categories ) as $revId ) {
						$revision = $revisionLookup->getRevisionById( $revId );
						if ( !$revision || ProposalRule::isHidden( $revision->getVisibility() ) ) {
							$hidden++;
							continue;
						}
						// Since answers are recorded, a revision without one that holds what the
						// revision before it held, as when a page is protected, says what that
						// one said.
						$before = $answers->savedBefore( $revId ) ? null : $history->sameContentBefore( $revision );
						$beforeId = $before ? (int)$before->getId() : 0;
						$answer = $before
							? $done[$beforeId] ?? $answers->get( [ $beforeId ], $categories )[$beforeId] ?? []
							: [];
						if ( count( $answer ) !== count( $categories ) ) {
							$names = $history->renderCategories( $revision );
							if ( $names === null ) {
								$unreadable++;
								continue;
							}
							$answer = RevisionAnswers::membership( $names, $categories );
						}
						$answers->record( $revId, $answer );
						$done[$revId] = $answer;
						$recorded++;
					}
				}
			}
			$this->waitForReplication();
			if ( $pageIds ) {
				$this->output( "Pages read so far: $pages; revisions recorded: $recorded\n" );
			}
		} while ( count( $pageIds ) === $batchSize );

		$this->output( "Done. Pages: $pages. Revisions recorded: $recorded. " .
			"Skipped, hidden or suppressed: $hidden. Skipped, could not be read: $unreadable.\n" );
		if ( $unreadable ) {
			$this->output( 'The log of the BenangMerah channel says why each could not be read; ' .
				"run this again once that is fixed.\n" );
		}
	}
}

// @codeCoverageIgnoreStart
$maintClass = RecordConsentAnswers::class;
require_once RUN_MAINTENANCE_IF_MAIN;
// @codeCoverageIgnoreEnd
