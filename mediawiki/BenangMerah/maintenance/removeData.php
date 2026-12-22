<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Maintenance;

use MediaWiki\Deferred\DeferredUpdates;
use MediaWiki\Extension\BenangMerah\Consent\ConsentLog;
use MediaWiki\Extension\BenangMerah\CurationService;
use MediaWiki\Extension\BenangMerah\Tables;
use MediaWiki\Extension\BenangMerah\WikithonPages;
use MediaWiki\Maintenance\Maintenance;
use MediaWiki\Storage\NameTableAccessException;
use MediaWiki\Title\Title;
use MediaWiki\User\User;
use Wikimedia\Rdbms\IDatabase;
use Wikimedia\Rdbms\IExpression;
use Wikimedia\Rdbms\RawSQLValue;

// @codeCoverageIgnoreStart
$IP = getenv( 'MW_INSTALL_PATH' );
if ( $IP === false ) {
	$IP = __DIR__ . '/../../..';
}
require_once "$IP/maintenance/Maintenance.php";
// @codeCoverageIgnoreEnd

/**
 * Remove what Benang Merah keeps on the wiki, while the extension is still
 * installed, before it is taken out of LocalSettings.php (see "Removing
 * everything" in docs/runbook.md).
 *
 * Without --remove it changes nothing: it says what there is, and lists the
 * pages that still show a result with {{#benangmerah:}}, for a person to edit.
 *
 * With --remove it deletes every page in the BenangMerah and BenangMerah_talk
 * namespaces, and any other page that holds a result, as MediaWiki deletes a
 * page, so that their links, search entries and the rows Benang Merah keeps
 * for them go too. Then it removes every revision of those namespaces for
 * good, including those deleted before: their rows in archive, slots and
 * content, the text the wiki keeps in its own text table, their change tags,
 * and their edit summaries where nothing else uses the same words. Revisions
 * saved by earlier versions hold proposals' words, and those
 * saved before the screening reasons were kept apart hold the reasons, so
 * deleting the pages is not enough: MediaWiki keeps a deleted page's revisions
 * for undeletion, and deleteArchivedRevisions.php, which would empty the
 * archive of the whole wiki, leaves their text in the database. It also takes
 * the result pages off every watchlist and deletes the change tags
 * benangmerah-import and benangmerah-curation.
 *
 * The consent log is for the host to decide: --consent-log deletes its
 * entries, with the curators' reasons where nothing else uses the same words,
 * and --keep-consent-log keeps them. While the log has entries, --remove
 * needs one of the two, because once the extension is gone MediaWiki no
 * longer knows that only users with the benangmerah-consent right may read it.
 *
 * It never changes a proposal page. The extension's tables stay, since it
 * reads them for as long as it is installed: sql/drop-tables.sql drops them
 * once it is out of LocalSettings.php. MediaWiki's own logs of who created,
 * moved and deleted each result page stay as well.
 *
 * Usage: php maintenance/run.php BenangMerah:removeData [--remove (--consent-log|--keep-consent-log)]
 */
class RemoveData extends Maintenance {

	/** The change tags the extension puts on edits of results. */
	private const TAGS = [ CurationService::TAG_IMPORT, CurationService::TAG_CURATION ];

	/** How many pages that embed a result are listed by name. */
	private const EMBEDS_LISTED = 50;

	/**
	 * Where MediaWiki keeps the id of a comment, such as an edit summary or a log reason:
	 * every such column of its tables.json, from 1.43 to 1.47. A wiki has some of the tables.
	 */
	private const COMMENT_FIELDS = [
		'revision' => [ 'rev_comment_id' ],
		'archive' => [ 'ar_comment_id' ],
		'logging' => [ 'log_comment_id' ],
		'recentchanges' => [ 'rc_comment_id' ],
		'protected_titles' => [ 'pt_reason_id' ],
		'block' => [ 'bl_reason_id' ],
		'image' => [ 'img_description_id' ],
		'oldimage' => [ 'oi_description_id' ],
		'filearchive' => [ 'fa_description_id', 'fa_deleted_reason_id' ],
		'filerevision' => [ 'fr_description_id' ],
	];

	public function __construct() {
		parent::__construct();
		$this->addDescription(
			'Say what Benang Merah keeps on this wiki and, with --remove, remove it for good: every result ' .
			'page and talk page with every revision, deleted ones included, their change tags, edit ' .
			'summaries and watchlist entries, and, with --consent-log, the consent log with its reasons. ' .
			'Proposal pages are never changed. Run it ' .
			'before taking the extension out of LocalSettings.php; its tables go after that, with ' .
			'sql/drop-tables.sql.'
		);
		$this->addOption( 'remove', 'Remove it. Without this, only say what there is' );
		$this->addOption( 'consent-log', 'Delete the entries of the consent log as well' );
		$this->addOption( 'keep-consent-log', 'Keep the entries of the consent log (the runbook says how ' .
			'to keep them from readers once the extension is gone)' );
		$this->addOption( 'user', 'User to delete the pages as (default: Maintenance script)', false, true );
		$this->addOption( 'reason', 'Reason for the deletion log (default: a message in the wiki\'s language)',
			false, true );
		$this->setBatchSize( 500 );
		$this->requireExtension( 'BenangMerah' );
	}

	/** @inheritDoc */
	public function execute() {
		$services = $this->getServiceContainer();
		$remove = $this->hasOption( 'remove' );
		$dropLog = $this->hasOption( 'consent-log' );
		$keepLog = $this->hasOption( 'keep-consent-log' );
		if ( $dropLog && $keepLog ) {
			$this->fatalError( 'Give --consent-log or --keep-consent-log, not both.' );
		}
		$dbw = $this->getPrimaryDB();

		$pages = $this->resultPages( $dbw );
		$found = $this->survey( $dbw, $pages );
		$this->output( "Benang Merah on this wiki:\n" . $this->describe( $found ) );
		$embeds = $this->embeddingPages( $dbw, array_keys( $pages ) );
		if ( $embeds ) {
			$this->output( "Pages that show a result with {{#benangmerah:}}, to edit by hand: without the " .
				"extension they show that text instead.\n" );
			foreach ( array_slice( $embeds, 0, self::EMBEDS_LISTED ) as $name ) {
				$this->output( "  $name\n" );
			}
			if ( count( $embeds ) > self::EMBEDS_LISTED ) {
				$this->output( '  and ' . ( count( $embeds ) - self::EMBEDS_LISTED ) . " more\n" );
			}
		}
		if ( !$remove ) {
			$this->output( "Nothing was removed. --remove removes the pages, every revision of them, their " .
				"change tags and watchlist entries; add --consent-log to delete the consent log's entries " .
				"as well, or --keep-consent-log to keep them. The tables go with sql/drop-tables.sql once the " .
				"extension is out of LocalSettings.php.\n" );
			return;
		}

		if ( $found['missing'] ) {
			$this->fatalError( 'The table ' . implode( ', ', $found['missing'] ) . ' is missing, and the ' .
				'extension needs its tables to delete result pages. Run update.php, then this script, and ' .
				'drop the tables only once the extension is out of LocalSettings.php.' );
		}
		if ( $found['log'] && !$dropLog && !$keepLog ) {
			$this->fatalError( "The consent log has {$found['log']} entries. Once the extension is gone, " .
				'MediaWiki no longer knows that only users with the benangmerah-consent right may read it ' .
				'and shows it to everyone. ' .
				'Decide with the host: --consent-log deletes the entries, --keep-consent-log keeps them, ' .
				'and the runbook says how to keep them from readers. Nothing was removed.' );
		}
		$readOnly = $services->getReadOnlyMode()->getReason();
		if ( $readOnly !== false ) {
			$this->fatalError( "The wiki is read-only, so nothing was removed: $readOnly" );
		}

		$failed = $this->deletePages( $pages );
		$revisions = 0;
		$texts = 0;
		$elsewhere = 0;
		$summaries = 0;
		foreach ( $this->archivedBatches( $dbw, array_keys( $pages ) ) as $revIds ) {
			[ $gone, $outside, $comments ] = $this->purgeRevisions( $dbw, $revIds );
			$revisions += count( $revIds );
			$texts += $gone;
			$elsewhere += $outside;
			$summaries += $comments;
			$this->waitForReplication();
		}
		$this->output( "Removed $revisions revisions for good, with $texts stored texts and $summaries " .
			"edit summaries that nothing else used.\n" );
		if ( $elsewhere ) {
			$this->output( "The text of $elsewhere of them is kept outside the wiki's text table, in external " .
				"storage, and stays there: ask the database's administrator to remove it.\n" );
		}
		$unwatched = $this->unwatch( $dbw, $pages );
		$this->output( "Took $unwatched watchlist entries off.\n" );
		if ( $dropLog ) {
			[ $entries, $reasons ] = $this->deleteConsentLog( $dbw );
			$this->output( "Deleted $entries consent log entries, with $reasons reasons that nothing else " .
				"used.\n" );
		}
		$this->deleteTags( $dbw );

		$left = $this->survey( $dbw, $this->resultPages( $dbw ) );
		$this->output( "What is left:\n" . $this->describe( $left ) );
		if ( $failed || $left['pages'] || $left['archived'] ) {
			$this->fatalError( 'Some pages or revisions could not be removed' .
				( $failed ? ': ' . implode( ', ', $failed ) : '' ) . '. Run this again once that is fixed.' );
		}
		$this->output( "Done. Now take the extension out of LocalSettings.php and drop its tables with " .
			"sql/drop-tables.sql, as the runbook says.\n" );
	}

	/**
	 * @return int[] The namespaces of results and of talk about them
	 */
	private function namespaces(): array {
		return [ NS_BENANGMERAH, NS_BENANGMERAH_TALK ];
	}

	/**
	 * @param IDatabase $db
	 * @return array<int,Title> The pages in the namespaces of results, and any other page that
	 *  holds a result, as one moved by an earlier version, by page id
	 */
	private function resultPages( IDatabase $db ): array {
		$rows = $db->newSelectQueryBuilder()
			->select( [ 'page_id', 'page_namespace', 'page_title' ] )
			->from( 'page' )
			->where( $db->orExpr( [
				$db->expr( 'page_namespace', '=', $this->namespaces() ),
				$db->expr( 'page_content_model', '=', WikithonPages::CONTENT_MODEL ),
			] ) )
			->orderBy( 'page_id' )
			->caller( __METHOD__ )
			->fetchResultSet();
		$pages = [];
		foreach ( $rows as $row ) {
			$pages[(int)$row->page_id] = Title::makeTitle( (int)$row->page_namespace, $row->page_title );
		}
		return $pages;
	}

	/**
	 * @param IDatabase $db
	 * @param array<int,Title> $pages As resultPages() gives them
	 * @return array What there is: how many pages, revisions, archived revisions, watchlist
	 *  entries and consent log entries ('pages', 'revisions', 'archived', 'watched', 'log'),
	 *  the uses of each change tag by name ('tags'), and which tables exist and which do not
	 *  ('tables', 'missing')
	 */
	private function survey( IDatabase $db, array $pages ): array {
		$revisions = $pages ? (int)$db->newSelectQueryBuilder()
			->select( 'COUNT(*)' )
			->from( 'revision' )
			->where( [ 'rev_page' => array_keys( $pages ) ] )
			->caller( __METHOD__ )
			->fetchField() : 0;
		$archived = 0;
		foreach ( $this->archivedConditions( $db, [] ) as $conds ) {
			$archived += (int)$db->newSelectQueryBuilder()
				->select( 'COUNT(*)' )
				->from( 'archive' )
				->where( $conds )
				->caller( __METHOD__ )
				->fetchField();
		}
		$watched = (int)$db->newSelectQueryBuilder()
			->select( 'COUNT(*)' )
			->from( 'watchlist' )
			->where( $this->watchConditions( $db, $pages ) )
			->caller( __METHOD__ )
			->fetchField();
		$log = (int)$db->newSelectQueryBuilder()
			->select( 'COUNT(*)' )
			->from( 'logging' )
			->where( [ 'log_type' => ConsentLog::TYPE ] )
			->caller( __METHOD__ )
			->fetchField();
		$tags = [];
		$rows = $db->newSelectQueryBuilder()
			->select( [ 'ctd_name', 'ctd_count' ] )
			->from( 'change_tag_def' )
			->where( [ 'ctd_name' => self::TAGS ] )
			->caller( __METHOD__ )
			->fetchResultSet();
		foreach ( $rows as $row ) {
			$tags[$row->ctd_name] = (int)$row->ctd_count;
		}
		$tables = [];
		$missing = [];
		foreach ( Tables::ALL as $table ) {
			if ( $db->tableExists( $table, __METHOD__ ) ) {
				$tables[] = $table;
			} else {
				$missing[] = $table;
			}
		}
		return [
			'pages' => count( $pages ),
			'revisions' => $revisions,
			'archived' => $archived,
			'watched' => $watched,
			'log' => $log,
			'tags' => $tags,
			'tables' => $tables,
			'missing' => $missing,
		];
	}

	/**
	 * @param array $found As survey() gives it
	 * @return string One line for each kind of thing, indented
	 */
	private function describe( array $found ): string {
		$tags = [];
		foreach ( $found['tags'] as $name => $uses ) {
			$tags[] = "$name ($uses uses)";
		}
		return "  Result pages and their talk pages: {$found['pages']}, with {$found['revisions']} revisions\n" .
			"  Revisions of them deleted before, kept in the archive: {$found['archived']}\n" .
			"  Watchlist entries for them: {$found['watched']}\n" .
			"  Consent log entries: {$found['log']}\n" .
			'  Change tags: ' . ( $tags ? implode( ', ', $tags ) : 'none' ) . "\n" .
			'  Tables: ' . ( $found['tables'] ? implode( ', ', $found['tables'] ) : 'none' ) . "\n";
	}

	/**
	 * The pages outside the namespaces of results that show one with {{#benangmerah:}}, which
	 * registers the result page as a template of the page, whether the result exists or not.
	 *
	 * @param IDatabase $db
	 * @param int[] $resultIds Pages that go anyway
	 * @return string[] Their names
	 */
	private function embeddingPages( IDatabase $db, array $resultIds ): array {
		$query = $db->newSelectQueryBuilder()
			->select( [ 'page_id', 'page_namespace', 'page_title' ] )
			->distinct()
			->from( 'templatelinks' )
			->join( 'linktarget', null, 'tl_target_id = lt_id' )
			->join( 'page', null, 'tl_from = page_id' )
			->where( [ 'lt_namespace' => NS_BENANGMERAH ] )
			->andWhere( $db->expr( 'page_namespace', '!=', $this->namespaces() ) )
			->orderBy( [ 'page_namespace', 'page_title' ] )
			->caller( __METHOD__ );
		$names = [];
		foreach ( $query->fetchResultSet() as $row ) {
			if ( !in_array( (int)$row->page_id, $resultIds, true ) ) {
				$names[] = Title::makeTitle( (int)$row->page_namespace, $row->page_title )->getPrefixedText();
			}
		}
		return $names;
	}

	/**
	 * @param array<int,Title> $pages
	 * @return string[] Pages that could not be deleted, with why
	 */
	private function deletePages( array $pages ): array {
		$services = $this->getServiceContainer();
		$performer = $this->getPerformer();
		$reason = $this->getOption( 'reason' ) ??
			wfMessage( 'benangmerah-remove-reason' )->inContentLanguage()->text();
		$failed = [];
		$deleted = 0;
		foreach ( $pages as $title ) {
			$page = $services->getWikiPageFactory()->newFromTitle( $title );
			$status = $services->getDeletePageFactory()->newDeletePage( $page, $performer )
				->forceImmediate( true )
				->deleteUnsafe( $reason );
			if ( $status->isOK() ) {
				$deleted++;
			} else {
				$failed[] = $title->getPrefixedText() . ' (' .
					wfMessage( $status->getMessages()[0] ?? 'unknown-error' )->text() . ')';
			}
			$this->waitForReplication();
		}
		// The rows Benang Merah keeps for a result go in updates that run after its deletion.
		DeferredUpdates::doUpdates();
		$this->output( "Deleted $deleted pages.\n" );
		return $failed;
	}

	/**
	 * Where the revisions to remove are in the archive: those of the namespaces of results,
	 * those of the pages just deleted, and any other deleted revision that held a result.
	 *
	 * @param IDatabase $db
	 * @param int[] $pageIds
	 * @return array[] Conditions, each for one select
	 */
	private function archivedConditions( IDatabase $db, array $pageIds ): array {
		$conds = [ [ 'ar_namespace' => $this->namespaces() ] ];
		if ( $pageIds ) {
			$conds[] = [ 'ar_page_id' => $pageIds ];
		}
		try {
			$model = $this->getServiceContainer()->getContentModelStore()->getId( WikithonPages::CONTENT_MODEL );
		} catch ( NameTableAccessException $e ) {
			return $conds;
		}
		// From the archive, which holds only deleted revisions, so as not to read the
		// content of every revision the wiki has.
		$revIds = $db->newSelectQueryBuilder()
			->select( 'ar_rev_id' )
			->from( 'archive' )
			->join( 'slots', null, 'slot_revision_id = ar_rev_id' )
			->join( 'content', null, 'content_id = slot_content_id' )
			->where( [ 'content_model' => $model ] )
			->andWhere( $db->expr( 'ar_namespace', '!=', $this->namespaces() ) )
			->caller( __METHOD__ )
			->fetchFieldValues();
		if ( $revIds ) {
			$conds[] = [ 'ar_rev_id' => array_map( 'intval', $revIds ) ];
		}
		return $conds;
	}

	/**
	 * @param IDatabase $dbw
	 * @param int[] $pageIds The pages just deleted
	 * @return iterable<int[]> The archived revisions to remove, a batch at a time
	 */
	private function archivedBatches( IDatabase $dbw, array $pageIds ): iterable {
		$batchSize = max( 1, (int)$this->getBatchSize() );
		foreach ( $this->archivedConditions( $dbw, $pageIds ) as $conds ) {
			do {
				$revIds = array_map( 'intval', $dbw->newSelectQueryBuilder()
					->select( 'ar_rev_id' )
					->from( 'archive' )
					->where( $conds )
					->orderBy( 'ar_rev_id' )
					->limit( $batchSize )
					->caller( __METHOD__ )
					->fetchFieldValues() );
				if ( $revIds ) {
					yield $revIds;
				}
			} while ( count( $revIds ) === $batchSize );
		}
	}

	/**
	 * Remove archived revisions for good, with their slots, the content that no other
	 * revision uses, the text of that content that the wiki keeps in its text table, and
	 * the edit summaries that nothing else uses. MediaWiki shares content between revisions
	 * that hold the same, such as the one it adds when a page is protected, and keeps each
	 * summary once for everything that says the same, so these go only when nothing else
	 * uses them.
	 *
	 * @param IDatabase $dbw
	 * @param int[] $revIds
	 * @return array{0:int,1:int,2:int} How many texts were deleted, how many are kept outside
	 *  the text table, in external storage, where this cannot reach them, and how many edit
	 *  summaries were deleted
	 */
	private function purgeRevisions( IDatabase $dbw, array $revIds ): array {
		$dbw->startAtomic( __METHOD__ );
		$contentIds = array_map( 'intval', $dbw->newSelectQueryBuilder()
			->select( 'slot_content_id' )
			->distinct()
			->from( 'slots' )
			->where( [ 'slot_revision_id' => $revIds ] )
			->caller( __METHOD__ )
			->fetchFieldValues() );
		$commentIds = array_map( 'intval', $dbw->newSelectQueryBuilder()
			->select( 'ar_comment_id' )
			->distinct()
			->from( 'archive' )
			->where( [ 'ar_rev_id' => $revIds ] )
			->caller( __METHOD__ )
			->fetchFieldValues() );
		$this->deleteTagRows( $dbw, 'ct_rev_id', $revIds );
		$dbw->newDeleteQueryBuilder()
			->deleteFrom( 'archive' )
			->where( [ 'ar_rev_id' => $revIds ] )
			->caller( __METHOD__ )
			->execute();
		$dbw->newDeleteQueryBuilder()
			->deleteFrom( 'slots' )
			->where( [ 'slot_revision_id' => $revIds ] )
			->caller( __METHOD__ )
			->execute();
		$texts = 0;
		$outside = 0;
		$used = $contentIds ? array_map( 'intval', $dbw->newSelectQueryBuilder()
			->select( 'slot_content_id' )
			->distinct()
			->from( 'slots' )
			->where( [ 'slot_content_id' => $contentIds ] )
			->caller( __METHOD__ )
			->fetchFieldValues() ) : [];
		$unused = array_values( array_diff( $contentIds, $used ) );
		if ( $unused ) {
			$addresses = array_values( array_unique( $dbw->newSelectQueryBuilder()
				->select( 'content_address' )
				->from( 'content' )
				->where( [ 'content_id' => $unused ] )
				->caller( __METHOD__ )
				->fetchFieldValues() ) );
			$dbw->newDeleteQueryBuilder()
				->deleteFrom( 'content' )
				->where( [ 'content_id' => $unused ] )
				->caller( __METHOD__ )
				->execute();
			$stillAddressed = $addresses ? $dbw->newSelectQueryBuilder()
				->select( 'content_address' )
				->distinct()
				->from( 'content' )
				->where( [ 'content_address' => $addresses ] )
				->caller( __METHOD__ )
				->fetchFieldValues() : [];
			$textIds = [];
			foreach ( array_diff( $addresses, $stillAddressed ) as $address ) {
				if ( preg_match( '/^tt:(\d+)$/', $address, $m ) ) {
					$textIds[] = (int)$m[1];
				} else {
					$outside++;
				}
			}
			if ( $textIds ) {
				$flags = $dbw->newSelectQueryBuilder()
					->select( 'old_flags' )
					->from( 'text' )
					->where( [ 'old_id' => $textIds ] )
					->caller( __METHOD__ )
					->fetchFieldValues();
				foreach ( $flags as $flag ) {
					if ( in_array( 'external', explode( ',', (string)$flag ), true ) ) {
						$outside++;
					}
				}
				$dbw->newDeleteQueryBuilder()
					->deleteFrom( 'text' )
					->where( [ 'old_id' => $textIds ] )
					->caller( __METHOD__ )
					->execute();
				$texts += $dbw->affectedRows();
			}
		}
		$summaries = $this->deleteUnusedComments( $dbw, $commentIds );
		$dbw->endAtomic( __METHOD__ );
		return [ $texts, $outside, $summaries ];
	}

	/**
	 * Delete these comments where nothing in MediaWiki's tables uses them any more.
	 *
	 * @param IDatabase $dbw
	 * @param int[] $ids
	 * @return int How many were deleted
	 */
	private function deleteUnusedComments( IDatabase $dbw, array $ids ): int {
		$ids = array_values( array_unique( array_filter( $ids ) ) );
		foreach ( self::COMMENT_FIELDS as $table => $fields ) {
			if ( !$ids || !$dbw->tableExists( $table, __METHOD__ ) ) {
				continue;
			}
			foreach ( $fields as $field ) {
				$used = $dbw->newSelectQueryBuilder()
					->select( $field )
					->distinct()
					->from( $table )
					->where( [ $field => $ids ] )
					->caller( __METHOD__ )
					->fetchFieldValues();
				$ids = array_values( array_diff( $ids, array_map( 'intval', $used ) ) );
			}
		}
		if ( !$ids ) {
			return 0;
		}
		$dbw->newDeleteQueryBuilder()
			->deleteFrom( 'comment' )
			->where( [ 'comment_id' => $ids ] )
			->caller( __METHOD__ )
			->execute();
		return $dbw->affectedRows();
	}

	/**
	 * Delete the change tags of these changes, and count them off their tags' uses, as
	 * MediaWiki does when a tag is taken off a change.
	 *
	 * @param IDatabase $dbw
	 * @param string $field ct_rev_id, ct_log_id or ct_rc_id
	 * @param int[] $ids
	 */
	private function deleteTagRows( IDatabase $dbw, string $field, array $ids ): void {
		if ( !$ids ) {
			return;
		}
		$rows = $dbw->newSelectQueryBuilder()
			->select( [ 'ct_tag_id', 'uses' => 'COUNT(*)' ] )
			->from( 'change_tag' )
			->where( [ $field => $ids ] )
			->groupBy( 'ct_tag_id' )
			->caller( __METHOD__ )
			->fetchResultSet();
		if ( !$rows->numRows() ) {
			return;
		}
		$dbw->newDeleteQueryBuilder()
			->deleteFrom( 'change_tag' )
			->where( [ $field => $ids ] )
			->caller( __METHOD__ )
			->execute();
		foreach ( $rows as $row ) {
			$dbw->newUpdateQueryBuilder()
				->update( 'change_tag_def' )
				->set( [ 'ctd_count' => new RawSQLValue( 'ctd_count - ' . (int)$row->uses ) ] )
				->where( [ 'ctd_id' => (int)$row->ct_tag_id ] )
				->caller( __METHOD__ )
				->execute();
		}
	}

	/**
	 * @param IDatabase $db
	 * @param array<int,Title> $pages
	 * @return IExpression The watchlist entries of result pages and their talk pages
	 */
	private function watchConditions( IDatabase $db, array $pages ): IExpression {
		$conds = [ $db->expr( 'wl_namespace', '=', $this->namespaces() ) ];
		foreach ( $pages as $title ) {
			if ( !in_array( $title->getNamespace(), $this->namespaces(), true ) ) {
				$conds[] = $db->expr( 'wl_namespace', '=', $title->getNamespace() )
					->and( 'wl_title', '=', $title->getDBkey() );
			}
		}
		return $db->orExpr( $conds );
	}

	/**
	 * Take result pages and their talk pages off every watchlist, through MediaWiki, which
	 * also clears what goes with an entry, such as when it expires.
	 *
	 * @param IDatabase $dbw
	 * @param array<int,Title> $pages The pages deleted, as resultPages() gave them
	 * @return int How many entries were taken off
	 */
	private function unwatch( IDatabase $dbw, array $pages ): int {
		$services = $this->getServiceContainer();
		$rows = $dbw->newSelectQueryBuilder()
			->select( [ 'wl_user', 'wl_namespace', 'wl_title' ] )
			->from( 'watchlist' )
			->where( $this->watchConditions( $dbw, $pages ) )
			->caller( __METHOD__ )
			->fetchResultSet();
		$byUser = [];
		foreach ( $rows as $row ) {
			$byUser[(int)$row->wl_user][] = Title::makeTitle( (int)$row->wl_namespace, $row->wl_title );
		}
		$done = 0;
		foreach ( $byUser as $userId => $titles ) {
			$user = $services->getUserIdentityLookup()->getUserIdentityByUserId( $userId );
			if ( !$user ) {
				continue;
			}
			foreach ( array_chunk( $titles, max( 1, (int)$this->getBatchSize() ) ) as $batch ) {
				if ( $services->getWatchedItemStore()->removeWatchBatchForUser( $user, $batch ) ) {
					$done += count( $batch );
				}
			}
		}
		return $done;
	}

	/**
	 * @param IDatabase $dbw
	 * @return array{0:int,1:int} How many entries of the consent log were deleted, and how
	 *  many of the curators' reasons
	 */
	private function deleteConsentLog( IDatabase $dbw ): array {
		$batchSize = max( 1, (int)$this->getBatchSize() );
		$deleted = 0;
		$reasons = 0;
		do {
			$logIds = array_map( 'intval', $dbw->newSelectQueryBuilder()
				->select( 'log_id' )
				->from( 'logging' )
				->where( [ 'log_type' => ConsentLog::TYPE ] )
				->orderBy( 'log_id' )
				->limit( $batchSize )
				->caller( __METHOD__ )
				->fetchFieldValues() );
			if ( !$logIds ) {
				break;
			}
			$dbw->startAtomic( __METHOD__ );
			$commentIds = array_map( 'intval', $dbw->newSelectQueryBuilder()
				->select( 'log_comment_id' )
				->distinct()
				->from( 'logging' )
				->where( [ 'log_id' => $logIds ] )
				->caller( __METHOD__ )
				->fetchFieldValues() );
			$this->deleteTagRows( $dbw, 'ct_log_id', $logIds );
			// The records are not sent to recent changes; this is in case one was.
			$rcIds = array_map( 'intval', $dbw->newSelectQueryBuilder()
				->select( 'rc_id' )
				->from( 'recentchanges' )
				->where( [ 'rc_logid' => $logIds ] )
				->caller( __METHOD__ )
				->fetchFieldValues() );
			if ( $rcIds ) {
				$this->deleteTagRows( $dbw, 'ct_rc_id', $rcIds );
				$dbw->newDeleteQueryBuilder()
					->deleteFrom( 'recentchanges' )
					->where( [ 'rc_id' => $rcIds ] )
					->caller( __METHOD__ )
					->execute();
			}
			$dbw->newDeleteQueryBuilder()
				->deleteFrom( 'log_search' )
				->where( [ 'ls_log_id' => $logIds ] )
				->caller( __METHOD__ )
				->execute();
			$dbw->newDeleteQueryBuilder()
				->deleteFrom( 'logging' )
				->where( [ 'log_id' => $logIds ] )
				->caller( __METHOD__ )
				->execute();
			$deleted += $dbw->affectedRows();
			$reasons += $this->deleteUnusedComments( $dbw, $commentIds );
			$dbw->endAtomic( __METHOD__ );
			$this->waitForReplication();
		} while ( count( $logIds ) === $batchSize );
		return [ $deleted, $reasons ];
	}

	/**
	 * Delete the extension's change tags, with any use of them that is left. The tag counts
	 * of other changes moved too, so MediaWiki reads them again.
	 *
	 * @param IDatabase $dbw
	 */
	private function deleteTags( IDatabase $dbw ): void {
		$store = $this->getServiceContainer()->getChangeTagsStore();
		$defined = $dbw->newSelectQueryBuilder()
			->select( 'ctd_name' )
			->from( 'change_tag_def' )
			->where( [ 'ctd_name' => self::TAGS ] )
			->caller( __METHOD__ )
			->fetchFieldValues();
		foreach ( $defined as $tag ) {
			$store->deleteTagEverywhere( $tag );
		}
		$store->purgeTagCacheAll();
		if ( $defined ) {
			$this->output( 'Deleted the change tags ' . implode( ', ', $defined ) . ".\n" );
		}
	}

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
}

// @codeCoverageIgnoreStart
$maintClass = RemoveData::class;
require_once RUN_MAINTENANCE_IF_MAIN;
// @codeCoverageIgnoreEnd
