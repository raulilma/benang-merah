<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Tests\CuratorsWork;

use RuntimeException;

/** A promise of the README that did not hold, and what happened instead. */
final class BrokenPromise extends RuntimeException {

	public function __construct( public readonly string $promise, string $what ) {
		parent::__construct( $what );
	}
}
