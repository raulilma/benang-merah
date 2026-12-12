<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\View;

use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\Curation;
use MediaWiki\Extension\BenangMerah\Clusters\DirectionControls;
use MediaWiki\Html\Html;
use MediaWiki\Message\Message;
use MediaWiki\Title\Title;
use MessageLocalizer;
use stdClass;

/**
 * Curator controls on Special:BenangMerah. Each control is a plain HTML form
 * that posts back to the special page with an edit token, the group and the
 * revision the curator was looking at, so it works without JavaScript and a
 * change made by someone else in the meantime is reported, not overwritten.
 *
 * Merging takes two steps, so that it costs the same however many groups a
 * result has: each group has a link to a page of its own, where one menu lists
 * the groups it can be merged into.
 */
class CurationForms {

	/** Label languages always offered, so a label can be given in both. */
	private const LABEL_LANGUAGES = [ 'id', 'en' ];

	private MessageLocalizer $localizer;

	private ClustersRenderer $renderer;

	private Title $action;

	private string $token;

	private int $baseRevId;

	/** @var array<string,array{labels?:array,note?:string}> What a curator typed, by group id */
	private array $typed = [];

	/**
	 * @param MessageLocalizer $localizer
	 * @param ClustersRenderer $renderer For language names and labels
	 * @param Title $action Where the forms post to
	 * @param string $token CSRF token
	 * @param int $baseRevId The revision shown to the curator
	 */
	public function __construct(
		MessageLocalizer $localizer, ClustersRenderer $renderer, Title $action, string $token, int $baseRevId
	) {
		$this->localizer = $localizer;
		$this->renderer = $renderer;
		$this->action = $action;
		$this->token = $token;
		$this->baseRevId = $baseRevId;
	}

	/**
	 * After an action that was refused, show in the forms of one group what the
	 * curator typed instead of what the result holds, so nothing they wrote is lost.
	 *
	 * @param string $groupId
	 * @param array|null $labels Labels by language code, as the label form sent them
	 * @param string|null $note The note, as the note form sent it
	 */
	public function keepTyped( string $groupId, ?array $labels, ?string $note ): void {
		if ( $labels !== null ) {
			$this->typed[$groupId]['labels'] = $labels;
		}
		if ( $note !== null ) {
			$this->typed[$groupId]['note'] = $note;
		}
	}

	/**
	 * All controls for one group, in a disclosure widget.
	 *
	 * @param ClustersDocument $doc
	 * @param stdClass $group
	 * @param bool $open Whether to show the controls open
	 * @return string HTML
	 */
	public function forGroup( ClustersDocument $doc, stdClass $group, bool $open ): string {
		$id = (string)$group->id;
		$body = $this->reviewForm( $group ) .
			$this->labelForm( $group ) .
			$this->noteForm( $group ) .
			$this->mergeLink( $doc, $group );
		$attribs = [ 'class' => 'ext-benangmerah-curate' ];
		if ( $open ) {
			$attribs['open'] = '';
		}
		return Html::rawElement( 'details', $attribs,
			Html::element( 'summary', [], $this->msg( 'benangmerah-curate-summary', $id )->text() ) .
			Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-curate-body' ], $body )
		);
	}

	/**
	 * The control to undo a merge, shown next to a group that was merged.
	 *
	 * @param stdClass $merged
	 * @return string HTML
	 */
	public function forMergedGroup( stdClass $merged ): string {
		$id = (string)$merged->id;
		return $this->form( 'unmerge', $id,
			$this->button( $this->msg( 'benangmerah-unmerge-button' )->text(), [
				'name' => 'bm-op',
				'value' => 'unmerge',
				'aria-label' => $this->msg( 'benangmerah-unmerge-label', $id )->text(),
			], 'cdx-button--weight-quiet' ),
			'ext-benangmerah-form--inline'
		);
	}

	/**
	 * @param stdClass $group
	 * @return string HTML
	 */
	private function reviewForm( stdClass $group ): string {
		$status = ClustersDocument::getStatus( $group );
		$buttons = '';
		if ( $status !== 'confirmed' ) {
			$buttons .= $this->button( $this->msg( 'benangmerah-confirm-button' )->text(),
				[ 'name' => 'bm-op', 'value' => 'confirm' ],
				'cdx-button--action-progressive cdx-button--weight-primary' );
		}
		if ( $status !== 'rejected' ) {
			$buttons .= $this->button( $this->msg( 'benangmerah-reject-button' )->text(),
				[ 'name' => 'bm-op', 'value' => 'reject' ], 'cdx-button--action-destructive' );
		}
		if ( ClustersDocument::isPriority( $group ) ) {
			$buttons .= $this->button( $this->msg( 'benangmerah-clearpriority-button' )->text(),
				[ 'name' => 'bm-op', 'value' => 'clearpriority' ] );
		} elseif ( $status !== 'rejected' ) {
			$buttons .= $this->button( $this->msg( 'benangmerah-setpriority-button' )->text(),
				[ 'name' => 'bm-op', 'value' => 'setpriority' ] );
		}
		return $this->form( 'review', (string)$group->id,
			Html::rawElement( 'fieldset', [],
				Html::element( 'legend', [], $this->msg( 'benangmerah-review-legend' )->text() ) .
				Html::element( 'p', [ 'class' => 'ext-benangmerah-help' ],
					$this->msg( 'benangmerah-review-help' )->text() ) .
				Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-buttons' ], $buttons )
			)
		);
	}

	/**
	 * @param stdClass $group
	 * @return string HTML
	 */
	private function labelForm( stdClass $group ): string {
		$id = (string)$group->id;
		// Shown as the view shows them; Curation leaves direction controls out of a saved label too.
		$labels = DirectionControls::stripAll( ClustersDocument::getLabels( $group ) );
		foreach ( $this->typed[$id]['labels'] ?? [] as $lang => $text ) {
			if ( preg_match( '/^[a-z]{2,3}$/D', (string)$lang ) && is_string( $text ) ) {
				$labels[(string)$lang] = $text;
			}
		}
		$languages = array_values( array_unique( array_merge( self::LABEL_LANGUAGES, array_keys( $labels ) ) ) );
		$fields = '';
		foreach ( $languages as $lang ) {
			$inputId = "bm-$id-label-$lang";
			$fields .= $this->field(
				$inputId,
				$this->msg( 'benangmerah-label-field', $this->renderer->languageName( $lang ) )->text(),
				Html::rawElement( 'div', [ 'class' => 'cdx-text-input' ],
					Html::input( "bm-label[$lang]", $labels[$lang] ?? '', 'text', [
						'id' => $inputId,
						'class' => 'cdx-text-input__input',
						'lang' => $lang,
						'maxlength' => Curation::MAX_LABEL_LENGTH,
					] )
				)
			);
		}
		return $this->form( 'rename', $id,
			Html::rawElement( 'fieldset', [],
				Html::element( 'legend', [], $this->msg( 'benangmerah-label-legend' )->text() ) .
				Html::element( 'p', [ 'class' => 'ext-benangmerah-help' ],
					$this->msg( 'benangmerah-label-help' )->text() ) .
				Html::hidden( 'bm-op', 'rename' ) .
				$fields .
				$this->button( $this->msg( 'benangmerah-label-button' )->text(), [ 'type' => 'submit' ] )
			)
		);
	}

	/**
	 * @param stdClass $group
	 * @return string HTML
	 */
	private function noteForm( stdClass $group ): string {
		$id = (string)$group->id;
		$inputId = "bm-$id-note";
		return $this->form( 'note', $id,
			Html::hidden( 'bm-op', 'note' ) .
			$this->field(
				$inputId,
				$this->msg( 'benangmerah-note-field' )->text(),
				Html::rawElement( 'div', [ 'class' => 'cdx-text-area' ],
					Html::textarea( 'bm-note', $this->typed[$id]['note']
						?? DirectionControls::strip( ClustersDocument::getNote( $group ) ), [
						'id' => $inputId,
						'class' => 'cdx-text-area__textarea',
						'rows' => 3,
						'maxlength' => Curation::MAX_NOTE_LENGTH,
						'aria-describedby' => "$inputId-help",
					] )
				),
				$this->msg( 'benangmerah-note-help' )->text(),
				"$inputId-help"
			) .
			$this->button( $this->msg( 'benangmerah-note-button' )->text(), [ 'type' => 'submit' ] )
		);
	}

	/**
	 * The first step of a merge: a link to the page that holds the merge form.
	 *
	 * @param ClustersDocument $doc
	 * @param stdClass $group
	 * @return string HTML, empty when there is no group to merge into
	 */
	private function mergeLink( ClustersDocument $doc, stdClass $group ): string {
		if ( !$doc->hasMergeTarget( $group ) ) {
			return '';
		}
		$id = (string)$group->id;
		return Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-merge-link' ],
			Html::element( 'a', [ 'href' => $this->action->getLocalURL( [ 'bm-merge' => $id ] ) ],
				$this->msg( 'benangmerah-merge-link', $id )->text() )
		);
	}

	/**
	 * The second step of a merge: one required menu of the groups the given
	 * one can be merged into, with an empty first choice, so that nothing is
	 * merged until a curator picks a group, even without JavaScript.
	 *
	 * @param ClustersDocument $doc
	 * @param stdClass $group A group that is not merged into another
	 * @return string HTML
	 */
	public function mergeForm( ClustersDocument $doc, stdClass $group ): string {
		$id = (string)$group->id;
		$targets = $doc->getMergeTargets( $group );
		if ( !$targets ) {
			return Html::noticeBox( $this->msg( 'benangmerah-merge-none', $id )->escaped(), 'ext-benangmerah-none' );
		}
		$options = Html::element( 'option', [ 'value' => '' ], $this->msg( 'benangmerah-merge-choose' )->text() );
		foreach ( $targets as $target ) {
			$label = $this->renderer->labelOrNull( $target );
			$message = $label === null
				? $this->msg( 'benangmerah-merge-option-unlabelled', (string)$target->id )
				: $this->msg( 'benangmerah-merge-option', (string)$target->id )->plaintextParams( $label );
			$text = $message->numParams( $doc->getCombinedSize( $target ) )->text();
			if ( ClustersDocument::getBorderline( $target ) ) {
				// A menu option holds text only, so the borderline mark is in words.
				$text = $this->msg( 'benangmerah-merge-option-borderline' )->plaintextParams( $text )->text();
			}
			$options .= Html::element( 'option', [ 'value' => (string)$target->id ], $text );
		}
		$inputId = 'bm-into';
		return $this->form( 'merge', $id,
			Html::hidden( 'bm-op', 'merge' ) .
			$this->field(
				$inputId,
				$this->msg( 'benangmerah-merge-field', $id )->text(),
				Html::rawElement( 'select', [
					'id' => $inputId,
					'name' => 'bm-into',
					'class' => 'cdx-select',
					'required' => '',
					'aria-describedby' => "$inputId-help",
				], $options ),
				$this->msg( 'benangmerah-merge-help' )->text(),
				"$inputId-help"
			) .
			Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-buttons' ],
				$this->button( $this->msg( 'benangmerah-merge-button' )->text(), [ 'type' => 'submit' ],
					'cdx-button--action-progressive cdx-button--weight-primary' ) .
				Html::element( 'a', [
					'href' => $this->action->createFragmentTarget( ClustersRenderer::anchor( $id ) )
						->getLinkURL( [ 'bm-group' => $id ] ),
					'class' => 'ext-benangmerah-cancel',
				], $this->msg( 'cancel' )->text() )
			)
		);
	}

	/**
	 * @param string $op Used for the form's class
	 * @param string $groupId
	 * @param string $body HTML
	 * @param string $class Extra class
	 * @return string HTML
	 */
	private function form( string $op, string $groupId, string $body, string $class = '' ): string {
		return Html::rawElement( 'form', [
			'method' => 'post',
			'action' => $this->action->getLocalURL(),
			'class' => trim( "ext-benangmerah-form ext-benangmerah-form--$op $class" ),
		],
			Html::hidden( 'wpEditToken', $this->token ) .
			Html::hidden( 'bm-group', $groupId ) .
			Html::hidden( 'bm-baserevid', (string)$this->baseRevId ) .
			$body
		);
	}

	/**
	 * A Codex field: label, control and optional help text.
	 *
	 * @param string $inputId
	 * @param string $label
	 * @param string $control HTML
	 * @param string|null $help
	 * @param string|null $helpId
	 * @return string HTML
	 */
	private function field(
		string $inputId, string $label, string $control, ?string $help = null, ?string $helpId = null
	): string {
		$html = Html::rawElement( 'div', [ 'class' => 'cdx-label' ],
			Html::rawElement( 'label', [ 'class' => 'cdx-label__label', 'for' => $inputId ],
				Html::element( 'span', [ 'class' => 'cdx-label__label__text' ], $label ) )
		) . Html::rawElement( 'div', [ 'class' => 'cdx-field__control' ], $control );
		if ( $help !== null ) {
			$html .= Html::element( 'div', [ 'class' => 'cdx-field__help-text', 'id' => $helpId ], $help );
		}
		return Html::rawElement( 'div', [ 'class' => 'cdx-field' ], $html );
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
	 * @param mixed ...$params
	 * @return Message
	 */
	private function msg( string $key, ...$params ): Message {
		return $this->localizer->msg( $key, ...$params );
	}
}
