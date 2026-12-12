<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Consent;

use MediaWiki\Deferred\DeferrableUpdate;
use MediaWiki\Deferred\MWCallableUpdate;
use MediaWiki\Extension\BenangMerah\ProposalPolicy;
use MediaWiki\Revision\Hook\RevisionRecordInsertedHook;
use MediaWiki\Revision\RenderedRevision;
use MediaWiki\Revision\RevisionRecord;
use MediaWiki\Storage\Hook\RevisionDataUpdatesHook;
use MediaWiki\Title\Title;

/**
 * Records what each new revision answers as it is saved: whether it puts its
 * page in the consent category and in the opt-out category (see
 * RevisionAnswers). It runs with the other updates MediaWiki makes after a
 * save, such as the page's category links, from the same rendering of the
 * revision, with the templates as they are at that moment. A page imported
 * from another wiki gets its revisions recorded the same way, as each becomes
 * the page's latest.
 *
 * It records the revisions of pages in the proposal namespaces, and of any
 * other page while it is in one of the two categories, so that a proposal
 * moved into a proposal namespace brings its yes along.
 *
 * Only a revision saved in the same request is recorded. MediaWiki also renders
 * a page's latest revision again later, such as when a template it uses
 * changes, to update its links; what that rendering says is not what the
 * revision said, so it is never recorded. A revision that MediaWiki adds
 * without an edit, as when a page is moved, holds what the revision before it
 * held, and gets that one's answer.
 */
class AnswerRecorder implements RevisionDataUpdatesHook, RevisionRecordInsertedHook {

	private ProposalPolicy $policy;

	private RevisionAnswers $answers;

	private ConsentHistory $history;

	/** @var array<int,true> The revisions saved in this request, by id */
	private array $saved = [];

	/**
	 * @param ProposalPolicy $policy
	 * @param RevisionAnswers $answers
	 * @param ConsentHistory $history
	 */
	public function __construct( ProposalPolicy $policy, RevisionAnswers $answers, ConsentHistory $history ) {
		$this->policy = $policy;
		$this->answers = $answers;
		$this->history = $history;
	}

	/**
	 * @param RevisionRecord $revisionRecord
	 */
	public function onRevisionRecordInserted( $revisionRecord ) {
		$this->saved[(int)$revisionRecord->getId()] = true;
	}

	/**
	 * @param Title $title
	 * @param RenderedRevision $renderedRevision
	 * @param DeferrableUpdate[] &$updates
	 */
	public function onRevisionDataUpdates( $title, $renderedRevision, &$updates ) {
		$revision = $renderedRevision->getRevision();
		$revId = (int)$revision->getId();
		// A revision saved before Benang Merah recorded answers, or in another request,
		// is rendered here only to update its page's links, with the templates as they
		// are now, so what it says now is not its own answer. recordConsentAnswers.php
		// records those saved before.
		if ( !isset( $this->saved[$revId] ) || $this->answers->savedBefore( $revId ) ) {
			return;
		}
		$consent = $this->policy->getConsent();
		$categories = array_map(
			static fn ( Title $category ) => $category->getDBkey(),
			array_filter( [ $consent->getConsentCategory(), $consent->getOptOutCategory() ] )
		);
		if ( !$categories ) {
			return;
		}
		$proposalNamespace = in_array( $title->getNamespace(), $this->policy->getPages()->getNamespaces(), true );
		$updates[] = new MWCallableUpdate(
			function () use ( $renderedRevision, $revision, $revId, $categories, $proposalNamespace ) {
				$before = $this->history->sameContentBefore( $revision );
				$beforeId = $before ? (int)$before->getId() : 0;
				$answers = $before ? $this->answers->get( [ $beforeId ], $categories )[$beforeId] ?? [] : [];
				if ( count( $answers ) !== count( $categories ) ) {
					$names = $renderedRevision->getRevisionParserOutput( [ 'generate-html' => false ] )
						->getCategoryNames();
					$answers = RevisionAnswers::membership( array_map( 'strval', $names ), $categories );
				}
				if ( $proposalNamespace || in_array( true, $answers, true ) ) {
					$this->answers->record( $revId, $answers );
				}
			},
			__METHOD__
		);
	}
}
