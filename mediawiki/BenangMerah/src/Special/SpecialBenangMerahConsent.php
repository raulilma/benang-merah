<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Special;

use MediaWiki\Extension\BenangMerah\Consent\ConsentLog;
use MediaWiki\Extension\BenangMerah\Consent\ConsentRule;
use MediaWiki\Extension\BenangMerah\Consent\GuardianRecord;
use MediaWiki\Extension\BenangMerah\Consent\WaitingList;
use MediaWiki\Extension\BenangMerah\Export\ExportException;
use MediaWiki\Extension\BenangMerah\ProposalPolicy;
use MediaWiki\Extension\BenangMerah\Rights;
use MediaWiki\Extension\BenangMerah\View\ClustersRenderer;
use MediaWiki\Extension\BenangMerah\View\Slice;
use MediaWiki\Html\Html;
use MediaWiki\HTMLForm\HTMLForm;
use MediaWiki\Languages\LanguageNameUtils;
use MediaWiki\Logger\LoggerFactory;
use MediaWiki\MainConfigNames;
use MediaWiki\Message\Message;
use MediaWiki\SpecialPage\FormSpecialPage;
use MediaWiki\SpecialPage\SpecialPage;
use MediaWiki\Title\Title;
use MediaWiki\Title\TitleFactory;

/**
 * Special:BenangMerahConsent: a user with the benangmerah-consent right (see
 * Rights) records consent that the writer gave outside the wiki, or that a
 * parent or guardian agreed, or that the writer is 18 or over, as the host's
 * own registration shows (see GuardianRecord), or that any of these was
 * withdrawn, always with a reason. A record is for one proposal or for several
 * at once, one page per line; each page gets an entry of its own in the Benang
 * Merah log, which only users with that right can read (see ConsentLog), with
 * who recorded it and when. The latest record of each kind for a proposal
 * counts from the next view and the next export. The page records only that
 * consent was given; the wording a writer or a guardian agrees to is the
 * host's.
 *
 * A page the user may not read is skipped, and so is a title without a page,
 * with the same words, so that the form never tells whether a page exists.
 * Each page recorded counts towards the rate limit
 * $wgRateLimits['benangmerah-consent'].
 *
 * Under the form, where the wiki asks for a parent's or guardian's agreement,
 * the page lists the proposals of a Wikithon that wait only for that record
 * (see WaitingList), titles only, WaitingList::PER_PAGE at a time. It offers
 * only Wikithons whose page the user may read, as it lists only such proposals,
 * and tells browsers and caches not to keep it. The user
 * ticks those whose agreement came back, or takes them all, and they are put
 * in the form, which records them at once. One whose agreement, or record of 18
 * or over, was withdrawn says so, and is put in the form only when it is
 * ticked, since a guardian may have said no.
 *
 * Special:BenangMerahConsent/<page> fills in the page.
 */
class SpecialBenangMerahConsent extends FormSpecialPage {

	/** The most characters a reason can have, as MediaWiki keeps for any log comment. */
	private const REASON_MAX = 500;

	/** The most pages one record can be for. */
	public const PAGES_MAX = 100;

	/** The key in $wgRateLimits: each page recorded counts once. */
	public const RATE_LIMIT = 'benangmerah-consent';

	/** The records the page can make. */
	private const RECORDS = [
		'benangmerah-consent-record-consent' => ConsentRule::RECORD_CONSENT,
		'benangmerah-consent-record-withdraw' => ConsentRule::RECORD_WITHDRAW,
		'benangmerah-consent-record-guardian' => GuardianRecord::RECORD,
		'benangmerah-consent-record-adult' => GuardianRecord::RECORD_ADULT,
		'benangmerah-consent-record-guardian-withdraw' => GuardianRecord::RECORD_WITHDRAW,
	];

	/** Where the list of proposals that wait is, and where its links lead. */
	private const WAITING_ID = 'bm-waiting';

	private ConsentLog $log;

	private TitleFactory $titleFactory;

	private WaitingList $waitingList;

	private ProposalPolicy $policy;

	private LanguageNameUtils $languageNameUtils;

	/** @var string The Wikithon whose proposals that wait are listed; '' for none */
	private string $wikithon = '';

	/** @var string[]|null The Wikithons to choose from, once looked for */
	private ?array $wikithons = null;

	/**
	 * @var array<array{0:Title,1:bool}>|null The proposals of that Wikithon that wait, each
	 *  with whether its record was withdrawn, once looked for
	 */
	private ?array $waiting = null;

	/** @var bool Whether they could not be looked for */
	private bool $waitingFailed = false;

	/** @var Title[]|null The proposals put in the form from the list; null when none were asked for */
	private ?array $filled = null;

	/** @var Title[] The pages the record was made for */
	private array $pages = [];

	/** @var string[] The titles given that name no page the user may read, as typed */
	private array $skipped = [];

	private string $record = '';

	/**
	 * @param ConsentLog $log
	 * @param TitleFactory $titleFactory
	 * @param WaitingList $waitingList
	 * @param ProposalPolicy $policy
	 * @param LanguageNameUtils $languageNameUtils
	 */
	public function __construct(
		ConsentLog $log,
		TitleFactory $titleFactory,
		WaitingList $waitingList,
		ProposalPolicy $policy,
		LanguageNameUtils $languageNameUtils
	) {
		parent::__construct( 'BenangMerahConsent' );
		if ( property_exists( SpecialPage::class, 'mRestriction' ) ) {
			// MediaWiki 1.43 checks the right through this property; 1.47 calls
			// getRestriction() and has no such property.
			$this->mRestriction = Rights::CONSENT;
		}
		$this->log = $log;
		$this->titleFactory = $titleFactory;
		$this->waitingList = $waitingList;
		$this->policy = $policy;
		$this->languageNameUtils = $languageNameUtils;
	}

	/** @inheritDoc */
	public function execute( $par ) {
		// The curator guide, which says how to keep the records, as on Special:BenangMerah;
		// a user without the right finds there why the page is closed to them.
		$this->addHelpLink( $this->msg( 'benangmerah-guide-url' )->plain(), true );
		// Which proposals wait for a guardian is only for users with the right, so neither
		// a cache nor the browser of a computer that others use after them keeps the page.
		$this->getOutput()->disableClientCache();
		// The form keeps it, so that the list is there again once a record is saved.
		$this->wikithon = trim( $this->getRequest()->getText( 'bm-wikithon' ) );
		// This checks the right before anything is looked for.
		parent::execute( $par );
		$this->getOutput()->addModuleStyles( [ 'ext.benangMerah.styles' ] );
		$this->getOutput()->addHTML( $this->waitingSection() );
	}

	/** @inheritDoc */
	public function getRestriction(): string {
		return Rights::CONSENT;
	}

	/** @inheritDoc */
	public function doesWrites() {
		return true;
	}

	/** @inheritDoc */
	protected function getGroupName() {
		return 'wiki';
	}

	/** @inheritDoc */
	protected function getDisplayFormat() {
		return 'codex';
	}

	/** @inheritDoc */
	protected function getSubpageField() {
		return 'Page';
	}

	/** @inheritDoc */
	protected function getFormFields() {
		return [
			'Page' => [
				// Not 'exists': whether a page exists is checked with whether the user
				// may read it, in onSubmit(), so that the form never tells.
				'type' => 'title',
				'required' => false,
				'label-message' => 'benangmerah-consent-page',
				'help-message' => 'benangmerah-consent-page-help',
			],
			'Pages' => [
				'type' => 'textarea',
				'rows' => 4,
				'required' => false,
				'label-message' => 'benangmerah-consent-pages',
				'help-message' => [ 'benangmerah-consent-pages-help', self::PAGES_MAX ],
				'default' => implode( "\n", array_map(
					static fn ( Title $page ) => $page->getPrefixedText(), $this->getFilled() ?? []
				) ),
			],
			'Record' => [
				'type' => 'radio',
				'required' => true,
				'label-message' => 'benangmerah-consent-record',
				'options-messages' => self::RECORDS,
			],
			'Reason' => [
				'type' => 'text',
				'required' => true,
				'maxlength' => self::REASON_MAX,
				'label-message' => 'benangmerah-consent-reason',
				'help-message' => 'benangmerah-consent-reason-help',
			],
		];
	}

	/** @inheritDoc */
	protected function alterForm( HTMLForm $form ) {
		$form->setSubmitTextMsg( 'benangmerah-consent-submit' );
		if ( $this->wikithon !== '' ) {
			$form->addHiddenField( 'bm-wikithon', $this->wikithon );
			$offset = $this->getRequest()->getInt( 'bm-offset' );
			if ( $offset > 0 ) {
				$form->addHiddenField( 'bm-offset', (string)$offset );
			}
		}
	}

	/** @inheritDoc */
	protected function preHtml() {
		$filled = $this->getFilled();
		if ( $filled === null ) {
			return '';
		}
		if ( !$filled ) {
			return Html::warningBox(
				$this->msg( 'benangmerah-waiting-filled-none' )->escaped(),
				'ext-benangmerah-waiting-filled'
			);
		}
		return Html::noticeBox(
			$this->msg( 'benangmerah-waiting-filled' )->numParams( count( $filled ) )->escaped(),
			'ext-benangmerah-waiting-filled'
		);
	}

	/** @inheritDoc */
	public function onSubmit( array $data ) {
		// One page in the first field, or several, one per line, in the second.
		$names = array_merge(
			[ (string)( $data['Page'] ?? '' ) ],
			preg_split( '/\R/u', (string)( $data['Pages'] ?? '' ) ) ?: []
		);
		$names = array_unique( array_filter( array_map( 'trim', $names ), 'strlen' ) );
		if ( !$names ) {
			return [ 'benangmerah-consent-error-no-page' ];
		}
		if ( count( $names ) > self::PAGES_MAX ) {
			return [ [ 'benangmerah-consent-error-pages-max', self::PAGES_MAX ] ];
		}
		$record = (string)$data['Record'];
		if ( !in_array( $record, self::RECORDS, true ) ) {
			return false;
		}
		$reason = trim( (string)$data['Reason'] );
		if ( $reason === '' ) {
			return [ 'benangmerah-consent-error-reason' ];
		}
		$pages = [];
		$skipped = [];
		foreach ( $names as $name ) {
			$page = $this->titleFactory->newFromText( $name );
			// A page the user may not read is skipped like a title without a page, with
			// the same words, before anything else about it is looked at.
			if ( !$page || !$page->canExist() || !$this->getAuthority()->definitelyCan( 'read', $page )
				|| !$page->exists()
			) {
				$skipped[] = $name;
				continue;
			}
			if ( $page->isRedirect() ) {
				// A record belongs to a page; a moved proposal's old title is only a redirect.
				$title = Message::plaintextParam( $page->getPrefixedText() );
				return [ [ 'benangmerah-consent-error-redirect', $title ] ];
			}
			$pages[$page->getArticleID()] = $page;
		}
		if ( !$pages ) {
			// HTMLForm parses the message as wikitext: what was typed is plain text in it.
			$typed = Message::plaintextParam( $this->getLanguage()->listToText( $skipped ) );
			return [ [ 'benangmerah-consent-error-page', $typed, Message::numParam( count( $skipped ) ) ] ];
		}
		if ( $this->getUser()->pingLimiter( self::RATE_LIMIT, count( $pages ) ) ) {
			return [ 'actionthrottledtext' ];
		}
		// Each page gets an entry of its own, which can be found and answered one by one.
		foreach ( $pages as $page ) {
			$this->log->record( $this->getUser(), $page, $record, $reason );
		}
		$this->pages = array_values( $pages );
		$this->skipped = $skipped;
		$this->record = $record;
		return true;
	}

	/** @inheritDoc */
	public function onSuccess() {
		if ( !$this->pages ) {
			return;
		}
		$linkRenderer = $this->getLinkRenderer();
		$links = array_map(
			static fn ( Title $page ) => ClustersRenderer::pageLink( $linkRenderer, $page ),
			$this->pages
		);
		// Messages: benangmerah-consent-saved-consent, benangmerah-consent-saved-withdraw,
		// benangmerah-consent-saved-guardian, benangmerah-consent-saved-adult,
		// benangmerah-consent-saved-guardian-withdraw
		$html = $this->msg( 'benangmerah-consent-saved-' . $this->record )
			->rawParams( $this->getLanguage()->listToText( $links ) )
			->numParams( count( $links ) )
			->escaped();
		if ( count( $this->pages ) === 1 ) {
			$html .= ' ' . $this->logLink( $this->pages[0] );
		}
		$this->getOutput()->addHTML( Html::successBox( $html, 'ext-benangmerah-consent-saved' ) );
		if ( $this->skipped ) {
			$this->getOutput()->addHTML( Html::warningBox(
				$this->msg( 'benangmerah-consent-skipped' )
					->plaintextParams( $this->getLanguage()->listToText( $this->skipped ) )
					->numParams( count( $this->skipped ) )
					->escaped(),
				'ext-benangmerah-consent-skipped'
			) );
		}
	}

	/**
	 * @param Title $page
	 * @return string HTML link to the records for that page in the consent log
	 */
	private function logLink( Title $page ): string {
		return $this->getLinkRenderer()->makeKnownLink(
			SpecialPage::getTitleFor( 'Log', ConsentLog::TYPE ),
			$this->msg( 'benangmerah-consent-log-link' )->text(),
			[],
			[ 'page' => $page->getPrefixedText() ]
		);
	}

	/**
	 * The proposals put in the form from the list: the ones ticked that still
	 * wait, or every one on the page of the list but those whose record was
	 * withdrawn, at most as many as one record can be for.
	 *
	 * @return Title[]|null Null when none were asked for
	 */
	private function getFilled(): ?array {
		if ( $this->filled !== null ) {
			return $this->filled;
		}
		$request = $this->getRequest();
		$fill = $request->getVal( 'bm-fill' );
		if ( $request->wasPosted() || ( $fill !== 'ticked' && $fill !== 'all' ) ) {
			return null;
		}
		$waiting = $this->getWaiting();
		if ( $fill === 'all' ) {
			$chosen = self::neverWithdrawn( $this->slice( count( $waiting ) )->items( $waiting ) );
		} else {
			$ticked = array_flip( $request->getIntArray( 'bm-pick' ) ?? [] );
			$chosen = array_filter(
				$waiting, static fn ( array $entry ) => isset( $ticked[$entry[0]->getArticleID()] )
			);
		}
		$this->filled = array_slice( array_column( $chosen, 0 ), 0, self::PAGES_MAX );
		return $this->filled;
	}

	/**
	 * @param array<array{0:Title,1:bool}> $waiting Proposals that wait
	 * @return array<array{0:Title,1:bool}> Those without a withdrawn record, which one
	 *  button puts in the form together
	 */
	private static function neverWithdrawn( array $waiting ): array {
		return array_filter( $waiting, static fn ( array $entry ) => !$entry[1] );
	}

	/**
	 * @return array<array{0:Title,1:bool}> The proposals of the chosen Wikithon that wait,
	 *  which the user may read, each with whether its record was withdrawn; none when no
	 *  Wikithon is chosen or they could not be looked for
	 */
	private function getWaiting(): array {
		if ( $this->waiting !== null ) {
			return $this->waiting;
		}
		$this->waiting = [];
		if ( $this->wikithon === '' || !in_array( $this->wikithon, $this->getWikithons(), true ) ) {
			return $this->waiting;
		}
		try {
			$this->waiting = $this->waitingList->getWaiting( $this->wikithon, $this->getAuthority() );
		} catch ( ExportException $e ) {
			$this->failed( $e );
		}
		return $this->waiting;
	}

	/**
	 * @return string[] The Wikithons to choose from: those whose page the user may read,
	 *  so that the menu names no page that the list and the form would not
	 */
	private function getWikithons(): array {
		if ( $this->wikithons === null ) {
			$this->wikithons = [];
			try {
				$this->wikithons = array_values( array_filter(
					$this->waitingList->getWikithons(),
					function ( string $wikithon ): bool {
						$page = $this->titleFactory->newFromText( $wikithon );
						// A name that no page can have hides no page.
						return !$page || !$page->canExist()
							|| $this->getAuthority()->definitelyCan( 'read', $page );
					}
				) );
			} catch ( ExportException $e ) {
				$this->failed( $e );
			}
		}
		return $this->wikithons;
	}

	/**
	 * The page says that the list could not be made; the log says why.
	 *
	 * @param ExportException $e
	 */
	private function failed( ExportException $e ): void {
		$this->waitingFailed = true;
		LoggerFactory::getInstance( 'BenangMerah' )->warning(
			'No list of the proposals that wait for a guardian\'s record: {message}',
			[ 'message' => $e->getMessage() ]
		);
	}

	/**
	 * @param int $total How many proposals wait
	 * @return Slice The page of the list asked for
	 */
	private function slice( int $total ): Slice {
		return new Slice( $total, $this->getRequest()->getInt( 'bm-offset' ), WaitingList::PER_PAGE );
	}

	/**
	 * Where the wiki asks for a parent's or guardian's agreement: a way to choose
	 * a Wikithon, and its proposals that wait for it, or why there are none.
	 *
	 * @return string HTML
	 */
	private function waitingSection(): string {
		$guardian = $this->policy->getGuardian()?->getMode();
		if ( $this->policy->getProblems() ) {
			$items = '';
			foreach ( $this->policy->getProblems() as $problem ) {
				$items .= Html::element( 'li', [], $this->msg( $problem )->text() );
			}
			$body = Html::errorBox(
				$this->msg( 'benangmerah-waiting-settings' )->escaped() . Html::rawElement( 'ul', [], $items )
			);
		} elseif ( $guardian === null || $guardian === GuardianRecord::NONE ) {
			$body = $this->paragraph( 'benangmerah-waiting-not-asked' );
		} elseif ( !$this->waitingList->isAvailable() ) {
			$body = $this->paragraph( 'benangmerah-waiting-unavailable' );
		} else {
			// Messages: benangmerah-waiting-intro-opt-in, benangmerah-waiting-intro-opt-out
			$body = Html::element( 'p', [ 'class' => 'ext-benangmerah-section-intro' ], $this->msg(
				'benangmerah-waiting-intro-' .
					( $this->policy->getConsent()->getMode() === ConsentRule::OPT_OUT ? 'opt-out' : 'opt-in' )
			)->text() );
			$wikithons = $this->getWikithons();
			$waiting = $this->getWaiting();
			if ( $this->waitingFailed ) {
				$body .= Html::errorBox( $this->msg( 'benangmerah-waiting-error' )->escaped() );
			} elseif ( !$wikithons ) {
				$body .= $this->paragraph( 'benangmerah-waiting-no-wikithons' );
			} else {
				$body .= $this->wikithonChooser( $wikithons );
				if ( in_array( $this->wikithon, $wikithons, true ) ) {
					$body .= $this->waitingPages( $waiting );
				}
			}
		}
		return Html::rawElement( 'div', [ 'class' => 'ext-benangmerah ext-benangmerah-waiting' ],
			Html::element( 'h2', [ 'id' => self::WAITING_ID ], $this->msg( 'benangmerah-waiting-heading' )->text() ) .
			$body
		);
	}

	/**
	 * @param string[] $wikithons
	 * @return string HTML form that chooses the Wikithon whose proposals are listed
	 */
	private function wikithonChooser( array $wikithons ): string {
		$options = '';
		foreach ( $wikithons as $wikithon ) {
			$options .= Html::element( 'option', [ 'value' => $wikithon ] +
				( $wikithon === $this->wikithon ? [ 'selected' => '' ] : [] ),
				SpecialBenangMerah::wikithonName( $wikithon ) );
		}
		$inputId = 'bm-waiting-wikithon';
		return $this->reloadForm( self::WAITING_ID,
			$this->field( $inputId, $this->msg( 'benangmerah-waiting-wikithon' )->text(),
				Html::rawElement( 'select', [ 'id' => $inputId, 'name' => 'bm-wikithon', 'class' => 'cdx-select' ],
					$options )
			) .
			Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-buttons' ],
				$this->button( $this->msg( 'benangmerah-waiting-show' )->text(), [] ) )
		);
	}

	/**
	 * @param array<array{0:Title,1:bool}> $waiting The proposals of the chosen Wikithon
	 *  that wait, each with whether its record was withdrawn
	 * @return string HTML: a page of them, each with a box to tick, and buttons that
	 *  put them in the form above
	 */
	private function waitingPages( array $waiting ): string {
		$name = SpecialBenangMerah::wikithonName( $this->wikithon );
		if ( !$waiting ) {
			return Html::element( 'p', [ 'class' => 'ext-benangmerah-none' ],
				$this->msg( 'benangmerah-waiting-none' )->plaintextParams( $name )->text() );
		}
		$slice = $this->slice( count( $waiting ) );
		$listed = $slice->items( $waiting );
		$together = count( self::neverWithdrawn( $listed ) );
		$ticked = [];
		foreach ( $this->getFilled() ?? [] as $page ) {
			$ticked[$page->getArticleID()] = true;
		}
		$items = '';
		foreach ( $listed as [ $page, $withdrawn ] ) {
			$id = $page->getArticleID();
			$boxId = "bm-waiting-$id";
			$items .= Html::rawElement( 'li', [],
				Html::element( 'input', [
					'type' => 'checkbox',
					'name' => 'bm-pick[]',
					'value' => (string)$id,
					'id' => $boxId,
					'class' => 'ext-benangmerah-choose-box',
					'aria-labelledby' => "$boxId-name",
				] + ( $withdrawn ? [ 'aria-describedby' => "$boxId-note" ] : [] ) +
					( isset( $ticked[$id] ) ? [ 'checked' => '' ] : [] ) ) .
				Html::rawElement( 'span', [ 'id' => "$boxId-name" ],
					ClustersRenderer::pageLink( $this->getLinkRenderer(), $page ) ) .
				( $withdrawn
					? Html::rawElement( 'div', [ 'id' => "$boxId-note", 'class' => 'ext-benangmerah-member-note' ],
						$this->msg( 'benangmerah-waiting-withdrawn' )->escaped() . ' ' . $this->logLink( $page ) )
					: '' )
			);
		}
		$renderer = new ClustersRenderer(
			$this->getContext(), $this->getLanguage(), $this->getLinkRenderer(), $this->languageNameUtils
		);
		$pager = $renderer->pager( $slice, 'waiting', $this->getPageTitle(),
			[ 'bm-wikithon' => $this->wikithon ], 'bm-offset', self::WAITING_ID );
		return ( $together < count( $listed ) ? Html::element( 'p', [ 'class' => 'ext-benangmerah-help' ],
			$this->msg( 'benangmerah-waiting-withdrawn-help' )->text() ) : '' ) .
		$pager . $this->reloadForm( '',
			Html::hidden( 'bm-wikithon', $this->wikithon ) .
			( $slice->offset > 0 ? Html::hidden( 'bm-offset', (string)$slice->offset ) : '' ) .
			Html::rawElement( 'fieldset', [ 'class' => 'ext-benangmerah-choose' ],
				Html::element( 'legend', [],
					$this->msg( 'benangmerah-waiting-legend' )->plaintextParams( $name )->text() ) .
				Html::rawElement( 'ol', [ 'class' => 'ext-benangmerah-member-list' ] +
					( $slice->offset > 0 ? [ 'start' => (string)$slice->first() ] : [] ), $items )
			) .
			Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-buttons' ],
				$this->button( $this->msg( 'benangmerah-waiting-fill' )->text(),
					[ 'name' => 'bm-fill', 'value' => 'ticked' ],
					'cdx-button--action-progressive cdx-button--weight-primary' ) .
				( $together > 0
					? $this->button(
						$this->msg( 'benangmerah-waiting-fill-all' )->numParams( $together )->text(),
						[ 'name' => 'bm-fill', 'value' => 'all' ]
					)
					: '' )
			)
		) . $pager;
	}

	/**
	 * @param string $fragment Where on the page the form leads, if anywhere
	 * @param string $body HTML
	 * @return string HTML form that reloads this page with what it holds
	 */
	private function reloadForm( string $fragment, string $body ): string {
		return Html::rawElement( 'form', [
			'method' => 'get',
			'action' => $this->getConfig()->get( MainConfigNames::Script ) .
				( $fragment === '' ? '' : "#$fragment" ),
			'class' => 'ext-benangmerah-form',
		], Html::hidden( 'title', $this->getPageTitle()->getPrefixedDBkey() ) . $body );
	}

	/**
	 * A Codex field: label and control.
	 *
	 * @param string $inputId
	 * @param string $label
	 * @param string $control HTML
	 * @return string HTML
	 */
	private function field( string $inputId, string $label, string $control ): string {
		return Html::rawElement( 'div', [ 'class' => 'cdx-field' ],
			Html::rawElement( 'div', [ 'class' => 'cdx-label' ],
				Html::rawElement( 'label', [ 'class' => 'cdx-label__label', 'for' => $inputId ],
					Html::element( 'span', [ 'class' => 'cdx-label__label__text' ], $label ) )
			) . Html::rawElement( 'div', [ 'class' => 'cdx-field__control' ], $control )
		);
	}

	/**
	 * @param string $text
	 * @param array $attribs
	 * @param string $modifiers Codex button classes
	 * @return string HTML
	 */
	private function button( string $text, array $attribs, string $modifiers = '' ): string {
		return Html::element( 'button', $attribs + [
			'type' => 'submit',
			'class' => trim( "cdx-button $modifiers" ),
		], $text );
	}

	/**
	 * @param string $key
	 * @return string HTML paragraph of the message
	 */
	private function paragraph( string $key ): string {
		return Html::element( 'p', [ 'class' => 'ext-benangmerah-none' ], $this->msg( $key )->text() );
	}
}
