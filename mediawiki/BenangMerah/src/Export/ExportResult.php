<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Export;

use stdClass;

/**
 * What one export produced. Only counts and page titles are kept about the
 * pages that were left out, never their words.
 */
class ExportResult {

	/** @var stdClass[] Records in the responses format, sorted by id */
	public array $records;

	/**
	 * @var array<string,string[]> Titles of the pages that were left out, by why:
	 *  the ConsentRule::LEFT_* and ProposalRule::LEFT_* constants. Pages that are
	 *  not proposal pages are there too, as ProposalRule::LEFT_ELSEWHERE. Only
	 *  reasons with a page are there.
	 */
	public array $leftOut;

	/** @var array<string,int> Field name => number of records that have it */
	public array $fieldCounts;

	/** @var string[] Problems with single pages that did not stop the export */
	public array $warnings;

	/**
	 * @var int How many records were read from a revision a reviewer accepted that is
	 *  older than the page's latest one, because a later edit waits for review
	 */
	public int $pending;

	/**
	 * @param stdClass[] $records
	 * @param array<string,string[]> $leftOut
	 * @param array<string,int> $fieldCounts
	 * @param string[] $warnings
	 * @param int $pending
	 */
	public function __construct(
		array $records,
		array $leftOut,
		array $fieldCounts,
		array $warnings,
		int $pending = 0
	) {
		$this->records = $records;
		$this->leftOut = $leftOut;
		$this->fieldCounts = $fieldCounts;
		$this->warnings = $warnings;
		$this->pending = $pending;
	}

	/**
	 * @return bool Whether no page carried the Wikithon property with the value
	 *  asked for: no record, and no page left out either
	 */
	public function matchesNothing(): bool {
		return !$this->records && !array_filter( $this->leftOut );
	}
}
