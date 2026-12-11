<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\CommentStore\CommentStoreComment;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\Curation;
use MediaWiki\Extension\BenangMerah\Clusters\CurationException;
use MediaWiki\Extension\BenangMerah\Content\ClustersContent;
use MediaWiki\Json\FormatJson;
use MediaWiki\Page\WikiPageFactory;
use MediaWiki\Permissions\Authority;
use MediaWiki\Permissions\PermissionStatus;
use MediaWiki\Revision\RevisionRecord;
use MediaWiki\Revision\SlotRecord;
use MediaWiki\Title\Title;
use MediaWiki\User\UserIdentity;
use StatusValue;
use stdClass;
use Wikimedia\Message\ITextFormatter;
use Wikimedia\Message\MessageValue;

/**
 * Saves curator actions and imports as ordinary wiki edits: through the page
 * update API, with an edit summary in the wiki's language and a change tag, so
 * each one shows in the page history, in recent changes and on watchlists, and
 * can be undone like any other edit.
 */
class CurationService {

	/** Right needed for curator actions. */
	public const RIGHT = 'benangmerah-curate';

	/** Change tag on curator actions. */
	public const TAG_CURATION = 'benangmerah-curation';

	/** Change tag on imported results. */
	public const TAG_IMPORT = 'benangmerah-import';

	private WikithonPages $pages;

	private WikiPageFactory $wikiPageFactory;

	private ITextFormatter $contentLanguageFormatter;

	/**
	 * @param WikithonPages $pages
	 * @param WikiPageFactory $wikiPageFactory
	 * @param ITextFormatter $contentLanguageFormatter Formats edit summaries in the wiki's language
	 */
	public function __construct(
		WikithonPages $pages,
		WikiPageFactory $wikiPageFactory,
		ITextFormatter $contentLanguageFormatter
	) {
		$this->pages = $pages;
		$this->wikiPageFactory = $wikiPageFactory;
		$this->contentLanguageFormatter = $contentLanguageFormatter;
	}

	/**
	 * Apply one curator action and save it as an edit.
	 *
	 * The caller checks the CSRF token. This method checks the curate right and
	 * the ordinary edit permission, which covers blocks, page protection, the
	 * namespace protection, rate limits and read-only mode.
	 *
	 * @param Authority $performer
	 * @param Title $title Page in the BenangMerah namespace
	 * @param string $op One of Curation::OPERATIONS
	 * @param string $groupId
	 * @param array $args See Curation::apply()
	 * @param int $baseRevId The revision the curator was looking at, or 0 to act on the current one
	 * @return StatusValue On success, the value is an array with 'revision' (the new
	 *  RevisionRecord, or null when nothing changed), 'parent' (the revision acted on)
	 *  and 'summary' (the edit summary)
	 */
	public function apply(
		Authority $performer, Title $title, string $op, string $groupId, array $args, int $baseRevId = 0
	): StatusValue {
		if ( !$performer->isAllowed( self::RIGHT ) ) {
			return StatusValue::newFatal( 'benangmerah-error-permission' );
		}
		$permissionStatus = PermissionStatus::newEmpty();
		if ( !$performer->authorizeWrite( 'edit', $title, $permissionStatus ) ) {
			return $permissionStatus;
		}
		$current = $this->pages->loadLatest( $title );
		if ( !$current ) {
			return StatusValue::newFatal( 'benangmerah-error-noresult', $title->getPrefixedText() );
		}
		if ( $baseRevId && $baseRevId !== $current->revision->getId() ) {
			return StatusValue::newFatal( 'benangmerah-error-conflict' );
		}
		try {
			$change = Curation::apply( $current->document->getData(), $op, $groupId, $args );
		} catch ( CurationException $e ) {
			return StatusValue::newFatal( $e->getMessageKey(), ...$e->getParams() );
		}
		if ( !$change->changed ) {
			return StatusValue::newGood( [
				'revision' => null,
				'parent' => $current->revision,
				'summary' => '',
			] );
		}
		$summary = $this->format( $change->summaryKey, $change->summaryParams );
		return $this->save(
			$performer, $title, $change->data, $summary, self::TAG_CURATION, $current->revision
		);
	}

	/**
	 * Save a whole result. Does not check permissions; apply() and the import
	 * script do that.
	 *
	 * The proposals' words are left out: the page keeps a pointer to each
	 * proposal, and views read its words from the proposal's page. A result
	 * imported before the wiki worked that way loses its copy of the words with
	 * its next save, a curator action included.
	 *
	 * @param Authority|UserIdentity $performer
	 * @param Title $title
	 * @param stdClass $data The result to save; the engine's file may still carry words
	 * @param string $summary Edit summary
	 * @param string $tag Change tag
	 * @param RevisionRecord|null $expectedParent The revision the change was made against,
	 *  or null when the page is expected not to exist yet
	 * @return StatusValue See apply()
	 */
	public function save(
		$performer, Title $title, stdClass $data, string $summary, string $tag, ?RevisionRecord $expectedParent
	): StatusValue {
		$content = new ClustersContent(
			FormatJson::encode( ClustersDocument::withoutWords( $data ), "\t", FormatJson::UTF8_OK )
		);
		$updater = $this->wikiPageFactory->newFromTitle( $title )->newPageUpdater( $performer );
		// Compare and swap: refuse to overwrite an edit that came in after the result was read.
		if ( $updater->hasEditConflict( $expectedParent ? $expectedParent->getId() : 0 ) ) {
			return StatusValue::newFatal( 'benangmerah-error-conflict' );
		}
		$updater->setContent( SlotRecord::MAIN, $content );
		$updater->addTag( $tag );
		$revision = $updater->saveRevision(
			CommentStoreComment::newUnsavedComment( $summary ),
			$expectedParent ? EDIT_UPDATE : EDIT_NEW
		);
		$status = $updater->getStatus();
		if ( !$status->isOK() ) {
			return $status;
		}
		return StatusValue::newGood( [
			'revision' => $revision,
			'parent' => $expectedParent,
			'summary' => $summary,
		] );
	}

	/**
	 * @param string $key
	 * @param array $params
	 * @return string Message text in the wiki's language
	 */
	public function format( string $key, array $params ): string {
		return $this->contentLanguageFormatter->format( MessageValue::new( $key, $params ) );
	}
}
