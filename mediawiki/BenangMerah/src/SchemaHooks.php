<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Installer\Hook\LoadExtensionSchemaUpdatesHook;

/**
 * update.php makes the extension's tables: the reading index (ReadingIndex)
 * and the screening reasons kept for curators (ScreeningReasons). Both are in
 * sql/tables.json, from which sql/<database type>/tables-generated.sql is made
 * with maintenance/generateSchemaSql.php.
 */
class SchemaHooks implements LoadExtensionSchemaUpdatesHook {

	/** @inheritDoc */
	public function onLoadExtensionSchemaUpdates( $updater ) {
		$file = dirname( __DIR__ ) . '/sql/' . $updater->getDB()->getType() . '/tables-generated.sql';
		$updater->addExtensionTable( ReadingIndex::TABLE, $file );
		$updater->addExtensionTable( ScreeningReasons::TABLE, $file );
	}
}
