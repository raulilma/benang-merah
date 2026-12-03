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

	/** @var string[] Titles of pages skipped because they opted out */
	public array $optedOut;

	/** @var array<string,int> Field name => number of records that have it */
	public array $fieldCounts;

	/** @var string[] Problems with single pages that did not stop the export */
	public array $warnings;

	/**
	 * @param stdClass[] $records
	 * @param string[] $optedOut
	 * @param array<string,int> $fieldCounts
	 * @param string[] $warnings
	 */
	public function __construct( array $records, array $optedOut, array $fieldCounts, array $warnings ) {
		$this->records = $records;
		$this->optedOut = $optedOut;
		$this->fieldCounts = $fieldCounts;
		$this->warnings = $warnings;
	}
}
