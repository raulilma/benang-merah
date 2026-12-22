<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Consent;

use MediaWiki\Extension\BenangMerah\Export\ExportException;
use MediaWiki\Extension\BenangMerah\Export\ResponseExporter;
use MediaWiki\Extension\BenangMerah\ProposalPolicy;
use MediaWiki\Permissions\Authority;
use MediaWiki\Title\Title;

/**
 * Which proposals of a Wikithon wait only for a record that a parent or
 * guardian agreed, or that the writer is 18 or over (see GuardianRecord):
 * those that ProposalPolicy, as the views and the export ask it, leaves out
 * for that reason alone, since it decides consent and review first. In opt-in
 * mode their writers said yes, on the wiki or on paper; in opt-out mode they
 * did not say no.
 *
 * A proposal whose latest record is a withdrawal waits as well, for a new one,
 * and is told apart from one that never had any: a guardian may have said no.
 *
 * Special:BenangMerahConsent lists them, a page at a time, so that a user with
 * the benangmerah-consent right can record the agreements that came back. The
 * pages of a Wikithon are found as the export finds them, through Semantic
 * MediaWiki, so without it there is no list.
 *
 * The rule itself, select(), has no MediaWiki dependencies, so it can be unit
 * tested on its own.
 */
class WaitingList {

	/** Pages listed at a time: as many as one record on the consent page can be for. */
	public const PER_PAGE = 100;

	/** The most Wikithons to offer. */
	public const WIKITHONS_MAX = 500;

	/** Why ProposalPolicy leaves out a proposal that waits only for a record. */
	private const REASONS = [ GuardianRecord::LEFT_NO_GUARDIAN, GuardianRecord::LEFT_WITHDRAWN ];

	private ProposalPolicy $policy;

	private ?ResponseExporter $source;

	/**
	 * @param ProposalPolicy $policy
	 * @param ResponseExporter|null $source Where the pages of a Wikithon are found;
	 *  null without Semantic MediaWiki
	 */
	public function __construct( ProposalPolicy $policy, ?ResponseExporter $source ) {
		$this->policy = $policy;
		$this->source = $source;
	}

	/**
	 * @return bool Whether the wiki can find the pages of a Wikithon
	 */
	public function isAvailable(): bool {
		return $this->source !== null;
	}

	/**
	 * @return string[] The Wikithons that response pages answer, as the export
	 *  names them, sorted, whoever may read their pages; none without Semantic
	 *  MediaWiki
	 * @throws ExportException When the Wikithon property in the field map is not usable
	 */
	public function getWikithons(): array {
		return $this->source ? $this->source->getWikithons( self::WIKITHONS_MAX ) : [];
	}

	/**
	 * @param string $wikithon A Wikithon id
	 * @param Authority $reader Who asks: only the pages they may read are given
	 * @return array<array{0:Title,1:bool}> The pages of that Wikithon that wait only for
	 *  the record, in the order of their titles, each with whether one was withdrawn
	 * @throws ExportException When the pages cannot be found, as for an export
	 */
	public function getWaiting( string $wikithon, Authority $reader ): array {
		if ( !$this->source || $this->policy->getProblems() ) {
			return [];
		}
		$pages = [];
		foreach ( $this->source->getPages( $wikithon ) as $page ) {
			if ( $page->getArticleID() > 0 ) {
				$pages[$page->getArticleID()] = $page;
			}
		}
		$titles = array_map( static fn ( Title $page ) => $page->getPrefixedText(), $pages );
		$waiting = [];
		foreach ( self::select( $titles, $this->policy->decide( $pages ) ) as $id => $withdrawn ) {
			// A page the reader may not read is not named, as on the form below.
			if ( $reader->definitelyCan( 'read', $pages[$id] ) ) {
				$waiting[] = [ $pages[$id], $withdrawn ];
			}
		}
		return $waiting;
	}

	/**
	 * @param array<int,string> $titles The pages to choose from, page id => title
	 * @param array<int,ConsentDecision> $decisions What ProposalPolicy decided for
	 *  them, by page id
	 * @return array<int,bool> The pages that wait only for that record, by page id, in
	 *  the order of their titles: whether the latest record is a withdrawal
	 */
	public static function select( array $titles, array $decisions ): array {
		$waiting = [];
		foreach ( $titles as $id => $title ) {
			$decision = $decisions[$id] ?? null;
			if ( $decision && !$decision->used && in_array( $decision->reason, self::REASONS, true ) ) {
				$waiting[(int)$id] = (string)$title;
			}
		}
		asort( $waiting, SORT_STRING );
		$withdrawn = [];
		foreach ( $waiting as $id => $title ) {
			$withdrawn[$id] = $decisions[$id]->reason === GuardianRecord::LEFT_WITHDRAWN;
		}
		return $withdrawn;
	}
}
