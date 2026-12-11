<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Extension\BenangMerah\Clusters\LiveExcerpt;
use MediaWiki\Title\Title;

/**
 * What one reader may see of the proposals a result names, decided by
 * ProposalLookup once per view. A proposal that is not shown is withdrawn:
 * views neither link it nor name it nor quote it.
 */
class ProposalSet {

	/** @var array<string,Title> */
	private array $shown;

	/** @var array<string,array<string,string>> */
	private array $texts;

	private bool $canQuote;

	/**
	 * @param array<string,Title> $shown The pages of the proposals the reader may see, by response id
	 * @param array<string,array<string,string>> $texts The words of the quoted ones among them,
	 *  by response id, as language code => text
	 * @param bool $canQuote Whether this wiki can read a proposal's words to quote them
	 */
	public function __construct( array $shown, array $texts, bool $canQuote ) {
		$this->shown = $shown;
		$this->texts = $texts;
		$this->canQuote = $canQuote;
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
}
