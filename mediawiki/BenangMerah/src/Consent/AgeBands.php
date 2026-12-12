<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Consent;

use MediaWiki\Extension\BenangMerah\ProposalRule;
use MediaWiki\Parser\ParserOutput;
use MediaWiki\Revision\RevisionLookup;
use MediaWiki\Title\Title;
use SMW\DIProperty;
use SMW\DIWikiPage;
use SMW\ParserData;
use SMWDataItem;
use SMWDIBlob;
use SMWDINumber;
use Throwable;

/**
 * The age band a proposal's writer gave, in the Semantic MediaWiki property
 * that $wgBenangMerahAgeBandProperty names, read only to decide whether the
 * proposal needs a guardian's record (see GuardianRecord).
 *
 * It is read once for each revision, as the revision is saved, from the same
 * rendering that records its consent answer (see AnswerRecorder), and only
 * whether it was 18 or over is kept, in benangmerah_answer (see
 * RevisionAnswers): never the band itself, which is never exported or shown
 * either. So what a revision gave cannot change after, whoever edits the page
 * or a template it uses: a later edit only adds a revision, with an answer of
 * its own.
 *
 * A page counts as its writer's being 18 or over only when every one of its
 * revisions gave a band of 18 or over when it was saved, its first, which its
 * author made, included (see GuardianRecord::isAdultByBand()). A revision
 * whose band was not recorded, such as one saved before Benang Merah recorded
 * age bands, until recordConsentAnswers.php records it, or one whose text is
 * hidden, counts as giving none.
 *
 * Without Semantic MediaWiki, or with no property set, the default, no
 * revision gives a band, and every proposal needs a curator's record.
 */
class AgeBands {

	/** At most this many revisions are followed back through copies of the one before. */
	private const MAX_COPIES = 50;

	private ?string $property;

	private RevisionAnswers $answers;

	private ConsentHistory $history;

	private RevisionLookup $revisionLookup;

	/**
	 * @param string|null $property The property that holds the age band, or null on a
	 *  wiki that reads none: without Semantic MediaWiki, or with no property set
	 * @param RevisionAnswers $answers Where each revision's answer is recorded
	 * @param ConsentHistory $history Who made each revision of a page
	 * @param RevisionLookup $revisionLookup
	 */
	public function __construct(
		?string $property,
		RevisionAnswers $answers,
		ConsentHistory $history,
		RevisionLookup $revisionLookup
	) {
		$this->property = $property;
		$this->answers = $answers;
		$this->history = $history;
		$this->revisionLookup = $revisionLookup;
	}

	/**
	 * @return bool Whether this wiki reads an age band at all
	 */
	public function isRead(): bool {
		return $this->property !== null;
	}

	/**
	 * @param Title $page The page the revision belongs to
	 * @param ParserOutput $output A rendering of the revision
	 * @return bool Whether the revision, so rendered, gives an age band of 18 or over (see
	 *  GuardianRecord::bandsAreAdult())
	 */
	public function isAdultOutput( Title $page, ParserOutput $output ): bool {
		return GuardianRecord::bandsAreAdult( $this->fromOutput( $page, $output ) );
	}

	/**
	 * @param Title $page The page the revision belongs to
	 * @param ParserOutput $output A rendering of the revision
	 * @return string[] The age bands it gives, often one; none when it gives none, or when
	 *  they cannot be read
	 */
	public function fromOutput( Title $page, ParserOutput $output ): array {
		if ( $this->property === null ) {
			return [];
		}
		try {
			$property = DIProperty::newFromUserLabel( $this->property );
			$items = ( new ParserData( $page, $output ) )->getSemanticData()->getPropertyValues( $property );
		} catch ( Throwable $e ) {
			return [];
		}
		return array_values( array_filter( array_map( [ self::class, 'text' ], $items ) ) );
	}

	/**
	 * @param array<int,Title> $pages Proposal pages, by page id
	 * @param array<int,int> $used The revision of each page whose words are used, by page id
	 * @return array<int,true> Those of the pages whose age band is 18 or over, as every one
	 *  of their revisions gave it when it was saved, by page id
	 */
	public function adultPages( array $pages, array $used ): array {
		if ( $this->property === null || !$pages ) {
			return [];
		}
		$histories = $this->history->getRevisions( array_keys( $pages ) );
		$hidden = [];
		foreach ( $histories as $revisions ) {
			foreach ( $revisions as $revision ) {
				$hidden[$revision['id']] = $revision['hidden'];
			}
		}
		$recorded = $this->answers->getAdult( array_keys( $hidden ) );
		$answer = function ( int $revId ) use ( $hidden, $recorded ): ?bool {
			// A revision whose text is hidden, or that was suppressed, is never read.
			if ( $hidden[$revId] ?? true ) {
				return null;
			}
			return $recorded[$revId] ?? $this->copied( $revId );
		};
		$adult = [];
		foreach ( $pages as $id => $page ) {
			if ( GuardianRecord::isAdultByBand( $histories[$id] ?? [], $used[$id] ?? 0, $answer ) ) {
				$adult[$id] = true;
			}
		}
		return $adult;
	}

	/**
	 * A revision that MediaWiki added without an edit, such as by protecting the
	 * page, has no answer of its own, but holds what the revision before it
	 * held, and gave the band that one gave.
	 *
	 * @param int $revId A revision without a recorded answer
	 * @return bool|null Whether the revision it copies gave a band of 18 or over, or null
	 *  when it copies none, or that one's answer is not recorded either
	 */
	private function copied( int $revId ): ?bool {
		$revision = $this->revisionLookup->getRevisionById( $revId );
		for ( $steps = 0; $revision && $steps < self::MAX_COPIES; $steps++ ) {
			$revision = $this->history->sameContentBefore( $revision );
			if ( !$revision || ProposalRule::isHidden( $revision->getVisibility() ) ) {
				return null;
			}
			$answer = $this->answers->getAdult( [ (int)$revision->getId() ] )[(int)$revision->getId()] ?? null;
			if ( $answer !== null ) {
				return $answer;
			}
		}
		return null;
	}

	/**
	 * @param SMWDataItem $item
	 * @return string
	 */
	private static function text( SMWDataItem $item ): string {
		if ( $item instanceof SMWDIBlob ) {
			return trim( $item->getString() );
		}
		if ( $item instanceof SMWDINumber ) {
			return (string)$item->getNumber();
		}
		if ( $item instanceof DIWikiPage ) {
			return $item->getTitle() ? $item->getTitle()->getText() : '';
		}
		return trim( $item->getSerialization() );
	}
}
