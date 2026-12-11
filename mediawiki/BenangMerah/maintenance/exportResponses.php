<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Maintenance;

use InvalidArgumentException;
use MediaWiki\Extension\BenangMerah\Clusters\SchemaValidator;
use MediaWiki\Extension\BenangMerah\Consent\ConsentPolicy;
use MediaWiki\Extension\BenangMerah\Consent\ConsentRule;
use MediaWiki\Extension\BenangMerah\Export\ExportException;
use MediaWiki\Extension\BenangMerah\Export\ExportResult;
use MediaWiki\Extension\BenangMerah\Export\FieldMap;
use MediaWiki\Extension\BenangMerah\Export\ResponseExporter;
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
 * ConsentPolicy lets the export use are written: by default, those whose
 * authors said yes ($wgBenangMerahConsentMode). The others are only counted,
 * by why they were left out. A consent setting that is not usable stops the
 * export before it reads any page.
 *
 * The records go to standard output or --output; everything else goes to
 * standard error, so the two never mix.
 *
 * Usage: php maintenance/run.php BenangMerah:exportResponses --wikithon Wikithon:Example --output responses.jsonl
 */
class ExportResponses extends Maintenance {

	public function __construct() {
		parent::__construct();
		$this->addDescription(
			'Export Wikithon responses as JSON Lines for the Benang Merah engine. ' .
			'By default only responses whose authors said yes are exported; the others are only counted.'
		);
		$this->addOption( 'wikithon', 'Only export responses to this Wikithon, for example ' .
			'"Wikithon:Sampah_Upacara" (default: every Wikithon)', false, true );
		$this->addOption( 'output', 'Write the records to this file instead of standard output', false, true );
		$this->addOption( 'verbose', 'Also list the titles of the pages that were left out, and why' );
		$this->requireExtension( 'BenangMerah' );
		$this->requireExtension( 'SemanticMediaWiki' );
	}

	/** @inheritDoc */
	public function execute() {
		$config = $this->getConfig();
		try {
			$fieldMap = new FieldMap( (array)$config->get( 'BenangMerahFieldMap' ) );
		} catch ( InvalidArgumentException $e ) {
			$this->fatalError( '$wgBenangMerahFieldMap: ' . $e->getMessage() );
		}
		/** @var ConsentPolicy $consent */
		$consent = $this->getServiceContainer()->get( 'BenangMerah.ConsentPolicy' );
		$problems = $consent->getProblems();
		if ( $problems ) {
			$why = [ wfMessage( 'benangmerah-export-error-consent' )->text() ];
			foreach ( $problems as $problem ) {
				$why[] = wfMessage( $problem )->text();
			}
			$this->fatalError( implode( "\n", $why ) );
		}
		$exporter = new ResponseExporter(
			$fieldMap,
			$consent,
			StoreFactory::getStore(),
			(int)( $GLOBALS['smwgQMaxLimit'] ?? 10000 )
		);
		$wikithon = $this->getOption( 'wikithon' );
		try {
			$result = $exporter->export( $wikithon === null ? null : trim( $wikithon ) );
		} catch ( ExportException $e ) {
			$this->fatalError( $e->getMessage() );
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
		if ( $output === null ) {
			print $lines;
		} else {
			$this->writeFile( $output, $lines );
		}

		$scope = $wikithon === null ? 'every Wikithon' : $exporter->normaliseWikithon( trim( $wikithon ) );
		$this->report( 'Exported responses: ' . count( $result->records ) . " ($scope)" .
			( $output === null ? '' : ", written to $output" ) );
		$this->reportConsent( $consent, $result );
		$fields = [];
		foreach ( $result->fieldCounts as $field => $count ) {
			$fields[] = "$field $count";
		}
		$this->report( 'Records with each field: ' . implode( ', ', $fields ) );
		foreach ( $result->warnings as $warning ) {
			$this->report( "Warning: $warning" );
		}
	}

	/**
	 * The consent mode, and how many pages were left out for each reason. Only
	 * with --verbose are their titles listed, here and never in the file.
	 *
	 * @param ConsentPolicy $consent
	 * @param ExportResult $result
	 */
	private function reportConsent( ConsentPolicy $consent, ExportResult $result ): void {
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
		$reasons = array_unique( array_merge( ConsentRule::leftOutReasons( $mode ), array_keys( $result->leftOut ) ) );
		$total = 0;
		$counts = [];
		$labels = [];
		foreach ( $reasons as $reason ) {
			// Messages: benangmerah-left-out-opted-out, benangmerah-left-out-withdrawn,
			// benangmerah-left-out-no-consent, benangmerah-left-out-not-author,
			// benangmerah-left-out-missing, benangmerah-left-out-settings
			$labels[$reason] = wfMessage( "benangmerah-left-out-$reason" )->text();
			$count = count( $result->leftOut[$reason] ?? [] );
			$total += $count;
			$counts[] = wfMessage( 'benangmerah-export-left-out-count' )
				->plaintextParams( $labels[$reason] )->numParams( $count )->text();
		}
		$language = $this->getServiceContainer()->getContentLanguage();
		$this->report( wfMessage( 'benangmerah-export-left-out' )
			->numParams( $total )->plaintextParams( $language->commaList( $counts ) )->text() );
		if ( $this->hasOption( 'verbose' ) ) {
			foreach ( $reasons as $reason ) {
				foreach ( $result->leftOut[$reason] ?? [] as $title ) {
					$this->report( '  ' . wfMessage( 'benangmerah-export-left-out-page' )
						->plaintextParams( $labels[$reason], $title )->text() );
				}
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
