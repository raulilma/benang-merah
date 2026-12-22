<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Consent;

use Exception;
use MediaWiki\Extension\BenangMerah\ProposalRule;
use MediaWiki\Parser\ParserOutput;
use MediaWiki\Revision\RevisionLookup;
use MediaWiki\Revision\RevisionRecord;
use MediaWiki\Revision\RevisionRenderer;
use MediaWiki\User\UserNameUtils;
use Psr\Log\LoggerInterface;
use Wikimedia\IPUtils;
use Wikimedia\ObjectCache\WANObjectCache;
use Wikimedia\Rdbms\IConnectionProvider;
use Wikimedia\Timestamp\ConvertibleTimestamp;

/**
 * What ConsentRule needs to know about a page's history: who made each
 * revision, and whether a revision put the page in a category: the latest
 * one, an older one that may have recorded the yes, or, where a later edit
 * waits for review, the revision a reviewer accepted and the edit that waits.
 *
 * Whether a revision put its page in a category is what it answered when it
 * was saved, as RevisionAnswers recorded it, so a later change to a template
 * changes nothing about it. Only a revision saved before Benang Merah recorded
 * answers is read again, with the templates as they are now, since nothing
 * else can tell (see ConsentRule::answer()): an older revision by rendering
 * it, as MediaWiki does when it saves a page's links, with the answer cached
 * by revision id, and a page's latest revision from the page's category
 * links, which MediaWiki keeps from the same rendering. A revision that
 * MediaWiki adds without an edit holds the same content as the revision before
 * it, so it says what that one said: AnswerRecorder records it so when a page
 * is moved, but when a page is protected nothing is recorded, and such a
 * revision is read through the one before it. A revision whose text is
 * hidden, or that was suppressed, is never read, and no answer recorded or
 * cached for it is used.
 */
class ConsentHistory {

	private IConnectionProvider $dbProvider;

	private RevisionLookup $revisionLookup;

	private RevisionRenderer $revisionRenderer;

	private WANObjectCache $cache;

	private LoggerInterface $logger;

	private RevisionAnswers $answers;

	private UserNameUtils $userNameUtils;

	/**
	 * @param IConnectionProvider $dbProvider
	 * @param RevisionLookup $revisionLookup
	 * @param RevisionRenderer $revisionRenderer
	 * @param WANObjectCache $cache
	 * @param LoggerInterface $logger
	 * @param RevisionAnswers $answers
	 * @param UserNameUtils $userNameUtils
	 */
	public function __construct(
		IConnectionProvider $dbProvider,
		RevisionLookup $revisionLookup,
		RevisionRenderer $revisionRenderer,
		WANObjectCache $cache,
		LoggerInterface $logger,
		RevisionAnswers $answers,
		UserNameUtils $userNameUtils
	) {
		$this->dbProvider = $dbProvider;
		$this->revisionLookup = $revisionLookup;
		$this->revisionRenderer = $revisionRenderer;
		$this->cache = $cache;
		$this->logger = $logger;
		$this->answers = $answers;
		$this->userNameUtils = $userNameUtils;
	}

	/**
	 * @param int[] $pageIds
	 * @return array<int,array<int,array{id:int,actor:int,named:bool,time:string,hidden:bool}>>
	 *  The revisions of each page, oldest first, by page id. A revision is named when it
	 *  was made by a user name, rather than an IP address or a temporary account, which
	 *  ConsentRule treats alike on purpose (see ConsentRule::recordedByAuthor()), and
	 *  hidden when its text is hidden or it was suppressed (see ProposalRule::isHidden()).
	 *  Its time is when it was saved, in 14 digits.
	 */
	public function getRevisions( array $pageIds ): array {
		$pageIds = array_values( array_unique( array_filter( $pageIds ) ) );
		if ( !$pageIds ) {
			return [];
		}
		$rows = $this->dbProvider->getReplicaDatabase()->newSelectQueryBuilder()
			->select( [ 'rev_page', 'rev_id', 'rev_actor', 'rev_timestamp', 'rev_deleted', 'actor_name' ] )
			->from( 'revision' )
			->join( 'actor', null, 'actor_id = rev_actor' )
			->where( [ 'rev_page' => $pageIds ] )
			->orderBy( [ 'rev_page', 'rev_timestamp', 'rev_id' ] )
			->caller( __METHOD__ )
			->fetchResultSet();
		$revisions = [];
		foreach ( $rows as $row ) {
			$revisions[(int)$row->rev_page][] = [
				'id' => (int)$row->rev_id,
				'actor' => (int)$row->rev_actor,
				'named' => !IPUtils::isIPAddress( (string)$row->actor_name )
					&& !$this->userNameUtils->isTemp( (string)$row->actor_name ),
				'time' => (string)ConvertibleTimestamp::convert( TS_MW, $row->rev_timestamp ),
				'hidden' => ProposalRule::isHidden( (int)$row->rev_deleted ),
			];
		}
		return $revisions;
	}

	/**
	 * Read the recorded answers of these revisions at once, so that isInCategory()
	 * needs no query of its own for them.
	 *
	 * @param int[] $revIds
	 * @param string[] $categories DB keys of categories, without the namespace
	 */
	public function preload( array $revIds, array $categories ): void {
		$this->answers->get( $revIds, $categories );
	}

	/**
	 * @param int $revId
	 * @param string $category A category's DB key, without the namespace
	 * @return bool|null Whether that revision put its page in the category when it was
	 *  saved, or null when that cannot be told: the revision cannot be read, or must not
	 *  be, since its text is hidden or it was suppressed; or it was saved since Benang
	 *  Merah records answers, has none, and is not a copy of the revision before it
	 */
	public function isInCategory( int $revId, string $category ): ?bool {
		$revision = $this->revisionLookup->getRevisionById( $revId );
		for ( $steps = 0; ; $steps++ ) {
			if ( !$revision || ProposalRule::isHidden( $revision->getVisibility() ) ) {
				return null;
			}
			$revId = (int)$revision->getId();
			$recorded = $this->answers->get( [ $revId ], [ $category ] )[$revId][$category] ?? null;
			if ( $recorded !== null || $this->answers->savedBefore( $revId )
				|| $steps >= ConsentRule::MAX_REVISIONS_READ
			) {
				break;
			}
			// MediaWiki adds a revision without an edit when a page is protected, and
			// records nothing for it. It holds what the revision before it held, so it
			// says what that one said.
			$revision = $this->sameContentBefore( $revision );
		}
		return ConsentRule::answer(
			$recorded,
			$this->answers->savedBefore( $revId ),
			fn () => $this->rendered( $revision, $category )
		);
	}

	/**
	 * Whether the latest revision of each page put its page in a category, for
	 * many pages at once. The caller knows that these revisions may be read.
	 *
	 * @param array<int,int> $latest The latest revision of each page, by page id
	 * @param string $category A category's DB key, without the namespace
	 * @param callable(int[]):array<int,true> $linked Which of the given pages the category
	 *  links put in the category now, by page id. Asked only about pages whose latest
	 *  revision was saved before Benang Merah recorded answers and has none.
	 * @return array<int,bool|null> By page id: whether the latest revision put its page in
	 *  the category when it was saved, or null when that cannot be told
	 */
	public function latestInCategory( array $latest, string $category, callable $linked ): array {
		$recorded = $this->answers->get( array_values( $latest ), [ $category ] );
		$unrecorded = [];
		foreach ( $latest as $pageId => $revId ) {
			if ( !isset( $recorded[$revId][$category] ) && $this->answers->savedBefore( $revId ) ) {
				$unrecorded[] = $pageId;
			}
		}
		$linkedNow = $unrecorded ? $linked( $unrecorded ) : [];
		$answers = [];
		foreach ( $latest as $pageId => $revId ) {
			$answers[$pageId] = isset( $recorded[$revId][$category] ) || $this->answers->savedBefore( $revId )
				? ConsentRule::answer(
					$recorded[$revId][$category] ?? null,
					true,
					static fn () => isset( $linkedNow[$pageId] )
				)
				// Saved since answers are recorded, without one: perhaps a revision added
				// without an edit, such as by protecting the page (see isInCategory()).
				: $this->isInCategory( $revId, $category );
		}
		return $answers;
	}

	/**
	 * A revision that MediaWiki added without an edit, such as by protecting the
	 * page, holds the content of the revision before it, and says what that one
	 * said: here, and in recordConsentAnswers.php.
	 *
	 * @param RevisionRecord $revision
	 * @return RevisionRecord|null The revision before it, when both hold the same content,
	 *  as when MediaWiki adds a revision without an edit; otherwise null
	 */
	public function sameContentBefore( RevisionRecord $revision ): ?RevisionRecord {
		$parentId = (int)$revision->getParentId();
		$parent = $parentId > 0 ? $this->revisionLookup->getRevisionById( $parentId ) : null;
		return $parent && $parent->getPageId() === $revision->getPageId() && $revision->hasSameContent( $parent )
			? $parent
			: null;
	}

	/**
	 * @param RevisionRecord $revision A revision saved before Benang Merah recorded answers
	 * @param string $category A category's DB key, without the namespace
	 * @return bool|null Whether the revision, rendered now, puts its page in the category,
	 *  or null when it cannot be read
	 */
	private function rendered( RevisionRecord $revision, string $category ): ?bool {
		$revId = (int)$revision->getId();
		$answer = $this->cache->getWithSetCallback(
			$this->cache->makeKey( 'benangmerah-revision-category', $revId, md5( $category ) ),
			WANObjectCache::TTL_WEEK,
			function ( $old, &$ttl ) use ( $revision, $category ) {
				$categories = $this->renderCategories( $revision );
				if ( $categories === null ) {
					$ttl = WANObjectCache::TTL_UNCACHEABLE;
					return 'unknown';
				}
				return in_array( $category, $categories, true ) ? 'yes' : 'no';
			}
		);
		return $answer === 'unknown' ? null : $answer === 'yes';
	}

	/**
	 * Render a revision with the templates as they are now, for a revision saved
	 * before Benang Merah recorded answers: here, and in recordConsentAnswers.php,
	 * which records them. The caller checks that the revision may be read.
	 *
	 * @param RevisionRecord $revision
	 * @return string[]|null DB keys of the categories the revision puts its page in,
	 *  or null when it cannot be read
	 */
	public function renderCategories( RevisionRecord $revision ): ?array {
		$output = $this->render( $revision );
		return $output ? array_map( 'strval', $output->getCategoryNames() ) : null;
	}

	/**
	 * Render a revision with the templates as they are now, as for its page's
	 * links, for renderCategories() and recordConsentAnswers.php, which reads its
	 * categories and its age band from the same rendering. The caller checks that
	 * the revision may be read, and takes only answers from it, never the text.
	 *
	 * @param RevisionRecord $revision
	 * @return ParserOutput|null The rendering, or null when the revision cannot be read
	 */
	public function render( RevisionRecord $revision ): ?ParserOutput {
		try {
			// A hidden or suppressed revision never gets here.
			$rendered = $this->revisionRenderer->getRenderedRevision( $revision, null, null, [
				'audience' => RevisionRecord::RAW,
				'for-links-update' => true,
			] );
			return $rendered ? $rendered->getRevisionParserOutput( [ 'generate-html' => false ] ) : null;
		} catch ( Exception $e ) {
			$this->logger->warning( 'Cannot render revision {revId}: {message}', [
				'revId' => $revision->getId(),
				'message' => $e->getMessage(),
			] );
			return null;
		}
	}
}
