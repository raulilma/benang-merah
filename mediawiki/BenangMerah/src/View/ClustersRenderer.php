<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\View;

use DateTimeImmutable;
use DateTimeZone;
use Exception;
use MediaWiki\Extension\BenangMerah\Clusters\ClustersDocument;
use MediaWiki\Extension\BenangMerah\OptOut;
use MediaWiki\Html\Html;
use MediaWiki\Language\Language;
use MediaWiki\Languages\LanguageNameUtils;
use MediaWiki\Linker\LinkRenderer;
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
 * never mistaken for the author's words.
 */
class ClustersRenderer {

	private MessageLocalizer $localizer;

	private Language $language;

	private LinkRenderer $linkRenderer;

	private LanguageNameUtils $languageNameUtils;

	private ?OptOut $optOut;

	/** @var array<string,Title> Pages linked from the output, by prefixed DB key */
	private array $linkedTitles = [];

	/**
	 * @param MessageLocalizer $localizer Messages in the language of the output
	 * @param Language $language Language of the output, for numbers and dates
	 * @param LinkRenderer $linkRenderer
	 * @param LanguageNameUtils $languageNameUtils
	 * @param OptOut|null $optOut When given, the words of opted out responses are not shown.
	 *  Leave it out for output that is cached, which never shows excerpts.
	 */
	public function __construct(
		MessageLocalizer $localizer,
		Language $language,
		LinkRenderer $linkRenderer,
		LanguageNameUtils $languageNameUtils,
		?OptOut $optOut = null
	) {
		$this->localizer = $localizer;
		$this->language = $language;
		$this->linkRenderer = $linkRenderer;
		$this->languageNameUtils = $languageNameUtils;
		$this->optOut = $optOut;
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
		$question = $doc->getQuestion();
		$picked = ClustersDocument::pick( $question, $this->preferredLanguages() );
		if ( $picked ) {
			$html .= Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-question' ],
				Html::element( 'span', [ 'class' => 'ext-benangmerah-term' ],
					$this->msg( 'benangmerah-question' )->text() ) . ' ' .
				Html::element( 'q', [ 'lang' => $picked[0] ], $picked[1] )
			);
			$others = array_diff_key( $question, [ $picked[0] => true ] );
			$items = '';
			foreach ( $others as $lang => $text ) {
				if ( trim( $text ) === '' ) {
					continue;
				}
				$items .= Html::rawElement( 'li', [],
					Html::element( 'span', [ 'class' => 'ext-benangmerah-term' ],
						$this->msg( 'benangmerah-in-language', $this->languageName( $lang ) )->text() ) . ' ' .
					Html::element( 'q', [ 'lang' => $lang ], $text )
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
			$wikithon ? $this->link( $wikithon ) : htmlspecialchars( $doc->getWikithonId() )
		)->escaped();
		$facts[] = $this->msg( 'benangmerah-result-page' )->rawParams(
			$this->link( $resultPage ),
			$this->linkRenderer->makeKnownLink(
				$resultPage, $this->msg( 'benangmerah-history' )->text(), [], [ 'action' => 'history' ]
			)
		)->escaped();
		$generator = $doc->getGenerator();
		$facts[] = $this->msg( 'benangmerah-generated' )->params(
			$this->formatDate( $doc->getGeneratedAt() ),
			(string)( $generator->version ?? '' ),
			(string)( $generator->embedding ?? '' )
		)->escaped();
		$items = '';
		foreach ( $facts as $fact ) {
			$items .= Html::rawElement( 'li', [], $fact );
		}
		$html .= Html::rawElement( 'ul', [ 'class' => 'ext-benangmerah-facts' ], $items );
		return Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-intro' ], $html );
	}

	/**
	 * Counts and the language mix.
	 *
	 * @param ClustersDocument $doc
	 * @return string HTML
	 */
	public function renderSummary( ClustersDocument $doc ): string {
		$groups = count( array_filter(
			$doc->getTopLevelGroups(),
			static fn ( stdClass $group ) => ClustersDocument::getStatus( $group ) !== 'rejected'
		) );
		$stats = [
			'benangmerah-count-total' => $doc->getCount( 'responses_total' ),
			'benangmerah-count-groups' => $groups,
			'benangmerah-count-grouped' => $doc->getCount( 'responses_grouped' ),
			'benangmerah-count-unique' => $doc->getCount( 'responses_unique' ),
			'benangmerah-count-flagged' => $doc->getCount( 'responses_flagged' ),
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
		return $html . $this->renderLanguageTable( $doc->getLanguageCounts() );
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
						$this->msg( 'percent', $this->language->formatNum( $percent ) )->text() )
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
	 * @return string HTML
	 */
	public function renderGroup(
		ClustersDocument $doc, stdClass $group, ?CurationForms $forms = null, bool $open = false
	): string {
		$id = (string)$group->id;
		$status = ClustersDocument::getStatus( $group );
		$anchor = self::anchor( $id );

		$head = $this->renderLabel( $group, 'h3', [ 'id' => "$anchor-label" ] ) .
			Html::rawElement( 'ul', [ 'class' => 'ext-benangmerah-chips' ], $this->statusChips( $group ) );

		$size = $doc->getCombinedSize( $group );
		$facts = [
			$this->msg( 'benangmerah-group-size' )->numParams( $size )->escaped(),
			$this->msg( 'benangmerah-group-id', $id )->escaped(),
			$this->msg( ClustersDocument::isCuratorLabel( $group )
				? 'benangmerah-label-curator' : 'benangmerah-label-auto' )->escaped(),
		];
		if ( isset( $group->cohesion ) && is_numeric( $group->cohesion ) ) {
			$facts[] = $this->msg( 'benangmerah-group-cohesion' )
				->params( $this->language->formatNum( round( (float)$group->cohesion, 2 ) ) )->escaped();
		}
		$body = $this->factList( $facts );
		$body .= $this->languageChips( $doc->getCombinedLanguages( $group ) );

		$keywords = $doc->getCombinedKeywords( $group );
		if ( $keywords ) {
			$body .= Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-keywords' ],
				Html::element( 'span', [ 'class' => 'ext-benangmerah-term' ],
					$this->msg( 'benangmerah-keywords' )->text() ) . ' ' .
				$this->language->commaList( array_map( 'htmlspecialchars', $keywords ) )
			);
		}
		$note = ClustersDocument::getNote( $group );
		if ( $note !== '' ) {
			$body .= Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-note' ],
				Html::element( 'span', [ 'class' => 'ext-benangmerah-term' ],
					$this->msg( 'benangmerah-note' )->text() ) . ' ' .
				Html::element( 'span', [ 'class' => 'ext-benangmerah-note-text' ], $note )
			);
		}

		$body .= Html::element( 'h4', [], $this->msg( 'benangmerah-representatives' )->text() );
		$body .= $this->renderExcerpts( $doc->getCombinedRepresentatives( $group ) );

		$merged = $doc->getMergedInto( $id );
		if ( $merged ) {
			$items = '';
			foreach ( $merged as $child ) {
				$size = (int)( $child->size ?? 0 );
				$text = $this->labelOrNull( $child ) === null
					? $this->msg( 'benangmerah-merged-item-unlabelled', (string)$child->id )
						->numParams( $size )->escaped()
					: $this->msg( 'benangmerah-merged-item' )->rawParams(
						htmlspecialchars( (string)$child->id ),
						$this->renderLabel( $child, 'span' )
					)->numParams( $size )->escaped();
				$items .= Html::rawElement( 'li', [],
					$text . ( $forms ? ' ' . $forms->forMergedGroup( $child ) : '' )
				);
			}
			$body .= Html::element( 'h4', [], $this->msg( 'benangmerah-merged-heading' )->text() ) .
				Html::rawElement( 'ul', [ 'class' => 'ext-benangmerah-merged' ], $items );
		}

		$body .= $this->renderMembers( $doc->getCombinedMembers( $group ) );
		if ( $forms ) {
			$body .= $forms->forGroup( $doc, $group, $open );
		}

		return Html::rawElement( 'section', [
			'class' => "ext-benangmerah-group ext-benangmerah-group--$status",
			'id' => $anchor,
			'aria-labelledby' => "$anchor-label",
		], Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-group-head' ], $head ) . $body );
	}

	/**
	 * @param ClustersDocument $doc
	 * @return string HTML for the unique voices
	 */
	public function renderUnique( ClustersDocument $doc ): string {
		$unique = $doc->getUnique();
		if ( !$unique ) {
			return Html::element( 'p', [ 'class' => 'ext-benangmerah-none' ],
				$this->msg( 'benangmerah-unique-none' )->text() );
		}
		return $this->renderExcerpts( $unique );
	}

	/**
	 * @param ClustersDocument $doc
	 * @return string HTML table of flagged responses
	 */
	public function renderFlags( ClustersDocument $doc ): string {
		$flags = $doc->getFlags();
		if ( !$flags ) {
			return Html::element( 'p', [ 'class' => 'ext-benangmerah-none' ],
				$this->msg( 'benangmerah-flags-none' )->text() );
		}
		$rows = '';
		foreach ( $flags as $flag ) {
			$reasons = [];
			foreach ( $flag->reasons ?? [] as $reason ) {
				// Messages: benangmerah-flag-empty, benangmerah-flag-too_short, benangmerah-flag-placeholder,
				// benangmerah-flag-duplicate, benangmerah-flag-field_mismatch, benangmerah-flag-personal_data,
				// benangmerah-flag-link, benangmerah-flag-needs_care
				$reasons[] = Html::element( 'li', [], $this->msg( "benangmerah-flag-$reason" )->text() );
			}
			$details = [];
			if ( isset( $flag->duplicate_of ) && is_string( $flag->duplicate_of ) ) {
				$details[] = $this->msg( 'benangmerah-flag-duplicate-of' )
					->rawParams( $this->responseLink( $flag->duplicate_of ) )->escaped();
			}
			if ( isset( $flag->detail ) && is_string( $flag->detail ) && $flag->detail !== '' ) {
				$details[] = htmlspecialchars( $flag->detail );
			}
			$rows .= Html::rawElement( 'tr', [],
				Html::rawElement( 'td', [], $this->responseLink( (string)$flag->response_id ) ) .
				Html::rawElement( 'td', [], Html::rawElement( 'ul', [ 'class' => 'ext-benangmerah-reasons' ],
					implode( '', $reasons ) ) ) .
				Html::rawElement( 'td', [], implode( Html::element( 'br' ), $details ) )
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
	 * The short view on the result page. It shows no excerpts, so cached copies
	 * never keep the words of someone who opts out later.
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
		$html .= $this->heading( 'h2', 'benangmerah-heading-groups' );
		$rows = '';
		foreach ( $doc->getTopLevelGroups() as $group ) {
			$rows .= Html::rawElement( 'tr', [],
				Html::element( 'td', [], (string)$group->id ) .
				Html::rawElement( 'td', [], $this->renderLabel( $group, 'span' ) ) .
				Html::element( 'td', [ 'class' => 'ext-benangmerah-num' ],
					$this->language->formatNum( $doc->getCombinedSize( $group ) ) ) .
				Html::rawElement( 'td', [], Html::rawElement( 'ul', [ 'class' => 'ext-benangmerah-chips' ],
					$this->statusChips( $group ) ) )
			);
		}
		if ( $rows === '' ) {
			return $html . Html::element( 'p', [ 'class' => 'ext-benangmerah-none' ],
				$this->msg( 'benangmerah-groups-none' )->text() );
		}
		return $html . self::scrollBox(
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
		);
	}

	/**
	 * Priority groups, for {{#benangmerah:}} on an issue page. Labels, sizes,
	 * languages and notes only: no excerpts.
	 *
	 * @param ClustersDocument $doc
	 * @return string HTML
	 */
	public function renderEmbed( ClustersDocument $doc ): string {
		$special = SpecialPage::getTitleFor( 'BenangMerah', $doc->getWikithonId() );
		$question = ClustersDocument::pick( $doc->getQuestion(), $this->preferredLanguages() );
		$wikithon = Title::newFromText( $doc->getWikithonId() );
		$questionHtml = $question
			? Html::element( 'q', [ 'lang' => $question[0] ], $question[1] )
			: htmlspecialchars( $doc->getWikithonId() );
		if ( $wikithon ) {
			$questionHtml = $this->linkRenderer->makeLink( $wikithon, null ) . ': ' . $questionHtml;
			$this->linkedTitles[$wikithon->getPrefixedDBkey()] = $wikithon;
		}
		$html = Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-embed-intro' ],
			$this->msg( 'benangmerah-embed-intro' )->rawParams( $questionHtml )->escaped() );
		if ( $doc->getSource() === 'synthetic' || $doc->getSource() === 'nusax' ) {
			$html .= Html::element( 'p', [ 'class' => 'ext-benangmerah-embed-source' ],
				$this->msg( 'benangmerah-source-' . $doc->getSource() )->text() );
		}
		$items = '';
		foreach ( $doc->getPriorityGroups() as $group ) {
			$languages = [];
			foreach ( $doc->getCombinedLanguages( $group ) as $lang => $count ) {
				$languages[] = $this->msg( 'benangmerah-language-count',
					$this->language->ucfirst( $this->languageName( $lang ) ) )->numParams( $count )->escaped();
			}
			$item = $this->renderLabel( $group, 'span', [ 'class' => 'ext-benangmerah-embed-label' ] ) . ' ' .
				Html::rawElement( 'span', [ 'class' => 'ext-benangmerah-embed-facts' ],
					$this->msg( 'benangmerah-embed-facts' )
						->numParams( $doc->getCombinedSize( $group ) )
						->rawParams( $this->language->commaList( $languages ) )
						->escaped()
				);
			$note = ClustersDocument::getNote( $group );
			if ( $note !== '' ) {
				$item .= Html::rawElement( 'div', [ 'class' => 'ext-benangmerah-note' ],
					Html::element( 'span', [ 'class' => 'ext-benangmerah-term' ],
						$this->msg( 'benangmerah-note' )->text() ) . ' ' .
					Html::element( 'span', [ 'class' => 'ext-benangmerah-note-text' ], $note )
				);
			}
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
	 * @return string The language's name in the output language, or the code when unknown
	 */
	public function languageName( string $code ): string {
		if ( preg_match( '/^[a-z]{2,3}$/', $code ) ) {
			// Messages: benangmerah-lang-id, benangmerah-lang-en, benangmerah-lang-jv and so on
			$message = $this->msg( "benangmerah-lang-$code" );
			if ( $message->exists() ) {
				return $message->text();
			}
			$name = $this->languageNameUtils->getLanguageName( $code, $this->language->getCode() );
			if ( $name !== '' ) {
				return $name;
			}
		}
		return $code;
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
		return $chips;
	}

	/**
	 * The group's label in the best available language, as an element with that language.
	 *
	 * @param stdClass $group
	 * @param string $element
	 * @param array $attribs
	 * @return string HTML
	 */
	public function renderLabel( stdClass $group, string $element, array $attribs = [] ): string {
		$picked = ClustersDocument::pick( ClustersDocument::getLabels( $group ), $this->preferredLanguages() );
		if ( !$picked ) {
			return Html::element( $element, $attribs,
				$this->msg( 'benangmerah-label-missing', (string)$group->id )->text() );
		}
		return Html::rawElement( $element, $attribs, Html::element( 'span', [ 'lang' => $picked[0] ], $picked[1] ) );
	}

	/**
	 * @param stdClass $group
	 * @return string The label in the best available language, as plain text
	 */
	public function labelText( stdClass $group ): string {
		return $this->labelOrNull( $group )
			?? $this->msg( 'benangmerah-label-missing', (string)$group->id )->text();
	}

	/**
	 * A group of two gets no label from its words until a curator names it.
	 *
	 * @param stdClass $group
	 * @return string|null The label in the best available language, or null when the group has none
	 */
	public function labelOrNull( stdClass $group ): ?string {
		$picked = ClustersDocument::pick( ClustersDocument::getLabels( $group ), $this->preferredLanguages() );
		return $picked ? $picked[1] : null;
	}

	/**
	 * @param stdClass[] $excerpts
	 * @return string HTML ordered list of excerpts
	 */
	private function renderExcerpts( array $excerpts ): string {
		$items = '';
		foreach ( $excerpts as $excerpt ) {
			$items .= Html::rawElement( 'li', [ 'class' => 'ext-benangmerah-excerpt' ],
				$this->renderExcerpt( $excerpt ) );
		}
		return Html::rawElement( 'ol', [ 'class' => 'ext-benangmerah-excerpts' ], $items );
	}

	/**
	 * Original words first, then the labelled reading aid, then a note when the
	 * engine hid words or cut the quote short, then where it came from.
	 *
	 * @param stdClass $excerpt
	 * @return string HTML
	 */
	private function renderExcerpt( stdClass $excerpt ): string {
		$responseId = (string)( $excerpt->response_id ?? '' );
		$lang = (string)( $excerpt->lang ?? '' );
		if ( $this->optOut && $this->optOut->isOptedOut( $responseId ) ) {
			return Html::element( 'p', [ 'class' => 'ext-benangmerah-optedout' ],
				$this->msg( 'benangmerah-opted-out' )->text() );
		}
		$html = Html::rawElement( 'blockquote', [ 'class' => 'ext-benangmerah-original', 'lang' => $lang ],
			Html::element( 'p', [], (string)( $excerpt->text ?? '' ) ) );
		$gloss = $excerpt->gloss ?? null;
		if ( $gloss instanceof stdClass && isset( $gloss->text ) && isset( $gloss->lang ) ) {
			// Messages: benangmerah-gloss-author, benangmerah-gloss-dictionary
			$source = ( $gloss->source ?? '' ) === 'dictionary' ? 'dictionary' : 'author';
			$html .= Html::rawElement( 'div', [ 'class' => "ext-benangmerah-gloss ext-benangmerah-gloss--$source" ],
				Html::element( 'p', [ 'class' => 'ext-benangmerah-gloss-label' ],
					$this->msg( "benangmerah-gloss-$source", $this->languageName( (string)$gloss->lang ) )->text() ) .
				Html::element( 'p', [ 'class' => 'ext-benangmerah-gloss-text', 'lang' => (string)$gloss->lang ],
					(string)$gloss->text )
			);
		}
		$notes = [];
		foreach ( [ 'masked', 'truncated' ] as $note ) {
			if ( ( $excerpt->$note ?? false ) === true ) {
				// Messages: benangmerah-excerpt-masked, benangmerah-excerpt-truncated
				$notes[] = $this->msg( "benangmerah-excerpt-$note" )->text();
			}
		}
		if ( $notes ) {
			$html .= Html::element( 'p', [ 'class' => 'ext-benangmerah-excerpt-note' ], implode( ' ', $notes ) );
		}
		$html .= Html::rawElement( 'p', [ 'class' => 'ext-benangmerah-excerpt-source' ],
			$this->msg( 'benangmerah-written-in', $this->languageName( $lang ) )->escaped() . ' ' .
			$this->responseLink( $responseId, $excerpt->url ?? null )
		);
		return $html;
	}

	/**
	 * @param string[] $members Response ids
	 * @return string HTML
	 */
	private function renderMembers( array $members ): string {
		$items = '';
		foreach ( $members as $responseId ) {
			$items .= Html::rawElement( 'li', [], $this->responseLink( $responseId ) );
		}
		return Html::rawElement( 'details', [ 'class' => 'ext-benangmerah-members' ],
			Html::element( 'summary', [],
				$this->msg( 'benangmerah-members' )->numParams( count( $members ) )->text() ) .
			Html::rawElement( 'ul', [], $items )
		);
	}

	/**
	 * A link to a response: to its page when the id is a page title, otherwise to
	 * its URL when the result has one. Opted out responses are named, not linked.
	 *
	 * @param string $responseId
	 * @param mixed $url
	 * @return string HTML
	 */
	private function responseLink( string $responseId, $url = null ): string {
		if ( $this->optOut && $this->optOut->isOptedOut( $responseId ) ) {
			return Html::element( 'span', [ 'class' => 'ext-benangmerah-optedout-id' ],
				$this->msg( 'benangmerah-opted-out-short' )->text() );
		}
		$title = Title::newFromText( $responseId );
		$hasUrl = is_string( $url ) && preg_match( '#^https?://#i', $url );
		// A result made on another wiki links back there, unless the page also exists here.
		if ( $title && !$title->isExternal() && $title->canExist() && ( !$hasUrl || $title->exists() ) ) {
			return $this->link( $title );
		}
		if ( $hasUrl ) {
			return Html::element( 'a', [ 'href' => $url, 'class' => 'external', 'rel' => 'nofollow' ], $responseId );
		}
		return htmlspecialchars( $responseId );
	}

	/**
	 * @param Title $title
	 * @return string HTML link, remembered for the link tables
	 */
	private function link( Title $title ): string {
		$this->linkedTitles[$title->getPrefixedDBkey()] = $title;
		return $this->linkRenderer->makeLink( $title );
	}

	/**
	 * @param array<string,int> $counts
	 * @return string HTML
	 */
	private function languageChips( array $counts ): string {
		$chips = '';
		foreach ( $counts as $lang => $count ) {
			$chips .= $this->chip(
				$this->msg( 'benangmerah-language-count', $this->language->ucfirst( $this->languageName( $lang ) ) )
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
	 * @return string HTML
	 */
	public function heading( string $element, string $key ): string {
		return Html::element( $element, [], $this->msg( $key )->text() );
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
		return $this->msg( 'benangmerah-date-utc', $this->language->timeanddate( $utc, false ) )->text();
	}

	/**
	 * @return string[] Language codes to prefer when a text is given in several
	 */
	private function preferredLanguages(): array {
		return array_values( array_unique( [ $this->language->getCode(), 'id', 'en' ] ) );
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
