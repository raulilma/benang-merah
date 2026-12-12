<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Special;

use MediaWiki\Extension\BenangMerah\Consent\ConsentLog;
use MediaWiki\Extension\BenangMerah\Consent\ConsentRule;
use MediaWiki\Extension\BenangMerah\Consent\GuardianRecord;
use MediaWiki\Extension\BenangMerah\CurationService;
use MediaWiki\Extension\BenangMerah\View\ClustersRenderer;
use MediaWiki\Html\Html;
use MediaWiki\HTMLForm\HTMLForm;
use MediaWiki\Message\Message;
use MediaWiki\SpecialPage\FormSpecialPage;
use MediaWiki\SpecialPage\SpecialPage;
use MediaWiki\Title\Title;
use MediaWiki\Title\TitleFactory;

/**
 * Special:BenangMerahConsent: a curator records consent that the writer gave
 * outside the wiki, or that a parent or guardian agreed (see GuardianRecord),
 * or that either was withdrawn, always with a reason. A record is for one
 * proposal or for several at once, one page per line; each page gets an entry
 * of its own in the Benang Merah log, which only curators can read (see
 * ConsentLog), with who recorded it and when. The latest record of each kind
 * for a proposal counts from the next view and the next export. The page
 * records only that consent was given; the wording a writer or a guardian
 * agrees to is the host's.
 *
 * Special:BenangMerahConsent/<page> fills in the page.
 */
class SpecialBenangMerahConsent extends FormSpecialPage {

	/** The most characters a reason can have, as MediaWiki keeps for any log comment. */
	private const REASON_MAX = 500;

	/** The most pages one record can be for. */
	public const PAGES_MAX = 100;

	/** The records a curator can make. */
	private const RECORDS = [
		'benangmerah-consent-record-consent' => ConsentRule::RECORD_CONSENT,
		'benangmerah-consent-record-withdraw' => ConsentRule::RECORD_WITHDRAW,
		'benangmerah-consent-record-guardian' => GuardianRecord::RECORD,
		'benangmerah-consent-record-guardian-withdraw' => GuardianRecord::RECORD_WITHDRAW,
	];

	private ConsentLog $log;

	private TitleFactory $titleFactory;

	/** @var Title[] The pages the record was made for */
	private array $pages = [];

	private string $record = '';

	/**
	 * @param ConsentLog $log
	 * @param TitleFactory $titleFactory
	 */
	public function __construct( ConsentLog $log, TitleFactory $titleFactory ) {
		parent::__construct( 'BenangMerahConsent' );
		if ( property_exists( SpecialPage::class, 'mRestriction' ) ) {
			// MediaWiki 1.43 checks the right through this property; 1.47 calls
			// getRestriction() and has no such property.
			$this->mRestriction = CurationService::RIGHT;
		}
		$this->log = $log;
		$this->titleFactory = $titleFactory;
	}

	/** @inheritDoc */
	public function getRestriction(): string {
		return CurationService::RIGHT;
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
				'type' => 'title',
				'exists' => true,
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
		$pages = [];
		foreach ( $names as $name ) {
			$page = $this->titleFactory->newFromText( $name );
			if ( !$page || !$page->exists() ) {
				// HTMLForm parses the message as wikitext: what was typed is plain text in it.
				return [ [ 'benangmerah-consent-error-page', Message::plaintextParam( $name ) ] ];
			}
			if ( $page->isRedirect() ) {
				// A record belongs to a page; a moved proposal's old title is only a redirect.
				$title = Message::plaintextParam( $page->getPrefixedText() );
				return [ [ 'benangmerah-consent-error-redirect', $title ] ];
			}
			$pages[$page->getArticleID()] = $page;
		}
		$record = (string)$data['Record'];
		if ( !in_array( $record, self::RECORDS, true ) ) {
			return false;
		}
		$reason = trim( (string)$data['Reason'] );
		if ( $reason === '' ) {
			return [ 'benangmerah-consent-error-reason' ];
		}
		// Each page gets an entry of its own, which a curator can find and answer one by one.
		foreach ( $pages as $page ) {
			$this->log->record( $this->getUser(), $page, $record, $reason );
		}
		$this->pages = array_values( $pages );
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
		// benangmerah-consent-saved-guardian, benangmerah-consent-saved-guardian-withdraw
		$html = $this->msg( 'benangmerah-consent-saved-' . $this->record )
			->rawParams( $this->getLanguage()->listToText( $links ) )
			->numParams( count( $links ) )
			->escaped();
		if ( count( $this->pages ) === 1 ) {
			$html .= ' ' . $linkRenderer->makeKnownLink(
				SpecialPage::getTitleFor( 'Log', ConsentLog::TYPE ),
				$this->msg( 'benangmerah-consent-log-link' )->text(),
				[],
				[ 'page' => $this->pages[0]->getPrefixedText() ]
			);
		}
		$this->getOutput()->addHTML( Html::successBox( $html, 'ext-benangmerah-consent-saved' ) );
	}
}
