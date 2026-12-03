<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Export;

use RuntimeException;

/**
 * An export that cannot go on: a property that is not there, a query that
 * Semantic MediaWiki refused, or more responses than one query may return.
 */
class ExportException extends RuntimeException {
}
