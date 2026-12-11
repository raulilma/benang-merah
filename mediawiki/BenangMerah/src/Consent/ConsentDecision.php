<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Consent;

/**
 * Whether one proposal may be used, and why. A proposal that is not used is
 * neither exported for grouping nor named nor quoted.
 *
 * This class has no MediaWiki dependencies, so it can be unit tested on its own.
 */
class ConsentDecision {

	/**
	 * @param bool $used Whether the proposal may be used
	 * @param string $reason One of the ConsentRule::USED_* or ConsentRule::LEFT_* constants
	 */
	public function __construct(
		public readonly bool $used,
		public readonly string $reason
	) {
	}
}
