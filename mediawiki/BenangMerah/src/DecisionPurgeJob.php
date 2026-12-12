<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use Job;

/**
 * Purges again what the views keep of some results, or of every result, when
 * the object cache did not take the purge made as they changed (see
 * DecisionCache). Should the object cache refuse this one too, the job fails,
 * and the job queue runs it again later.
 *
 * Its parameters are "results", the page ids of the results, and "all",
 * whether to purge what is kept for every result.
 */
class DecisionPurgeJob extends Job {

	/** The job's type, as extension.json registers it. */
	public const TYPE = 'benangMerahPurgeDecisions';

	private DecisionCache $decisions;

	/**
	 * @param array $params
	 * @param DecisionCache $decisions
	 */
	public function __construct( array $params, DecisionCache $decisions ) {
		parent::__construct( self::TYPE, $params );
		$this->decisions = $decisions;
		// One job waiting for the same results is enough.
		$this->removeDuplicates = true;
	}

	/** @inheritDoc */
	public function run() {
		return $this->decisions->retry(
			array_map( 'intval', (array)( $this->params['results'] ?? [] ) ),
			(bool)( $this->params['all'] ?? false )
		);
	}
}
