<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah\Export;

use Exception;
use MediaWiki\Extension\BenangMerah\Consent\ConsentRule;
use MediaWiki\Extension\BenangMerah\ProposalPolicy;
use MediaWiki\Extension\BenangMerah\ProposalRule;
use MediaWiki\Json\FormatJson;
use MediaWiki\Title\Title;
use SMW\DataValueFactory;
use SMW\DIProperty;
use SMW\DIWikiPage;
use SMW\Query\Language\SomeProperty;
use SMW\Query\Language\ThingDescription;
use SMW\Query\Language\ValueDescription;
use SMW\RequestOptions;
use SMW\SemanticData;
use SMW\Store;
use SMWDataItem;
use SMWDIBlob;
use SMWDIBoolean;
use SMWDINumber;
use SMWDITime;
use SMWDIUri;
use SMWQuery;
use stdClass;

/**
 * Reads response pages through Semantic MediaWiki and turns each one into a
 * record of the responses format (schema/responses.schema.json).
 *
 * The pages are found with the query [[<wikithon property>::<Wikithon id>]],
 * or [[<wikithon property>::+]] for every Wikithon. A page that ProposalPolicy
 * does not let the export use is skipped before any of its data is read, and
 * only counted, by the reason it was left out: one that is not a proposal page,
 * such as a user page that carries the property, the same way.
 *
 * A proposal is read from the revision ProposalPolicy chose: the one a
 * reviewer accepted, on a page that FlaggedRevs or Approved Revs reviews, and
 * the latest one elsewhere. Its words are what that revision's own text says
 * (RevisionData), not Semantic MediaWiki's data for the page, which may hold
 * another revision; so each record can name the page and the revision it was
 * read from, and a view can tell whether a proposal still says what the
 * engine screened. A property that Semantic MediaWiki records itself when it
 * stores a page, such as Creation date, is not in any revision's text and
 * comes from that data.
 *
 * Only class names that Semantic MediaWiki 5, 6 and 7 all provide are used.
 */
class ResponseExporter {

	private FieldMap $fieldMap;

	private ProposalPolicy $policy;

	private Store $store;

	private RevisionData $revisions;

	private bool $subobjects;

	private int $maxResults;

	/** @var array<string,DIProperty> */
	private array $properties = [];

	/**
	 * @param FieldMap $fieldMap
	 * @param ProposalPolicy $policy
	 * @param Store $store
	 * @param RevisionData $revisions Where accepted revisions are read
	 * @param int $maxResults The most pages one query may return ($smwgQMaxLimit)
	 * @param bool $subobjects Whether a subobject of a page may be a proposal
	 *  ($wgBenangMerahSubobjects). When not, the export leaves each one out.
	 */
	public function __construct(
		FieldMap $fieldMap,
		ProposalPolicy $policy,
		Store $store,
		RevisionData $revisions,
		int $maxResults,
		bool $subobjects = false
	) {
		$this->fieldMap = $fieldMap;
		$this->policy = $policy;
		$this->store = $store;
		$this->revisions = $revisions;
		$this->maxResults = $maxResults;
		$this->subobjects = $subobjects;
	}

	/**
	 * @param string|null $wikithon Only responses to this Wikithon, or null for all
	 * @return ExportResult
	 * @throws ExportException
	 */
	public function export( ?string $wikithon ): ExportResult {
		if ( $this->policy->getProblems() ) {
			// exportResponses.php says what is wrong before it gets here.
			throw new ExportException( 'A setting is not usable, so no response is exported.' );
		}
		$wikithonId = $wikithon === null ? null : $this->normaliseWikithon( $wikithon );
		$pages = $this->query( $wikithon );
		$decisions = $this->policy->decide( array_column( $pages, 1 ) );

		$records = [];
		$leftOut = [];
		$warnings = [];
		$pending = [];
		$counts = array_fill_keys( $this->getFieldNames(), 0 );
		foreach ( $pages as [ $page, $title ] ) {
			$pageId = $title->getPrefixedDBkey();
			$decision = $decisions[$title->getArticleID()] ?? null;
			if ( !$decision || !$decision->used ) {
				$leftOut[$decision ? $decision->reason : ConsentRule::LEFT_MISSING][$pageId] = true;
				continue;
			}
			$id = $page->getSubobjectName() === '' ? $pageId : $pageId . '#' . $page->getSubobjectName();
			if ( $id !== $pageId && !$this->subobjects ) {
				// Consent, the author and the review belong to the whole page, so each
				// proposal needs a page of its own.
				$leftOut[ProposalRule::LEFT_SUBOBJECT][$id] = true;
				continue;
			}
			if ( isset( $records[$id] ) ) {
				continue;
			}
			$data = $this->dataOf( $page, $decision->revision );
			if ( !$data ) {
				$leftOut[ProposalRule::LEFT_HIDDEN][$pageId] = true;
				continue;
			}
			if ( $wikithonId !== null && !in_array( $wikithonId,
				$this->texts( $data, $this->fieldMap->getWikithonProperty(), true, $page ), true )
			) {
				if ( $decision->pending ) {
					// Only an edit that waits for review makes it answer this Wikithon.
					$leftOut[ProposalRule::LEFT_UNREVIEWED][$pageId] = true;
				} else {
					$warnings[] = "$id answers another Wikithon in revision {$decision->revision}, " .
						"which Semantic MediaWiki has not stored yet, so it was not exported.";
				}
				continue;
			}
			$record = $this->buildRecord( $id, $data, $page, $wikithonId, $warnings );
			$record->url = $title->getCanonicalURL();
			// What a view checks before it quotes the proposal: still this revision.
			$record->page_id = $title->getArticleID();
			$record->revision_id = $decision->revision;
			$records[$id] = $record;
			if ( $decision->pending ) {
				$pending[$pageId] = true;
			}
			foreach ( $this->presentFields( $record ) as $field ) {
				$counts[$field]++;
			}
		}
		uksort( $records, 'strcmp' );
		foreach ( $leftOut as $reason => $titles ) {
			$titles = array_map( 'strval', array_keys( $titles ) );
			sort( $titles, SORT_STRING );
			$leftOut[$reason] = $titles;
		}
		return new ExportResult( array_values( $records ), $leftOut, $counts, $warnings, count( $pending ) );
	}

	/**
	 * The response pages that answer one Wikithon, or every Wikithon, as
	 * Semantic MediaWiki holds them, found with the query an export runs: the
	 * pages whose decisions export() looks at. A page with subobjects that
	 * answer is given once, as a page. It does not look at whether a page may
	 * be used or who may read it; the caller does.
	 *
	 * @param string|null $wikithon A Wikithon id, or null for every Wikithon
	 * @return Title[] Sorted by page
	 * @throws ExportException When the query cannot run, or matches more pages
	 *  than one query may return
	 */
	public function getPages( ?string $wikithon ): array {
		$pages = [];
		foreach ( $this->query( $wikithon ) as [ , $title ] ) {
			$pages[$title->getPrefixedDBkey()] ??= $title->hasFragment()
				? $title->createFragmentTarget( '' )
				: $title;
		}
		return array_values( $pages );
	}

	/**
	 * The Wikithons that response pages answer, as an export names them: for a
	 * page property, the prefixed title with underscores.
	 *
	 * @param int $limit The most to give
	 * @return string[] Sorted
	 * @throws ExportException When the Wikithon property in the field map is not usable
	 */
	public function getWikithons( int $limit ): array {
		$options = new RequestOptions();
		$options->limit = $limit;
		$options->sort = true;
		$wikithons = [];
		foreach ( $this->store->getPropertyValues(
			null, $this->property( $this->fieldMap->getWikithonProperty() ), $options
		) as $item ) {
			$id = self::toText( $item, true );
			if ( $id !== '' ) {
				$wikithons[$id] = true;
			}
		}
		$wikithons = array_map( 'strval', array_keys( $wikithons ) );
		sort( $wikithons, SORT_STRING );
		return $wikithons;
	}

	/**
	 * The pages that answer one Wikithon, or every Wikithon: each page, and each
	 * subobject of one, that holds the Wikithon property, sorted by page.
	 *
	 * @param string|null $wikithon
	 * @return array<array{0:DIWikiPage,1:Title}>
	 * @throws ExportException
	 */
	private function query( ?string $wikithon ): array {
		$wikithonProperty = $this->property( $this->fieldMap->getWikithonProperty() );
		$condition = $wikithon === null
			? new ThingDescription()
			: new ValueDescription( $this->parseValue( $wikithonProperty, $wikithon ), $wikithonProperty );
		$query = new SMWQuery( new SomeProperty( $wikithonProperty, $condition ) );
		$query->setLimit( $this->maxResults, false );
		$query->setOffset( 0 );
		// Sort by page, so the same wiki gives the same file.
		$query->setSortKeys( [ '' => 'ASC' ] );
		$query->setOption( SMWQuery::NO_CACHE, true );
		$query->setOption( SMWQuery::NO_DEPENDENCY_TRACE, true );
		$result = $this->store->getQueryResult( $query );
		$errors = array_merge( $query->getErrors(), $result->getErrors() );
		if ( $errors ) {
			throw new ExportException( 'Semantic MediaWiki could not run the query: ' . implode( '; ',
				array_map( static fn ( $e ) => is_string( $e ) ? $e : FormatJson::encode( $e ), $errors ) ) );
		}
		if ( $result->hasFurtherResults() ) {
			throw new ExportException( "More than {$this->maxResults} pages match, which is the most one " .
				'Semantic MediaWiki query may return. Raise $smwgQMaxLimit, or export one Wikithon at a time ' .
				'with --wikithon.' );
		}
		$pages = [];
		foreach ( $result->getResults() as $page ) {
			$title = $page instanceof DIWikiPage ? $page->getTitle() : null;
			if ( $title ) {
				$pages[] = [ $page, $title ];
			}
		}
		return $pages;
	}

	/**
	 * The words of one response page, read as an export reads them. This is
	 * where Special:BenangMerah takes the words it quotes, each time it shows
	 * them, so a result never needs a copy. It does not look at whether the page
	 * may be used or who may read it; the caller does.
	 *
	 * @param Title $page A response page, or a subobject of one as "Page#name"
	 * @param int $revision The revision of the page to read, as ProposalPolicy chose it
	 * @return array<string,string> Language code => text, in the order of the
	 *  field map, for the languages that have text; none when the revision cannot
	 *  be read
	 * @throws ExportException When a property in the field map is not usable
	 */
	public function readTexts( Title $page, int $revision ): array {
		$item = DIWikiPage::newFromTitle( $page );
		$data = $this->dataOf( $item, $revision );
		return $data ? $this->languageTexts( $data, $this->fieldMap->getTextProperties(), $item ) : [];
	}

	/**
	 * The titles of one response page, read as an export reads them. The
	 * reading box on a proposal's page shows them. Like readTexts, it does not
	 * look at whether the page may be used or who may read it; the caller does.
	 *
	 * @param Title $page A response page
	 * @param int $revision As for readTexts()
	 * @return array<string,string> Language code => title, in the order of the
	 *  field map, for the languages that have one
	 * @throws ExportException When a property in the field map is not usable
	 */
	public function readTitles( Title $page, int $revision ): array {
		$item = DIWikiPage::newFromTitle( $page );
		$data = $this->dataOf( $item, $revision );
		return $data ? $this->languageTexts( $data, $this->fieldMap->getTitleProperties(), $item ) : [];
	}

	/**
	 * Turn a Wikithon id into the form an export writes: for a page property,
	 * the prefixed title with underscores, as in "Wikithon:Sampah_Upacara".
	 *
	 * @param string $wikithon
	 * @return string
	 * @throws ExportException When the value does not fit the property
	 */
	public function normaliseWikithon( string $wikithon ): string {
		$property = $this->property( $this->fieldMap->getWikithonProperty() );
		return self::toText( $this->parseValue( $property, $wikithon ), true );
	}

	/**
	 * The question file the engine reads with --wikithon, from what the wiki
	 * knows about one Wikithon: its id, as the records name it; its question,
	 * in each language of "question" in the field map that the Wikithon page
	 * holds; and the address of that page. It leaves out "source": the wiki
	 * cannot tell a real Wikithon from a test, and a file written by hand can
	 * say "synthetic".
	 *
	 * @param string $wikithon
	 * @return array{0:stdClass,1:string[]} The question file's object, and
	 *  warnings about what it lacks
	 * @throws ExportException When the value does not fit the Wikithon property
	 */
	public function describeWikithon( string $wikithon ): array {
		$item = $this->parseValue( $this->property( $this->fieldMap->getWikithonProperty() ), $wikithon );
		$id = self::toText( $item, true );
		$described = (object)[ 'id' => $id, 'question' => (object)[] ];
		$properties = $this->fieldMap->getQuestionProperties();
		$title = $item instanceof DIWikiPage ? $item->getTitle() : null;
		if ( !$title ) {
			return [ $described, [ "The Wikithon property \"{$this->fieldMap->getWikithonProperty()}\" " .
				'is not of type Page, so there is no Wikithon page to read the question from, and the ' .
				'question file holds none. Write the file by hand instead.' ] ];
		}
		if ( !$title->exists() ) {
			return [ $described, [ "There is no page {$title->getPrefixedText()}, so the question file " .
				'holds no question. Create the page with its question, or write the file by hand.' ] ];
		}
		$question = $this->languageTexts( $this->store->getSemanticData( $item ), $properties );
		$described->question = (object)$question;
		$described->url = $title->getCanonicalURL();
		if ( $question ) {
			return [ $described, [] ];
		}
		if ( !$properties ) {
			return [ $described, [ '"question" in $wgBenangMerahFieldMap names no property, so the question ' .
				'file holds no question. Name the properties of the Wikithon page that hold it, or write ' .
				'the file by hand.' ] ];
		}
		$names = implode( ', ', array_map( static fn ( $name ) => "\"$name\"", $properties ) );
		return [ $described, [ "{$title->getPrefixedText()} holds no question in the properties $names, " .
			'so the question file holds none. Store the question there, or write the file by hand.' ] ];
	}

	/**
	 * @param DIWikiPage $page A response page, or a subobject of one
	 * @param int $revision The revision of the page to read
	 * @return SemanticData|null What that revision's text says, for the page or the
	 *  subobject, or null when it cannot be read
	 */
	private function dataOf( DIWikiPage $page, int $revision ): ?SemanticData {
		$title = $page->getTitle();
		$data = $title && $revision > 0 ? $this->revisions->get( $title->createFragmentTarget( '' ), $revision ) : null;
		if ( $data && $page->getSubobjectName() !== '' ) {
			$data = $data->findSubSemanticData( $page->getSubobjectName() );
		}
		return $data instanceof SemanticData ? $data : null;
	}

	/**
	 * @return string[] Every field the field map asks for, as named in the counts
	 */
	public function getFieldNames(): array {
		$names = [ 'wikithon' ];
		if ( $this->fieldMap->getCreatedProperty() !== null ) {
			$names[] = 'created';
		}
		foreach ( array_keys( $this->fieldMap->getTitleProperties() ) as $language ) {
			$names[] = "title.$language";
		}
		foreach ( array_keys( $this->fieldMap->getTextProperties() ) as $language ) {
			$names[] = "text.$language";
		}
		foreach ( array_keys( $this->fieldMap->getMetaProperties() ) as $key ) {
			$names[] = "meta.$key";
		}
		return $names;
	}

	/**
	 * @param string $id
	 * @param SemanticData $data
	 * @param DIWikiPage|null $stored See values()
	 * @param string|null $wikithonId The Wikithon asked for, if any
	 * @param string[] &$warnings
	 * @return stdClass
	 */
	private function buildRecord(
		string $id,
		SemanticData $data,
		?DIWikiPage $stored,
		?string $wikithonId,
		array &$warnings
	): stdClass {
		$record = new stdClass;
		$record->id = $id;
		if ( $wikithonId === null ) {
			$values = array_unique( $this->texts( $data, $this->fieldMap->getWikithonProperty(), true, $stored ) );
			sort( $values, SORT_STRING );
			$wikithonId = $values[0] ?? '';
			if ( count( $values ) > 1 ) {
				$warnings[] = "$id names " . count( $values ) . " Wikithons; it is exported once, for $wikithonId.";
			}
		}
		$record->wikithon = $wikithonId;

		$titles = $this->languageTexts( $data, $this->fieldMap->getTitleProperties(), $stored );
		if ( $titles ) {
			$record->title = (object)$titles;
		}
		// Required by the schema even when a response has no text: the engine
		// flags it as empty instead of losing it.
		$record->text = (object)$this->languageTexts( $data, $this->fieldMap->getTextProperties(), $stored );

		$createdProperty = $this->fieldMap->getCreatedProperty();
		if ( $createdProperty !== null ) {
			foreach ( $this->values( $data, $createdProperty, $stored ) as $item ) {
				$created = $item instanceof SMWDITime ? self::toDateTime( $item ) : null;
				if ( $created !== null ) {
					$record->created = $created;
					break;
				}
			}
		}

		$meta = [];
		foreach ( $this->fieldMap->getMetaProperties() as $key => $property ) {
			$values = array_map( [ self::class, 'toJsonValue' ], $this->values( $data, $property, $stored ) );
			if ( count( $values ) === 1 ) {
				$meta[$key] = $values[0];
			} elseif ( $values ) {
				$meta[$key] = $values;
			}
		}
		if ( $meta ) {
			$record->meta = (object)$meta;
		}
		return $record;
	}

	/**
	 * @param stdClass $record
	 * @return string[]
	 */
	private function presentFields( stdClass $record ): array {
		$fields = [];
		if ( $record->wikithon !== '' ) {
			$fields[] = 'wikithon';
		}
		if ( isset( $record->created ) ) {
			$fields[] = 'created';
		}
		foreach ( [ 'title', 'text', 'meta' ] as $group ) {
			foreach ( array_keys( (array)( $record->$group ?? [] ) ) as $key ) {
				$fields[] = "$group.$key";
			}
		}
		return $fields;
	}

	/**
	 * @param SemanticData $data
	 * @param array<string,string> $properties Language code => property
	 * @param DIWikiPage|null $stored See values()
	 * @return array<string,string> Language code => text, for the languages that have text
	 */
	private function languageTexts( SemanticData $data, array $properties, ?DIWikiPage $stored = null ): array {
		$texts = [];
		foreach ( $properties as $language => $property ) {
			// Several values (a form with repeated fields) are all kept.
			$text = implode( "\n\n", $this->texts( $data, $property, false, $stored ) );
			if ( $text !== '' ) {
				$texts[$language] = $text;
			}
		}
		return $texts;
	}

	/**
	 * @param SemanticData $data
	 * @param string $property
	 * @param bool $pageAsId
	 * @param DIWikiPage|null $stored See values()
	 * @return string[] Non-empty values, trimmed
	 */
	private function texts( SemanticData $data, string $property, bool $pageAsId, ?DIWikiPage $stored = null ): array {
		$texts = [];
		foreach ( $this->values( $data, $property, $stored ) as $item ) {
			$text = trim( self::toText( $item, $pageAsId ) );
			if ( $text !== '' ) {
				$texts[] = $text;
			}
		}
		return $texts;
	}

	/**
	 * @param SemanticData $data
	 * @param string $property
	 * @param DIWikiPage|null $stored When $data is what one revision's text says, the
	 *  page it is of: a property that Semantic MediaWiki records itself when it stores
	 *  a page, such as Creation date, is in no revision's text, so it is read from
	 *  Semantic MediaWiki's data for that page instead
	 * @return SMWDataItem[]
	 */
	private function values( SemanticData $data, string $property, ?DIWikiPage $stored = null ): array {
		$property = $this->property( $property );
		$values = array_values( $data->getPropertyValues( $property ) );
		if ( !$values && $stored && !$property->isUserDefined() ) {
			$values = array_values( $this->store->getPropertyValues( $stored, $property ) );
		}
		return $values;
	}

	/**
	 * @param string $label
	 * @return DIProperty
	 * @throws ExportException
	 */
	private function property( string $label ): DIProperty {
		if ( !isset( $this->properties[$label] ) ) {
			try {
				$this->properties[$label] = DIProperty::newFromUserLabel( $label );
			} catch ( Exception $e ) {
				throw new ExportException( "\"$label\" is not a usable property name: {$e->getMessage()}" );
			}
		}
		return $this->properties[$label];
	}

	/**
	 * @param DIProperty $property
	 * @param string $value
	 * @return SMWDataItem
	 * @throws ExportException
	 */
	private function parseValue( DIProperty $property, string $value ): SMWDataItem {
		$dataValue = DataValueFactory::getInstance()->newDataValueByProperty( $property, $value );
		if ( !$dataValue->isValid() ) {
			throw new ExportException( "\"$value\" is not a valid value of the property " .
				"\"{$property->getLabel()}\"." );
		}
		return $dataValue->getDataItem();
	}

	/**
	 * @param SMWDataItem $item
	 * @param bool $pageAsId Write a page as "Namespace:Title_with_underscores"
	 * @return string
	 */
	private static function toText( SMWDataItem $item, bool $pageAsId ): string {
		if ( $item instanceof SMWDIBlob ) {
			return $item->getString();
		}
		if ( $item instanceof DIWikiPage ) {
			$title = $item->getTitle();
			if ( !$title ) {
				return '';
			}
			return $pageAsId ? $title->getPrefixedDBkey() : $title->getPrefixedText();
		}
		if ( $item instanceof SMWDITime ) {
			return self::toDateTime( $item ) ?? '';
		}
		if ( $item instanceof SMWDIUri ) {
			return $item->getURI();
		}
		if ( $item instanceof SMWDINumber ) {
			return (string)$item->getNumber();
		}
		if ( $item instanceof SMWDIBoolean ) {
			return $item->getBoolean() ? 'true' : 'false';
		}
		return $item->getSerialization();
	}

	/**
	 * @param SMWDataItem $item
	 * @return string|int|float|bool
	 */
	private static function toJsonValue( SMWDataItem $item ) {
		if ( $item instanceof SMWDINumber ) {
			return $item->getNumber();
		}
		if ( $item instanceof SMWDIBoolean ) {
			return $item->getBoolean();
		}
		return self::toText( $item, false );
	}

	/**
	 * Semantic MediaWiki keeps dates in UTC (a written offset such as +07:00
	 * is applied when the value is saved), so the result ends in Z. A date
	 * without a time reads as midnight UTC; a year or a month alone is not a
	 * date-time and is left out.
	 *
	 * @param SMWDITime $time
	 * @return string|null RFC 3339 date-time
	 */
	private static function toDateTime( SMWDITime $time ): ?string {
		if ( $time->getPrecision() < SMWDITime::PREC_YMD ) {
			return null;
		}
		$time = $time->getForCalendarModel( SMWDITime::CM_GREGORIAN );
		$timestamp = $time->getMwTimestamp( TS_ISO_8601 );
		return is_string( $timestamp ) ? $timestamp : null;
	}
}
