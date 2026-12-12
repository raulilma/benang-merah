<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Api;

use MediaWiki\Api\ApiBase;
use MediaWiki\Api\ApiMain;
use MediaWiki\Extension\BenangMerah\Clusters\Curation;
use MediaWiki\Extension\BenangMerah\CurationService;
use MediaWiki\Extension\BenangMerah\WikithonPages;
use Wikimedia\ParamValidator\ParamValidator;

/**
 * action=benangmerah: the curator actions of Special:BenangMerah, for scripts
 * and tools. Each call is one ordinary edit to the result page.
 */
class ApiBenangMerah extends ApiBase {

	private WikithonPages $pages;

	private CurationService $curation;

	/**
	 * @param ApiMain $main
	 * @param string $action
	 * @param WikithonPages $pages
	 * @param CurationService $curation
	 */
	public function __construct( ApiMain $main, string $action, WikithonPages $pages, CurationService $curation ) {
		parent::__construct( $main, $action );
		$this->pages = $pages;
		$this->curation = $curation;
	}

	/** @inheritDoc */
	public function execute() {
		$params = $this->extractRequestParams();
		$title = $this->pages->getTitle( $params['wikithon'] );
		if ( !$title ) {
			$this->dieWithError( [ 'benangmerah-error-badtitle', wfEscapeWikiText( $params['wikithon'] ) ] );
		}
		$op = $params['op'];
		$args = [];
		if ( $op === 'rename' ) {
			$this->requireAtLeastOneParameter( $params, 'label' );
			if ( $params['lang'] === null ) {
				$this->dieWithError( [ 'apierror-missingparam', 'lang' ] );
			}
			// One language changes. The others are kept as the revision that is
			// changed has them, so a label another curator just saved stays.
			$args['lang'] = $params['lang'];
			$args['label'] = $params['label'];
		} elseif ( $op === 'note' ) {
			// A missing note is a slip; only an explicit empty one removes the note.
			if ( $params['note'] === null ) {
				$this->dieWithError( [ 'apierror-missingparam', 'note' ] );
			}
			$args['note'] = $params['note'];
		} elseif ( $op === 'merge' || $op === 'give' ) {
			$this->requireAtLeastOneParameter( $params, 'into' );
			$args['into'] = $params['into'];
		} elseif ( $op === 'take' || $op === 'decline' || $op === 'undecline' ) {
			$this->requireAtLeastOneParameter( $params, 'proposals' );
			$args['proposals'] = $params['proposals'];
		} elseif ( $op === 'move' || $op === 'split' ) {
			$this->requireAtLeastOneParameter( $params, 'proposals' );
			$args['proposals'] = $params['proposals'];
			if ( $op === 'move' ) {
				$this->requireAtLeastOneParameter( $params, 'into' );
				$args['into'] = $params['into'];
			}
		}

		$status = $this->curation->apply(
			$this->getAuthority(), $title, $op, $params['group'], $args, (int)$params['baserevid']
		);
		if ( !$status->isOK() ) {
			$this->dieStatus( $status );
		}
		$value = $status->getValue();
		$result = [
			'result' => 'Success',
			'title' => $title->getPrefixedText(),
			'wikithon' => $this->pages->getWikithonId( $title ),
			'op' => $op,
			'group' => $params['group'],
			'oldrevid' => $value['parent']->getId(),
		];
		if ( $value['revision'] ) {
			$result['newrevid'] = $value['revision']->getId();
			$result['summary'] = $value['summary'];
		} else {
			$result['nochange'] = true;
		}
		$this->getResult()->addValue( null, $this->getModuleName(), $result );
	}

	/** @inheritDoc */
	public function mustBePosted() {
		return true;
	}

	/** @inheritDoc */
	public function isWriteMode() {
		return true;
	}

	/** @inheritDoc */
	public function needsToken() {
		return 'csrf';
	}

	/** @inheritDoc */
	public function getAllowedParams() {
		return [
			'wikithon' => [
				ParamValidator::PARAM_TYPE => 'string',
				ParamValidator::PARAM_REQUIRED => true,
			],
			'op' => [
				ParamValidator::PARAM_TYPE => Curation::OPERATIONS,
				ParamValidator::PARAM_REQUIRED => true,
				ApiBase::PARAM_HELP_MSG_PER_VALUE => [],
			],
			'group' => [
				ParamValidator::PARAM_TYPE => 'string',
				ParamValidator::PARAM_REQUIRED => true,
			],
			'label' => [
				ParamValidator::PARAM_TYPE => 'string',
			],
			'lang' => [
				ParamValidator::PARAM_TYPE => 'string',
			],
			'note' => [
				ParamValidator::PARAM_TYPE => 'text',
			],
			'into' => [
				ParamValidator::PARAM_TYPE => 'string',
			],
			'proposals' => [
				ParamValidator::PARAM_TYPE => 'string',
				ParamValidator::PARAM_ISMULTI => true,
				// As many as one move takes, for every curator: the list of a group's
				// proposals offers that many at once.
				ParamValidator::PARAM_ISMULTI_LIMIT1 => Curation::MAX_PROPOSALS,
				ParamValidator::PARAM_ISMULTI_LIMIT2 => Curation::MAX_PROPOSALS,
			],
			'baserevid' => [
				ParamValidator::PARAM_TYPE => 'integer',
				ParamValidator::PARAM_DEFAULT => 0,
			],
		];
	}

	/** @inheritDoc */
	protected function getExamplesMessages() {
		$wikithon = 'wikithon=Wikithon:Contoh_Kesehatan_Mental_di_Sekolah';
		return [
			"action=benangmerah&$wikithon&op=confirm&group=g1&token=123ABC"
				=> 'apihelp-benangmerah-example-confirm',
			"action=benangmerah&$wikithon&op=rename&group=g1&lang=id&label=Ruang%20BK%20yang%20aman&token=123ABC"
				=> 'apihelp-benangmerah-example-rename',
			"action=benangmerah&$wikithon&op=merge&group=g3&into=g1&token=123ABC"
				=> 'apihelp-benangmerah-example-merge',
			"action=benangmerah&$wikithon&op=move&group=unique"
				. '&proposals=WikithonResponse:Contoh_ruang_curhat|WikithonResponse:Contoh_konselor_teman'
				. '&into=g1&token=123ABC'
				=> 'apihelp-benangmerah-example-move',
			"action=benangmerah&$wikithon&op=split&group=g1"
				. '&proposals=WikithonResponse:Contoh_ruang_curhat|WikithonResponse:Contoh_konselor_teman'
				. '&token=123ABC'
				=> 'apihelp-benangmerah-example-split',
			"action=benangmerah&$wikithon&op=give&group=g5&into=g2&token=123ABC"
				=> 'apihelp-benangmerah-example-give',
			"action=benangmerah&$wikithon&op=decline&group=g1"
				. '&proposals=WikithonResponse:Contoh_ruang_curhat&token=123ABC'
				=> 'apihelp-benangmerah-example-decline',
			"action=benangmerah&$wikithon&op=undecline&group=g1"
				. '&proposals=WikithonResponse:Contoh_ruang_curhat&token=123ABC'
				=> 'apihelp-benangmerah-example-undecline',
		];
	}

	/** @inheritDoc */
	public function getHelpUrls() {
		return 'https://github.com/raulilma/benang-merah/blob/main/mediawiki/README.md#api';
	}
}
