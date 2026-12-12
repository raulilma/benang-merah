<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Extension\BenangMerah\Clusters\LiveExcerpt;
use MediaWiki\Title\Title;

/**
 * What one reader may see of the proposals a result names, decided by
 * ProposalLookup once per view. A proposal that is not shown is withdrawn:
 * views neither link it nor name it nor quote it. A proposal that is shown but
 * changed since the result was made is linked and named, but its words and its
 * title are not shown, since the engine has not screened them.
 */
class ProposalSet {

	/** @var array<string,Title> */
	private array $shown;

	/** @var array<string,array<string,string>> */
	private array $texts;

	private bool $canQuote;

	/** @var array<string,array<string,string>> */
	private array $titles;

	/** @var array<string,true> */
	private array $changed;

	/** @var string[] */
	private array $decided;

	/**
	 * @param array<string,Title> $shown The pages of the proposals the reader may see, by response id
	 * @param array<string,array<string,string>> $texts The words of the quoted ones among them,
	 *  by response id, as language code => text
	 * @param bool $canQuote Whether this wiki can read a proposal's words to quote them
	 * @param array<string,array<string,string>> $titles The titles of the titled ones among
	 *  them, by response id, as language code => title
	 * @param array<string,true> $changed The shown proposals, by response id, that
	 *  changed since the result was made, so that they are not quoted
	 * @param string[] $decided Every proposal decided for the view, shown or not
	 */
	public function __construct(
		array $shown, array $texts, bool $canQuote, array $titles = [], array $changed = [], array $decided = []
	) {
		$this->shown = $shown;
		$this->texts = $texts;
		$this->canQuote = $canQuote;
		$this->titles = $titles;
		$this->changed = $changed;
		$this->decided = array_values( array_map( 'strval', $decided ) );
	}

	/**
	 * @param string $responseId
	 * @return Title|null The proposal's page, or null when the proposal is withdrawn
	 *  for this reader
	 */
	public function getPage( string $responseId ): ?Title {
		return $this->shown[$responseId] ?? null;
	}

	/**
	 * @return string[] The proposals the reader may see, which the views count
	 */
	public function getShownIds(): array {
		return array_map( 'strval', array_keys( $this->shown ) );
	}

	/**
	 * @return string[] Every proposal decided for the view, shown or not, so that its
	 *  counts can follow what was decided for the proposals it names
	 */
	public function getDecidedIds(): array {
		return $this->decided;
	}

	/**
	 * @param string $responseId
	 * @return bool Whether the proposal is shown, but its page no longer says what
	 *  the engine screened: the revision a view would read is another one now
	 */
	public function isChanged( string $responseId ): bool {
		return isset( $this->shown[$responseId] ) && isset( $this->changed[$responseId] );
	}

	/**
	 * @return bool Whether views can quote proposals here. Without a source of
	 *  words they link to each proposal instead.
	 */
	public function canQuote(): bool {
		return $this->canQuote;
	}

	/**
	 * @param string $responseId
	 * @param string $lang The language the result names for the excerpt
	 * @return LiveExcerpt|null The words to show, or null when there are none to show
	 */
	public function getExcerpt( string $responseId, string $lang ): ?LiveExcerpt {
		if ( !isset( $this->shown[$responseId] ) || !isset( $this->texts[$responseId] ) ) {
			return null;
		}
		return LiveExcerpt::fromTexts( $lang, $this->texts[$responseId] );
	}

	/**
	 * @param string $responseId
	 * @return array<string,string> The proposal's titles as its page holds them now,
	 *  language code => title; empty when it is withdrawn for this reader, was not
	 *  asked for, or this wiki cannot read titles
	 */
	public function getTitles( string $responseId ): array {
		return isset( $this->shown[$responseId] ) ? ( $this->titles[$responseId] ?? [] ) : [];
	}
}
