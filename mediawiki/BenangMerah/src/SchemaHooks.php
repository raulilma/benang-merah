<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Extension\BenangMerah\Consent\RevisionAnswers;
use MediaWiki\Installer\DatabaseUpdater;
use MediaWiki\Installer\Hook\LoadExtensionSchemaUpdatesHook;

/**
 * update.php: makes the table where each revision's consent answer is
 * recorded (see RevisionAnswers), with the SQL generated for the wiki's
 * database from sql/tables.json, and notes the newest revision the wiki has
 * then. Every revision saved after it is recorded as it is saved; the ones up
 * to it were saved before, and recordConsentAnswers.php records those. A
 * table made before Benang Merah recorded each revision's age band gets the
 * column for it from a file of its own, made from sql/abstractSchemaChanges;
 * recordConsentAnswers.php fills it in for the rows already there.
 *
 * It makes the reading index (see ReadingIndex) and the table of screening
 * reasons kept for curators (see ScreeningReasons) too: every table in
 * Tables::ALL, which a unit test checks against sql/tables.json. A new wiki
 * gets them all from tables-generated.sql; a wiki that has the first already
 * gets each later one from a file of its own, made from
 * sql/abstractSchemaChanges.
 *
 * MediaWiki runs this hook without services, so it is a handler of its own.
 */
class SchemaHooks implements LoadExtensionSchemaUpdatesHook {

	/** @inheritDoc */
	public function onLoadExtensionSchemaUpdates( $updater ) {
		$type = $updater->getDB()->getType();
		$sql = dirname( __DIR__ ) . '/sql';
		$first = Tables::ALL[0];
		$updater->addExtensionTable( $first, "$sql/$type/tables-generated.sql" );
		$updater->addExtensionField(
			RevisionAnswers::TABLE,
			'bma_adult',
			"$sql/$type/patch-benangmerah_answer-bma_adult.sql"
		);
		foreach ( array_slice( Tables::ALL, 1 ) as $table ) {
			$updater->addExtensionTable( $table, "$sql/$type/patch-$table.sql" );
		}
		$updater->addExtensionUpdate( [ [ self::class, 'noteStart' ] ] );
	}

	/**
	 * Note the newest revision, once: the revisions after it are the ones whose
	 * answers are recorded as they are saved.
	 *
	 * @param DatabaseUpdater $updater
	 */
	public static function noteStart( DatabaseUpdater $updater ): void {
		if ( $updater->updateRowExists( RevisionAnswers::START_KEY ) ) {
			$updater->output( "...Benang Merah already records the consent answer of each new revision.\n" );
			return;
		}
		$newest = (int)$updater->getDB()->newSelectQueryBuilder()
			->select( 'MAX(rev_id)' )
			->from( 'revision' )
			->caller( __METHOD__ )
			->fetchField();
		// MediaWiki keeps no value of 0, which reads back as 0 all the same.
		$updater->insertUpdateRow( RevisionAnswers::START_KEY, (string)$newest );
		$updater->output( '...Benang Merah records the consent answer of each revision from revision ' .
			( $newest + 1 ) . " on. Run recordConsentAnswers.php for the revisions before it.\n" );
	}
}
