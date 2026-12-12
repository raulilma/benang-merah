<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\View;

use MediaWiki\Html\Html;
use MediaWiki\Message\Message;
use MessageLocalizer;
use StatusValue;

/**
 * The message for a page in the BenangMerah namespace that holds no result
 * this wiki can read (see WikithonPages::readContent()): that it is not shown,
 * each problem, and how to put it right.
 */
class UnreadableNotice {

	/**
	 * @param MessageLocalizer $localizer
	 * @param StatusValue $read What WikithonPages::readContent() or read() said
	 * @param Message $intro What comes first: which page, and that it is not shown
	 * @param string $history HTML of a link to the page's history
	 * @return string HTML of an error box
	 */
	public static function html(
		MessageLocalizer $localizer, StatusValue $read, Message $intro, string $history
	): string {
		$items = '';
		foreach ( $read->getMessages() as $message ) {
			$items .= Html::rawElement( 'li', [], $localizer->msg( $message )->parse() );
		}
		return Html::errorBox(
			Html::rawElement( 'p', [], $intro->parse() ) .
			Html::rawElement( 'ul', [], $items ) .
			Html::rawElement( 'p', [],
				$localizer->msg( 'benangmerah-unreadable-help' )->rawParams( $history )->parse() ),
			'',
			'ext-benangmerah-unreadable'
		);
	}
}
