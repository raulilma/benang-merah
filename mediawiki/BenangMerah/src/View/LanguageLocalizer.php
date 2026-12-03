<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\View;

use MediaWiki\Language\Language;
use MediaWiki\Message\Message;
use MessageLocalizer;

/**
 * Messages in a fixed language, for places that render without a request
 * context: page views of results and the {{#benangmerah:}} parser function.
 */
class LanguageLocalizer implements MessageLocalizer {

	private Language $language;

	/**
	 * @param Language $language
	 */
	public function __construct( Language $language ) {
		$this->language = $language;
	}

	/**
	 * @param string|string[]|\Wikimedia\Message\MessageSpecifier $key
	 * @param mixed ...$params
	 * @return Message
	 */
	public function msg( $key, ...$params ) {
		return wfMessage( $key, ...$params )->inLanguage( $this->language );
	}
}
