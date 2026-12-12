<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Extension\BenangMerah\Consent\RevisionAnswers;

/**
 * The tables Benang Merah adds to the wiki's database, as sql/tables.json
 * defines them, in the order they came. update.php makes each of them (see
 * SchemaHooks), removeData.php counts on them, and sql/drop-tables.sql drops
 * each of them, with the note update.php keeps in updatelog, once the
 * extension is taken out of LocalSettings.php. A unit test checks that the
 * list, sql/tables.json and the SQL files agree, so a new table cannot be left
 * out of any of them.
 */
final class Tables {

	/**
	 * The first is made with tables-generated.sql, which makes them all on a new
	 * wiki; each later one has a file of its own too, for a wiki made before it.
	 */
	public const ALL = [
		RevisionAnswers::TABLE,
		ReadingIndex::TABLE,
		ScreeningReasons::TABLE,
	];
}
