<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Maintenance;

use InvalidArgumentException;
use MediaWiki\Extension\BenangMerah\Clusters\SchemaValidator;
use MediaWiki\Extension\BenangMerah\Consent\ConsentRule;
use MediaWiki\Extension\BenangMerah\Consent\GuardianRecord;
use MediaWiki\Extension\BenangMerah\Export\ExportException;
use MediaWiki\Extension\BenangMerah\Export\ExportResult;
use MediaWiki\Extension\BenangMerah\Export\FieldMap;
use MediaWiki\Extension\BenangMerah\Export\ResponseExporter;
use MediaWiki\Extension\BenangMerah\ProposalPolicy;
use MediaWiki\Extension\BenangMerah\ProposalRule;
use MediaWiki\Json\FormatJson;
use MediaWiki\Maintenance\Maintenance;
use SMW\StoreFactory;

// @codeCoverageIgnoreStart
$IP = getenv( 'MW_INSTALL_PATH' );
if ( $IP === false ) {
	$IP = __DIR__ . '/../../..';
}
require_once "$IP/maintenance/Maintenance.php";
// @codeCoverageIgnoreEnd

/**
 * Write the responses of a Wikithon as JSON Lines in the responses format, for
 * the grouping engine. Pages are found with Semantic MediaWiki, and fields are
 * read from the properties in $wgBenangMerahFieldMap. Only the pages that
 * ProposalPolicy lets the export use are written: proposal pages
 * ($wgBenangMerahProposalNamespaces) whose authors said yes, by default
 * ($wgBenangMerahConsentMode), and, where FlaggedRevs or Approved Revs reviews
 * them, that a reviewer accepted, read from the accepted revision even while a
 * later edit waits for review. The others are only counted, by why they were
 * left out, and so are the other pages that carry the Wikithon property. A
 * setting that is not usable stops the export before it reads any page.
 *
 * A --wikithon that no page names, most often a misspelt one, stops the export
 * with an error before it writes anything, so that an empty file never stands
 * in for a Wikithon's proposals. A Wikithon whose pages are all left out
 * exports no record, and the report says why.
 *
 * The records go to standard output or --output; everything else goes to
 * standard error, so the two never mix. With --question-output, the export also
 * writes the question file that the engine reads with --wikithon, from the
 * Wikithon page, so that nobody has to write it by hand.
 *
 * Usage: php maintenance/run.php BenangMerah:exportResponses --wikithon Wikithon:Example --output responses.jsonl
 *   [--question-output wikithon.json]
 */
class ExportResponses extends Maintenance {

	public function __construct() {
		parent::__construct();
		$this->addDescription(
			'Export Wikithon responses as JSON Lines for the Benang Merah engine. ' .
			'Only proposal pages are read, and by default only responses whose authors said yes are ' .
			'exported; the others are only counted.'
		);
		$this->addOption( 'wikithon', 'Only export responses to this Wikithon, for example ' .
			'"Wikithon:Sampah_Upacara" (default: every Wikithon)', false, true );
		$this->addOption( 'output', 'Write the records to this file instead of standard output', false, true );
		$this->addOption( 'question-output', 'Also write the Wikithon\'s question to this file, as the engine ' .
			'reads it with --wikithon (wikithon.json). Needs --wikithon', false, true );
		$this->addOption( 'verbose', 'Also list the titles of the pages that were left out, and why' );
		$this->requireExtension( 'BenangMerah' );
		$this->requireExtension( 'SemanticMediaWiki' );
	}

	/** @inheritDoc */
	public function execute() {
		$questionOutput = $this->getOption( 'question-output' );
		if ( $questionOutput !== null && $this->getOption( 'wikithon' ) === null ) {
			$this->fatalError( '--question-output needs --wikithon: a question file is for one Wikithon.' );
		}
		$config = $this->getConfig();
		try {
			$fieldMap = new FieldMap( (array)$config->get( 'BenangMerahFieldMap' ) );
		} catch ( InvalidArgumentException $e ) {
			$this->fatalError( '$wgBenangMerahFieldMap: ' . $e->getMessage() );
		}
		/** @var ProposalPolicy $policy */
		$policy = $this->getServiceContainer()->get( 'BenangMerah.ProposalPolicy' );
		$problems = $policy->getProblems();
		if ( $problems ) {
			$why = [ wfMessage( 'benangmerah-export-error-settings' )->text() ];
			foreach ( $problems as $problem ) {
				$why[] = wfMessage( $problem )->text();
			}
			$this->fatalError( implode( "\n", $why ) );
		}
		$exporter = new ResponseExporter(
			$fieldMap,
			$policy,
			StoreFactory::getStore(),
			$this->getServiceContainer()->get( 'BenangMerah.RevisionData' ),
			(int)( $GLOBALS['smwgQMaxLimit'] ?? 10000 ),
			(bool)$this->getConfig()->get( 'BenangMerahSubobjects' )
		);
		$wikithon = $this->getOption( 'wikithon' );
		try {
			$result = $exporter->export( $wikithon === null ? null : trim( $wikithon ) );
			[ $question, $questionWarnings ] = $questionOutput === null
				? [ null, [] ]
				: $exporter->describeWikithon( trim( $wikithon ) );
		} catch ( ExportException $e ) {
			$this->fatalError( $e->getMessage() );
		}
		if ( $wikithon !== null && $result->matchesNothing() ) {
			$this->fatalError( wfMessage( 'benangmerah-export-error-nomatch' )->plaintextParams(
				$exporter->normaliseWikithon( trim( $wikithon ) ), $fieldMap->getWikithonProperty()
			)->text() );
		}

		// Never hand the engine a record it would reject.
		$validator = new SchemaValidator( dirname( __DIR__ ) . '/schema/responses.schema.json' );
		$lines = '';
		foreach ( $result->records as $record ) {
			$errors = $validator->validate( $record );
			if ( $errors ) {
				[ $path, $message ] = $errors[0];
				$this->fatalError( "{$record->id} does not fit the responses schema at $path: $message" );
			}
			$line = FormatJson::encode( $record, false, FormatJson::ALL_OK );
			if ( $line === false ) {
				$this->fatalError( "{$record->id} could not be written as JSON." );
			}
			$lines .= $line . "\n";
		}

		$output = $this->getOption( 'output' );
		if ( $question !== null ) {
			$json = FormatJson::encode( $question, '  ', FormatJson::ALL_OK );
			if ( $json === false ) {
				$this->fatalError( 'The question file could not be written as JSON.' );
			}
			$this->writeFile( $questionOutput, $json . "\n" );
		}
		if ( $output === null ) {
			print $lines;
		} else {
			$this->writeFile( $output, $lines );
		}

		$scope = $wikithon === null ? 'every Wikithon' : $exporter->normaliseWikithon( trim( $wikithon ) );
		$this->report( 'Exported responses: ' . count( $result->records ) . " ($scope)" .
			( $output === null ? '' : ", written to $output" ) );
		$this->reportPolicy( $policy, $result );
		$fields = [];
		foreach ( $result->fieldCounts as $field => $count ) {
			$fields[] = "$field $count";
		}
		$this->report( 'Records with each field: ' . implode( ', ', $fields ) );
		foreach ( $result->warnings as $warning ) {
			$this->report( "Warning: $warning" );
		}
		if ( $question !== null ) {
			$languages = array_keys( (array)$question->question );
			$this->report( 'Question: ' . ( $languages ? 'in ' . implode( ', ', $languages ) : 'none' ) .
				", written to $questionOutput" );
			foreach ( $questionWarnings as $warning ) {
				$this->report( "Warning: $warning" );
			}
		}
	}

	/**
	 * Which pages are proposal pages, the consent mode, the review extension
	 * if one runs and how many proposals were read from an older accepted
	 * revision, how many proposals were left out for each reason, and how many
	 * other pages carry the Wikithon property. Only with --verbose are their
	 * titles listed, here and never in the file.
	 *
	 * @param ProposalPolicy $policy
	 * @param ExportResult $result
	 */
	private function reportPolicy( ProposalPolicy $policy, ExportResult $result ): void {
		$language = $this->getServiceContainer()->getContentLanguage();
		$namespaces = [];
		foreach ( $policy->getPages()->getNamespaces() as $namespace ) {
			$namespaces[] = $namespace === NS_MAIN
				? wfMessage( 'blanknamespace' )->text()
				: $language->getFormattedNsText( $namespace );
		}
		$category = $policy->getPages()->getCategory();
		$this->report( $category
			? wfMessage( 'benangmerah-export-pages-category' )
				->plaintextParams( $language->commaList( $namespaces ), $category->getPrefixedText() )->text()
			: wfMessage( 'benangmerah-export-pages' )->plaintextParams( $language->commaList( $namespaces ) )->text()
		);

		$consent = $policy->getConsent();
		$mode = (string)$consent->getMode();
		$consentCategory = $consent->getConsentCategory();
		$optOutCategory = $consent->getOptOutCategory();
		$this->report( $mode === ConsentRule::OPT_OUT
			? wfMessage( 'benangmerah-export-mode-opt-out' )
				->plaintextParams( $optOutCategory ? $optOutCategory->getPrefixedText() : '' )->text()
			: wfMessage( 'benangmerah-export-mode-opt-in' )->plaintextParams(
				$consentCategory ? $consentCategory->getPrefixedText() : '',
				$optOutCategory ? $optOutCategory->getPrefixedText() : ''
			)->text()
		);
		$guardian = $policy->getGuardian()?->getMode() ?? GuardianRecord::NONE;
		// Messages: benangmerah-export-guardian-under18, benangmerah-export-guardian-all,
		// benangmerah-export-guardian-none
		$this->report( wfMessage( "benangmerah-export-guardian-$guardian" )->text() );
		$reviewers = $policy->getReview()->getNames();
		if ( $reviewers ) {
			$this->report( wfMessage( 'benangmerah-export-review' )
				->plaintextParams( $language->listToText( $reviewers ) )->text() );
			$this->report( wfMessage( 'benangmerah-export-pending' )->numParams( $result->pending )->text() );
		}

		$elsewhere = $result->leftOut[ProposalRule::LEFT_ELSEWHERE] ?? [];
		$reasons = array_diff(
			array_unique( array_merge(
				ProposalRule::leftOutReasons( $mode, (bool)$reviewers ),
				$guardian === GuardianRecord::NONE
					? []
					: [ GuardianRecord::LEFT_NO_GUARDIAN, GuardianRecord::LEFT_WITHDRAWN ],
				array_keys( $result->leftOut )
			) ),
			[ ProposalRule::LEFT_ELSEWHERE ]
		);
		$total = 0;
		$counts = [];
		$labels = [];
		foreach ( $reasons as $reason ) {
			// Messages: benangmerah-left-out-opted-out, benangmerah-left-out-withdrawn,
			// benangmerah-left-out-no-consent, benangmerah-left-out-not-author,
			// benangmerah-left-out-unreviewed, benangmerah-left-out-hidden,
			// benangmerah-left-out-missing, benangmerah-left-out-settings,
			// benangmerah-left-out-subobject, benangmerah-left-out-no-guardian,
			// benangmerah-left-out-guardian-withdrawn
			$labels[$reason] = wfMessage( "benangmerah-left-out-$reason" )->text();
			$count = count( $result->leftOut[$reason] ?? [] );
			$total += $count;
			$counts[] = wfMessage( 'benangmerah-export-left-out-count' )
				->plaintextParams( $labels[$reason] )->numParams( $count )->text();
		}
		$this->report( wfMessage( 'benangmerah-export-left-out' )
			->numParams( $total )->plaintextParams( $language->commaList( $counts ) )->text() );
		$this->report( wfMessage( 'benangmerah-export-elsewhere' )->numParams( count( $elsewhere ) )->text() );
		if ( $this->hasOption( 'verbose' ) ) {
			foreach ( $reasons as $reason ) {
				foreach ( $result->leftOut[$reason] ?? [] as $title ) {
					$this->report( '  ' . wfMessage( 'benangmerah-export-left-out-page' )
						->plaintextParams( $labels[$reason], $title )->text() );
				}
			}
			$label = wfMessage( 'benangmerah-left-out-elsewhere' )->text();
			foreach ( $elsewhere as $title ) {
				$this->report( '  ' . wfMessage( 'benangmerah-export-left-out-page' )
					->plaintextParams( $label, $title )->text() );
			}
		}
	}

	/**
	 * Status lines go to standard error, so that standard output carries
	 * nothing but records.
	 *
	 * @param string $line
	 */
	private function report( string $line ): void {
		if ( !$this->isQuiet() ) {
			fwrite( STDERR, $line . "\n" );
		}
	}

	/**
	 * Write the whole file or nothing, so a stopped export never leaves a
	 * file that looks complete. The file holds contributors' words, so it
	 * stays readable by its owner only (tempnam() creates it that way).
	 *
	 * @param string $path
	 * @param string $contents
	 */
	private function writeFile( string $path, string $contents ): void {
		$directory = dirname( $path );
		if ( !is_dir( $directory ) || !is_writable( $directory ) ) {
			$this->fatalError( "Cannot write to the folder $directory" );
		}
		$temporary = tempnam( $directory, '.benangmerah-export-' );
		if ( $temporary === false || file_put_contents( $temporary, $contents ) !== strlen( $contents ) ) {
			if ( $temporary !== false && is_file( $temporary ) ) {
				unlink( $temporary );
			}
			$this->fatalError( "Could not write $path" );
		}
		if ( !rename( $temporary, $path ) ) {
			unlink( $temporary );
			$this->fatalError( "Could not write $path" );
		}
	}
}

// @codeCoverageIgnoreStart
$maintClass = ExportResponses::class;
require_once RUN_MAINTENANCE_IF_MAIN;
// @codeCoverageIgnoreEnd
