<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Special;

use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Consent\ConsentPolicy;
use MediaWiki\Extension\BenangMerah\Consent\ConsentRule;
use MediaWiki\Extension\BenangMerah\CurationService;
use MediaWiki\Extension\BenangMerah\LoadedResult;
use MediaWiki\Extension\BenangMerah\ProposalLookup;
use MediaWiki\Extension\BenangMerah\ProposalSet;
use MediaWiki\Extension\BenangMerah\View\ClustersRenderer;
use MediaWiki\Extension\BenangMerah\View\CurationForms;
use MediaWiki\Extension\BenangMerah\WikithonPages;
use MediaWiki\Html\Html;
use MediaWiki\Languages\LanguageNameUtils;
use MediaWiki\Linker\Linker;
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
 */
class SpecialBenangMerah extends SpecialPage {

	private const HELP_URL = 'https://github.com/raulilma/benang-merah/blob/main/mediawiki/README.md';

	private WikithonPages $pages;

	private CurationService $curation;

	private ConsentPolicy $consent;

	private ProposalLookup $proposalLookup;

	private LanguageNameUtils $languageNameUtils;

	private RevisionLookup $revisionLookup;

	/**
	 * @param WikithonPages $pages
	 * @param CurationService $curation
	 * @param ConsentPolicy $consent
	 * @param ProposalLookup $proposalLookup
	 * @param LanguageNameUtils $languageNameUtils
	 * @param RevisionLookup $revisionLookup
	 */
	public function __construct(
		WikithonPages $pages,
		CurationService $curation,
		ConsentPolicy $consent,
		ProposalLookup $proposalLookup,
		LanguageNameUtils $languageNameUtils,
		RevisionLookup $revisionLookup
	) {
		parent::__construct( 'BenangMerah' );
		$this->pages = $pages;
		$this->curation = $curation;
		$this->consent = $consent;
		$this->proposalLookup = $proposalLookup;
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
		$this->addHelpLink( self::HELP_URL, true );
		$this->getOutput()->addModuleStyles( [ 'ext.benangMerah.styles' ] );
		$this->getOutput()->addHTML( $this->consentProblems() );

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
			$args['note'] = $request->getText( 'bm-note' );
		} elseif ( $op === 'merge' ) {
			$args['into'] = (string)$request->getRawVal( 'bm-into' );
		}
		$status = $this->curation->apply(
			$this->getAuthority(), $title, $op, $groupId, $args, $request->getInt( 'bm-baserevid' )
		);
		if ( !$status->isOK() ) {
			return $status;
		}
		$revision = $status->getValue()['revision'];
		$query = [ 'bm-group' => $groupId ];
		if ( $revision ) {
			$query['bm-saved'] = $revision->getId();
		} else {
			$query['bm-nochange'] = '1';
		}
		$target = $this->getPageTitle( $this->pages->getWikithonId( $title ) )
			->createFragmentTarget( ClustersRenderer::anchor( $groupId ) );
		$this->getOutput()->redirect( $target->getFullURL( $query ) );
		return null;
	}

	/**
	 * The list of results.
	 */
	private function showList(): void {
		$out = $this->getOutput();
		$authority = $this->getAuthority();
		$results = array_filter(
			$this->pages->listResults(),
			static fn ( LoadedResult $result ) => $authority->probablyCan( 'read', $result->title )
		);
		if ( !$results ) {
			$out->addHTML( Html::noticeBox(
				$this->msg( 'benangmerah-list-empty' )->parse(), 'ext-benangmerah-empty'
			) );
			$out->addHTML( $this->optOutNote() );
			return;
		}
		$renderer = $this->newRenderer( null );
		$rows = '';
		foreach ( $results as $result ) {
			$rows .= $this->listRow( $result, $renderer );
		}
		$headers = '';
		foreach ( [ 'wikithon', 'responses', 'groups', 'unique', 'flagged', 'priority', 'changed' ] as $column ) {
			// Messages: benangmerah-list-wikithon, benangmerah-list-responses, benangmerah-list-groups,
			// benangmerah-list-unique, benangmerah-list-flagged, benangmerah-list-priority, benangmerah-list-changed
			$headers .= Html::element( 'th', [ 'scope' => 'col' ], $this->msg( "benangmerah-list-$column" )->text() );
		}
		$caption = 'ext-benangmerah-list-caption';
		$out->addHTML( Html::rawElement( 'div', [ 'class' => 'ext-benangmerah' ],
			ClustersRenderer::scrollBox(
				Html::rawElement( 'table', [ 'class' => 'wikitable ext-benangmerah-list' ],
					Html::element( 'caption', [ 'id' => $caption ], $this->msg( 'benangmerah-list-caption' )->text() ) .
					Html::rawElement( 'thead', [], Html::rawElement( 'tr', [], $headers ) ) .
					Html::rawElement( 'tbody', [], $rows )
				),
				[ 'aria-labelledby' => $caption ]
			) .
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
		$question = ClustersDocument::pick( $doc->getQuestion(), [ $this->getLanguage()->getCode(), 'id', 'en' ] );
		$name = Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-list-name' ],
			$linkRenderer->makeKnownLink(
				$this->getPageTitle( $wikithonId ), str_replace( '_', ' ', $wikithonId )
			) .
			( in_array( $doc->getSource(), [ 'synthetic', 'nusax' ], true )
				? ' ' . Html::rawElement( 'span', [ 'class' => 'cdx-info-chip ext-benangmerah-chip' ],
					// Messages: benangmerah-source-chip-synthetic, benangmerah-source-chip-nusax
					Html::element( 'span', [ 'class' => 'cdx-info-chip--text' ],
						$this->msg( 'benangmerah-source-chip-' . $doc->getSource() )->text() ) )
				: '' )
		);
		if ( $question ) {
			$name .= Html::element( 'div', [ 'class' => 'ext-benangmerah-list-question', 'lang' => $question[0] ],
				$question[1] );
		}
		$groups = array_filter(
			$doc->getTopLevelGroups(),
			static fn ( stdClass $group ) => ClustersDocument::getStatus( $group ) !== 'rejected'
		);
		$lang = $this->getLanguage();
		$cells = Html::rawElement( 'td', [], $name );
		foreach ( [
			$doc->getCount( 'responses_total' ),
			count( $groups ),
			$doc->getCount( 'responses_unique' ),
			$doc->getCount( 'responses_flagged' ),
			count( $doc->getPriorityGroups() ),
		] as $count ) {
			$cells .= Html::element( 'td', [ 'class' => 'ext-benangmerah-num' ], $lang->formatNum( $count ) );
		}
		$cells .= Html::rawElement( 'td', [], $this->lastChange( $result ) );
		return Html::rawElement( 'tr', [], $cells );
	}

	/**
	 * @param LoadedResult $result
	 * @return string HTML: when, by whom, and a link to the history
	 */
	private function lastChange( LoadedResult $result ): string {
		$revision = $result->revision;
		$user = $revision->getUser( RevisionRecord::FOR_THIS_USER, $this->getAuthority() );
		$when = $this->getLanguage()->userTimeAndDate( $revision->getTimestamp(), $this->getUser() );
		return $this->msg( 'benangmerah-list-changed-by' )->rawParams(
			htmlspecialchars( $when ),
			$user ? Linker::userLink( $user->getId(), $user->getName() ) : $this->msg( 'rev-deleted-user' )->escaped(),
			$this->getLinkRenderer()->makeKnownLink(
				$result->title, $this->msg( 'benangmerah-history' )->text(), [], [ 'action' => 'history' ]
			)
		)->escaped();
	}

	/**
	 * One result in full.
	 *
	 * @param Title $title
	 * @param StatusValue|null $error A failed curator action to report
	 */
	private function showResult( Title $title, ?StatusValue $error ): void {
		$out = $this->getOutput();
		$request = $this->getRequest();
		$wikithonId = $this->pages->getWikithonId( $title );
		$out->setPageTitleMsg(
			$this->msg( 'benangmerah-result-title' )->plaintextParams( str_replace( '_', ' ', $wikithonId ) )
		);
		$out->addBacklinkSubtitle( $this->getPageTitle() );

		$result = $this->pages->loadLatest( $title );
		if ( !$result ) {
			$out->setStatusCode( 404 );
			$out->addHTML( Html::errorBox(
				$this->msg( 'benangmerah-error-noresult' )->plaintextParams( $title->getPrefixedText() )->parse()
			) );
			return;
		}
		if ( $error ) {
			$out->addHTML( Html::errorBox( $this->statusHtml( $error ) ) );
		} else {
			$out->addHTML( $this->savedNotice( $result ) );
		}

		$doc = $result->document;
		// The view quotes proposals as they are now, for this reader: it must not
		// be kept by the browser either.
		$out->disableClientCache();
		$authority = $this->getAuthority();
		$renderer = $this->newRenderer(
			$this->proposalLookup->load( $authority, $doc->getResponseIds(), $doc->getQuotedIds() )
		);
		$forms = null;
		if ( $authority->isAllowed( CurationService::RIGHT ) && $authority->probablyCan( 'edit', $title ) ) {
			$forms = new CurationForms(
				$this->getContext(),
				$renderer,
				$this->getPageTitle( $wikithonId ),
				$this->getContext()->getCsrfTokenSet()->getToken()->toString(),
				$result->revision->getId()
			);
		}

		$html = $renderer->renderSourceNotice( $doc ) . $renderer->renderIntro( $doc, $title );
		$html .= $renderer->heading( 'h2', 'benangmerah-heading-summary' ) . $renderer->renderSummary( $doc );

		$html .= $renderer->heading( 'h2', 'benangmerah-heading-groups' ) .
			Html::element( 'p', [ 'class' => 'ext-benangmerah-section-intro' ],
				$this->msg( 'benangmerah-groups-intro' )->text() );
		$groups = $doc->getTopLevelGroups();
		$openGroup = (string)$request->getRawVal( 'bm-group' );
		foreach ( $groups as $group ) {
			$html .= $renderer->renderGroup( $doc, $group, $forms, $openGroup === $group->id );
		}
		if ( !$groups ) {
			$html .= Html::element( 'p', [ 'class' => 'ext-benangmerah-none' ],
				$this->msg( 'benangmerah-groups-none' )->text() );
		}

		$html .= $renderer->heading( 'h2', 'benangmerah-heading-unique' ) .
			Html::element( 'p', [ 'class' => 'ext-benangmerah-section-intro' ],
				$this->msg( 'benangmerah-unique-intro' )->text() ) .
			$renderer->renderUnique( $doc );
		$html .= $renderer->heading( 'h2', 'benangmerah-heading-flags' ) .
			Html::element( 'p', [ 'class' => 'ext-benangmerah-section-intro' ],
				$this->msg( 'benangmerah-flags-intro' )->text() ) .
			$renderer->renderFlags( $doc );
		$html .= $this->optOutNote();
		$out->addHTML( Html::rawElement( 'div', [ 'class' => 'ext-benangmerah' ], $html ) );
	}

	/**
	 * After a redirect from a curator action: what was saved, with links to
	 * the change and to undo it.
	 *
	 * @param LoadedResult $result
	 * @return string HTML
	 */
	private function savedNotice( LoadedResult $result ): string {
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
			$this->msg( 'benangmerah-saved' )->plaintextParams( $comment ? $comment->text : '' )->escaped() . ' ' .
				$this->getLanguage()->pipeList( $links ),
			'ext-benangmerah-saved'
		);
	}

	/**
	 * @return string HTML that tells readers which proposals are shown: in opt-in
	 *  mode, those whose authors said yes; in opt-out mode, all but those that opted out
	 */
	private function optOutNote(): string {
		$consent = $this->consent->getConsentCategory();
		$optOut = $this->consent->getOptOutCategory();
		if ( $this->consent->getProblems() || !$consent || !$optOut ) {
			// consentProblems() says what is wrong, at the top of the page.
			return '';
		}
		$linkRenderer = $this->getLinkRenderer();
		$message = $this->consent->getMode() === ConsentRule::OPT_OUT
			? $this->msg( 'benangmerah-optout-note' )->rawParams(
				$linkRenderer->makeLink( $optOut, $optOut->getText() ) )
			: $this->msg( 'benangmerah-consent-note' )->rawParams(
				$linkRenderer->makeLink( $consent, $consent->getText() ),
				$linkRenderer->makeLink( $optOut, $optOut->getText() ) );
		return Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-optout-note' ], $message->escaped() );
	}

	/**
	 * While a consent setting is not usable, no proposal is named or quoted, and
	 * this says why, so that an administrator can fix it.
	 *
	 * @return string HTML error box, or an empty string when the settings are fine
	 */
	private function consentProblems(): string {
		$problems = $this->consent->getProblems();
		if ( !$problems ) {
			return '';
		}
		$items = '';
		foreach ( $problems as $problem ) {
			$items .= Html::element( 'li', [], $this->msg( $problem )->text() );
		}
		return Html::errorBox(
			$this->msg( 'benangmerah-consent-error-views' )->escaped() . Html::rawElement( 'ul', [], $items ),
			'',
			'ext-benangmerah-consent-error'
		);
	}

	/**
	 * @param ProposalSet|null $proposals What the reader may see of the proposals, for
	 *  a view that names or quotes them
	 * @return ClustersRenderer
	 */
	private function newRenderer( ?ProposalSet $proposals ): ClustersRenderer {
		return new ClustersRenderer(
			$this->getContext(),
			$this->getLanguage(),
			$this->getLinkRenderer(),
			$this->languageNameUtils,
			$proposals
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
