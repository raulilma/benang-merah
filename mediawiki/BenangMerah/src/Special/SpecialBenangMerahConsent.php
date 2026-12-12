<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Special;

use MediaWiki\Extension\BenangMerah\Consent\ConsentLog;
use MediaWiki\Extension\BenangMerah\Consent\ConsentRule;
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
 * Special:BenangMerahConsent: a curator records consent that was given
 * outside the wiki, such as a parent's or guardian's, or records that consent
 * was withdrawn, always with a reason. Each record is an entry in the Benang
 * Merah log, which only curators can read (see ConsentLog). The latest record
 * for a proposal counts from the next view and the next export.
 *
 * Special:BenangMerahConsent/<page> fills in the page.
 */
class SpecialBenangMerahConsent extends FormSpecialPage {

	/** The most characters a reason can have, as MediaWiki keeps for any log comment. */
	private const REASON_MAX = 500;

	private ConsentLog $log;

	private TitleFactory $titleFactory;

	private ?Title $page = null;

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
				'required' => true,
				'label-message' => 'benangmerah-consent-page',
				'help-message' => 'benangmerah-consent-page-help',
			],
			'Record' => [
				'type' => 'radio',
				'required' => true,
				'label-message' => 'benangmerah-consent-record',
				'options-messages' => [
					'benangmerah-consent-record-consent' => ConsentRule::RECORD_CONSENT,
					'benangmerah-consent-record-withdraw' => ConsentRule::RECORD_WITHDRAW,
				],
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
		$page = $this->titleFactory->newFromText( (string)$data['Page'] );
		if ( !$page || !$page->exists() ) {
			// HTMLForm parses the message as wikitext: what was typed is plain text in it.
			return [ [ 'benangmerah-consent-error-page', Message::plaintextParam( (string)$data['Page'] ) ] ];
		}
		if ( $page->isRedirect() ) {
			// A record belongs to a page; a moved proposal's old title is only a redirect.
			return [ [ 'benangmerah-consent-error-redirect', Message::plaintextParam( $page->getPrefixedText() ) ] ];
		}
		$record = (string)$data['Record'];
		if ( !in_array( $record, [ ConsentRule::RECORD_CONSENT, ConsentRule::RECORD_WITHDRAW ], true ) ) {
			return false;
		}
		$reason = trim( (string)$data['Reason'] );
		if ( $reason === '' ) {
			return [ 'benangmerah-consent-error-reason' ];
		}
		$this->log->record( $this->getUser(), $page, $record, $reason );
		$this->page = $page;
		$this->record = $record;
		return true;
	}

	/** @inheritDoc */
	public function onSuccess() {
		if ( !$this->page ) {
			return;
		}
		$linkRenderer = $this->getLinkRenderer();
		$this->getOutput()->addHTML( Html::successBox(
			// Messages: benangmerah-consent-saved-consent, benangmerah-consent-saved-withdraw
			$this->msg( 'benangmerah-consent-saved-' . $this->record )
				->rawParams( ClustersRenderer::pageLink( $linkRenderer, $this->page ) )->escaped() . ' ' .
			$linkRenderer->makeKnownLink(
				SpecialPage::getTitleFor( 'Log', ConsentLog::TYPE ),
				$this->msg( 'benangmerah-consent-log-link' )->text(),
				[],
				[ 'page' => $this->page->getPrefixedText() ]
			),
			'ext-benangmerah-consent-saved'
		) );
	}
}
