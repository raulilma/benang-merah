<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\View;

use DateTimeImmutable;
use DateTimeZone;
use Exception;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\Clusters\DirectionControls;
use MediaWiki\Extension\BenangMerah\Clusters\LiveExcerpt;
use MediaWiki\Extension\BenangMerah\Clusters\ShownCounts;
use MediaWiki\Extension\BenangMerah\ProposalSet;
use MediaWiki\Html\Html;
use MediaWiki\Language\Language;
use MediaWiki\Languages\LanguageNameUtils;
use MediaWiki\Linker\LinkRenderer;
use MediaWiki\MediaWikiServices;
use MediaWiki\Message\Message;
use MediaWiki\SpecialPage\SpecialPage;
use MediaWiki\Title\Title;
use MessageLocalizer;
use stdClass;

/**
 * HTML for grouping results: the full view on Special:BenangMerah, the short
 * view on the result page itself, and the {{#benangmerah:}} embed.
 *
 * Original words always come first, in an element marked with their language.
 * A reading aid follows, introduced by a label that says what it is, so it is
 * never mistaken for the author's words. The words come from the proposal's
 * page, through ProposalSet, never from the result.
 *
 * Every text from a proposal's page or from a result (words, the question,
 * labels, keywords, notes, flag details and page titles) is shown without
 * direction controls (see DirectionControls), so that it shows in the order
 * it is stored, and in an element of its own with dir="auto", so that a word
 * in a right to left script cannot move the interface's words around it.
 *
 * Every count, and every list a count goes with, leaves out the proposals the
 * reader may not see (see ShownCounts): a withdrawn proposal, or one whose
 * consent does not count, is counted nowhere, as it is listed nowhere. Only a
 * group's representatives still say that one of them was withdrawn, in place
 * of its words.
 */
class ClustersRenderer {

	/** A group lists at most this many of its proposals; the rest are a link away. */
	public const GROUP_MEMBERS = 50;

	/**
	 * Groups on one page of a result: on Special:BenangMerah, and in the table
	 * on the result page, which shows the first page and links to the others.
	 */
	public const GROUPS_PER_PAGE = 50;

	/** The reading box shows at most this many characters of a proposal's title. */
	public const TITLE_CHARS = 150;

	private MessageLocalizer $localizer;

	private Language $language;

	private LinkRenderer $linkRenderer;

	private LanguageNameUtils $languageNameUtils;

	private ?ProposalSet $proposals;

	private ?ShownCounts $counts;

	/** @var array<string,Title> Pages linked from the output, by prefixed DB key */
	private array $linkedTitles = [];

	/** @var string[]|null */
	private ?array $preferredLanguages = null;

	/**
	 * @param MessageLocalizer $localizer Messages in the language of the output
	 * @param Language $language Language of the output, for numbers and dates
	 * @param LinkRenderer $linkRenderer
	 * @param LanguageNameUtils $languageNameUtils
	 * @param ProposalSet|null $proposals What the reader may see of the proposals, for the
	 *  views that name and quote them. Leave it out for output that names and quotes no
	 *  proposal; without it, every proposal reads as withdrawn.
	 * @param ShownCounts|null $counts Which proposals of the result the reader may see,
	 *  for the counts and the lists; without it, every count leaves every proposal out
	 */
	public function __construct(
		MessageLocalizer $localizer,
		Language $language,
		LinkRenderer $linkRenderer,
		LanguageNameUtils $languageNameUtils,
		?ProposalSet $proposals = null,
		?ShownCounts $counts = null
	) {
		$this->localizer = $localizer;
		$this->language = $language;
		$this->linkRenderer = $linkRenderer;
		$this->languageNameUtils = $languageNameUtils;
		$this->proposals = $proposals;
		$this->counts = $counts;
	}

	/**
	 * @param ClustersDocument $doc
	 * @return ShownCounts What the views count of the result: the counts given to
	 *  this renderer, or, without them, none of its proposals
	 */
	public function shownCounts( ClustersDocument $doc ): ShownCounts {
		return $this->counts ?? new ShownCounts( $doc, [] );
	}

	/**
	 * @return Title[] Wiki pages linked from the HTML rendered so far, for link tables
	 */
	public function getLinkedTitles(): array {
		return array_values( $this->linkedTitles );
	}

	/**
	 * A notice when the result is not about real wiki content.
	 *
	 * @param ClustersDocument $doc
	 * @return string HTML, empty for real wiki content
	 */
	public function renderSourceNotice( ClustersDocument $doc ): string {
		$source = $doc->getSource();
		if ( $source !== 'synthetic' && $source !== 'nusax' ) {
			return '';
		}
		// Messages: benangmerah-source-synthetic, benangmerah-source-nusax
		return Html::noticeBox( $this->msg( "benangmerah-source-$source" )->escaped(), 'ext-benangmerah-source' );
	}

	/**
	 * The question, and where the result lives and came from.
	 *
	 * @param ClustersDocument $doc
	 * @param Title $resultPage
	 * @return string HTML
	 */
	public function renderIntro( ClustersDocument $doc, Title $resultPage ): string {
		$html = '';
		$question = DirectionControls::stripAll( $doc->getQuestion() );
		$picked = ClustersDocument::pick( $question, $this->preferredLanguages() );
		if ( $picked ) {
			$html .= Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-question' ],
				Html::element( 'span', [ 'class' => 'ext-benangmerah-term' ],
					$this->msg( 'benangmerah-question' )->text() ) . ' ' .
				Html::element( 'q', [ 'lang' => $picked[0], 'dir' => 'auto' ], $picked[1] )
			);
			$others = array_diff_key( $question, [ $picked[0] => true ] );
			$items = '';
			foreach ( $others as $lang => $text ) {
				if ( trim( $text ) === '' ) {
					continue;
				}
				$items .= Html::rawElement( 'li', [],
					Html::element( 'span', [ 'class' => 'ext-benangmerah-term' ],
						$this->msg( 'benangmerah-in-language' )
							->plaintextParams( $this->languageName( $lang ) )->text() ) . ' ' .
					Html::element( 'q', [ 'lang' => $lang, 'dir' => 'auto' ], $text )
				);
			}
			if ( $items !== '' ) {
				$html .= Html::rawElement( 'details', [ 'class' => 'ext-benangmerah-question-other' ],
					Html::element( 'summary', [], $this->msg( 'benangmerah-question-other' )->text() ) .
					Html::rawElement( 'ul', [], $items )
				);
			}
		}

		$facts = [];
		$wikithon = Title::newFromText( $doc->getWikithonId() );
		$facts[] = $this->msg( 'benangmerah-wikithon' )->rawParams(
			$wikithon ? $this->link( $wikithon ) : self::isolate( $doc->getWikithonId() )
		)->escaped();
		$facts[] = $this->msg( 'benangmerah-result-page' )->rawParams(
			$this->link( $resultPage ),
			$this->linkRenderer->makeKnownLink(
				$resultPage, $this->msg( 'benangmerah-history' )->text(), [], [ 'action' => 'history' ]
			)
		)->escaped();
		$generator = $doc->getGenerator();
		// The engine's version and model come from the result: plain text, never wikitext.
		$facts[] = $this->msg( 'benangmerah-generated' )->plaintextParams(
			$this->formatDate( $doc->getGeneratedAt() ),
			DirectionControls::strip( (string)( $generator->version ?? '' ) ),
			DirectionControls::strip( (string)( $generator->embedding ?? '' ) )
		)->escaped();
		$items = '';
		foreach ( $facts as $fact ) {
			$items .= Html::rawElement( 'li', [], $fact );
		}
		$html .= Html::rawElement( 'ul', [ 'class' => 'ext-benangmerah-facts' ], $items );
		return Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-intro' ], $html );
	}

	/**
	 * Counts and the language mix, of the proposals the reader may see.
	 *
	 * @param ClustersDocument $doc
	 * @return string HTML
	 */
	public function renderSummary( ClustersDocument $doc ): string {
		$groups = count( array_filter(
			$doc->getTopLevelGroups(),
			static fn ( stdClass $group ) => ClustersDocument::getStatus( $group ) !== 'rejected'
		) );
		$counts = $this->shownCounts( $doc );
		$shown = $counts->summary();
		$stats = [
			'benangmerah-count-total' => $shown['total'],
			'benangmerah-count-groups' => $groups,
			'benangmerah-count-grouped' => $shown['grouped'],
			'benangmerah-count-unique' => $shown['unique'],
			'benangmerah-count-flagged' => $shown['flagged'],
		];
		$items = '';
		foreach ( $stats as $key => $count ) {
			// Messages: benangmerah-count-total, benangmerah-count-groups, benangmerah-count-grouped,
			// benangmerah-count-unique, benangmerah-count-flagged
			$items .= Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-stat' ],
				Html::element( 'dt', [], $this->msg( $key )->numParams( $count )->text() ) .
				Html::element( 'dd', [], $this->language->formatNum( $count ) )
			);
		}
		$html = Html::rawElement( 'dl', [ 'class' => 'ext-benangmerah-stats' ], $items );
		$languages = $counts->languages();
		if ( $languages === null ) {
			return $html . Html::element( 'p', [ 'class' => 'ext-benangmerah-languages-unknown' ],
				$this->msg( 'benangmerah-languages-unknown' )->text() );
		}
		return $html . $this->renderLanguageTable( $languages );
	}

	/**
	 * The note, above the groups, that the proposals look no more alike than
	 * unrelated texts would be by chance, so the groups are weak hints: one
	 * sentence, and for curators the numbers behind it, in a fold. It hides,
	 * moves or changes no group.
	 *
	 * @param ClustersDocument $doc
	 * @param bool $numbers Whether to add the numbers, for curators
	 * @return string HTML, empty unless the engine found the proposals no more
	 *  alike than chance, as for a result without the field
	 */
	public function renderChance( ClustersDocument $doc, bool $numbers = false ): string {
		$note = $doc->getChanceNote();
		if ( $note === null ) {
			return '';
		}
		$html = Html::element( 'p', [], $this->msg( 'benangmerah-chance-note' )->text() );
		if ( $numbers ) {
			// Whole from 10, with one decimal below, as "about" asks.
			$expected = $note['expected'] >= 10 ? round( $note['expected'] ) : round( $note['expected'], 1 );
			$items = Html::element( 'li', [], $this->msg( 'benangmerah-chance-observed' )
					->numParams( $note['observed'], $note['pairs'] )->text() ) .
				Html::element( 'li', [], $this->msg( 'benangmerah-chance-expected' )
					->numParams( $expected )->text() ) .
				Html::element( 'li', [], $this->msg( 'benangmerah-chance-p' )
					->params( $this->percent( $note['p'] ), $this->percent( $note['alpha'] ) )->text() );
			$html .= Html::rawElement( 'details', [ 'class' => 'ext-benangmerah-chance-numbers' ],
				Html::element( 'summary', [], $this->msg( 'benangmerah-chance-numbers' )->text() ) .
				Html::rawElement( 'ul', [], $items )
			);
		}
		return Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-chance' ], $html );
	}

	/**
	 * @param float $share Between 0 and 1
	 * @return string The share as a whole percentage, in the output language
	 */
	private function percent( float $share ): string {
		return $this->msg( 'percent', $this->language->formatNum( (int)round( 100 * $share ) ) )->text();
	}

	/**
	 * @param array<string,int> $counts Responses per original language
	 * @return string HTML
	 */
	private function renderLanguageTable( array $counts ): string {
		$total = array_sum( $counts );
		if ( $total === 0 ) {
			return '';
		}
		$rows = '';
		foreach ( $counts as $lang => $count ) {
			$percent = (int)round( 100 * $count / $total );
			$rows .= Html::rawElement( 'tr', [],
				Html::element( 'th', [ 'scope' => 'row' ], $this->language->ucfirst( $this->languageName( $lang ) ) ) .
				Html::element( 'td', [ 'class' => 'ext-benangmerah-num' ], $this->language->formatNum( $count ) ) .
				Html::rawElement( 'td', [ 'class' => 'ext-benangmerah-share' ],
					Html::element( 'span', [
						'class' => 'ext-benangmerah-bar',
						'style' => "width: {$percent}%;",
						'aria-hidden' => 'true',
					] ) .
					Html::element( 'span', [ 'class' => 'ext-benangmerah-percent' ],
						$this->msg( 'percent' )->plaintextParams( $this->language->formatNum( $percent ) )->text() )
				)
			);
		}
		return Html::rawElement( 'table', [ 'class' => 'wikitable ext-benangmerah-languages' ],
			Html::element( 'caption', [], $this->msg( 'benangmerah-languages-caption' )->text() ) .
			Html::rawElement( 'thead', [], Html::rawElement( 'tr', [],
				Html::element( 'th', [ 'scope' => 'col' ], $this->msg( 'benangmerah-languages-language' )->text() ) .
				Html::element( 'th', [ 'scope' => 'col' ], $this->msg( 'benangmerah-languages-responses' )->text() ) .
				Html::element( 'th', [ 'scope' => 'col' ], $this->msg( 'benangmerah-languages-share' )->text() )
			) ) .
			Html::rawElement( 'tbody', [], $rows )
		);
	}

	/**
	 * One group with its representatives and members, and curator controls when given.
	 *
	 * @param ClustersDocument $doc
	 * @param stdClass $group A group that is not merged into another
	 * @param CurationForms|null $forms Curator controls, or null for readers
	 * @param bool $open Whether the curator controls start open
	 * @param string $notice HTML of a notice about this group, such as what a curator
	 *  action saved, shown under its heading, where the page opens after the action
	 * @return string HTML
	 */
	public function renderGroup(
		ClustersDocument $doc, stdClass $group, ?CurationForms $forms = null, bool $open = false,
		string $notice = ''
	): string {
		$id = (string)$group->id;
		$status = ClustersDocument::getStatus( $group );
		$anchor = self::anchor( $id );

		$head = $this->renderLabel( $doc, $group, 'h3', [ 'id' => "$anchor-label" ] ) .
			Html::rawElement( 'ul', [ 'class' => 'ext-benangmerah-chips' ], $this->statusChips( $group ) );

		$counts = $this->shownCounts( $doc );
		$facts = [
			$this->msg( 'benangmerah-group-size' )->numParams( $counts->size( $group ) )->escaped(),
			$this->msg( 'benangmerah-group-id' )->plaintextParams( $id )->escaped(),
		];
		// Who gave the label, only when there is one: a group without one shows by its id.
		$labelSource = $counts->labelSource( $group );
		if ( $labelSource !== null ) {
			// Messages: benangmerah-label-auto, benangmerah-label-curator
			$facts[] = $this->msg( "benangmerah-label-$labelSource" )->escaped();
		}
		if ( isset( $group->cohesion ) && is_numeric( $group->cohesion ) ) {
			$facts[] = $this->msg( 'benangmerah-group-cohesion' )
				->plaintextParams( $this->language->formatNum( round( (float)$group->cohesion, 2 ) ) )->escaped();
		}
		$body = $this->factList( $facts );
		$body .= $this->languageChips( $counts->groupLanguages( $group ) ?? [] );
		$body .= $this->renderBorderline( $group );

		$keywords = [];
		foreach ( $counts->keywords( $group ) as [ $keyword, $lang ] ) {
			// Each keyword in the language the result gives it, so a screen reader reads it in that language.
			$keywords[] = self::isolate( $keyword, $lang );
		}
		if ( $keywords ) {
			$body .= Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-keywords' ],
				Html::element( 'span', [ 'class' => 'ext-benangmerah-term' ],
					$this->msg( 'benangmerah-keywords' )->text() ) . ' ' .
				$this->language->commaList( $keywords )
			);
		}
		$body .= $this->renderNote( $group );

		$body .= Html::element( 'h4', [], $this->msg( 'benangmerah-representatives' )->text() );
		$body .= $this->renderExcerpts( $doc->getCombinedRepresentatives( $group ), $doc->getScreened() );

		$merged = $doc->getMergedInto( $id );
		if ( $merged ) {
			$items = '';
			foreach ( $merged as $child ) {
				$size = $counts->ownSize( $child );
				$text = $this->labelOrNull( $doc, $child ) === null
					? $this->msg( 'benangmerah-merged-item-unlabelled' )->plaintextParams( (string)$child->id )
						->numParams( $size )->escaped()
					: $this->msg( 'benangmerah-merged-item' )->rawParams(
						htmlspecialchars( (string)$child->id ),
						$this->renderLabel( $doc, $child, 'span' )
					)->numParams( $size )->escaped();
				$items .= Html::rawElement( 'li', [],
					$text . $this->borderlineMark( $child ) . ( $forms ? ' ' . $forms->forMergedGroup( $child ) : '' )
				);
			}
			$body .= Html::element( 'h4', [], $this->msg( 'benangmerah-merged-heading' )->text() ) .
				Html::rawElement( 'ul', [ 'class' => 'ext-benangmerah-merged' ], $items );
		}

		$body .= $this->renderMembers( $doc, $group );
		if ( $forms ) {
			$body .= $forms->forGroup( $doc, $group, $open );
		}

		return Html::rawElement( 'section', [
			'class' => "ext-benangmerah-group ext-benangmerah-group--$status",
			'id' => $anchor,
			'aria-labelledby' => "$anchor-label",
		], Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-group-head' ], $head ) . $notice . $body );
	}

	/**
	 * One line above the groups on what the cohesion on their cards measures,
	 * so that nobody reads it as a score or a percentage. When the result gives
	 * its grouping threshold, the line adds that the threshold is for the
	 * similarity between proposals, not for cohesion, which is measured to
	 * the centre of the group.
	 *
	 * @param ClustersDocument $doc
	 * @param stdClass[] $groups The groups whose cards the page shows
	 * @return string HTML, empty when none of those cards gives a cohesion
	 */
	public function renderCohesionHelp( ClustersDocument $doc, array $groups ): string {
		$withCohesion = array_filter( $groups, static function ( stdClass $group ): bool {
			return isset( $group->cohesion ) && is_numeric( $group->cohesion );
		} );
		if ( !$withCohesion ) {
			return '';
		}
		$text = $this->msg( 'benangmerah-cohesion-help' )->text();
		$threshold = $doc->getThreshold();
		if ( $threshold !== null ) {
			$text .= ' ' . $this->msg( 'benangmerah-cohesion-threshold' )
				->numParams( round( $threshold, 2 ) )->text();
		}
		return Html::element( 'p', [ 'class' => 'ext-benangmerah-help' ], $text );
	}

	/**
	 * @param ClustersDocument $doc
	 * @param Slice|null $slice The unique voices to show, or null for all of them
	 * @return string HTML for the unique voices
	 */
	public function renderUnique( ClustersDocument $doc, ?Slice $slice = null ): string {
		$unique = $this->shownCounts( $doc )->unique();
		if ( !$unique ) {
			return Html::element( 'p', [ 'class' => 'ext-benangmerah-none' ],
				$this->msg( 'benangmerah-unique-none' )->text() );
		}
		if ( $slice ) {
			return $this->renderExcerpts( $slice->items( $unique ), $doc->getScreened(), $slice->first() );
		}
		return $this->renderExcerpts( $unique, $doc->getScreened() );
	}

	/**
	 * Proposals of a group as a numbered list of links, for the page that lists
	 * them all. For a curator, each proposal that is not withdrawn has a box to
	 * choose it, named by its link, a line on how close it is, the proposals in
	 * other languages that the engine found closest to it, and a mark when it is
	 * new since the last import.
	 *
	 * @param string[] $responseIds
	 * @param int $start Position of the first, counted from 1
	 * @param array<string,string> $notes A line of HTML under some of them, by response id
	 * @param array<string,true>|null $chosen The proposals whose box is checked, or
	 *  null for a list without boxes
	 * @param array<string,true> $new The proposals to mark as new since the last import
	 * @param string $boxPrefix The start of each box's id, which a second list of
	 *  boxes on the same page needs to be another
	 * @param array<string,string> $close HTML of the close proposals in other languages
	 *  under some of them, by response id (see renderClose())
	 * @return string HTML
	 */
	public function renderMemberList(
		array $responseIds, int $start = 1, array $notes = [], ?array $chosen = null, array $new = [],
		string $boxPrefix = 'bm-proposal-', array $close = []
	): string {
		$items = '';
		$position = $start;
		foreach ( $responseIds as $responseId ) {
			$item = $this->responseLink( $responseId );
			$boxId = $boxPrefix . $position++;
			if ( $chosen !== null && $this->proposals && $this->proposals->getPage( $responseId ) ) {
				$item = Html::element( 'input', [
					'type' => 'checkbox',
					'name' => 'bm-proposals[]',
					'value' => $responseId,
					'id' => $boxId,
					'class' => 'ext-benangmerah-choose-box',
					'aria-labelledby' => "$boxId-name",
				] + ( isset( $chosen[$responseId] ) ? [ 'checked' => '' ] : [] ) ) .
					Html::rawElement( 'span', [ 'id' => "$boxId-name" ], $item );
			}
			if ( isset( $new[$responseId] ) ) {
				$item .= ' ' . Html::element( 'strong', [ 'class' => 'ext-benangmerah-new' ],
					$this->msg( 'benangmerah-new' )->text() );
			}
			if ( isset( $notes[$responseId] ) ) {
				$item .= Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-member-note' ], $notes[$responseId] );
			}
			$item .= $close[$responseId] ?? '';
			$items .= Html::rawElement( 'li', [], $item );
		}
		return Html::rawElement( 'ol', [ 'class' => 'ext-benangmerah-member-list' ] +
			( $start > 1 ? [ 'start' => (string)$start ] : [] ), $items );
	}

	/**
	 * For a curator, under a proposal on the page that lists a group's proposals
	 * or the unique voices: the proposals in other languages that the engine
	 * found closest to it (its neighbours in the result, since schema 1.1),
	 * closest first, that the curator may see now, each linked, with the
	 * language it was written in and where it is now. It decides like the
	 * reading box: the pointers leave out a proposal that the result flags for
	 * words a person should read first (see ClustersDocument::getReadingList),
	 * and this leaves out one that the views do not show. It shows no words of
	 * the engine and no scores.
	 *
	 * @param ClustersDocument $doc
	 * @param stdClass[] $pointers From ClustersDocument::getReadingList
	 * @param array<string,true> $here The proposals of the group the page lists, with
	 *  those of the groups merged into it, by response id; none for the unique voices
	 * @return string HTML, empty when the curator may see none of them
	 */
	public function renderClose( ClustersDocument $doc, array $pointers, array $here ): string {
		$items = [];
		foreach ( $pointers as $pointer ) {
			$id = (string)$pointer->response_id;
			$page = $this->proposals ? $this->proposals->getPage( $id ) : null;
			if ( !$page ) {
				continue;
			}
			$place = $doc->getShownPlace( $id );
			// Messages: benangmerah-close-unique, benangmerah-close-here,
			// benangmerah-close-group, benangmerah-close-item
			$key = match ( true ) {
				$place === ClustersDocument::UNIQUE => 'benangmerah-close-unique',
				isset( $here[$id] ) => 'benangmerah-close-here',
				$place === null => 'benangmerah-close-item',
				default => 'benangmerah-close-group',
			};
			$message = $this->msg( $key )->rawParams( $this->link( $page ) )
				->plaintextParams( $this->languageName( (string)$pointer->lang ) );
			if ( $key === 'benangmerah-close-group' ) {
				$message->rawParams( $this->linkRenderer->makeKnownLink(
					SpecialPage::getTitleFor( 'BenangMerah', $doc->getWikithonId() ),
					$place,
					[],
					[ 'bm-members' => $place ]
				) );
			}
			$items[] = $message->escaped();
		}
		if ( !$items ) {
			return '';
		}
		return Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-member-note ext-benangmerah-member-close' ],
			$this->msg( 'benangmerah-close' )->rawParams( $this->language->commaList( $items ) )->escaped()
		);
	}

	/**
	 * @param ClustersDocument $doc
	 * @return string The message for a result without groups: one that holds no
	 *  proposals at all says so, rather than that no groups were formed
	 */
	public static function noGroupsKey( ClustersDocument $doc ): string {
		return $doc->getCount( 'responses_total' ) === 0 ? 'benangmerah-groups-noresponses' : 'benangmerah-groups-none';
	}

	/**
	 * Where a long list stands: which items this page shows, and links to the
	 * pages before and after it. The links name what they lead to, so they make
	 * sense on their own, without a script.
	 *
	 * @param Slice $slice
	 * @param string $kind What the list holds: groups, unique, flags, members, results or waiting
	 * @param Title $page Where the links go
	 * @param array<string,string|int> $query Query of the links, besides the offset
	 * @param string $param The query parameter that holds the offset
	 * @param string $fragment Where on that page the links go, if anywhere
	 * @return string HTML, empty when the list fits on one page
	 */
	public function pager(
		Slice $slice, string $kind, Title $page, array $query, string $param, string $fragment = ''
	): string {
		if ( !$slice->isPaged() ) {
			return '';
		}
		$target = $fragment === '' ? $page : $page->createFragmentTarget( $fragment );
		$links = '';
		foreach ( [
			'previous' => [ $slice->previousOffset(), $slice->previousCount() ],
			'next' => [ $slice->nextOffset(), $slice->nextCount() ],
		] as $direction => [ $offset, $count ] ) {
			if ( $offset === null ) {
				continue;
			}
			// Messages: benangmerah-pager-groups-previous, benangmerah-pager-groups-next,
			// benangmerah-pager-unique-previous, benangmerah-pager-unique-next,
			// benangmerah-pager-flags-previous, benangmerah-pager-flags-next,
			// benangmerah-pager-members-previous, benangmerah-pager-members-next,
			// benangmerah-pager-results-previous, benangmerah-pager-results-next,
			// benangmerah-pager-waiting-previous, benangmerah-pager-waiting-next
			$links .= Html::rawElement( 'li', [], $this->linkRenderer->makeKnownLink(
				$target,
				$this->msg( "benangmerah-pager-$kind-$direction" )->numParams( $count )->text(),
				[ 'rel' => $direction === 'previous' ? 'prev' : 'next' ],
				( $offset > 0 ? [ $param => $offset ] : [] ) + $query
			) );
		}
		return Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-pager' ],
			$this->sliceCount( $slice, $kind ) .
			Html::rawElement( 'ul', [ 'class' => 'ext-benangmerah-pager-links' ], $links )
		);
	}

	/**
	 * @param Slice $slice
	 * @param string $kind What the list holds: groups, unique, flags, members, results or waiting
	 * @return string HTML that says which items are shown, of how many
	 */
	private function sliceCount( Slice $slice, string $kind ): string {
		// Messages: benangmerah-pager-groups, benangmerah-pager-unique, benangmerah-pager-flags,
		// benangmerah-pager-members, benangmerah-pager-results, benangmerah-pager-waiting
		return Html::element( 'p', [ 'class' => 'ext-benangmerah-pager-count' ],
			$this->msg( "benangmerah-pager-$kind" )
				->numParams( $slice->first(), $slice->last(), $slice->total )->text()
		);
	}

	/**
	 * The flagged proposals, for users with the benangmerah-consent right: each
	 * with its reasons in the reader's language, the proposal it repeats, and the
	 * engine's own note. A wiki's copy of a result gives read_first in place of
	 * the screening reasons, so those, and the note that says what was found,
	 * come from what the wiki keeps for them apart from the result (see
	 * ScreeningReasons).
	 *
	 * @param ClustersDocument $doc
	 * @param Slice|null $slice The page of flags to show; all of them when null
	 * @param array<string,stdClass> $kept The screening reasons kept apart from the result, by
	 *  response id, as ScreeningReasons::get() gives them
	 * @return string HTML table of flagged responses
	 */
	public function renderFlags( ClustersDocument $doc, ?Slice $slice = null, array $kept = [] ): string {
		$flags = $this->shownCounts( $doc )->flags();
		if ( !$flags ) {
			return Html::element( 'p', [ 'class' => 'ext-benangmerah-none' ],
				$this->msg( 'benangmerah-flags-none' )->text() );
		}
		$rows = '';
		foreach ( $slice ? $slice->items( $flags ) : $flags as $flag ) {
			$responseId = (string)$flag->response_id;
			$given = is_array( $flag->reasons ?? null ) ? $flag->reasons : [];
			$note = $flag->detail ?? null;
			$missing = false;
			if ( in_array( ClustersDocument::READ_FIRST, $given, true ) ) {
				$missing = !isset( $kept[$responseId] );
				if ( !$missing ) {
					$given = $kept[$responseId]->reasons;
					$note = $kept[$responseId]->detail ?? null;
				}
			}
			$reasons = [];
			foreach ( $given as $reason ) {
				// Messages: benangmerah-flag-empty, benangmerah-flag-too_short, benangmerah-flag-placeholder,
				// benangmerah-flag-duplicate, benangmerah-flag-field_mismatch, benangmerah-flag-personal_data,
				// benangmerah-flag-link, benangmerah-flag-needs_care, benangmerah-flag-unscreened_script,
				// benangmerah-flag-too_long, benangmerah-flag-unreadable_script,
				// benangmerah-flag-read_first
				$reasons[] = Html::element( 'li', [], $this->msg( "benangmerah-flag-$reason" )->text() );
			}
			$details = '';
			if ( isset( $flag->duplicate_of ) && is_string( $flag->duplicate_of ) ) {
				$details .= Html::rawElement( 'p', [],
					$this->msg( 'benangmerah-flag-duplicate-of' )
						->rawParams( $this->responseLink( $flag->duplicate_of ) )->escaped()
				);
			}
			if ( is_string( $note ) && trim( $note ) !== '' ) {
				// The reasons are translated; the engine writes its own note in English only,
				// so it comes second, labelled, and marked as English.
				$details .= Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-engine-note' ],
					Html::element( 'span', [ 'class' => 'ext-benangmerah-term' ],
						$this->msg( 'benangmerah-flag-engine-note' )->text() ) . ' ' .
					self::isolate( $note, 'en' )
				);
			}
			if ( $missing ) {
				$details .= Html::element( 'p', [ 'class' => 'ext-benangmerah-reasons-missing' ],
					$this->msg( 'benangmerah-flag-reasons-missing' )->text() );
			}
			$rows .= Html::rawElement( 'tr', [],
				Html::rawElement( 'td', [], $this->responseLink( $responseId ) ) .
				Html::rawElement( 'td', [], Html::rawElement( 'ul', [ 'class' => 'ext-benangmerah-reasons' ],
					implode( '', $reasons ) ) ) .
				Html::rawElement( 'td', [ 'class' => 'ext-benangmerah-flag-details' ], $details )
			);
		}
		return Html::rawElement( 'table', [ 'class' => 'wikitable ext-benangmerah-flags' ],
			Html::element( 'caption', [], $this->msg( 'benangmerah-flags-caption' )->text() ) .
			Html::rawElement( 'thead', [], Html::rawElement( 'tr', [],
				Html::element( 'th', [ 'scope' => 'col' ], $this->msg( 'benangmerah-flags-response' )->text() ) .
				Html::element( 'th', [ 'scope' => 'col' ], $this->msg( 'benangmerah-flags-reasons' )->text() ) .
				Html::element( 'th', [ 'scope' => 'col' ], $this->msg( 'benangmerah-flags-details' )->text() )
			) ) .
			Html::rawElement( 'tbody', [], $rows )
		);
	}

	/**
	 * Above the flagged proposals: one line that says that the
	 * engine's duplicate check stopped at its limit on work, so some proposals
	 * nearly the same as an earlier one may not be flagged. It gives no count,
	 * since the engine's count would include proposals withdrawn since.
	 *
	 * @param ClustersDocument $doc
	 * @return string HTML, empty when the check compared every proposal
	 */
	public function renderUnchecked( ClustersDocument $doc ): string {
		if ( $doc->getCount( 'responses_unchecked_for_duplicates' ) < 1 ) {
			return '';
		}
		return Html::element( 'p', [ 'class' => 'ext-benangmerah-unchecked' ],
			$this->msg( 'benangmerah-flags-unchecked' )->text() );
	}

	/**
	 * What readers without the benangmerah-consent right, curators who only
	 * group included, see in place of the flagged proposals:
	 * one line that says that some proposals are not quoted and can be read on
	 * their pages, when the engine held any back that the reader may see. It
	 * names none of them.
	 *
	 * @param ClustersDocument $doc
	 * @return string HTML, empty when the engine held no such proposal back
	 */
	public function renderNotQuoted( ClustersDocument $doc ): string {
		if ( !$this->shownCounts( $doc )->anyHeld() ) {
			return '';
		}
		return Html::element( 'p', [ 'class' => 'ext-benangmerah-notquoted' ],
			$this->msg( 'benangmerah-notquoted' )->text() );
	}

	/**
	 * The short view on the result page. It shows no excerpts and names no
	 * proposal. Its counts are those of the proposals the reader may see, so
	 * the page is made again at each view (see ClustersContentHandler). Its
	 * table lists the first page of groups and links to the next one on
	 * Special:BenangMerah, which shows the groups a page at a time.
	 *
	 * @param ClustersDocument $doc
	 * @param Title $resultPage
	 * @return string HTML
	 */
	public function renderPageView( ClustersDocument $doc, Title $resultPage ): string {
		$special = SpecialPage::getTitleFor( 'BenangMerah', $doc->getWikithonId() );
		$html = $this->renderSourceNotice( $doc );
		$html .= Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-pageview-intro' ],
			$this->msg( 'benangmerah-pageview-intro' )->rawParams(
				$this->linkRenderer->makeKnownLink( $special, $this->msg( 'benangmerah-pageview-review' )->text() )
			)->escaped()
		);
		$html .= $this->renderIntro( $doc, $resultPage );
		$html .= $this->heading( 'h2', 'benangmerah-heading-summary' ) . $this->renderSummary( $doc );
		$html .= $this->heading( 'h2', 'benangmerah-heading-groups' ) . $this->renderChance( $doc );
		$groups = $doc->getTopLevelGroups();
		$slice = new Slice( count( $groups ), 0, self::GROUPS_PER_PAGE );
		$counts = $this->shownCounts( $doc );
		$rows = '';
		$borderline = false;
		foreach ( $slice->items( $groups ) as $group ) {
			$borderline = $borderline || ClustersDocument::getBorderline( $group );
			$rows .= Html::rawElement( 'tr', [],
				Html::element( 'td', [], (string)$group->id ) .
				Html::rawElement( 'td', [], $this->renderLabel( $doc, $group, 'span' ) ) .
				Html::element( 'td', [ 'class' => 'ext-benangmerah-num' ],
					$this->language->formatNum( $counts->size( $group ) ) ) .
				Html::rawElement( 'td', [], Html::rawElement( 'ul', [ 'class' => 'ext-benangmerah-chips' ],
					$this->statusChips( $group ) ) )
			);
		}
		if ( $rows === '' ) {
			return $html . Html::element( 'p', [ 'class' => 'ext-benangmerah-none' ],
				$this->msg( self::noGroupsKey( $doc ) )->text() );
		}
		$pager = $this->pager( $slice, 'groups', $special, [], 'bm-groups', 'ext-benangmerah-groups' );
		return $html . $pager . self::scrollBox(
			Html::rawElement( 'table', [ 'class' => 'wikitable ext-benangmerah-grouptable' ],
				Html::rawElement( 'thead', [], Html::rawElement( 'tr', [],
					Html::element( 'th', [ 'scope' => 'col' ], $this->msg( 'benangmerah-table-group' )->text() ) .
					Html::element( 'th', [ 'scope' => 'col' ], $this->msg( 'benangmerah-table-label' )->text() ) .
					Html::element( 'th', [ 'scope' => 'col' ], $this->msg( 'benangmerah-table-responses' )->text() ) .
					Html::element( 'th', [ 'scope' => 'col' ], $this->msg( 'benangmerah-table-status' )->text() )
				) ) .
				Html::rawElement( 'tbody', [], $rows )
			),
			[ 'aria-label' => $this->msg( 'benangmerah-heading-groups' )->text() ]
		) . ( $borderline ? Html::element( 'p', [ 'class' => 'ext-benangmerah-borderline-legend' ],
			$this->msg( 'benangmerah-borderline-legend' )
				->plaintextParams( $this->msg( 'benangmerah-status-borderline' )->text() )->text()
		) : '' ) . $pager;
	}

	/**
	 * The reading box on a proposal's page: the close proposals in other
	 * languages that the reader may see now, each linked, with its title as its
	 * page holds it now (or the page's name where this wiki cannot read titles)
	 * and the language it was written in, then a plain note on what "close"
	 * means. It shows no words of the engine and no scores.
	 *
	 * @param stdClass[] $pointers From ClustersDocument::getReadingList
	 * @return string HTML, empty when the reader may see none of them
	 */
	public function renderReadingBox( array $pointers ): string {
		$items = '';
		foreach ( $pointers as $pointer ) {
			$id = (string)$pointer->response_id;
			$page = $this->proposals ? $this->proposals->getPage( $id ) : null;
			if ( !$page ) {
				continue;
			}
			$lang = (string)$pointer->lang;
			$title = ClustersDocument::pick(
				DirectionControls::stripAll( $this->proposals->getTitles( $id ) ), [ $lang ]
			);
			$link = $title === null
				? self::pageLink( $this->linkRenderer, $page )
				: $this->linkRenderer->makeLink( $page, LiveExcerpt::cap( trim( $title[1] ), self::TITLE_CHARS )[0],
					[ 'lang' => $title[0], 'dir' => 'auto' ] );
			$items .= Html::rawElement( 'li', [],
				$this->msg( 'benangmerah-reading-item' )->rawParams( $link )
					->plaintextParams( $this->languageName( $lang ) )->escaped()
			);
		}
		if ( $items === '' ) {
			return '';
		}
		return Html::rawElement( 'aside', [
			'class' => 'ext-benangmerah ext-benangmerah-reading',
			'aria-labelledby' => 'ext-benangmerah-reading-heading',
		],
			Html::element( 'h2', [ 'id' => 'ext-benangmerah-reading-heading' ],
				$this->msg( 'benangmerah-reading-heading' )->text() ) .
			Html::rawElement( 'ul', [ 'class' => 'ext-benangmerah-reading-list' ], $items ) .
			Html::element( 'p', [ 'class' => 'ext-benangmerah-reading-note' ],
				$this->msg( 'benangmerah-reading-note' )->text() )
		);
	}

	/**
	 * Priority groups, for {{#benangmerah:}} on an issue page. Labels, sizes,
	 * languages and notes only: no excerpts. The sizes and languages are those
	 * of the proposals a reader may see.
	 *
	 * @param ClustersDocument $doc
	 * @return string HTML
	 */
	public function renderEmbed( ClustersDocument $doc ): string {
		$special = SpecialPage::getTitleFor( 'BenangMerah', $doc->getWikithonId() );
		$question = $this->pickText( $doc->getQuestion() );
		$wikithon = Title::newFromText( $doc->getWikithonId() );
		$questionHtml = $question
			? Html::element( 'q', [ 'lang' => $question[0], 'dir' => 'auto' ], $question[1] )
			: self::isolate( $doc->getWikithonId() );
		if ( $wikithon ) {
			$questionHtml = $this->link( $wikithon ) . $this->msg( 'colon-separator' )->escaped() . $questionHtml;
		}
		$html = Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-embed-intro' ],
			$this->msg( 'benangmerah-embed-intro' )->rawParams( $questionHtml )->escaped() );
		if ( $doc->getSource() === 'synthetic' || $doc->getSource() === 'nusax' ) {
			$html .= Html::element( 'p', [ 'class' => 'ext-benangmerah-embed-source' ],
				$this->msg( 'benangmerah-source-' . $doc->getSource() )->text() );
		}
		$html .= $this->renderChance( $doc );
		$counts = $this->shownCounts( $doc );
		$items = '';
		foreach ( $doc->getPriorityGroups() as $group ) {
			$languages = [];
			foreach ( $counts->groupLanguages( $group ) ?? [] as $lang => $count ) {
				$languages[] = $this->msg( 'benangmerah-language-count' )
					->plaintextParams( $this->language->ucfirst( $this->languageName( $lang ) ) )
					->numParams( $count )->escaped();
			}
			$size = $counts->size( $group );
			$item = $this->renderLabel( $doc, $group, 'span', [ 'class' => 'ext-benangmerah-embed-label' ] ) . ' ' .
				Html::rawElement( 'span', [ 'class' => 'ext-benangmerah-embed-facts' ], $languages
					? $this->msg( 'benangmerah-embed-facts' )
						->numParams( $size )->rawParams( $this->language->commaList( $languages ) )->escaped()
					: $this->msg( 'benangmerah-group-size' )->numParams( $size )->escaped()
				);
			if ( ClustersDocument::getBorderline( $group ) ) {
				$item .= Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-borderline' ],
					Html::element( 'span', [ 'class' => 'ext-benangmerah-term' ],
						$this->msg( 'benangmerah-borderline' )->text() ) . ' ' .
					$this->msg( 'benangmerah-embed-borderline' )->escaped()
				);
			}
			$item .= $this->renderNote( $group );
			$items .= Html::rawElement( 'li', [], $item );
		}
		$html .= $items === ''
			? Html::element( 'p', [ 'class' => 'ext-benangmerah-none' ],
				$this->msg( 'benangmerah-embed-none' )->text() )
			: Html::rawElement( 'ul', [ 'class' => 'ext-benangmerah-embed-list' ], $items );
		$html .= Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-embed-more' ],
			$this->linkRenderer->makeKnownLink( $special, $this->msg( 'benangmerah-embed-more' )->text() ) );
		return Html::rawElement( 'div', [ 'class' => 'ext-benangmerah ext-benangmerah-embed' ], $html );
	}

	/**
	 * @param string $code Language code
	 * @return string The language's name in the output language, or the code when unknown.
	 *  A code with a script, such as ban-bali, is named by its language with the code
	 *  after it, "Balinese (ban-bali)", so the name says which script is meant.
	 */
	public function languageName( string $code ): string {
		if ( !preg_match( ClustersDocument::LANGUAGE_CODE, $code ) ) {
			return $code;
		}
		$language = explode( '-', $code, 2 )[0];
		// Messages: benangmerah-lang-id, benangmerah-lang-en, benangmerah-lang-jv and so on
		$message = $this->msg( "benangmerah-lang-$language" );
		$name = $message->exists()
			? $message->text()
			: $this->languageNameUtils->getLanguageName( $language, $this->language->getCode() );
		if ( $name === '' ) {
			return $code;
		}
		if ( $language === $code ) {
			return $name;
		}
		return $this->msg( 'benangmerah-lang-script' )->plaintextParams( $name, $code )->text();
	}

	/**
	 * @param stdClass $group
	 * @return string HTML list items with the group's status chips
	 */
	public function statusChips( stdClass $group ): string {
		$status = ClustersDocument::getStatus( $group );
		// Messages: benangmerah-status-auto, benangmerah-status-confirmed, benangmerah-status-merged,
		// benangmerah-status-rejected
		$chips = $this->chip( $this->msg( "benangmerah-status-$status" )->text(), "ext-benangmerah-chip--$status" );
		if ( ClustersDocument::isPriority( $group ) ) {
			$chips .= $this->chip(
				$this->msg( 'benangmerah-status-priority' )->text(), 'ext-benangmerah-chip--priority'
			);
		}
		if ( ClustersDocument::getBorderline( $group ) ) {
			$chips .= $this->chip(
				$this->msg( 'benangmerah-status-borderline' )->text(), 'ext-benangmerah-chip--borderline'
			);
		}
		return $chips;
	}

	/**
	 * What the borderline mark means for this group and what to check. The
	 * mark is a hint for curators: it hides, moves or changes no group, and
	 * says nothing about the proposals or the people who wrote them.
	 *
	 * @param stdClass $group
	 * @return string HTML, empty when the engine did not mark the group, as in schema 1.0
	 */
	public function renderBorderline( stdClass $group ): string {
		$kinds = ClustersDocument::getBorderline( $group );
		if ( !$kinds ) {
			return '';
		}
		$kind = count( $kinds ) > 1 ? 'both' : $kinds[0];
		return Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-borderline' ],
			Html::rawElement( 'p', [],
				Html::element( 'span', [ 'class' => 'ext-benangmerah-term' ],
					$this->msg( 'benangmerah-borderline' )->text() ) . ' ' .
				// Messages: benangmerah-borderline-split, benangmerah-borderline-join,
				// benangmerah-borderline-both
				$this->msg( "benangmerah-borderline-$kind" )->escaped()
			) .
			Html::element( 'p', [ 'class' => 'ext-benangmerah-borderline-hint' ],
				$this->msg( 'benangmerah-borderline-hint' )->text() )
		);
	}

	/**
	 * @param stdClass $group
	 * @return string HTML: a space and the borderline chip, inside a line of
	 *  text, or an empty string when the group is not marked
	 */
	private function borderlineMark( stdClass $group ): string {
		if ( !ClustersDocument::getBorderline( $group ) ) {
			return '';
		}
		return ' ' . Html::rawElement( 'span', [
			'class' => 'cdx-info-chip ext-benangmerah-chip ext-benangmerah-chip--borderline',
		], Html::element( 'span', [ 'class' => 'cdx-info-chip--text' ],
			$this->msg( 'benangmerah-status-borderline' )->text() ) );
	}

	/**
	 * The group's label in the best available language, as an element with that
	 * language, or the group's id when the views show no label for it (see
	 * ShownCounts::labels()).
	 *
	 * @param ClustersDocument $doc
	 * @param stdClass $group
	 * @param string $element
	 * @param array $attribs
	 * @return string HTML
	 */
	public function renderLabel(
		ClustersDocument $doc, stdClass $group, string $element, array $attribs = []
	): string {
		$picked = $this->pickText( $this->shownCounts( $doc )->labels( $group ) );
		if ( !$picked ) {
			return Html::element( $element, $attribs,
				$this->msg( 'benangmerah-label-missing' )->plaintextParams( (string)$group->id )->text() );
		}
		return Html::rawElement( $element, $attribs,
			Html::element( 'span', [ 'lang' => $picked[0], 'dir' => 'auto' ], $picked[1] ) );
	}

	/**
	 * A group of two gets no label from its words until a curator names it.
	 *
	 * @param ClustersDocument $doc
	 * @param stdClass $group
	 * @return string|null The label in the best available language, or null when the views
	 *  show none for the group (see ShownCounts::labels())
	 */
	public function labelOrNull( ClustersDocument $doc, stdClass $group ): ?string {
		$picked = $this->pickText( $this->shownCounts( $doc )->labels( $group ) );
		return $picked ? $picked[1] : null;
	}

	/**
	 * @param array<string,string> $texts One text, such as a label or the question, per language
	 * @return array{0:string,1:string}|null The language and the text to show, without
	 *  direction controls, in the best available language, or null when there is none
	 */
	public function pickText( array $texts ): ?array {
		return ClustersDocument::pick( DirectionControls::stripAll( $texts ), $this->preferredLanguages() );
	}

	/**
	 * A curator's note on a group, as readers see it.
	 *
	 * @param stdClass $group
	 * @return string HTML, empty when the group has no note
	 */
	private function renderNote( stdClass $group ): string {
		$note = trim( DirectionControls::strip( ClustersDocument::getNote( $group ) ) );
		if ( $note === '' ) {
			return '';
		}
		return Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-note' ],
			Html::element( 'span', [ 'class' => 'ext-benangmerah-term' ],
				$this->msg( 'benangmerah-note' )->text() ) . ' ' .
			Html::element( 'span', [ 'class' => 'ext-benangmerah-note-text', 'dir' => 'auto' ], $note )
		);
	}

	/**
	 * @param stdClass[] $excerpts
	 * @param array<string,true> $screened Ids of the responses with a screening flag
	 * @param int $start Position of the first excerpt in its list, counted from 1
	 * @return string HTML ordered list of excerpts
	 */
	private function renderExcerpts( array $excerpts, array $screened, int $start = 1 ): string {
		$items = '';
		foreach ( $excerpts as $excerpt ) {
			$responseId = (string)( $excerpt->response_id ?? '' );
			$items .= Html::rawElement( 'li', [ 'class' => 'ext-benangmerah-excerpt' ],
				$this->renderExcerpt( $excerpt,
					isset( $screened[$responseId] ) || ( $excerpt->masked ?? false ) === true )
			);
		}
		return Html::rawElement( 'ol', [ 'class' => 'ext-benangmerah-excerpts' ] +
			( $start > 1 ? [ 'start' => (string)$start ] : [] ), $items );
	}

	/**
	 * Original words first, then the labelled reading aid, then where they came
	 * from. The words are read from the proposal's page for this view; a
	 * withdrawn proposal gets a short note instead, without its words.
	 *
	 * The engine masks words that look like personal data or a link, or that are
	 * on the community's needs_care list, in its own quotes, and quotes nothing of
	 * a proposal in a script it cannot check word by word. The wiki reads the
	 * words from the page instead, so it does not quote such a proposal at all:
	 * a note and a link to its page stand in for the words, so that a person
	 * reads it there first. A proposal whose page changed since the result was
	 * made is not quoted either, since the engine has not screened its new words:
	 * a note says so, next to a link to its page. A long quote stops after
	 * LiveExcerpt::MAX_CHARS characters, with a note.
	 *
	 * @param stdClass $excerpt A pointer to a proposal
	 * @param bool $screened Whether the engine flagged the proposal for words to read first
	 * @return string HTML
	 */
	private function renderExcerpt( stdClass $excerpt, bool $screened ): string {
		$responseId = (string)( $excerpt->response_id ?? '' );
		$lang = (string)( $excerpt->lang ?? '' );
		$page = $this->proposals ? $this->proposals->getPage( $responseId ) : null;
		if ( !$page ) {
			return $this->withdrawn();
		}
		if ( $screened ) {
			return Html::element( 'p', [ 'class' => 'ext-benangmerah-screened' ],
				$this->msg( 'benangmerah-excerpt-screened' )->text() ) .
				$this->excerptSource( $lang, $page );
		}
		if ( $this->proposals->isChanged( $responseId ) ) {
			return Html::element( 'p', [ 'class' => 'ext-benangmerah-changed' ],
				$this->msg( 'benangmerah-excerpt-changed' )->text() ) .
				$this->excerptSource( $lang, $page );
		}
		if ( !$this->proposals->canQuote() ) {
			// No source of words on this wiki: send the reader to the proposal itself.
			return Html::element( 'p', [ 'class' => 'ext-benangmerah-elsewhere' ],
				$this->msg( 'benangmerah-words-elsewhere' )->text() ) .
				$this->excerptSource( $lang, $page );
		}
		$words = $this->proposals->getExcerpt( $responseId, $lang );
		if ( !$words ) {
			return $this->withdrawn();
		}
		$html = Html::rawElement( 'blockquote', [
			'class' => 'ext-benangmerah-original',
			'lang' => $words->lang,
			'dir' => 'auto',
		], Html::element( 'p', [], $words->text ) );
		if ( $words->gloss !== null ) {
			$html .= Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-gloss ext-benangmerah-gloss--author' ],
				Html::element( 'p', [ 'class' => 'ext-benangmerah-gloss-label' ],
					$this->msg( 'benangmerah-gloss-author' )
						->plaintextParams( $this->languageName( LiveExcerpt::GLOSS_LANGUAGE ) )->text() ) .
				Html::element( 'p', [
					'class' => 'ext-benangmerah-gloss-text',
					'lang' => LiveExcerpt::GLOSS_LANGUAGE,
					'dir' => 'auto',
				], $words->gloss )
			);
		}
		if ( $words->truncated ) {
			$html .= Html::element( 'p', [ 'class' => 'ext-benangmerah-excerpt-note' ],
				$this->msg( 'benangmerah-excerpt-truncated' )->text() );
		}
		return $html . $this->excerptSource( $words->lang, $page );
	}

	/**
	 * @return string HTML that stands in for a withdrawn proposal's words
	 */
	private function withdrawn(): string {
		return Html::element( 'p', [ 'class' => 'ext-benangmerah-withdrawn' ],
			$this->msg( 'benangmerah-withdrawn' )->text() );
	}

	/**
	 * @param string $lang Language of the original words
	 * @param Title $page The proposal's page
	 * @return string HTML: the language, and a link to the proposal
	 */
	private function excerptSource( string $lang, Title $page ): string {
		return Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-excerpt-source' ],
			$this->msg( 'benangmerah-written-in' )->plaintextParams( $this->languageName( $lang ) )->escaped() . ' ' .
			$this->link( $page )
		);
	}

	/**
	 * The proposals of a group and of the groups merged into it that the reader
	 * may see: up to GROUP_MEMBERS of them, and for a larger group, a link to
	 * the page that lists them all.
	 *
	 * @param ClustersDocument $doc
	 * @param stdClass $group
	 * @return string HTML, empty when the reader may see none of them
	 */
	private function renderMembers( ClustersDocument $doc, stdClass $group ): string {
		$members = $this->shownCounts( $doc )->members( $group );
		if ( !$members ) {
			return '';
		}
		$slice = new Slice( count( $members ), 0, self::GROUP_MEMBERS );
		$items = '';
		foreach ( $slice->items( $members ) as $responseId ) {
			$items .= Html::rawElement( 'li', [], $this->responseLink( $responseId ) );
		}
		$html = Html::element( 'summary', [],
			$this->msg( 'benangmerah-members' )->numParams( count( $members ) )->text() );
		if ( !$slice->isPaged() ) {
			return Html::rawElement( 'details', [ 'class' => 'ext-benangmerah-members' ],
				$html . Html::rawElement( 'ul', [], $items ) );
		}
		$id = (string)$group->id;
		return Html::rawElement( 'details', [ 'class' => 'ext-benangmerah-members' ],
			$html . $this->sliceCount( $slice, 'members' ) . Html::rawElement( 'ul', [], $items ) .
			Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-more' ],
				$this->linkRenderer->makeKnownLink(
					SpecialPage::getTitleFor( 'BenangMerah', $doc->getWikithonId() ),
					$this->msg( 'benangmerah-members-all' )
						->numParams( count( $members ) )->plaintextParams( $id )->text(),
					[],
					[ 'bm-members' => $id ]
				)
			)
		);
	}

	/**
	 * A link to a proposal's page, or, when the proposal is withdrawn, a short
	 * note that neither links nor names it.
	 *
	 * @param string $responseId
	 * @return string HTML
	 */
	private function responseLink( string $responseId ): string {
		$page = $this->proposals ? $this->proposals->getPage( $responseId ) : null;
		if ( !$page ) {
			return Html::element( 'span', [ 'class' => 'ext-benangmerah-withdrawn-name' ],
				$this->msg( 'benangmerah-withdrawn-short' )->text() );
		}
		return $this->link( $page );
	}

	/**
	 * @param Title $title
	 * @return string HTML link, remembered for the link tables
	 */
	private function link( Title $title ): string {
		$this->linkedTitles[$title->getPrefixedDBkey()] = $title;
		return self::pageLink( $this->linkRenderer, $title );
	}

	/**
	 * A link to a page, named by its title without direction controls.
	 * MediaWiki leaves U+200E, U+200F and U+202A to U+202E out of titles, but
	 * a title can hold the isolates U+2066 to U+2069 and U+061C.
	 *
	 * @param LinkRenderer $linkRenderer
	 * @param Title $title
	 * @return string HTML
	 */
	public static function pageLink( LinkRenderer $linkRenderer, Title $title ): string {
		$name = DirectionControls::strip( $title->getPrefixedText() );
		return $linkRenderer->makeLink( $title, $name,
			( $name === $title->getPrefixedText() ? [] : [ 'title' => $name ] ) + [ 'dir' => 'auto' ] );
	}

	/**
	 * @param string $text A text from a proposal's page or from a result
	 * @param string|null $lang The language the text is in, when known
	 * @return string HTML: the text without direction controls, isolated from the words around it
	 */
	public static function isolate( string $text, ?string $lang = null ): string {
		return Html::element( 'bdi', $lang === null ? [] : [ 'lang' => $lang ], DirectionControls::strip( $text ) );
	}

	/**
	 * @param array<string,int> $counts
	 * @return string HTML
	 */
	private function languageChips( array $counts ): string {
		$chips = '';
		foreach ( $counts as $lang => $count ) {
			$chips .= $this->chip(
				$this->msg( 'benangmerah-language-count' )
					->plaintextParams( $this->language->ucfirst( $this->languageName( $lang ) ) )
					->numParams( $count )->text(),
				'ext-benangmerah-chip--language'
			);
		}
		return Html::rawElement( 'ul', [
			'class' => 'ext-benangmerah-chips ext-benangmerah-languages-chips',
			'aria-label' => $this->msg( 'benangmerah-group-languages' )->text(),
		], $chips );
	}

	/**
	 * @param string $text
	 * @param string $class
	 * @return string HTML list item styled as a Codex info chip
	 */
	private function chip( string $text, string $class ): string {
		return Html::rawElement( 'li', [ 'class' => "cdx-info-chip ext-benangmerah-chip $class" ],
			Html::element( 'span', [ 'class' => 'cdx-info-chip--text' ], $text ) );
	}

	/**
	 * @param string[] $facts HTML snippets
	 * @return string HTML
	 */
	private function factList( array $facts ): string {
		$items = '';
		foreach ( $facts as $fact ) {
			$items .= Html::rawElement( 'li', [], $fact );
		}
		return Html::rawElement( 'ul', [ 'class' => 'ext-benangmerah-facts' ], $items );
	}

	/**
	 * @param string $element
	 * @param string $key
	 * @param array<string,string> $attribs
	 * @return string HTML
	 */
	public function heading( string $element, string $key, array $attribs = [] ): string {
		return Html::element( $element, $attribs, $this->msg( $key )->text() );
	}

	/**
	 * @param string $iso RFC 3339 timestamp
	 * @return string Date and time in the output language, or the input when it cannot be read
	 */
	private function formatDate( string $iso ): string {
		try {
			$date = new DateTimeImmutable( $iso );
		} catch ( Exception $e ) {
			return $iso;
		}
		$utc = $date->setTimezone( new DateTimeZone( 'UTC' ) )->format( 'YmdHis' );
		return $this->msg( 'benangmerah-date-utc' )
			->plaintextParams( $this->language->timeanddate( $utc, false ) )->text();
	}

	/**
	 * @return string[] Language codes to prefer when a text is given in several: the
	 *  reader's language and those MediaWiki falls back to from it, as for messages,
	 *  then the wiki's language and its fallbacks, then Indonesian and English. So a
	 *  reader of Javanese gets the Indonesian label when there is no Javanese one.
	 */
	private function preferredLanguages(): array {
		if ( $this->preferredLanguages === null ) {
			$code = $this->language->getCode();
			[ $own, $site ] = MediaWikiServices::getInstance()->getLanguageFallback()
				->getAllIncludingSiteLanguage( $code );
			$this->preferredLanguages = array_values( array_unique(
				array_merge( [ $code ], $own, $site, [ 'id', 'en' ] )
			) );
		}
		return $this->preferredLanguages;
	}

	/**
	 * @param string $id Group id
	 * @return string The HTML id of the group's section
	 */
	public static function anchor( string $id ): string {
		return 'ext-benangmerah-' . $id;
	}

	/**
	 * A box around a table with too many columns for a narrow screen. On such
	 * a screen the box scrolls sideways instead of the page. The box takes
	 * keyboard focus and has a name, so it can be scrolled without a mouse.
	 * The ext.benangMerah.scroll module, which the views that show one load,
	 * keeps the tab stop only while the box can scroll.
	 *
	 * @param string $table HTML of the table
	 * @param array<string,string> $name [ 'aria-labelledby' => id ] or [ 'aria-label' => text ]
	 * @return string HTML
	 */
	public static function scrollBox( string $table, array $name ): string {
		return Html::rawElement( 'div', [
			'class' => 'ext-benangmerah-scroll',
			'role' => 'region',
			'tabindex' => '0',
		] + $name, $table );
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
