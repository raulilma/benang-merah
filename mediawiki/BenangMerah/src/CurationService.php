<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\CommentStore\CommentStoreComment;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\Curation;
use MediaWiki\Extension\BenangMerah\Clusters\CurationException;
use MediaWiki\Extension\BenangMerah\Clusters\DirectionControls;
use MediaWiki\Extension\BenangMerah\Clusters\TextList;
use MediaWiki\Extension\BenangMerah\Content\ClustersContent;
use MediaWiki\Json\FormatJson;
use MediaWiki\Message\Message;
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
use Wikimedia\Message\ListParam;
use Wikimedia\Message\ListType;
use Wikimedia\Message\MessageParam;
use Wikimedia\Message\MessageValue;
use Wikimedia\Message\ParamType;
use Wikimedia\Message\ScalarParam;
use Wikimedia\Rdbms\ReadOnlyMode;

/**
 * Saves curator actions and imports as ordinary wiki edits: through the page
 * update API, with an edit summary in the wiki's language and a change tag, so
 * each one shows in the page history, in recent changes and on watchlists, and
 * can be undone like any other edit.
 *
 * The page update API does not check the wiki's page size limit
 * ($wgMaxArticleSize); only the edit page does. So this class checks it, and a
 * result larger than a page may be is not saved, whether it comes from an
 * import or from a curator action. Nor does it check whether the wiki is in
 * read-only mode, so this class does that too, and says what the wiki says.
 */
class CurationService {

	/** Right needed for curator actions (see Rights). */
	public const RIGHT = Rights::CURATE;

	/** Change tag on curator actions. */
	public const TAG_CURATION = 'benangmerah-curation';

	/** Change tag on imported results. */
	public const TAG_IMPORT = 'benangmerah-import';

	private WikithonPages $pages;

	private WikiPageFactory $wikiPageFactory;

	private ITextFormatter $contentLanguageFormatter;

	private ReadOnlyMode $readOnlyMode;

	private ProposalLookup $proposals;

	private ScreeningReasons $screening;

	/** The largest page this wiki takes, in bytes. */
	private int $maxSize;

	/**
	 * @param WikithonPages $pages
	 * @param WikiPageFactory $wikiPageFactory
	 * @param ITextFormatter $contentLanguageFormatter Formats edit summaries in the wiki's language
	 * @param ReadOnlyMode $readOnlyMode
	 * @param int $maxArticleSize The largest page this wiki takes, in kibibytes ($wgMaxArticleSize)
	 * @param ProposalLookup $proposals Says which proposals a curator may move
	 * @param ScreeningReasons $screening Keeps the screening reasons a save takes out
	 */
	public function __construct(
		WikithonPages $pages,
		WikiPageFactory $wikiPageFactory,
		ITextFormatter $contentLanguageFormatter,
		ReadOnlyMode $readOnlyMode,
		int $maxArticleSize,
		ProposalLookup $proposals,
		ScreeningReasons $screening
	) {
		$this->pages = $pages;
		$this->wikiPageFactory = $wikiPageFactory;
		$this->contentLanguageFormatter = $contentLanguageFormatter;
		$this->readOnlyMode = $readOnlyMode;
		$this->maxSize = $maxArticleSize * 1024;
		$this->proposals = $proposals;
		$this->screening = $screening;
	}

	/**
	 * Apply one curator action and save it as an edit.
	 *
	 * The caller checks the CSRF token. This method checks the curate right,
	 * read-only mode and the ordinary edit permission, which covers blocks, page
	 * protection, the namespace protection and rate limits.
	 *
	 * When the curator looked at an older revision than the current one, the
	 * action is applied to the current one, unless a group it acts on changed in
	 * between (see Curation::changedGroups()): a change to another group, by
	 * another curator, is kept.
	 *
	 * A curator moves, takes in or turns down only proposals they may see in
	 * the views: a proposal that is withdrawn (see ProposalLookup), or one they
	 * may not read, is left as it is, and the message does not name it.
	 *
	 * @param Authority $performer
	 * @param Title $title Page in the BenangMerah namespace
	 * @param string $op One of Curation::OPERATIONS
	 * @param string $groupId
	 * @param array $args See Curation::apply()
	 * @param int $baseRevId The revision the curator was looking at, or 0 to act on the current one
	 * @return StatusValue On success, the value is an array with 'revision' (the new
	 *  RevisionRecord, or null when nothing changed), 'parent' (the revision acted on)
	 *  and 'summary' (the edit summary), and, when the result changed, 'data' (the
	 *  changed result)
	 */
	public function apply(
		Authority $performer, Title $title, string $op, string $groupId, array $args, int $baseRevId = 0
	): StatusValue {
		if ( !$performer->isAllowed( self::RIGHT ) ) {
			return StatusValue::newFatal( 'benangmerah-error-permission' );
		}
		$readOnly = $this->checkReadOnly();
		if ( !$readOnly->isOK() ) {
			return $readOnly;
		}
		$permissionStatus = PermissionStatus::newEmpty();
		if ( !$performer->authorizeWrite( 'edit', $title, $permissionStatus ) ) {
			return $permissionStatus;
		}
		$read = $this->pages->readLatest( $title );
		if ( !$read ) {
			return StatusValue::newFatal(
				'benangmerah-error-noresult', Message::plaintextParam( $title->getPrefixedText() )
			);
		}
		if ( !$read->isOK() ) {
			// The page holds no result this wiki can read; say why.
			return $read;
		}
		/** @var LoadedResult $current */
		$current = $read->getValue();
		if ( $baseRevId && $baseRevId !== $current->revision->getId() ) {
			$seen = $this->pages->loadRevision( $baseRevId, $title );
			$changed = $seen
				? Curation::changedGroups( $seen->document, $current->document, $op, $groupId, $args )
				: [ $groupId ];
			if ( $changed ) {
				// When the revision seen cannot be read, the group is named as the curator sent it.
				return StatusValue::newFatal(
					'benangmerah-error-conflict', Message::plaintextParam( implode( ', ', $changed ) ),
					count( $changed )
				);
			}
		}
		if ( in_array( $op, [ 'move', 'split', 'take', 'decline', 'undecline' ], true ) ) {
			$withdrawn = $this->countWithdrawn( $performer, $current->document, $args['proposals'] ?? [] );
			if ( $withdrawn ) {
				$key = [
					'decline' => 'benangmerah-error-decline-withdrawn',
					'undecline' => 'benangmerah-error-undecline-withdrawn',
				][$op] ?? 'benangmerah-error-move-withdrawn';
				return StatusValue::newFatal( $key, Message::numParam( $withdrawn ) );
			}
		}
		try {
			$change = Curation::apply( $current->document->getData(), $op, $groupId, $args );
		} catch ( CurationException $e ) {
			return StatusValue::newFatal( $e->getMessageKey(), ...self::messageParams( $e->getParams() ) );
		}
		if ( !$change->changed ) {
			return StatusValue::newGood( [
				'revision' => null,
				'parent' => $current->revision,
				'summary' => '',
			] );
		}
		$summary = $this->format( $change->summaryKey, $change->summaryParams );
		foreach ( $change->more as [ $key, $params ] ) {
			$summary = $this->contentLanguageFormatter->format( MessageValue::new( 'benangmerah-editsummary-also' )
				->plaintextParams( $summary, $this->format( $key, $params ) ) );
		}
		$saved = $this->save(
			$performer, $title, $change->data, $summary, self::TAG_CURATION, $current->revision
		);
		if ( $saved->isOK() ) {
			$saved->setResult( true, $saved->getValue() + [ 'data' => $change->data ] );
		}
		return $saved;
	}

	/**
	 * @param Authority $performer
	 * @param ClustersDocument $result The result the proposals are in
	 * @param mixed $proposals Response ids, as the curator sent them
	 * @return int How many of them are withdrawn, or not for the curator to read
	 */
	private function countWithdrawn( Authority $performer, ClustersDocument $result, $proposals ): int {
		$ids = Curation::chosenIds( $proposals );
		if ( !$ids || count( $ids ) > Curation::MAX_PROPOSALS ) {
			// Curation::apply() says what is wrong with the choice.
			return 0;
		}
		$set = $this->proposals->load( $performer, $result, $ids, [] );
		return count( array_filter( $ids, static fn ( string $id ) => !$set->getPage( $id ) ) );
	}

	/**
	 * Save a whole result. Does not check permissions; apply() and the import
	 * script do that.
	 *
	 * The proposals' words are left out: the page keeps a pointer to each
	 * proposal, and views read its words from the proposal's page. A result
	 * imported before the wiki worked that way loses its copy of the words with
	 * its next save, a curator action included. So does what the engine's
	 * screening found: the page gives read_first in place of the reasons, and
	 * a result that still carries them, such as one imported before the wiki
	 * kept them apart, has them kept for curators (see ScreeningReasons).
	 *
	 * @param Authority|UserIdentity $performer
	 * @param Title $title
	 * @param stdClass $data The result to save; the engine's file may still carry words
	 * @param string $summary Edit summary
	 * @param string $tag Change tag
	 * @param RevisionRecord|null $expectedParent The revision the change was made against,
	 *  or null when the page is expected not to exist yet
	 * @return StatusValue See apply(). Not OK, with nothing saved, when the result is
	 *  larger than a page of this wiki may be.
	 */
	public function save(
		$performer, Title $title, stdClass $data, string $summary, string $tag, ?RevisionRecord $expectedParent
	): StatusValue {
		$readOnly = $this->checkReadOnly();
		if ( !$readOnly->isOK() ) {
			return $readOnly;
		}
		$content = $this->newContent( $data );
		$size = $this->checkSize( $content );
		if ( !$size->isOK() ) {
			return $size;
		}
		$reasons = ( new ClustersDocument( $data ) )->getScreeningReasons();
		$updater = $this->wikiPageFactory->newFromTitle( $title )->newPageUpdater( $performer );
		// Compare and swap: refuse to overwrite an edit that came in after the result was read.
		if ( $updater->hasEditConflict( $expectedParent ? $expectedParent->getId() : 0 ) ) {
			return StatusValue::newFatal( 'benangmerah-error-changed' );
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
		if ( $reasons && $revision ) {
			$this->screening->record( $revision->getPageId(), $reasons );
		}
		return StatusValue::newGood( [
			'revision' => $revision,
			'parent' => $expectedParent,
			'summary' => $summary,
		] );
	}

	/**
	 * @param stdClass $data A result; the engine's file may still carry words and
	 *  screening reasons
	 * @return ClustersContent The page content it is saved as: without the proposals'
	 *  words, and with read_first in place of the screening reasons
	 */
	public function newContent( stdClass $data ): ClustersContent {
		return new ClustersContent( FormatJson::encode(
			ClustersDocument::withoutReasons( ClustersDocument::withoutWords( $data ) ), "\t", FormatJson::UTF8_OK
		) );
	}

	/**
	 * The page update API saves even while the wiki is in read-only mode, until
	 * the database refuses, so the edit page's check comes first.
	 *
	 * @return StatusValue Not OK, with the wiki's own message and its reason, while
	 *  the wiki is in read-only mode
	 */
	public function checkReadOnly(): StatusValue {
		$reason = $this->readOnlyMode->getReason();
		return $reason === false ? StatusValue::newGood() : StatusValue::newFatal( 'readonlytext', $reason );
	}

	/**
	 * The check the edit page makes ($wgMaxArticleSize), which the page update API does not.
	 *
	 * @param ClustersContent $content
	 * @return StatusValue Not OK when the content is larger than a page of this wiki may be
	 */
	public function checkSize( ClustersContent $content ): StatusValue {
		$size = $content->getSize();
		if ( $size > $this->maxSize ) {
			return StatusValue::newFatal(
				'benangmerah-error-toolarge', Message::sizeParam( $size ), Message::sizeParam( $this->maxSize )
			);
		}
		return StatusValue::newGood();
	}

	/**
	 * An edit summary, whose parameters, such as a label or the engine's
	 * version from a result, are given without direction controls, so that
	 * the page history shows them in the order they are stored, and as plain
	 * text, so that a template or a link in a curator's label is shown as the
	 * text it is and never expanded. A number is written the way the wiki's
	 * language writes numbers, and a list is joined the way it joins lists.
	 *
	 * @param string $key
	 * @param array<int,string|int|TextList> $params
	 * @return string Message text in the wiki's language
	 */
	public function format( string $key, array $params ): string {
		$text = static fn ( string $value ) =>
			new ScalarParam( ParamType::PLAINTEXT, DirectionControls::strip( $value ) );
		$params = array_map( static function ( $param ) use ( $text ) {
			if ( $param instanceof TextList ) {
				// ListType's constants, which MediaWiki 1.45 made the cases of an enum.
				return new ListParam( $param->type === TextList::SEMICOLON ? ListType::SEMICOLON : ListType::COMMA,
					array_map( $text, $param->items ) );
			}
			if ( is_int( $param ) ) {
				return new ScalarParam( ParamType::NUM, $param );
			}
			return is_string( $param ) ? $text( $param ) : $param;
		}, $params );
		return $this->contentLanguageFormatter->format( MessageValue::new( $key, $params ) );
	}

	/**
	 * Parameters of an error from a class without MediaWiki dependencies, such
	 * as Curation or ClustersValidator, made ready for a message that may be
	 * parsed as wikitext. A string, such as a group id as the curator sent it or
	 * a proposal id from a page, is a plain text parameter, so it shows as the
	 * text it is and never as a link or a template. A number is a number
	 * parameter, so the message writes it the way its language writes numbers,
	 * and PLURAL sees a number.
	 *
	 * @param array<int,string|int> $params
	 * @return array<int,MessageParam>
	 */
	public static function messageParams( array $params ): array {
		return array_map( static function ( $param ) {
			if ( is_string( $param ) ) {
				return Message::plaintextParam( $param );
			}
			return is_int( $param ) ? Message::numParam( $param ) : $param;
		}, $params );
	}
}
