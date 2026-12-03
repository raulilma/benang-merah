<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Clusters;

use Exception;

/**
 * A curator action that cannot be applied, with a message key that explains why.
 */
class CurationException extends Exception {

	private string $messageKey;

	/** @var array<int,string|int> */
	private array $params;

	/**
	 * @param string $messageKey Key of an interface message
	 * @param array<int,string|int> $params Parameters for that message
	 */
	public function __construct( string $messageKey, array $params = [] ) {
		parent::__construct( $messageKey );
		$this->messageKey = $messageKey;
		$this->params = $params;
	}

	/**
	 * @return string
	 */
	public function getMessageKey(): string {
		return $this->messageKey;
	}

	/**
	 * @return array<int,string|int>
	 */
	public function getParams(): array {
		return $this->params;
	}
}
