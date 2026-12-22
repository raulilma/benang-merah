<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Maintenance;

use DateTimeImmutable;
use DateTimeZone;
use Exception;
use InvalidArgumentException;
use MediaWiki\Extension\BenangMerah\Clusters\Carried;
use MediaWiki\Extension\BenangMerah\Clusters\Carry;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\TextList;
use MediaWiki\Extension\BenangMerah\CurationService;
use MediaWiki\Json\FormatJson;
use MediaWiki\Maintenance\Maintenance;
use MediaWiki\User\User;
use stdClass;

// @codeCoverageIgnoreStart
$IP = getenv( 'MW_INSTALL_PATH' );
if ( $IP === false ) {
	$IP = __DIR__ . '/../../..';
}
require_once "$IP/maintenance/Maintenance.php";
// @codeCoverageIgnoreEnd

/**
 * Save a grouping result (clusters.json) on the wiki, as the page
 * BenangMerah:<Wikithon id>. The file is checked before anything is saved.
 * The work of curators on the result the page holds is carried over to the
 * new result, proposal by proposal (see Carry), unless --force starts again
 * from the new result as it is. Only --force replaces a page that holds no
 * result this wiki can read, or a result with proposals by one without any,
 * which is what an export under a misspelt Wikithon id leads to. A result
 * larger than a page of the wiki may be ($wgMaxArticleSize) is not saved,
 * even with --force, and nothing is saved while the wiki is in read-only mode.
 *
 * The page keeps a pointer to each quoted proposal and none of its words: the
 * excerpts' text and reading aids are left out, and so are the dictionary
 * glosses, and Special:BenangMerah reads the words from the proposal pages when
 * it shows them. Nor does it say what the engine's screening found: each flag
 * gives read_first in place of the reasons personal_data, link, needs_care,
 * unscreened_script and too_long, without the engine's note, and the reasons are kept apart
 * from the page, only for users with the benangmerah-consent right (see ScreeningReasons).
 *
 * Usage: php maintenance/run.php BenangMerah:importClusters path/to/clusters.json
 */
class ImportClusters extends Maintenance {

	public function __construct() {
		parent::__construct();
		$this->addDescription(
			'Save a Benang Merah grouping result (clusters.json) as the page BenangMerah:<Wikithon id>. ' .
			'The file is checked against the clusters schema and the accounting rule first. ' .
			'The proposals\' words in it are not saved: the page points to the proposal pages.'
		);
		$this->addArg( 'file', 'Path to the clusters.json file' );
		$this->addOption( 'user', 'User to save the edit as (default: Maintenance script)', false, true );
		$this->addOption( 'summary', 'Edit summary (default: one that describes the result)', false, true );
		$this->addOption( 'force', 'Start again from the new result instead of carrying the curators\' work over, ' .
			'and replace a page that holds no result this wiki can read, or a result with proposals ' .
			'by one without any. The page history keeps what was there.' );
		$this->addOption( 'dry-run', 'Check the file and say what would happen, without saving' );
		$this->requireExtension( 'BenangMerah' );
	}

	/** @inheritDoc */
	public function execute() {
		$services = $this->getServiceContainer();
		$path = $this->getArg( 0 );
		$text = is_readable( $path ) ? file_get_contents( $path ) : false;
		if ( $text === false ) {
			$this->fatalError( "Cannot read $path" );
		}
		try {
			$doc = ClustersDocument::newFromJson( $text );
		} catch ( InvalidArgumentException $e ) {
			$this->fatalError( "$path: " . $e->getMessage() );
		}
		$errors = $services->get( 'BenangMerah.ClustersValidator' )->validate( $doc->getData() );
		if ( $errors ) {
			foreach ( $errors as [ $key, $params ] ) {
				// Ids from the file are shown as they are, without expanding templates in them.
				$this->error( "$path: " . wfMessage( $key, ...CurationService::messageParams( $params ) )->text() );
			}
			$this->fatalError( 'This is not a valid grouping result, so nothing was saved.' );
		}

		$pages = $services->get( 'BenangMerah.WikithonPages' );
		$title = $pages->getTitle( $doc->getWikithonId() );
		if ( !$title ) {
			$this->fatalError( "No valid page title can be made from the Wikithon id \"{$doc->getWikithonId()}\"." );
		}
		$words = $doc->getWordPaths();
		$fields = array_map( static fn ( string $field ): string => "/$field", ClustersDocument::WORD_FIELDS );
		$glossed = array_intersect( $words, $fields );
		$quoted = count( $words ) - count( $glossed );
		// Kept apart from the page, for users with the benangmerah-consent right.
		$reasons = $doc->getScreeningReasons();
		// What the page will hold: the result without the proposals' words, and with
		// read_first in place of what the engine's screening found.
		$doc = new ClustersDocument(
			ClustersDocument::withoutReasons( ClustersDocument::withoutWords( $doc->getData() ) )
		);
		$curation = $services->get( 'BenangMerah.CurationService' );
		$force = $this->hasOption( 'force' );
		$latest = $pages->getLatestRevision( $title );
		$read = $latest ? $pages->read( $latest ) : null;
		$current = $read && $read->isOK() ? $read->getValue() : null;
		if ( $read && !$current ) {
			// Brought in without the checks of a save, such as by an XML import.
			$problems = [ wfMessage( 'benangmerah-import-unreadable' )
				->plaintextParams( $title->getPrefixedText() )->text() ];
			foreach ( $read->getMessages() as $message ) {
				$problems[] = '- ' . wfMessage( $message )->text();
			}
			if ( !$force ) {
				$problems[] = wfMessage( 'benangmerah-import-force' )->text();
				$this->fatalError( implode( "\n", $problems ) );
			}
			$problems[] = wfMessage( 'benangmerah-import-forced' )->text();
			$this->output( implode( "\n", $problems ) . "\n" );
		}
		$encode = static fn ( $data ) => FormatJson::encode( $data, "\t", FormatJson::UTF8_OK );
		if ( $current && $encode( $current->document->getData() ) === $encode( $doc->getData() ) ) {
			$this->keepReasons( $latest->getPageId(), $reasons );
			$this->output( "{$title->getPrefixedText()} already holds this result; nothing to do.\n" );
			return;
		}
		$had = $current ? $current->document->getCount( 'responses_total' ) : 0;
		if ( $had > 0 && $doc->getCount( 'responses_total' ) === 0 && !$force ) {
			// Most often the export found nothing, under a misspelt Wikithon id.
			$this->fatalError( wfMessage( 'benangmerah-import-empty' )
				->plaintextParams( $title->getPrefixedText() )->numParams( $had )->text() . "\n" .
				wfMessage( 'benangmerah-import-force' )->text() );
		}
		$carried = null;
		if ( $current && self::hasCuration( $current->document ) && !$force ) {
			$carried = Carry::carry( $current->document->getData(), $doc->getData() );
			$doc = new ClustersDocument( $carried->data );
			$errors = $services->get( 'BenangMerah.ClustersValidator' )->validate( $doc->getData() );
			if ( $errors ) {
				foreach ( $errors as [ $key, $params ] ) {
					$this->error( wfMessage( $key, ...CurationService::messageParams( $params ) )->text() );
				}
				$this->fatalError( "Carrying the curators' work over gave a result that is not valid, " .
					'so nothing was saved. Run again with --force to start again from the new result.' );
			}
			if ( $encode( self::withoutNewMarks( $current->document->getData() ) )
				=== $encode( self::withoutNewMarks( $doc->getData() ) )
			) {
				$this->keepReasons( $latest->getPageId(), $reasons );
				$this->output( "{$title->getPrefixedText()} already holds this result, with the curators' " .
					"work carried over; nothing to do.\n" );
				return;
			}
		}
		$size = $curation->checkSize( $curation->newContent( $doc->getData() ) );
		if ( !$size->isOK() ) {
			foreach ( $size->getMessages() as $message ) {
				$this->error( "$path: " . wfMessage( $message )->text() );
			}
			$this->fatalError( 'Nothing was saved.' );
		}
		$counts = sprintf( '%d responses, %d groups, %d unique voices, %d flagged',
			$doc->getCount( 'responses_total' ), count( $doc->getGroups() ),
			$doc->getCount( 'responses_unique' ), $doc->getCount( 'responses_flagged' ) );
		if ( $quoted ) {
			$this->output( 'The page keeps no copy of the words of ' .
				( $quoted === 1 ? 'the quoted proposal' : "the $quoted quoted proposals" ) .
				'; Special:BenangMerah reads them from the proposal pages.' . "\n" );
		}
		if ( $glossed ) {
			$this->output( 'The dictionary glosses in the file are left out too: ' .
				'they repeat the proposals\' words, and the wiki does not show them.' . "\n" );
		}
		if ( $reasons ) {
			$this->output( 'The page gives read_first in place of the screening reasons of ' .
				( count( $reasons ) === 1 ? 'one proposal' : count( $reasons ) . ' proposals' ) .
				'; only users with the benangmerah-consent right see the reasons, on Special:BenangMerah.' . "\n" );
		}
		$carriedText = $carried ? $this->describeCarried( $carried ) : '';
		if ( $this->hasOption( 'dry-run' ) ) {
			$this->output( 'Dry run: would ' . ( $latest ? 'update' : 'create' ) .
				" {$title->getPrefixedText()} ($counts)" . ( $carried ? ", having $carriedText" : '' ) . ".\n" );
			return;
		}

		$generator = $doc->getGenerator();
		$summary = $this->getOption( 'summary' ) ?? $curation->format( 'benangmerah-editsummary-import', [
			$doc->getCount( 'responses_total' ),
			count( $doc->getGroups() ),
			$doc->getCount( 'responses_unique' ),
			$doc->getCount( 'responses_flagged' ),
			$this->madeOn( $doc->getGeneratedAt() ),
			(string)( $generator->version ?? '' ),
			(string)( $generator->embedding ?? '' ),
		] );
		if ( $carried && !$this->hasOption( 'summary' ) ) {
			$summary = $curation->format( 'benangmerah-editsummary-also', [ $summary, $carriedText ] );
		}
		$status = $curation->save(
			$this->getPerformer(), $title, $doc->getData(), $summary, CurationService::TAG_IMPORT, $latest
		);
		if ( !$status->isOK() ) {
			foreach ( $status->getMessages() as $message ) {
				$this->error( wfMessage( $message )->text() );
			}
			$this->fatalError( "Could not save {$title->getPrefixedText()}." );
		}
		$revision = $status->getValue()['revision'];
		$this->keepReasons( ( $revision ?? $latest )->getPageId(), $reasons );
		$this->output( ( $latest ? 'Updated' : 'Created' ) . " {$title->getPrefixedText()} ($counts)" .
			( $revision ? ", revision {$revision->getId()}" : '' ) . ".\n" );
		if ( $carried ) {
			$this->output( "As the curators had worked on it, the import $carriedText.\n" );
		}
	}

	/**
	 * Keep the screening reasons of the result the page now holds, apart from
	 * the page, in place of those of the result it held before.
	 *
	 * @param int $pageId The result page
	 * @param array<string,stdClass> $reasons As ClustersDocument::getScreeningReasons()
	 *  gives them
	 */
	private function keepReasons( int $pageId, array $reasons ): void {
		$this->getServiceContainer()->get( 'BenangMerah.ScreeningReasons' )->record( $pageId, $reasons );
	}

	/**
	 * @param Carried $carried
	 * @return string What carrying the curators' work over did and left to look
	 *  at, in the wiki's language, as for the edit summary
	 */
	private function describeCarried( Carried $carried ): string {
		$curation = $this->getServiceContainer()->get( 'BenangMerah.CurationService' );
		$parts = [ [ 'benangmerah-editsummary-carried',
			[ count( $carried->kept ), $carried->moves, count( $carried->carried ) ] ] ];
		if ( $carried->new || $carried->suggestions ) {
			$parts[] = [ 'benangmerah-editsummary-look', [ $carried->new, $carried->suggestions ] ];
		}
		if ( $carried->listed ) {
			$parts[] = [ 'benangmerah-editsummary-uncarried',
				[ count( $carried->listed ), new TextList( TextList::COMMA, $carried->listed ) ] ];
		}
		if ( $carried->removed ) {
			$parts[] = [ 'benangmerah-editsummary-kept-removed',
				[ count( $carried->removed ), new TextList( TextList::COMMA, $carried->removed ) ] ];
		}
		if ( $carried->withdrawn ) {
			$parts[] = [ 'benangmerah-editsummary-withdrawn', [ $carried->withdrawn ] ];
		}
		$text = '';
		foreach ( $parts as [ $key, $params ] ) {
			$part = $curation->format( $key, $params );
			$text = $text === '' ? $part : $curation->format( 'benangmerah-editsummary-also', [ $text, $part ] );
		}
		return $text;
	}

	/**
	 * @param stdClass $data
	 * @return stdClass A copy without the marks of proposals new since the last import
	 */
	private static function withoutNewMarks( stdClass $data ): stdClass {
		$copy = json_decode( json_encode( $data, JSON_THROW_ON_ERROR ), false, 512, JSON_THROW_ON_ERROR );
		if ( isset( $copy->curation ) && $copy->curation instanceof stdClass ) {
			unset( $copy->curation->new );
			if ( !get_object_vars( $copy->curation ) ) {
				unset( $copy->curation );
			}
		}
		return $copy;
	}

	/**
	 * @return User
	 */
	private function getPerformer(): User {
		$name = $this->getOption( 'user' );
		if ( $name === null ) {
			return User::newSystemUser( User::MAINTENANCE_SCRIPT_USER, [ 'steal' => true ] );
		}
		$user = $this->getServiceContainer()->getUserFactory()->newFromName( $name );
		if ( !$user || !$user->isRegistered() ) {
			$this->fatalError( "There is no user called \"$name\"." );
		}
		return $user;
	}

	/**
	 * @param string $iso When the engine made the result, as the file gives it
	 * @return string That date and time in the wiki's language, in UTC and saying so,
	 *  or the text as it is when it is not a date
	 */
	private function madeOn( string $iso ): string {
		try {
			$date = new DateTimeImmutable( $iso );
		} catch ( Exception $e ) {
			return $iso;
		}
		$utc = $date->setTimezone( new DateTimeZone( 'UTC' ) )->format( 'YmdHis' );
		$services = $this->getServiceContainer();
		return $services->get( 'BenangMerah.CurationService' )->format( 'benangmerah-date-utc',
			[ $services->getContentLanguage()->timeanddate( $utc, false ) ] );
	}

	/**
	 * @param ClustersDocument $doc
	 * @return bool Whether any curator decision is recorded in the result
	 */
	private static function hasCuration( ClustersDocument $doc ): bool {
		if ( $doc->getMoved() || $doc->getUncarried() ) {
			return true;
		}
		foreach ( $doc->getGroups() as $group ) {
			if ( ClustersDocument::isCuratorLabel( $group )
				|| ClustersDocument::getStatus( $group ) !== 'auto'
				|| ( $group->curation->priority ?? false ) === true
				|| ClustersDocument::getNote( $group ) !== ''
			) {
				return true;
			}
		}
		return false;
	}
}

// @codeCoverageIgnoreStart
$maintClass = ImportClusters::class;
require_once RUN_MAINTENANCE_IF_MAIN;
// @codeCoverageIgnoreEnd
