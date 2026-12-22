<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Special;

use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\DirectionControls;
use MediaWiki\Extension\BenangMerah\Clusters\ShownCounts;
use MediaWiki\Extension\BenangMerah\Consent\ConsentRule;
use MediaWiki\Extension\BenangMerah\Consent\GuardianRecord;
use MediaWiki\Extension\BenangMerah\CurationService;
use MediaWiki\Extension\BenangMerah\LoadedResult;
use MediaWiki\Extension\BenangMerah\ProposalLookup;
use MediaWiki\Extension\BenangMerah\ProposalPolicy;
use MediaWiki\Extension\BenangMerah\ProposalSet;
use MediaWiki\Extension\BenangMerah\Rights;
use MediaWiki\Extension\BenangMerah\ScreeningReasons;
use MediaWiki\Extension\BenangMerah\View\ClustersRenderer;
use MediaWiki\Extension\BenangMerah\View\CurationForms;
use MediaWiki\Extension\BenangMerah\View\Slice;
use MediaWiki\Extension\BenangMerah\View\UnreadableNotice;
use MediaWiki\Extension\BenangMerah\WikithonPages;
use MediaWiki\Html\Html;
use MediaWiki\Languages\LanguageNameUtils;
use MediaWiki\Linker\Linker;
use MediaWiki\Message\Message;
use MediaWiki\Permissions\PermissionStatus;
use MediaWiki\Revision\RevisionLookup;
use MediaWiki\Revision\RevisionRecord;
use MediaWiki\SpecialPage\SpecialPage;
use MediaWiki\Title\Title;
use StatusValue;
use stdClass;

/**
 * Special:BenangMerah lists the Wikithons that have a grouping result.
 * Special:BenangMerah/<Wikithon id> shows one result in full and, for users with
 * the benangmerah-curate right, the curator controls.
 *
 * This is the only view that quotes proposals. Their words are read from the
 * proposal pages on every view (see ProposalLookup), never from the result,
 * and the page is not cached, so a withdrawn proposal leaves it at once.
 *
 * Every count, and every list a count goes with, leaves out the proposals
 * the reader may not see, so each view decides, for every proposal it counts,
 * whether the reader may see it (see ShownCounts); only the proposals a page
 * quotes are read. Long lists are shown a page at a time: the list of results
 * (bm-offset), the groups (bm-groups), the unique voices (bm-unique) and the
 * flagged proposals (bm-flags) of a result, and the proposals of one group,
 * on a page of their own (bm-members, bm-offset).
 *
 * Only users with the benangmerah-consent right see the flagged proposals,
 * with the reasons the engine gave and its notes: a flag asks for a person to
 * read the proposal first, and for anyone else a list of them would be a list
 * of where to look. Other readers, curators who only group included, see one
 * line that says some proposals are not quoted (see Rights).
 * Merging a group (bm-merge) has a page of its own too. A curator moves
 * proposals on the page that lists a group's proposals, or the unique voices
 * (bm-members=unique), where each has a box to choose it. The proposals an
 * import suggested for a group are on the page of its proposals too, to move
 * in or turn down, and so are those curators turned down, to take the decline
 * back; the decisions an import could not carry over are at the top of the
 * result, each to give to a group or take off the list.
 *
 * A curator action that is refused, for example because another curator
 * changed the same group in the meantime, shows the result as it is now with
 * the reason, and keeps the label or note the curator typed in its form.
 */
class SpecialBenangMerah extends SpecialPage {

	/** Curator actions that act on proposals chosen with their boxes. */
	private const CHOOSING_OPS = [ 'move', 'split', 'take', 'decline', 'undecline' ];

	/** Unique voices on one page of a result. */
	private const UNIQUE_PER_PAGE = 50;

	/** Flagged proposals on one page of a result. */
	private const FLAGS_PER_PAGE = 50;

	/** Proposals on one page of the list of a group's proposals. */
	private const MEMBERS_PER_PAGE = 500;

	private WikithonPages $pages;

	private CurationService $curation;

	private ProposalPolicy $policy;

	private ProposalLookup $proposalLookup;

	private ScreeningReasons $screening;

	private LanguageNameUtils $languageNameUtils;

	private RevisionLookup $revisionLookup;

	/**
	 * @param WikithonPages $pages
	 * @param CurationService $curation
	 * @param ProposalPolicy $policy
	 * @param ProposalLookup $proposalLookup
	 * @param ScreeningReasons $screening
	 * @param LanguageNameUtils $languageNameUtils
	 * @param RevisionLookup $revisionLookup
	 */
	public function __construct(
		WikithonPages $pages,
		CurationService $curation,
		ProposalPolicy $policy,
		ProposalLookup $proposalLookup,
		ScreeningReasons $screening,
		LanguageNameUtils $languageNameUtils,
		RevisionLookup $revisionLookup
	) {
		parent::__construct( 'BenangMerah' );
		$this->pages = $pages;
		$this->curation = $curation;
		$this->policy = $policy;
		$this->proposalLookup = $proposalLookup;
		$this->screening = $screening;
		$this->languageNameUtils = $languageNameUtils;
		$this->revisionLookup = $revisionLookup;
	}

	/** @inheritDoc */
	public function doesWrites() {
		return true;
	}

	/** @inheritDoc */
	protected function getGroupName() {
		return 'wiki';
	}

	/**
	 * @param string|null $subPage A Wikithon id
	 */
	public function execute( $subPage ) {
		$this->setHeaders();
		$this->outputHeader();
		// The curator guide in the reader's language, or in the one it falls back to.
		$this->addHelpLink( $this->msg( 'benangmerah-guide-url' )->plain(), true );
		$this->getOutput()->addModuleStyles( [ 'ext.benangMerah.styles' ] );
		$this->getOutput()->addHTML( $this->settingsProblems() );

		$subPage = trim( (string)$subPage );
		if ( $subPage === '' ) {
			$this->showList();
			return;
		}
		$title = $this->pages->getTitle( $subPage );
		if ( !$title ) {
			$this->getOutput()->setStatusCode( 404 );
			$this->getOutput()->addHTML( Html::errorBox(
				$this->msg( 'benangmerah-error-badtitle' )->plaintextParams( $subPage )->parse()
			) );
			return;
		}
		// A wiki can keep its results out of some readers' reach; this page must not
		// show them a result their wiki would not.
		$readStatus = PermissionStatus::newEmpty();
		if ( !$this->getAuthority()->authorizeRead( 'read', $title, $readStatus ) ) {
			$this->getOutput()->showPermissionStatus( $readStatus, 'read' );
			return;
		}
		$error = null;
		$request = $this->getRequest();
		if ( $request->wasPosted() && $request->getRawVal( 'bm-op' ) !== null ) {
			$error = $this->handlePost( $title );
			if ( !$error ) {
				return;
			}
		}
		$this->showResult( $title, $error );
	}

	/**
	 * Apply a curator action. On success, redirect back to the result so a
	 * reload does not post again.
	 *
	 * @param Title $title
	 * @return StatusValue|null The problem, or null after a redirect
	 */
	private function handlePost( Title $title ): ?StatusValue {
		$request = $this->getRequest();
		if ( !$this->getContext()->getCsrfTokenSet()->matchTokenField( 'wpEditToken' ) ) {
			return StatusValue::newFatal( 'sessionfailure' );
		}
		$op = (string)$request->getRawVal( 'bm-op' );
		$groupId = (string)$request->getRawVal( 'bm-group' );
		$args = [];
		if ( $op === 'rename' ) {
			$args['labels'] = $request->getArray( 'bm-label' ) ?? [];
		} elseif ( $op === 'note' ) {
			$args['note'] = $request->getCheck( 'bm-note' ) ? $request->getText( 'bm-note' ) : null;
		} elseif ( $op === 'merge' || $op === 'give' ) {
			$args['into'] = (string)$request->getRawVal( 'bm-into' );
		} elseif ( in_array( $op, self::CHOOSING_OPS, true ) ) {
			$args['proposals'] = $request->getArray( 'bm-proposals' ) ?? [];
			if ( $op === 'move' ) {
				$args['into'] = (string)$request->getRawVal( 'bm-into' );
			}
		}
		$status = $this->curation->apply(
			$this->getAuthority(), $title, $op, $groupId, $args, $request->getInt( 'bm-baserevid' )
		);
		if ( !$status->isOK() ) {
			return $status;
		}
		$revision = $status->getValue()['revision'];
		$wikithonId = $this->pages->getWikithonId( $title );
		if ( ( $op === 'move' || $op === 'split' ) && $revision ) {
			$data = $status->getValue()['data'] ?? null;
			if ( $groupId === ClustersDocument::UNIQUE
				|| ( $data && ( new ClustersDocument( $data ) )->getGroup( $groupId ) )
			) {
				// Back to the list the proposals were chosen from, to choose more.
				$this->getOutput()->redirect( $this->getPageTitle( $wikithonId )->getFullURL( [
					'bm-members' => $groupId,
					'bm-saved' => $revision->getId(),
				] ) );
				return null;
			}
			// The group was left with fewer than two proposals and removed: to where they went.
			if ( $op === 'split' || $args['into'] === ClustersDocument::UNIQUE ) {
				$this->getOutput()->redirect( $this->getPageTitle( $wikithonId )->getFullURL( [
					'bm-saved' => $revision->getId(),
				] ) );
				return null;
			}
			$groupId = $args['into'];
		}
		if ( in_array( $op, [ 'take', 'decline', 'undecline' ], true ) && $revision ) {
			// Back to the group's proposals, where the suggestions and the declines are.
			$this->getOutput()->redirect( $this->getPageTitle( $wikithonId )->getFullURL( [
				'bm-members' => $groupId,
				'bm-saved' => $revision->getId(),
			] ) );
			return null;
		}
		if ( $op === 'dismiss' && $revision ) {
			// The entry names no group of the result, so the notice shows at the top.
			$this->getOutput()->redirect( $this->getPageTitle( $wikithonId )->getFullURL( [
				'bm-saved' => $revision->getId(),
			] ) );
			return null;
		}
		if ( ( $op === 'merge' || $op === 'give' ) && $revision ) {
			// The merged group now shows inside the group it joined, next to Undo merge;
			// the decisions given show on the group that took them.
			$groupId = $args['into'];
		}
		$query = [ 'bm-group' => $groupId ];
		if ( $revision ) {
			$query['bm-saved'] = $revision->getId();
		} else {
			$query['bm-nochange'] = '1';
		}
		$target = $this->getPageTitle( $wikithonId )
			->createFragmentTarget( ClustersRenderer::anchor( $groupId ) );
		$this->getOutput()->redirect( $target->getFullURL( $query ) );
		return null;
	}

	/**
	 * The list of results, a page at a time: as many as fit in
	 * WikithonPages::LIST_LIMIT results and WikithonPages::LIST_BYTES, since
	 * each row counts the proposals of its result. Only the results the reader
	 * may read are listed, counted and measured, so a result kept from a reader
	 * plays no part in the pages of their list.
	 */
	private function showList(): void {
		$out = $this->getOutput();
		$authority = $this->getAuthority();
		$readable = array_values( array_filter(
			$this->pages->listAll(),
			// The full check, as the view of each result makes it, not the quick one.
			static fn ( array $page ): bool => $authority->definitelyCan( 'read', $page[0] )
		) );
		$slice = Slice::bySize(
			array_column( $readable, 1 ),
			$this->getRequest()->getInt( 'bm-offset' ),
			WikithonPages::LIST_LIMIT,
			WikithonPages::LIST_BYTES
		);
		$renderer = $this->newRenderer( null );
		$rows = '';
		foreach ( $this->pages->readPages( array_column( $slice->items( $readable ), 0 ) )
			as [ $title, $revision, $read ]
		) {
			$rows .= $read->isOK()
				? $this->listRow( $read->getValue(), $renderer )
				: $this->unreadableRow( $title, $revision );
		}
		if ( $rows === '' && !$slice->isPaged() ) {
			$out->addHTML( Html::noticeBox(
				$this->msg( 'benangmerah-list-empty' )->parse(), 'ext-benangmerah-empty'
			) );
			$out->addHTML( $this->optOutNote() );
			return;
		}
		$pager = $renderer->pager( $slice, 'results', $this->getPageTitle(), [], 'bm-offset' );
		$out->addModules( [ 'ext.benangMerah.scroll' ] );
		$headers = '';
		foreach ( [ 'wikithon', 'responses', 'groups', 'unique', 'flagged', 'priority', 'changed' ] as $column ) {
			// Messages: benangmerah-list-wikithon, benangmerah-list-responses, benangmerah-list-groups,
			// benangmerah-list-unique, benangmerah-list-flagged, benangmerah-list-priority, benangmerah-list-changed
			$headers .= Html::element( 'th', [ 'scope' => 'col' ], $this->msg( "benangmerah-list-$column" )->text() );
		}
		$caption = 'ext-benangmerah-list-caption';
		$out->addHTML( Html::rawElement( 'div', [ 'class' => 'ext-benangmerah' ],
			$pager .
			ClustersRenderer::scrollBox(
				Html::rawElement( 'table', [ 'class' => 'wikitable ext-benangmerah-list' ],
					Html::element( 'caption', [ 'id' => $caption ], $this->msg( 'benangmerah-list-caption' )->text() ) .
					Html::rawElement( 'thead', [], Html::rawElement( 'tr', [], $headers ) ) .
					Html::rawElement( 'tbody', [], $rows )
				),
				[ 'aria-labelledby' => $caption ]
			) .
			$pager .
			$this->optOutNote()
		) );
	}

	/**
	 * @param LoadedResult $result
	 * @param ClustersRenderer $renderer
	 * @return string HTML table row
	 */
	private function listRow( LoadedResult $result, ClustersRenderer $renderer ): string {
		$doc = $result->document;
		$linkRenderer = $this->getLinkRenderer();
		$wikithonId = $this->pages->getWikithonId( $result->title );
		$question = $renderer->pickText( $doc->getQuestion() );
		$name = Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-list-name' ],
			$linkRenderer->makeKnownLink(
				$this->getPageTitle( $wikithonId ), self::wikithonName( $wikithonId ), [ 'dir' => 'auto' ]
			) .
			( in_array( $doc->getSource(), [ 'synthetic', 'nusax' ], true )
				? ' ' . Html::rawElement( 'span', [ 'class' => 'cdx-info-chip ext-benangmerah-chip' ],
					// Messages: benangmerah-source-chip-synthetic, benangmerah-source-chip-nusax
					Html::element( 'span', [ 'class' => 'cdx-info-chip--text' ],
						$this->msg( 'benangmerah-source-chip-' . $doc->getSource() )->text() ) )
				: '' )
		);
		if ( $question ) {
			$name .= Html::element( 'div', [
				'class' => 'ext-benangmerah-list-question',
				'lang' => $question[0],
				'dir' => 'auto',
			], $question[1] );
		}
		$groups = array_filter(
			$doc->getTopLevelGroups(),
			static fn ( stdClass $group ) => ClustersDocument::getStatus( $group ) !== 'rejected'
		);
		$shown = $this->countAll( $result )->summary();
		$lang = $this->getLanguage();
		$cells = Html::rawElement( 'td', [], $name );
		foreach ( [
			$shown['total'],
			count( $groups ),
			$shown['unique'],
			$shown['flagged'],
			count( $doc->getPriorityGroups() ),
		] as $count ) {
			$cells .= Html::element( 'td', [ 'class' => 'ext-benangmerah-num' ], $lang->formatNum( $count ) );
		}
		$cells .= Html::rawElement( 'td', [], $this->lastChange( $result->title, $result->revision ) );
		return Html::rawElement( 'tr', [], $cells );
	}

	/**
	 * A page that holds no result this wiki can read: its name, that it cannot be
	 * read, and who changed it last. Its own view says why.
	 *
	 * @param Title $title
	 * @param RevisionRecord $revision
	 * @return string HTML table row
	 */
	private function unreadableRow( Title $title, RevisionRecord $revision ): string {
		$wikithonId = $this->pages->getWikithonId( $title );
		return Html::rawElement( 'tr', [ 'class' => 'ext-benangmerah-list-unreadable' ],
			Html::rawElement( 'td', [],
				Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-list-name' ],
					$this->getLinkRenderer()->makeKnownLink(
						$this->getPageTitle( $wikithonId ), self::wikithonName( $wikithonId ), [ 'dir' => 'auto' ]
					)
				)
			) .
			Html::element( 'td', [ 'colspan' => 5 ], $this->msg( 'benangmerah-list-unreadable' )->text() ) .
			Html::rawElement( 'td', [], $this->lastChange( $title, $revision ) )
		);
	}

	/**
	 * @param Title $title
	 * @param RevisionRecord $revision Its current revision
	 * @return string HTML: when, by whom, and a link to the history
	 */
	private function lastChange( Title $title, RevisionRecord $revision ): string {
		$user = $revision->getUser( RevisionRecord::FOR_THIS_USER, $this->getAuthority() );
		$when = $this->getLanguage()->userTimeAndDate( $revision->getTimestamp(), $this->getUser() );
		$message = $this->msg( 'benangmerah-list-changed-by' )->rawParams(
			htmlspecialchars( $when ),
			$user ? Linker::userLink( $user->getId(), $user->getName() ) : $this->msg( 'rev-deleted-user' )->escaped(),
			$this->historyLink( $title )
		);
		// The user name too, for languages whose words change with the editor's gender.
		// GENDER needs it as an ordinary parameter; a user name cannot hold the braces
		// or brackets of wikitext.
		return $message->params( $user ? $user->getName() : '' )->escaped();
	}

	/**
	 * @param Title $title
	 * @return string HTML of a link to the page's history
	 */
	private function historyLink( Title $title ): string {
		return $this->getLinkRenderer()->makeKnownLink(
			$title, $this->msg( 'benangmerah-history' )->text(), [], [ 'action' => 'history' ]
		);
	}

	/**
	 * One result: its groups and unique voices, a page of each at a time, or,
	 * when asked, the page that merges one group or the page that lists the
	 * proposals of one group.
	 *
	 * @param Title $title
	 * @param StatusValue|null $error A failed curator action to report
	 */
	private function showResult( Title $title, ?StatusValue $error ): void {
		$out = $this->getOutput();
		$request = $this->getRequest();
		$wikithonId = $this->pages->getWikithonId( $title );
		$out->setPageTitleMsg(
			$this->msg( 'benangmerah-result-title' )->plaintextParams( self::wikithonName( $wikithonId ) )
		);

		$read = $this->pages->readLatest( $title );
		if ( !$read ) {
			$out->addBacklinkSubtitle( $this->getPageTitle() );
			$out->setStatusCode( 404 );
			$out->addHTML( Html::errorBox(
				$this->msg( 'benangmerah-error-noresult' )
					->plaintextParams( DirectionControls::strip( $title->getPrefixedText() ) )->parse()
			) );
			return;
		}
		if ( !$read->isOK() ) {
			// Brought in without the checks of a save, such as by an XML import: say
			// what is wrong instead of showing it. That covers a refused action too.
			$out->addBacklinkSubtitle( $this->getPageTitle() );
			$out->addHTML( UnreadableNotice::html( $this->getContext(), $read,
				$this->msg( 'benangmerah-error-unreadable' )->rawParams(
					$this->getLinkRenderer()->makeKnownLink( $title )
				),
				$this->historyLink( $title )
			) );
			return;
		}
		/** @var LoadedResult $result */
		$result = $read->getValue();
		// The view quotes proposals as they are now, for this reader: it must not
		// be kept by the browser either.
		$out->disableClientCache();
		$doc = $result->document;
		$authority = $this->getAuthority();
		$canCurate = $authority->isAllowed( CurationService::RIGHT ) && $authority->probablyCan( 'edit', $title );
		$readOnly = $this->curation->checkReadOnly();
		if ( $canCurate && !$readOnly->isOK() && !$error ) {
			// Before a curator starts typing, rather than after.
			$out->addHTML( Html::warningBox( $this->statusHtml( $readOnly ) ) );
		}

		// A merge that failed goes back to the page it was sent from.
		$mergeId = $error && $request->getRawVal( 'bm-op' ) === 'merge'
			? (string)$request->getRawVal( 'bm-group' )
			: (string)$request->getRawVal( 'bm-merge' );
		if ( $mergeId !== '' && $canCurate ) {
			$group = $doc->getGroup( $mergeId );
			if ( $group && ClustersDocument::getStatus( $group ) !== 'merged' ) {
				$this->showMerge( $result, $group, $error );
				return;
			}
			$error ??= $this->noSuchGroup( $doc, $mergeId );
		}
		// A move that failed goes back to the list it was sent from.
		$membersId = $error && in_array( $request->getRawVal( 'bm-op' ), self::CHOOSING_OPS, true )
			? (string)$request->getRawVal( 'bm-group' )
			: (string)$request->getRawVal( 'bm-members' );
		if ( $membersId === ClustersDocument::UNIQUE ) {
			$this->showMembers( $result, null, $error, $canCurate );
			return;
		}
		if ( $membersId !== '' ) {
			$group = $doc->getGroup( $membersId );
			if ( $group ) {
				$this->showMembers( $result, $group, $error, $canCurate );
				return;
			}
			$error ??= $this->noSuchGroup( $doc, $membersId );
		}
		$this->showGroups( $result, $error, $canCurate );
	}

	/**
	 * @param ClustersDocument $doc
	 * @param string $groupId A group that cannot be merged, or does not exist
	 * @return StatusValue Why
	 */
	private function noSuchGroup( ClustersDocument $doc, string $groupId ): StatusValue {
		$group = $doc->getGroup( $groupId );
		// The id is as the request gave it, so it goes in as plain text, never as wikitext.
		return $group
			? StatusValue::newFatal( 'benangmerah-error-merged', Message::plaintextParam( $groupId ),
				Message::plaintextParam( (string)( $group->curation->merged_into ?? '' ) ) )
			: StatusValue::newFatal( 'benangmerah-error-nogroup', Message::plaintextParam( $groupId ) );
	}

	/**
	 * The result with a page of its groups and a page of its unique voices. A
	 * group named in bm-group, as after a curator action, is on the page shown.
	 *
	 * @param LoadedResult $result
	 * @param StatusValue|null $error A failed curator action to report
	 * @param bool $canCurate Whether to show the curator controls
	 */
	private function showGroups( LoadedResult $result, ?StatusValue $error, bool $canCurate ): void {
		$out = $this->getOutput();
		$request = $this->getRequest();
		$doc = $result->document;
		$wikithonId = $this->pages->getWikithonId( $result->title );
		$out->addBacklinkSubtitle( $this->getPageTitle() );
		// A failed action shows at the top, where the page opens. After a saved one
		// the page opens at the group it acted on, so the notice is there too.
		$notice = '';
		if ( $error ) {
			$out->addHTML( Html::errorBox( $this->statusHtml( $error ) ) );
		} else {
			$notice = $this->savedNotice( $result );
		}

		$groups = $doc->getTopLevelGroups();
		$openGroup = (string)$request->getRawVal( 'bm-group' );
		$shown = $openGroup !== '' ? $doc->getShownGroup( $openGroup ) : null;
		$index = $shown ? array_search( $shown, $groups, true ) : false;
		$groupSlice = $index !== false
			? Slice::containing( count( $groups ), $index, ClustersRenderer::GROUPS_PER_PAGE )
			: new Slice( count( $groups ), $request->getInt( 'bm-groups' ), ClustersRenderer::GROUPS_PER_PAGE );
		$counts = $this->countAll( $result );
		$unique = $counts->unique();
		$uniqueSlice = new Slice( count( $unique ), $request->getInt( 'bm-unique' ), self::UNIQUE_PER_PAGE );
		// The flagged proposals are for those who keep the consent records only: no
		// other reader gets them, not even a curator who only groups.
		$seesFlags = $this->getAuthority()->isAllowed( Rights::CONSENT );
		$flags = $seesFlags ? $counts->flags() : [];
		$flagSlice = new Slice( count( $flags ), $request->getInt( 'bm-flags' ), self::FLAGS_PER_PAGE );
		$pageGroups = $groupSlice->items( $groups );
		if ( $notice !== '' && !in_array( $shown, $pageGroups, true ) ) {
			$out->addHTML( $notice );
			$notice = '';
		}

		// The pages of the proposals this page names, and the words of those it quotes.
		$named = $doc->getFlaggedIds( $flagSlice->items( $flags ) );
		$quoted = [];
		foreach ( $pageGroups as $group ) {
			array_push( $named,
				...array_slice( $counts->members( $group ), 0, ClustersRenderer::GROUP_MEMBERS ) );
			foreach ( $doc->getCombinedRepresentatives( $group ) as $excerpt ) {
				$quoted[] = (string)( $excerpt->response_id ?? '' );
			}
		}
		foreach ( $uniqueSlice->items( $unique ) as $excerpt ) {
			$quoted[] = (string)( $excerpt->response_id ?? '' );
		}
		// Decided once more for what this page shows, its counts follow suit.
		$proposals = $this->proposalLookup->load( $this->getAuthority(), $doc, $named, $quoted );
		$counts = $counts->withDecided( $proposals->getDecidedIds(), $proposals->getShownIds() );
		$renderer = $this->newRenderer( $proposals, $counts );
		$forms = $canCurate ? $this->newForms( $result, $renderer ) : null;
		if ( $forms && $error && $request->wasPosted() ) {
			// The action was refused: what the curator typed stays in its form.
			$op = (string)$request->getRawVal( 'bm-op' );
			$forms->keepTyped( $openGroup,
				$op === 'rename' ? $request->getArray( 'bm-label' ) : null,
				$op === 'note' && $request->getCheck( 'bm-note' ) ? $request->getText( 'bm-note' ) : null
			);
		}

		$html = $renderer->renderSourceNotice( $doc ) . $renderer->renderIntro( $doc, $result->title );
		$html .= $renderer->heading( 'h2', 'benangmerah-heading-summary' ) . $renderer->renderSummary( $doc );
		if ( $forms ) {
			// After a refused action, the group chosen for an entry stays chosen.
			$given = $error && $request->getRawVal( 'bm-op' ) === 'give'
				? [ (string)$request->getRawVal( 'bm-group' ) => (string)$request->getRawVal( 'bm-into' ) ]
				: [];
			$html .= $this->uncarried( $doc, $renderer, $wikithonId, $forms, $given );
		}

		$page = $this->getPageTitle( $wikithonId );
		// Each pager keeps where the other lists stand.
		$keep = array_filter( [
			'bm-groups' => $groupSlice->offset,
			'bm-unique' => $uniqueSlice->offset,
			'bm-flags' => $flagSlice->offset,
		] );
		$groupsPager = $renderer->pager( $groupSlice, 'groups', $page,
			array_diff_key( $keep, [ 'bm-groups' => true ] ), 'bm-groups', 'ext-benangmerah-groups' );
		$html .= $renderer->heading( 'h2', 'benangmerah-heading-groups', [ 'id' => 'ext-benangmerah-groups' ] ) .
			Html::element( 'p', [ 'class' => 'ext-benangmerah-section-intro' ],
				$this->msg( 'benangmerah-groups-intro' )->text() ) .
			$renderer->renderCohesionHelp( $doc, $pageGroups ) .
			$renderer->renderChance( $doc, $canCurate ) .
			$groupsPager;
		foreach ( $pageGroups as $group ) {
			$html .= $renderer->renderGroup( $doc, $group, $forms, $openGroup === $group->id,
				$group === $shown ? $notice : '' );
		}
		$html .= $groupsPager;
		if ( !$groups ) {
			$html .= Html::element( 'p', [ 'class' => 'ext-benangmerah-none' ],
				$this->msg( ClustersRenderer::noGroupsKey( $doc ) )->text() );
		}

		$uniquePager = $renderer->pager( $uniqueSlice, 'unique', $page,
			array_diff_key( $keep, [ 'bm-unique' => true ] ), 'bm-unique', 'ext-benangmerah-unique' );
		$html .= $renderer->heading( 'h2', 'benangmerah-heading-unique', [ 'id' => 'ext-benangmerah-unique' ] ) .
			Html::element( 'p', [ 'class' => 'ext-benangmerah-section-intro' ],
				$this->msg( 'benangmerah-unique-intro' )->text() ) .
			( $forms && $unique ? $forms->voicesLink() : '' ) .
			$uniquePager . $renderer->renderUnique( $doc, $uniqueSlice ) . $uniquePager;
		if ( $seesFlags ) {
			$flagsPager = $renderer->pager( $flagSlice, 'flags', $page,
				array_diff_key( $keep, [ 'bm-flags' => true ] ), 'bm-flags', 'ext-benangmerah-flags' );
			$html .= $renderer->heading( 'h2', 'benangmerah-heading-flags', [ 'id' => 'ext-benangmerah-flags' ] ) .
				Html::element( 'p', [ 'class' => 'ext-benangmerah-section-intro' ],
					$this->msg( 'benangmerah-flags-intro' )->text() ) .
				$renderer->renderUnchecked( $doc ) .
				$flagsPager .
				$renderer->renderFlags( $doc, $flagSlice, $this->screening->get( $result->title->getArticleID() ) ) .
				$flagsPager;
		} else {
			$html .= $renderer->renderNotQuoted( $doc );
		}
		$html .= $this->optOutNote();
		$out->addHTML( Html::rawElement( 'div', [ 'class' => 'ext-benangmerah' ], $html ) );
	}

	/**
	 * The second step of a merge: the page with the menu of groups that the
	 * given group can be merged into. It names no proposal, only groups, and
	 * links under the group to the page of all its proposals, so that a curator
	 * can read them again before merging, as the borderline mark may ask.
	 *
	 * @param LoadedResult $result
	 * @param stdClass $group A group that is not merged into another
	 * @param StatusValue|null $error A failed merge to report
	 */
	private function showMerge( LoadedResult $result, stdClass $group, ?StatusValue $error ): void {
		$out = $this->getOutput();
		$doc = $result->document;
		$id = (string)$group->id;
		$wikithonId = $this->pages->getWikithonId( $result->title );
		$out->setPageTitleMsg(
			$this->msg( 'benangmerah-merge-title' )->plaintextParams( $id, self::wikithonName( $wikithonId ) )
		);
		$this->addResultBacklink( $wikithonId, $id );
		if ( $error ) {
			$out->addHTML( Html::errorBox( $this->statusHtml( $error ) ) );
		}
		$counts = $this->countAll( $result );
		$renderer = $this->newRenderer( null, $counts );
		$forms = $this->newForms( $result, $renderer );
		$size = $counts->size( $group );
		$label = $renderer->labelOrNull( $doc, $group );
		$described = $label === null
			? $this->msg( 'benangmerah-merged-item-unlabelled' )->plaintextParams( $id )->numParams( $size )->escaped()
			: $this->msg( 'benangmerah-merged-item' )->rawParams(
				htmlspecialchars( $id ), $renderer->renderLabel( $doc, $group, 'span' )
			)->numParams( $size )->escaped();
		$proposals = $size > 0
			? Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-more' ],
				$this->getLinkRenderer()->makeKnownLink(
					$this->getPageTitle( $wikithonId ),
					$this->msg( 'benangmerah-members-all' )->numParams( $size )->plaintextParams( $id )->text(),
					[],
					[ 'bm-members' => $id ]
				)
			)
			: '';
		$out->addHTML( Html::rawElement( 'div', [ 'class' => 'ext-benangmerah' ],
			$renderer->renderSourceNotice( $doc ) .
			Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-merge-group' ], $described ) .
			$proposals .
			$renderer->renderBorderline( $group ) .
			$forms->mergeForm( $doc, $group )
		) );
	}

	/**
	 * Every proposal of one group, and of the groups merged into it, or every
	 * unique voice, that the reader may see, a page at a time. A curator can
	 * choose some of them, to move them or make a new group of them, and sees
	 * how close each one is, under a line on what that number measures, the
	 * proposals in other languages that the engine found closest to each one,
	 * and under them the proposals suggested for the group and those turned
	 * down for it.
	 *
	 * @param LoadedResult $result
	 * @param stdClass|null $group The group, or null for the unique voices
	 * @param StatusValue|null $error A move that failed, to report
	 * @param bool $canCurate Whether to show the curator controls
	 */
	private function showMembers(
		LoadedResult $result, ?stdClass $group, ?StatusValue $error, bool $canCurate
	): void {
		$out = $this->getOutput();
		$request = $this->getRequest();
		$doc = $result->document;
		$id = $group ? (string)$group->id : ClustersDocument::UNIQUE;
		$wikithonId = $this->pages->getWikithonId( $result->title );
		if ( $group ) {
			$out->setPageTitleMsg(
				$this->msg( 'benangmerah-members-title' )->plaintextParams( $id, self::wikithonName( $wikithonId ) )
			);
			$this->addResultBacklink( $wikithonId, $id );
			$members = $doc->getCombinedMembers( $group );
		} else {
			$out->setPageTitleMsg(
				$this->msg( 'benangmerah-voices-title' )->plaintextParams( self::wikithonName( $wikithonId ) )
			);
			$out->addBacklinkSubtitle(
				SpecialPage::getTitleFor( 'BenangMerah', $wikithonId, 'ext-benangmerah-unique' )
			);
			$members = array_column( $doc->getUnique(), 'response_id' );
		}
		if ( $error ) {
			$out->addHTML( Html::errorBox( $this->statusHtml( $error ) ) );
		}
		// What a curator acts on under the list: the suggestions for the group and,
		// unless it is merged into another, which shows them, what was turned down.
		$suggested = $canCurate && $group ? $doc->getOpenSuggestions( $group ) : [];
		$declined = $canCurate && $group && ClustersDocument::getStatus( $group ) !== 'merged'
			? $doc->getOpenDeclined( $group ) : [];
		// Every proposal of the result is counted, as the menu of where to move them
		// gives the size of each group; only those this page names are read.
		$counts = $this->countAll( $result );
		$members = $counts->filter( $members );
		$slice = new Slice( count( $members ), $request->getInt( 'bm-offset' ), self::MEMBERS_PER_PAGE );
		$shown = $slice->items( $members );
		// For a curator, the proposals in other languages that the engine found
		// closest to each one, decided with them, as the reading box decides them.
		$close = [];
		if ( $canCurate ) {
			foreach ( $shown as $responseId ) {
				$close[$responseId] = $doc->getReadingList( $responseId ) ?? [];
			}
		}
		$closeIds = array_map(
			static fn ( stdClass $pointer ): string => (string)$pointer->response_id,
			array_merge( [], ...array_values( $close ) )
		);
		$proposals = $this->proposalLookup->load(
			$this->getAuthority(), $doc, array_merge( $shown, $suggested, $declined, $closeIds ), []
		);
		$counts = $counts->withDecided( $proposals->getDecidedIds(), $proposals->getShownIds() );
		$shown = $counts->filter( $shown );
		$renderer = $this->newRenderer( $proposals, $counts );
		$pager = $renderer->pager( $slice, 'members', $this->getPageTitle( $wikithonId ),
			[ 'bm-members' => $id ], 'bm-offset' );
		$chosen = null;
		$notes = [];
		$measured = false;
		// After a refused action, the proposals chosen stay chosen, in the list they were chosen in.
		$sent = $error ? ( $request->getArray( 'bm-proposals' ) ?? [] ) : [];
		$sent = array_fill_keys( array_filter( $sent, 'is_string' ), true );
		$op = $request->getRawVal( 'bm-op' );
		$suggestionAction = in_array( $op, [ 'take', 'decline' ], true );
		$declineAction = $op === 'undecline';
		$closeHtml = [];
		if ( $canCurate ) {
			$chosen = $suggestionAction || $declineAction ? [] : $sent;
			$notes = $this->closeness( $doc, $proposals, $shown, $wikithonId, $measured );
			$here = $group ? array_fill_keys( $members, true ) : [];
			foreach ( $shown as $responseId ) {
				// A withdrawn proposal gets no line, as it gets no similarity.
				$html = $proposals->getPage( $responseId )
					? $renderer->renderClose( $doc, $close[$responseId] ?? [], $here )
					: '';
				if ( $html !== '' ) {
					$closeHtml[$responseId] = $html;
				}
			}
		}
		$new = $canCurate ? array_fill_keys( $doc->getNew(), true ) : [];
		$list = $pager .
			$renderer->renderMemberList( $shown, $slice->first(), $notes, $chosen, $new, 'bm-proposal-', $closeHtml ) .
			$pager;
		if ( $canCurate && $members ) {
			$list = $this->newForms( $result, $renderer )->moveForm(
				$doc, $group, $list, $error ? (string)$request->getRawVal( 'bm-into' ) : ''
			);
		}
		$count = $this->msg( $group ? 'benangmerah-members' : 'benangmerah-voices' )
			->numParams( count( $members ) )->text();
		$out->addHTML( Html::rawElement( 'div', [ 'class' => 'ext-benangmerah' ],
			$this->savedNotice( $result ) .
			$renderer->renderSourceNotice( $doc ) .
			( $group ? $renderer->renderLabel( $doc, $group, 'h2' ) : '' ) .
			Html::element( 'p', [], $count ) .
			( $group ? $renderer->renderBorderline( $group ) : '' ) .
			( $measured ? $this->similarityHelp( $doc ) : '' ) .
			( $closeHtml ? Html::element( 'p', [ 'class' => 'ext-benangmerah-help' ],
				$this->msg( 'benangmerah-close-help' )->text() ) : '' ) .
			$list .
			( $canCurate && $group
				? $this->suggestions( $result, $group, $renderer, $counts->filter( $suggested ), $wikithonId, $new,
					$suggestionAction ? $sent : [] )
				: '' ) .
			( $group && $declined
				? $this->declined( $result, $group, $renderer, $counts->filter( $declined ), $wikithonId,
					$declineAction ? $sent : [] )
				: '' ) .
			$this->optOutNote()
		) );
	}

	/**
	 * For a curator, the proposals the last import suggested for a group, as
	 * the engine put them with its proposals, each with a link to the list it
	 * is in now and a box to choose it, to move it here or turn it down.
	 *
	 * @param LoadedResult $result
	 * @param stdClass $group
	 * @param ClustersRenderer $renderer
	 * @param string[] $shown The suggestions the curator may see
	 * @param string $wikithonId
	 * @param array<string,true> $new The proposals new since the last import
	 * @param array<string,true> $chosen The proposals whose box is checked
	 * @return string HTML, empty when there are none to show
	 */
	private function suggestions(
		LoadedResult $result, stdClass $group, ClustersRenderer $renderer, array $shown, string $wikithonId,
		array $new, array $chosen
	): string {
		if ( !$shown ) {
			return '';
		}
		$notes = $this->placeNotes( $result->document, $shown, $wikithonId );
		return $renderer->heading( 'h2', 'benangmerah-suggested-heading', [ 'id' => 'ext-benangmerah-suggested' ] ) .
			Html::element( 'p', [ 'class' => 'ext-benangmerah-section-intro' ],
				$this->msg( 'benangmerah-suggested-intro' )->text() ) .
			$this->newForms( $result, $renderer )->suggestionsForm( $group,
				$renderer->renderMemberList( $shown, 1, $notes, $chosen, $new, 'bm-suggested-' ) );
	}

	/**
	 * For a curator, the proposals curators turned down as suggestions for a
	 * group, or for a group merged into it, each with a link to the list it is
	 * in now and a box to choose it, to take the decline back.
	 *
	 * @param LoadedResult $result
	 * @param stdClass $group A group that is not merged into another
	 * @param ClustersRenderer $renderer
	 * @param string[] $shown The proposals turned down that the curator may see
	 * @param string $wikithonId
	 * @param array<string,true> $chosen The proposals whose box is checked
	 * @return string HTML, empty when there are none to show
	 */
	private function declined(
		LoadedResult $result, stdClass $group, ClustersRenderer $renderer, array $shown, string $wikithonId,
		array $chosen
	): string {
		if ( !$shown ) {
			return '';
		}
		$notes = $this->placeNotes( $result->document, $shown, $wikithonId );
		return $renderer->heading( 'h2', 'benangmerah-declined-heading', [ 'id' => 'ext-benangmerah-declined' ] ) .
			Html::element( 'p', [ 'class' => 'ext-benangmerah-section-intro' ],
				$this->msg( 'benangmerah-declined-intro' )->text() ) .
			$this->newForms( $result, $renderer )->declinedForm( $group,
				$renderer->renderMemberList( $shown, 1, $notes, $chosen, [], 'bm-declined-' ) );
	}

	/**
	 * @param ClustersDocument $doc
	 * @param string[] $responseIds
	 * @param string $wikithonId
	 * @return array<string,string> For each proposal, by response id, a line of
	 *  HTML that says where it is now, with a link to that list
	 */
	private function placeNotes( ClustersDocument $doc, array $responseIds, string $wikithonId ): array {
		$notes = [];
		foreach ( $responseIds as $responseId ) {
			$place = (string)$doc->getPlace( $responseId );
			$unique = $place === ClustersDocument::UNIQUE;
			$key = $unique ? 'benangmerah-suggested-unique' : 'benangmerah-suggested-in-group';
			$notes[$responseId] = $this->msg( $key )
				->rawParams( $this->getLinkRenderer()->makeKnownLink(
					$this->getPageTitle( $wikithonId ),
					$unique ? $this->msg( 'benangmerah-suggested-unique-text' )->text() : $place,
					[], [ 'bm-members' => $place ]
				) )->escaped();
		}
		return $notes;
	}

	/**
	 * For a curator, the decisions an import could not carry over to a group
	 * of the new result without guessing, each with where the proposals of its
	 * group are now, and a form to give them to a group or take them off the list.
	 *
	 * @param ClustersDocument $doc
	 * @param ClustersRenderer $renderer
	 * @param string $wikithonId
	 * @param CurationForms $forms
	 * @param array<string,string> $given The group chosen for an entry, by its id,
	 *  when giving its decisions was refused
	 * @return string HTML, empty when the list is
	 */
	private function uncarried(
		ClustersDocument $doc, ClustersRenderer $renderer, string $wikithonId, CurationForms $forms, array $given
	): string {
		$entries = $doc->getUncarried();
		if ( !$entries ) {
			return '';
		}
		$language = $this->getLanguage();
		$shown = $renderer->shownCounts( $doc );
		$items = '';
		foreach ( $entries as $entry ) {
			$parts = [];
			$status = $entry->status ?? null;
			if ( $status === 'confirmed' || $status === 'rejected' ) {
				$parts[] = $this->msg( "benangmerah-status-$status" )->escaped();
			}
			$label = $entry->label ?? null;
			$picked = $label instanceof stdClass
				? $renderer->pickText( array_filter( get_object_vars( $label ), 'is_string' ) )
				: null;
			if ( $picked ) {
				$parts[] = $this->msg( 'benangmerah-uncarried-label' )->rawParams(
					Html::element( 'span', [ 'lang' => $picked[0], 'dir' => 'auto' ], $picked[1] )
				)->escaped();
			}
			$note = is_string( $entry->note ?? null ) ? DirectionControls::strip( $entry->note ) : '';
			if ( $note !== '' ) {
				$parts[] = $this->msg( 'benangmerah-uncarried-note' )->rawParams(
					Html::element( 'span', [ 'dir' => 'auto' ], $note )
				)->escaped();
			}
			if ( ( $entry->priority ?? false ) === true ) {
				$parts[] = $this->msg( 'benangmerah-uncarried-priority' )->escaped();
			}
			$counts = [];
			foreach ( is_array( $entry->proposals ?? null ) ? $entry->proposals : [] as $responseId ) {
				$place = is_string( $responseId ) && $shown->isShown( $responseId )
					? $doc->getPlace( $responseId ) : null;
				if ( $place !== null ) {
					$counts[$place] = ( $counts[$place] ?? 0 ) + 1;
				}
			}
			$places = [];
			foreach ( $counts as $place => $count ) {
				$place = (string)$place;
				$unique = $place === ClustersDocument::UNIQUE;
				$key = $unique ? 'benangmerah-uncarried-place-unique' : 'benangmerah-uncarried-place-group';
				$places[] = $this->msg( $key )
					->rawParams( $this->getLinkRenderer()->makeKnownLink(
						$this->getPageTitle( $wikithonId ),
						$unique ? $this->msg( 'benangmerah-uncarried-unique-text' )->text() : $place,
						[], [ 'bm-members' => $place ]
					) )->numParams( $count )->escaped();
			}
			$where = $places
				? $this->msg( 'benangmerah-uncarried-places' )->rawParams( $language->commaList( $places ) )->escaped()
				: $this->msg( 'benangmerah-uncarried-gone' )->escaped();
			$nameId = 'ext-benangmerah-entry-' . $entry->group;
			$items .= Html::rawElement( 'li', [],
				Html::element( 'strong', [ 'id' => $nameId ],
					$this->msg( 'benangmerah-uncarried-group' )->plaintextParams( (string)$entry->group )->text() ) .
				( $parts ? $this->msg( 'colon-separator' )->escaped() . $language->semicolonList( $parts ) : '' ) .
				Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-member-note' ], $where ) .
				$forms->listForm( $doc, $entry, $nameId, $given[$entry->group] ?? '' )
			);
		}
		return $renderer->heading( 'h2', 'benangmerah-uncarried-heading', [ 'id' => 'ext-benangmerah-uncarried' ] ) .
			Html::element( 'p', [ 'class' => 'ext-benangmerah-section-intro' ],
				$this->msg( 'benangmerah-uncarried-intro' )->text() ) .
			Html::rawElement( 'ul', [ 'class' => 'ext-benangmerah-uncarried' ], $items );
	}

	/**
	 * For a curator, how close each proposal shown is, as the engine measured
	 * it: a member's similarity to the rest of the group it drew, and a unique
	 * voice's closest group, said to be below the grouping threshold when it is.
	 * A proposal a curator moved says so instead, and a withdrawn one gets no line.
	 *
	 * @param ClustersDocument $doc
	 * @param ProposalSet $proposals
	 * @param string[] $responseIds
	 * @param string $wikithonId
	 * @param bool &$measured Set to whether any line gives a similarity
	 * @return array<string,string> HTML by response id
	 */
	private function closeness(
		ClustersDocument $doc, ProposalSet $proposals, array $responseIds, string $wikithonId, bool &$measured
	): array {
		$threshold = $doc->getThreshold();
		$moved = $doc->getMoved();
		$notes = [];
		$measured = false;
		foreach ( $responseIds as $responseId ) {
			if ( !$proposals->getPage( $responseId ) ) {
				continue;
			}
			if ( isset( $moved[$responseId] ) ) {
				$notes[$responseId] = $this->msg( 'benangmerah-member-moved' )->escaped();
				continue;
			}
			$closest = $doc->getPlace( $responseId ) === ClustersDocument::UNIQUE
				? $doc->getClosestGroup( $responseId )
				: null;
			if ( $closest ) {
				[ $groupId, $similarity ] = $closest;
				$below = $threshold !== null && $similarity < $threshold;
				$message = $this->msg( $below ? 'benangmerah-voice-closest-below' : 'benangmerah-voice-closest' )
					->rawParams( $this->getLinkRenderer()->makeKnownLink(
						$this->getPageTitle( $wikithonId ), $groupId, [], [ 'bm-members' => $groupId ]
					) )
					->numParams( round( $similarity, 2 ) );
				if ( $below ) {
					$message->numParams( round( $threshold, 2 ) );
				}
				$notes[$responseId] = $message->escaped();
				$measured = true;
				continue;
			}
			$similarity = $doc->getPlace( $responseId ) === ClustersDocument::UNIQUE
				? null
				: $doc->getSimilarity( $responseId );
			if ( $similarity !== null ) {
				$notes[$responseId] = $this->msg( 'benangmerah-member-similarity' )
					->numParams( round( $similarity, 2 ) )->escaped();
				$measured = true;
			}
		}
		return $notes;
	}

	/**
	 * For a curator, one line above a list that gives similarities: what the
	 * number measures, so that nobody reads it as a score or a percentage, and
	 * the result's grouping threshold to compare it with, when the result
	 * gives one.
	 *
	 * @param ClustersDocument $doc
	 * @return string HTML
	 */
	private function similarityHelp( ClustersDocument $doc ): string {
		$text = $this->msg( 'benangmerah-similarity-help' )->text();
		$threshold = $doc->getThreshold();
		if ( $threshold !== null ) {
			$text .= ' ' . $this->msg( 'benangmerah-similarity-threshold' )
				->numParams( round( $threshold, 2 ) )->text();
		}
		return Html::element( 'p', [ 'class' => 'ext-benangmerah-help' ], $text );
	}

	/**
	 * A link back to the result, at the given group.
	 *
	 * @param string $wikithonId
	 * @param string $groupId
	 */
	private function addResultBacklink( string $wikithonId, string $groupId ): void {
		$this->getOutput()->addBacklinkSubtitle(
			SpecialPage::getTitleFor( 'BenangMerah', $wikithonId, ClustersRenderer::anchor( $groupId ) ),
			[ 'bm-group' => $groupId ]
		);
	}

	/**
	 * @param LoadedResult $result
	 * @param ClustersRenderer $renderer
	 * @return CurationForms The curator controls for the shown revision of the result
	 */
	private function newForms( LoadedResult $result, ClustersRenderer $renderer ): CurationForms {
		// A label field in the wiki's language, Indonesian and English, and in the
		// curator's language when MediaWiki knows it, so a label can be given in each.
		$labelLanguages = array_filter( array_unique( [
			$this->getContentLanguage()->getCode(),
			'id',
			'en',
			$this->getLanguage()->getCode(),
		] ), fn ( string $code ): bool => $this->languageNameUtils->isKnownLanguageTag( $code ) );
		return new CurationForms(
			$this->getContext(),
			$renderer,
			$this->getPageTitle( $this->pages->getWikithonId( $result->title ) ),
			$this->getContext()->getCsrfTokenSet()->getToken()->toString(),
			$result->revision->getId(),
			$labelLanguages
		);
	}

	/**
	 * After a redirect from a curator action: what was saved, with links to
	 * the change and to undo it, as a status that screen readers can find.
	 *
	 * @param LoadedResult $result
	 * @return string HTML, empty when there is nothing to report
	 */
	private function savedNotice( LoadedResult $result ): string {
		$notice = $this->savedBox( $result );
		return $notice === '' ? '' : Html::rawElement( 'div', [
			'class' => 'ext-benangmerah-notice',
			'role' => 'status',
		], $notice );
	}

	/**
	 * @param LoadedResult $result
	 * @return string HTML message box, or an empty string
	 */
	private function savedBox( LoadedResult $result ): string {
		$request = $this->getRequest();
		if ( $request->getCheck( 'bm-nochange' ) ) {
			return Html::noticeBox( $this->msg( 'benangmerah-nochange' )->escaped(), 'ext-benangmerah-saved' );
		}
		$revId = $request->getInt( 'bm-saved' );
		$revision = $revId ? $this->revisionLookup->getRevisionById( $revId ) : null;
		// Only describe edits to this page, so the message cannot be pointed at anything else.
		if ( !$revision || !$revision->getPage()->isSamePageAs( $result->title ) ) {
			return '';
		}
		$comment = $revision->getComment( RevisionRecord::FOR_THIS_USER, $this->getAuthority() );
		$links = [
			$this->getLinkRenderer()->makeKnownLink(
				$result->title, $this->msg( 'benangmerah-saved-diff' )->text(), [], [ 'diff' => $revId ]
			),
		];
		$parentId = $revision->getParentId();
		if ( $parentId ) {
			$links[] = $this->getLinkRenderer()->makeKnownLink(
				$result->title, $this->msg( 'benangmerah-saved-undo' )->text(), [],
				[ 'action' => 'edit', 'undoafter' => $parentId, 'undo' => $revId ]
			);
		}
		return Html::successBox(
			$this->msg( 'benangmerah-saved' )
				->plaintextParams( $comment ? DirectionControls::strip( $comment->text ) : '' )->escaped() . ' ' .
				$this->getLanguage()->pipeList( $links ),
			'ext-benangmerah-saved'
		);
	}

	/**
	 * @return string HTML that tells readers which proposals are shown: in opt-in
	 *  mode, those whose authors said yes; in opt-out mode, all but those that opted out
	 */
	private function optOutNote(): string {
		$policy = $this->policy->getConsent();
		$consent = $policy->getConsentCategory();
		$optOut = $policy->getOptOutCategory();
		if ( $this->policy->getProblems() || !$consent || !$optOut ) {
			// settingsProblems() says what is wrong, at the top of the page.
			return '';
		}
		$linkRenderer = $this->getLinkRenderer();
		$message = $policy->getMode() === ConsentRule::OPT_OUT
			? $this->msg( 'benangmerah-optout-note' )->rawParams(
				$linkRenderer->makeLink( $optOut, $optOut->getText() ) )
			: $this->msg( 'benangmerah-consent-note' )->rawParams(
				$linkRenderer->makeLink( $consent, $consent->getText() ),
				$linkRenderer->makeLink( $optOut, $optOut->getText() ) );
		$guardian = $this->policy->getGuardian()?->getMode();
		$html = $message->escaped();
		if ( $guardian === GuardianRecord::UNDER18 || $guardian === GuardianRecord::ALL ) {
			// Messages: benangmerah-guardian-note-under18, benangmerah-guardian-note-all
			$html .= ' ' . $this->msg( "benangmerah-guardian-note-$guardian" )->escaped();
		}
		return Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-optout-note' ], $html );
	}

	/**
	 * While a setting that decides which proposals may be used is not usable, no
	 * proposal is named or quoted, and this says why, so that an administrator
	 * can fix it.
	 *
	 * @return string HTML error box, or an empty string when the settings are fine
	 */
	private function settingsProblems(): string {
		$problems = $this->policy->getProblems();
		if ( !$problems ) {
			return '';
		}
		$items = '';
		foreach ( $problems as $problem ) {
			$items .= Html::element( 'li', [], $this->msg( $problem )->text() );
		}
		return Html::errorBox(
			$this->msg( 'benangmerah-settings-error-views' )->escaped() . Html::rawElement( 'ul', [], $items ),
			'',
			'ext-benangmerah-settings-error'
		);
	}

	/**
	 * @param string $wikithonId
	 * @return string The Wikithon's name as text, with spaces and without direction controls
	 */
	public static function wikithonName( string $wikithonId ): string {
		return DirectionControls::strip( str_replace( '_', ' ', $wikithonId ) );
	}

	/**
	 * @param ProposalSet|null $proposals What the reader may see of the proposals, for
	 *  a view that names or quotes them
	 * @param ShownCounts|null $counts Which proposals of the result the reader may see,
	 *  for a view that counts them
	 * @return ClustersRenderer
	 */
	private function newRenderer( ?ProposalSet $proposals, ?ShownCounts $counts = null ): ClustersRenderer {
		return new ClustersRenderer(
			$this->getContext(),
			$this->getLanguage(),
			$this->getLinkRenderer(),
			$this->languageNameUtils,
			$proposals,
			$counts
		);
	}

	/**
	 * What the reader may see of every proposal a result names: one look at
	 * each of their pages, without reading any words.
	 *
	 * @param LoadedResult $result
	 * @return ShownCounts
	 */
	private function countAll( LoadedResult $result ): ShownCounts {
		$doc = $result->document;
		return $this->proposalLookup->count(
			$this->getAuthority(), $doc, $doc->getResponseIds(), $result->title->getArticleID()
		);
	}

	/**
	 * @param StatusValue $status
	 * @return string HTML with one line per message
	 */
	private function statusHtml( StatusValue $status ): string {
		$lines = [];
		foreach ( $status->getMessages() as $message ) {
			$lines[] = $this->msg( $message )->parse();
		}
		return implode( Html::element( 'br' ), $lines );
	}
}
