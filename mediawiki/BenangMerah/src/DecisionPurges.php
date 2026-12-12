<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Hook\ArticleMergeCompleteHook;
use MediaWiki\Hook\PageMoveCompleteHook;
use MediaWiki\Page\Hook\PageDeleteCompleteHook;
use MediaWiki\Page\Hook\PageUndeleteCompleteHook;
use MediaWiki\Page\Hook\RevisionFromEditCompleteHook;
use MediaWiki\Page\ProperPageIdentity;
use MediaWiki\Permissions\Authority;
use MediaWiki\Revision\RevisionRecord;
use MediaWiki\Title\Title;

/**
 * Drops what the views keep of the results that pin a proposal to a page (see
 * DecisionCache) each time MediaWiki, FlaggedRevs or Approved Revs tells of a
 * change to the page that may change whether the proposal is used. The
 * consent log and the answers recorded for revisions purge it themselves
 * (ConsentLog, RevisionAnswers).
 *
 * LinksUpdateComplete, ArticleRevisionVisibilitySet and AfterImportPage are
 * handled without their interfaces, which MediaWiki 1.47 moved to other
 * namespaces, and so are BlockIpComplete and UnblockUserComplete, whose
 * interfaces live with the special pages.
 */
class DecisionPurges implements
	ArticleMergeCompleteHook,
	PageDeleteCompleteHook,
	PageMoveCompleteHook,
	PageUndeleteCompleteHook,
	RevisionFromEditCompleteHook
{

	private DecisionCache $decisions;

	/**
	 * @param DecisionCache $decisions
	 */
	public function __construct( DecisionCache $decisions ) {
		$this->decisions = $decisions;
	}

	/**
	 * A page saved, created, protected or imported on Special:Import: its latest
	 * revision is another one.
	 *
	 * @inheritDoc
	 */
	public function onRevisionFromEditComplete( $wikiPage, $rev, $originalRevId, $user, &$tags ) {
		$this->decisions->purgePages( [ $wikiPage->getId() ] );
	}

	/**
	 * The categories and page properties of a page changed, after an edit or
	 * after a template it uses changed. They say whether it is a proposal page,
	 * whether its writer consented or opted out, and whether Approved Revs
	 * reviews it.
	 *
	 * @param mixed $linksUpdate LinksUpdate
	 * @param mixed $ticket
	 */
	public function onLinksUpdateComplete( $linksUpdate, $ticket ) {
		$this->decisions->purgePages( [ $linksUpdate->getPageId() ] );
	}

	/**
	 * A revision's text or its author was hidden, or shown again.
	 *
	 * @param Title $title
	 * @param mixed $ids
	 * @param mixed $visibilityChangeMap
	 */
	public function onArticleRevisionVisibilitySet( $title, $ids, $visibilityChangeMap ) {
		$this->decisions->purgePages( [ $title->getArticleID() ] );
	}

	/**
	 * Revisions were imported into a page from a dump.
	 *
	 * @param Title $title
	 * @param mixed $foreignTitle
	 * @param mixed $revCount
	 * @param mixed $sRevCount
	 * @param mixed $pageInfo
	 */
	public function onAfterImportPage( $title, $foreignTitle, $revCount, $sRevCount, $pageInfo ) {
		$this->decisions->purgePages( [ $title->getArticleID() ] );
	}

	/**
	 * A page was moved, perhaps out of the proposal namespaces or into them.
	 *
	 * @inheritDoc
	 */
	public function onPageMoveComplete( $old, $new, $user, $pageid, $redirid, $reason, $revision ) {
		$this->decisions->purgePages( [ (int)$pageid ] );
	}

	/**
	 * The history of one page was merged into another, which now has other
	 * revisions and authors.
	 *
	 * @inheritDoc
	 */
	public function onArticleMergeComplete( $targetTitle, $destTitle ) {
		$this->decisions->purgePages( [ $targetTitle->getArticleID(), $destTitle->getArticleID() ] );
	}

	/**
	 * Views find a deleted page gone at once; this only keeps nothing on for it.
	 *
	 * @param ProperPageIdentity $page
	 * @param Authority $deleter
	 * @param string $reason
	 * @param int $pageID
	 * @param RevisionRecord $deletedRev
	 * @param mixed $logEntry ManualLogEntry
	 * @param int $archivedRevisionCount
	 */
	public function onPageDeleteComplete(
		ProperPageIdentity $page,
		Authority $deleter,
		string $reason,
		int $pageID,
		RevisionRecord $deletedRev,
		$logEntry,
		int $archivedRevisionCount
	) {
		$this->decisions->purgePages( [ $pageID ] );
	}

	/**
	 * A page was restored, with the revisions an administrator chose. $page is the
	 * page as it was before, without an id when it did not exist, so the page is
	 * the one the restored revision is on now. MediaWiki 1.43 and 1.47 give the
	 * restored pages as [ page id => true ], with the ids the revisions had when
	 * they were deleted (see DecisionCache::pageIds()).
	 *
	 * @param ProperPageIdentity $page
	 * @param Authority $restorer
	 * @param string $reason
	 * @param RevisionRecord $restoredRev
	 * @param mixed $logEntry ManualLogEntry
	 * @param int $restoredRevisionCount
	 * @param bool $created
	 * @param array $restoredPageIds
	 */
	public function onPageUndeleteComplete(
		ProperPageIdentity $page,
		Authority $restorer,
		string $reason,
		RevisionRecord $restoredRev,
		$logEntry,
		int $restoredRevisionCount,
		bool $created,
		array $restoredPageIds
	): void {
		$this->decisions->purgePages( [ $restoredRev->getPageId(), ...DecisionCache::pageIds( $restoredPageIds ) ] );
	}

	/**
	 * A reviewer accepted a revision of a page, or took the acceptance back, on
	 * FlaggedRevs.
	 *
	 * @param mixed $form RevisionReviewForm
	 * @param mixed $status
	 */
	public function onFlaggedRevsRevisionReviewFormAfterDoSubmit( $form, $status ) {
		$title = is_object( $form ) && method_exists( $form, 'getTitle' ) ? $form->getTitle() : null;
		if ( $title instanceof Title ) {
			$this->decisions->purgePages( [ $title->getArticleID() ] );
		}
	}

	/**
	 * A reviewer approved a revision of a page on Approved Revs.
	 *
	 * @param mixed $output
	 * @param Title $title
	 * @param mixed $revId
	 * @param mixed $content
	 */
	public function onApprovedRevsRevisionApproved( $output, $title, $revId, $content ) {
		$this->decisions->purgePages( [ $title->getArticleID() ] );
	}

	/**
	 * A reviewer took back the approval of a page on Approved Revs.
	 *
	 * @param mixed $output
	 * @param Title $title
	 * @param mixed $content
	 */
	public function onApprovedRevsRevisionUnapproved( $output, $title, $content ) {
		$this->decisions->purgePages( [ $title->getArticleID() ] );
	}

	/**
	 * A block was placed or changed. One that hides the user's name suppresses
	 * every revision they made, and one that stops hiding it shows them again,
	 * with no other hook, so every result is purged.
	 *
	 * @param mixed $block The block, a MediaWiki\Block\DatabaseBlock
	 * @param mixed $user Who placed it
	 * @param mixed $priorBlock The block it replaced, if any
	 */
	public function onBlockIpComplete( $block, $user, $priorBlock ) {
		if ( self::hidesName( $block ) || self::hidesName( $priorBlock ) ) {
			$this->decisions->purgeAll();
		}
	}

	/**
	 * A block was taken off. When it hid the user's name, their revisions are
	 * shown again.
	 *
	 * @param mixed $block The block, a MediaWiki\Block\DatabaseBlock
	 * @param mixed $user Who took it off
	 */
	public function onUnblockUserComplete( $block, $user ) {
		if ( self::hidesName( $block ) ) {
			$this->decisions->purgeAll();
		}
	}

	/**
	 * @param mixed $block
	 * @return bool Whether it is a block that hides the user's name
	 */
	private static function hidesName( $block ): bool {
		return is_object( $block ) && method_exists( $block, 'getHideName' ) && $block->getHideName();
	}
}
