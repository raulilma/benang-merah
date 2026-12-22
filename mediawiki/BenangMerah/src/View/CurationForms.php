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
 * the groups it can be merged into. Moving proposals takes two steps as well:
 * the page that lists a group's proposals, or the unique voices, has a box to
 * choose each one, and one menu of where to move them. The proposals an import
 * suggested for a group are listed on that page too, each with a box, to move
 * them in or turn them down, and so are those curators turned down, to take
 * the decline back; each entry on the list of decisions an import could not
 * carry over has one menu of the groups to give them to. Every count leaves
 * out the proposals the curator may not see.
 */
class CurationForms {

	/** First strong isolate: what follows, up to PDI, takes its own direction. */
	private const FSI = "\u{2068}";

	/** Pop directional isolate: ends what FSI began. */
	private const PDI = "\u{2069}";

	private MessageLocalizer $localizer;

	private ClustersRenderer $renderer;

	private Title $action;

	private string $token;

	private int $baseRevId;

	/** @var string[] */
	private array $labelLanguages;

	/** @var array<string,array{labels?:array,note?:string}> What a curator typed, by group id */
	private array $typed = [];

	/**
	 * @param MessageLocalizer $localizer
	 * @param ClustersRenderer $renderer For language names and labels
	 * @param Title $action Where the forms post to
	 * @param string $token CSRF token
	 * @param int $baseRevId The revision shown to the curator
	 * @param string[] $labelLanguages Languages a label field is offered in even when
	 *  the group has no label in them, such as the wiki's language, Indonesian and
	 *  English; those the schema cannot store are left out
	 */
	public function __construct(
		MessageLocalizer $localizer, ClustersRenderer $renderer, Title $action, string $token, int $baseRevId,
		array $labelLanguages = [ 'id', 'en' ]
	) {
		$this->localizer = $localizer;
		$this->renderer = $renderer;
		$this->action = $action;
		$this->token = $token;
		$this->baseRevId = $baseRevId;
		$this->labelLanguages = array_values( array_filter( $labelLanguages,
			static fn ( string $lang ): bool => (bool)preg_match( ClustersDocument::LANGUAGE_CODE, $lang ) ) );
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
			$this->labelForm( $doc, $group ) .
			$this->noteForm( $group ) .
			$this->mergeLink( $doc, $group ) .
			$this->movesLink( $group );
		$attribs = [ 'class' => 'ext-benangmerah-curate' ];
		if ( $open ) {
			$attribs['open'] = '';
		}
		return $this->suggestionsLink( $doc, $group ) . $this->declinedLink( $doc, $group ) .
			Html::rawElement( 'details', $attribs,
			Html::element( 'summary', [], $this->msg( 'benangmerah-curate-summary' )->plaintextParams( $id )->text() ) .
			Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-curate-body' ], $body )
		);
	}

	/**
	 * @param ClustersDocument $doc
	 * @param stdClass $group
	 * @return string HTML link to the proposals the last import suggested for
	 *  the group, outside the folded controls so that it shows, or nothing
	 */
	private function suggestionsLink( ClustersDocument $doc, stdClass $group ): string {
		$count = count( $this->renderer->shownCounts( $doc )->filter( $doc->getOpenSuggestions( $group ) ) );
		if ( !$count ) {
			return '';
		}
		$id = (string)$group->id;
		return Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-merge-link' ],
			Html::element( 'a', [
				'href' => $this->action->getLocalURL( [ 'bm-members' => $id ] ) . '#ext-benangmerah-suggested',
			], $this->msg( 'benangmerah-suggested-link' )->numParams( $count )->params( $id )->text() )
		);
	}

	/**
	 * @param ClustersDocument $doc
	 * @param stdClass $group
	 * @return string HTML link to the proposals curators turned down as
	 *  suggestions for the group, next to the link to its suggestions, or nothing
	 */
	private function declinedLink( ClustersDocument $doc, stdClass $group ): string {
		$count = count( $this->renderer->shownCounts( $doc )->filter( $doc->getOpenDeclined( $group ) ) );
		if ( !$count ) {
			return '';
		}
		$id = (string)$group->id;
		return Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-merge-link' ],
			Html::element( 'a', [
				'href' => $this->action->getLocalURL( [ 'bm-members' => $id ] ) . '#ext-benangmerah-declined',
			], $this->msg( 'benangmerah-declined-link' )->numParams( $count )->params( $id )->text() )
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
				'aria-label' => $this->msg( 'benangmerah-unmerge-label' )->plaintextParams( $id )->text(),
			], 'cdx-button--weight-quiet' ),
			'ext-benangmerah-form--inline'
		);
	}

	/**
	 * @param stdClass $group
	 * @return string HTML
	 */
	private function reviewForm( stdClass $group ): string {
		$id = (string)$group->id;
		$status = ClustersDocument::getStatus( $group );
		// Many groups have the same buttons, so each button is described by the
		// label of its group, and the legend names the group too.
		$describedBy = [ 'aria-describedby' => ClustersRenderer::anchor( $id ) . '-label' ];
		$buttons = '';
		if ( $status !== 'confirmed' ) {
			$buttons .= $this->button( $this->msg( 'benangmerah-confirm-button' )->text(),
				[ 'name' => 'bm-op', 'value' => 'confirm' ] + $describedBy,
				'cdx-button--action-progressive cdx-button--weight-primary' );
		}
		if ( $status !== 'rejected' ) {
			$buttons .= $this->button( $this->msg( 'benangmerah-reject-button' )->text(),
				[ 'name' => 'bm-op', 'value' => 'reject' ] + $describedBy, 'cdx-button--action-destructive' );
		}
		if ( ClustersDocument::isPriority( $group ) ) {
			$buttons .= $this->button( $this->msg( 'benangmerah-clearpriority-button' )->text(),
				[ 'name' => 'bm-op', 'value' => 'clearpriority' ] + $describedBy );
		} elseif ( $status !== 'rejected' ) {
			$buttons .= $this->button( $this->msg( 'benangmerah-setpriority-button' )->text(),
				[ 'name' => 'bm-op', 'value' => 'setpriority' ] + $describedBy );
		}
		return $this->form( 'review', $id,
			Html::rawElement( 'fieldset', [],
				Html::element( 'legend', [],
					$this->msg( 'benangmerah-review-legend' )->plaintextParams( $id )->text() ) .
				Html::element( 'p', [ 'class' => 'ext-benangmerah-help' ],
					$this->msg( 'benangmerah-review-help' )->text() ) .
				Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-buttons' ], $buttons )
			)
		);
	}

	/**
	 * @param ClustersDocument $doc
	 * @param stdClass $group
	 * @return string HTML
	 */
	private function labelForm( ClustersDocument $doc, stdClass $group ): string {
		$id = (string)$group->id;
		// Shown as the view shows them; Curation leaves direction controls out of a saved label too.
		$labels = DirectionControls::stripAll( $this->renderer->shownCounts( $doc )->labels( $group ) );
		foreach ( $this->typed[$id]['labels'] ?? [] as $lang => $text ) {
			if ( preg_match( ClustersDocument::LANGUAGE_CODE, (string)$lang ) && is_string( $text ) ) {
				$labels[(string)$lang] = $text;
			}
		}
		$languages = array_values( array_unique( array_merge( $this->labelLanguages, array_keys( $labels ) ) ) );
		$fields = '';
		foreach ( $languages as $lang ) {
			$inputId = "bm-$id-label-$lang";
			$fields .= $this->field(
				$inputId,
				$this->msg( 'benangmerah-label-field' )
					->plaintextParams( $this->renderer->languageName( $lang ) )->text(),
				Html::rawElement( 'div', [ 'class' => 'cdx-text-input' ],
					Html::input( "bm-label[$lang]", $labels[$lang] ?? '', 'text', [
						'id' => $inputId,
						'class' => 'cdx-text-input__input',
						'lang' => $lang,
						'dir' => 'auto',
						'maxlength' => Curation::MAX_LABEL_LENGTH,
					] )
				)
			);
		}
		return $this->form( 'rename', $id,
			Html::rawElement( 'fieldset', [],
				Html::element( 'legend', [],
					$this->msg( 'benangmerah-label-legend' )->plaintextParams( $id )->text() ) .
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
				$this->msg( 'benangmerah-note-field' )->plaintextParams( $id )->text(),
				Html::rawElement( 'div', [ 'class' => 'cdx-text-area' ],
					Html::textarea( 'bm-note', $this->typed[$id]['note']
						?? DirectionControls::strip( ClustersDocument::getNote( $group ) ), [
						'id' => $inputId,
						'class' => 'cdx-text-area__textarea',
						'dir' => 'auto',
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
				$this->msg( 'benangmerah-merge-link' )->plaintextParams( $id )->text() )
		);
	}

	/**
	 * @param stdClass $group
	 * @return string HTML link to the page where a curator moves the group's proposals
	 */
	private function movesLink( stdClass $group ): string {
		$id = (string)$group->id;
		return Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-merge-link' ],
			Html::element( 'a', [ 'href' => $this->action->getLocalURL( [ 'bm-members' => $id ] ) ],
				$this->msg( 'benangmerah-moves-link' )->plaintextParams( $id )->text() )
		);
	}

	/**
	 * @return string HTML link to the page where a curator moves unique voices
	 */
	public function voicesLink(): string {
		return Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-merge-link' ],
			Html::element( 'a', [
				'href' => $this->action->getLocalURL( [ 'bm-members' => ClustersDocument::UNIQUE ] ),
			], $this->msg( 'benangmerah-moves-voices-link' )->text() )
		);
	}

	/**
	 * The second step of a move: around the list of proposals, each with a box
	 * to choose it, one required menu of where to move the chosen ones, with an
	 * empty first choice, so that nothing moves until a curator picks a place,
	 * and a button that makes a new group of them instead.
	 *
	 * @param ClustersDocument $doc
	 * @param stdClass|null $group The group the proposals are in, or null for the unique voices
	 * @param string $list HTML list of the proposals, with their boxes
	 * @param string $into The place chosen before, when a move was refused
	 * @return string HTML
	 */
	public function moveForm( ClustersDocument $doc, ?stdClass $group, string $list, string $into = '' ): string {
		$from = $group ? (string)$group->id : ClustersDocument::UNIQUE;
		$places = [ '' => $this->msg( 'benangmerah-moves-choose' )->text() ];
		if ( $group ) {
			$places[ClustersDocument::UNIQUE] = $this->msg( 'benangmerah-moves-option-unique' )->text();
		}
		foreach ( $doc->getTopLevelGroups() as $target ) {
			if ( $target->id !== $from && ClustersDocument::getStatus( $target ) !== 'rejected' ) {
				$places[(string)$target->id] = $this->groupOption( $doc, $target );
			}
		}
		$options = '';
		foreach ( $places as $value => $text ) {
			$options .= Html::element( 'option', [ 'value' => (string)$value ] +
				( $value !== '' && (string)$value === $into ? [ 'selected' => '' ] : [] ), $text );
		}
		$inputId = 'bm-into';
		return $this->form( 'move', $from,
			Html::rawElement( 'fieldset', [ 'class' => 'ext-benangmerah-choose' ],
				Html::element( 'legend', [], $this->msg( 'benangmerah-moves-legend' )->text() ) . $list
			) .
			$this->field(
				$inputId,
				$this->msg( 'benangmerah-moves-field' )->text(),
				Html::rawElement( 'select', [
					'id' => $inputId,
					'name' => 'bm-into',
					'class' => 'cdx-select',
					'required' => '',
					'aria-describedby' => "$inputId-help",
				], $options ),
				$this->msg( 'benangmerah-moves-help' )->text(),
				"$inputId-help"
			) .
			Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-buttons' ],
				$this->button( $this->msg( 'benangmerah-moves-button' )->text(),
					[ 'name' => 'bm-op', 'value' => 'move' ],
					'cdx-button--action-progressive cdx-button--weight-primary' ) .
				// A new group needs no place, so the menu need not be chosen for it.
				$this->button( $this->msg( 'benangmerah-split-button' )->text(),
					[ 'name' => 'bm-op', 'value' => 'split', 'formnovalidate' => '' ] )
			)
		);
	}

	/**
	 * Around the list of proposals an import suggested for a group, each with
	 * a box to choose it: a button that moves the chosen ones into the group,
	 * unless no proposal can be moved into it, and one that turns them down.
	 *
	 * @param stdClass $group
	 * @param string $list HTML list of the proposals, with their boxes
	 * @return string HTML
	 */
	public function suggestionsForm( stdClass $group, string $list ): string {
		$buttons = '';
		if ( !in_array( ClustersDocument::getStatus( $group ), [ 'merged', 'rejected' ], true ) ) {
			$buttons .= $this->button( $this->msg( 'benangmerah-suggested-take' )->text(),
				[ 'name' => 'bm-op', 'value' => 'take' ],
				'cdx-button--action-progressive cdx-button--weight-primary' );
		}
		$buttons .= $this->button( $this->msg( 'benangmerah-suggested-decline' )->text(),
			[ 'name' => 'bm-op', 'value' => 'decline' ] );
		return $this->form( 'suggested', (string)$group->id,
			Html::rawElement( 'fieldset', [ 'class' => 'ext-benangmerah-choose' ],
				Html::element( 'legend', [], $this->msg( 'benangmerah-suggested-legend' )->text() ) . $list
			) .
			Html::element( 'p', [ 'class' => 'ext-benangmerah-help' ],
				$this->msg( 'benangmerah-suggested-help' )->text() ) .
			Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-buttons' ], $buttons )
		);
	}

	/**
	 * Around the list of proposals curators turned down as suggestions for a
	 * group, each with a box to choose it: a button that takes the decline back,
	 * so that an import may suggest them for the group again.
	 *
	 * @param stdClass $group
	 * @param string $list HTML list of the proposals, with their boxes
	 * @return string HTML
	 */
	public function declinedForm( stdClass $group, string $list ): string {
		return $this->form( 'declined', (string)$group->id,
			Html::rawElement( 'fieldset', [ 'class' => 'ext-benangmerah-choose' ],
				Html::element( 'legend', [], $this->msg( 'benangmerah-declined-legend' )->text() ) . $list
			) .
			Html::element( 'p', [ 'class' => 'ext-benangmerah-help' ],
				$this->msg( 'benangmerah-declined-help' )->text() ) .
			Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-buttons' ],
				$this->button( $this->msg( 'benangmerah-declined-undecline' )->text(),
					[ 'name' => 'bm-op', 'value' => 'undecline' ] )
			)
		);
	}

	/**
	 * Under an entry on the list of decisions an import could not carry over:
	 * one required menu of the groups to give them to, with an empty first
	 * choice, so that nothing is given until a curator picks a group, and a
	 * button that takes the entry off the list instead.
	 *
	 * @param ClustersDocument $doc
	 * @param stdClass $entry
	 * @param string $describedBy The id of the entry's name, which tells the
	 *  buttons of one entry from those of the others
	 * @param string $into The group chosen before, when the action was refused
	 * @return string HTML
	 */
	public function listForm( ClustersDocument $doc, stdClass $entry, string $describedBy, string $into = '' ): string {
		$id = (string)$entry->group;
		$options = Html::element( 'option', [ 'value' => '' ], $this->msg( 'benangmerah-merge-choose' )->text() );
		foreach ( $doc->getTopLevelGroups() as $target ) {
			$value = (string)$target->id;
			$options .= Html::element( 'option', [ 'value' => $value ] +
				( $value === $into ? [ 'selected' => '' ] : [] ), $this->groupOption( $doc, $target ) );
		}
		$inputId = "bm-give-$id";
		return $this->form( 'give', $id,
			$this->field(
				$inputId,
				$this->msg( 'benangmerah-uncarried-field' )->plaintextParams( $id )->text(),
				Html::rawElement( 'select', [
					'id' => $inputId,
					'name' => 'bm-into',
					'class' => 'cdx-select',
					'required' => '',
					'aria-describedby' => "$inputId-help",
				], $options ),
				$this->msg( 'benangmerah-uncarried-help' )->text(),
				"$inputId-help"
			) .
			Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-buttons' ],
				$this->button( $this->msg( 'benangmerah-uncarried-give' )->text(),
					[ 'name' => 'bm-op', 'value' => 'give', 'aria-describedby' => $describedBy ],
					'cdx-button--action-progressive' ) .
				// Taking the entry off the list needs no group, so the menu need not be chosen for it.
				$this->button( $this->msg( 'benangmerah-uncarried-dismiss' )->text(), [
					'name' => 'bm-op',
					'value' => 'dismiss',
					'formnovalidate' => '',
					'aria-describedby' => $describedBy,
				] )
			)
		);
	}

	/**
	 * @param ClustersDocument $doc
	 * @param stdClass $target
	 * @return string A group as a menu option names it: id, label and size, and
	 *  its borderline mark in words
	 */
	private function groupOption( ClustersDocument $doc, stdClass $target ): string {
		$label = $this->renderer->labelOrNull( $doc, $target );
		// An option holds text only, so the label is isolated from the words
		// around it with the plain text form of dir="auto": U+2068 first strong
		// isolate before it and U+2069 pop directional isolate after it.
		$message = $label === null
			? $this->msg( 'benangmerah-merge-option-unlabelled' )->plaintextParams( (string)$target->id )
			: $this->msg( 'benangmerah-merge-option' )
				->plaintextParams( (string)$target->id, self::FSI . $label . self::PDI );
		$text = $message->numParams( $this->renderer->shownCounts( $doc )->size( $target ) )->text();
		if ( ClustersDocument::getBorderline( $target ) ) {
			// A menu option holds text only, so the borderline mark is in words.
			$text = $this->msg( 'benangmerah-merge-option-borderline' )->plaintextParams( $text )->text();
		}
		return $text;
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
			return Html::noticeBox(
				$this->msg( 'benangmerah-merge-none' )->plaintextParams( $id )->escaped(), 'ext-benangmerah-none'
			);
		}
		$options = Html::element( 'option', [ 'value' => '' ], $this->msg( 'benangmerah-merge-choose' )->text() );
		foreach ( $targets as $target ) {
			$options .= Html::element( 'option', [ 'value' => (string)$target->id ],
				$this->groupOption( $doc, $target ) );
		}
		$inputId = 'bm-into';
		return $this->form( 'merge', $id,
			Html::hidden( 'bm-op', 'merge' ) .
			$this->field(
				$inputId,
				$this->msg( 'benangmerah-merge-field' )->plaintextParams( $id )->text(),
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
