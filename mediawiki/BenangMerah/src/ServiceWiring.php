<?php
// SPDX-License-Identifier: GPL-2.0-or-later

use MediaWiki\Extension\BenangMerah\Clusters\ClustersValidator;
use MediaWiki\Extension\BenangMerah\Clusters\SchemaValidator;
use MediaWiki\Extension\BenangMerah\Consent\AgeBands;
use MediaWiki\Extension\BenangMerah\Consent\CategorySetting;
use MediaWiki\Extension\BenangMerah\Consent\ConsentHistory;
use MediaWiki\Extension\BenangMerah\Consent\ConsentLog;
use MediaWiki\Extension\BenangMerah\Consent\ConsentPolicy;
use MediaWiki\Extension\BenangMerah\Consent\GuardianRecord;
use MediaWiki\Extension\BenangMerah\Consent\RevisionAnswers;
use MediaWiki\Extension\BenangMerah\Consent\WaitingList;
use MediaWiki\Extension\BenangMerah\CurationService;
use MediaWiki\Extension\BenangMerah\DecisionCache;
use MediaWiki\Extension\BenangMerah\Export\FieldMap;
use MediaWiki\Extension\BenangMerah\Export\ResponseExporter;
use MediaWiki\Extension\BenangMerah\Export\RevisionData;
use MediaWiki\Extension\BenangMerah\MovedPages;
use MediaWiki\Extension\BenangMerah\ProposalLookup;
use MediaWiki\Extension\BenangMerah\ProposalPages;
use MediaWiki\Extension\BenangMerah\ProposalPolicy;
use MediaWiki\Extension\BenangMerah\ReadingIndex;
use MediaWiki\Extension\BenangMerah\ReviewedRevisions;
use MediaWiki\Extension\BenangMerah\ScreeningReasons;
use MediaWiki\Extension\BenangMerah\WikithonPages;
use MediaWiki\Logger\LoggerFactory;
use MediaWiki\MainConfigNames;
use MediaWiki\MediaWikiServices;
use MediaWiki\Registration\ExtensionRegistry;
use SMW\StoreFactory;
use Wikimedia\ObjectCache\WANObjectCache;

/**
 * What reads response pages as exportResponses.php does: through Semantic
 * MediaWiki and the field map. Null without Semantic MediaWiki, or with a
 * field map that cannot be used, which the log then names.
 */
$newExporter = static function ( MediaWikiServices $services ): ?ResponseExporter {
	if ( !ExtensionRegistry::getInstance()->isLoaded( 'SemanticMediaWiki' ) ) {
		return null;
	}
	try {
		return new ResponseExporter(
			new FieldMap( (array)$services->getMainConfig()->get( 'BenangMerahFieldMap' ) ),
			$services->get( 'BenangMerah.ProposalPolicy' ),
			StoreFactory::getStore(),
			$services->get( 'BenangMerah.RevisionData' ),
			(int)( $GLOBALS['smwgQMaxLimit'] ?? 10000 ),
			(bool)$services->getMainConfig()->get( 'BenangMerahSubobjects' )
		);
	} catch ( InvalidArgumentException $e ) {
		LoggerFactory::getInstance( 'BenangMerah' )->warning(
			'$wgBenangMerahFieldMap: {message}', [ 'message' => $e->getMessage() ]
		);
		return null;
	}
};

/** @phpcs-require-sorted-array */
return [
	'BenangMerah.AgeBands' => static function ( MediaWikiServices $services ): AgeBands {
		$property = $services->getMainConfig()->get( 'BenangMerahAgeBandProperty' );
		return new AgeBands(
			// Without Semantic MediaWiki, or a property to read, no revision gives an age band.
			ExtensionRegistry::getInstance()->isLoaded( 'SemanticMediaWiki' ) && is_string( $property )
				&& trim( $property ) !== '' ? trim( $property ) : null,
			$services->get( 'BenangMerah.RevisionAnswers' ),
			$services->get( 'BenangMerah.ConsentHistory' ),
			$services->getRevisionLookup()
		);
	},

	'BenangMerah.ClustersValidator' => static function ( MediaWikiServices $services ): ClustersValidator {
		return new ClustersValidator( new SchemaValidator( dirname( __DIR__ ) . '/schema/clusters.schema.json' ) );
	},

	'BenangMerah.ConsentHistory' => static function ( MediaWikiServices $services ): ConsentHistory {
		return new ConsentHistory(
			$services->getConnectionProvider(),
			$services->getRevisionLookup(),
			$services->getRevisionRenderer(),
			$services->getMainWANObjectCache(),
			LoggerFactory::getInstance( 'BenangMerah' ),
			$services->get( 'BenangMerah.RevisionAnswers' ),
			$services->getUserNameUtils()
		);
	},

	'BenangMerah.ConsentLog' => static function ( MediaWikiServices $services ): ConsentLog {
		return new ConsentLog( $services->getConnectionProvider(), $services->get( 'BenangMerah.DecisionCache' ) );
	},

	'BenangMerah.ConsentPolicy' => static function ( MediaWikiServices $services ): ConsentPolicy {
		$config = $services->getMainConfig();
		return new ConsentPolicy(
			$config->get( 'BenangMerahConsentMode' ),
			new CategorySetting(
				'$wgBenangMerahConsentCategory',
				$config->get( 'BenangMerahConsentCategory' ),
				$services->getTitleFactory(),
				$services->getConnectionProvider(),
				$services->getLinksMigration()
			),
			new CategorySetting(
				'$wgBenangMerahOptOutCategory',
				$config->get( 'BenangMerahOptOutCategory' ),
				$services->getTitleFactory(),
				$services->getConnectionProvider(),
				$services->getLinksMigration()
			),
			$services->get( 'BenangMerah.ConsentLog' ),
			$services->get( 'BenangMerah.ConsentHistory' )
		);
	},

	'BenangMerah.CurationService' => static function ( MediaWikiServices $services ): CurationService {
		return new CurationService(
			$services->get( 'BenangMerah.WikithonPages' ),
			$services->getWikiPageFactory(),
			$services->getMessageFormatterFactory()->getTextFormatter(
				$services->getContentLanguage()->getCode()
			),
			$services->getReadOnlyMode(),
			(int)$services->getMainConfig()->get( MainConfigNames::MaxArticleSize ),
			$services->get( 'BenangMerah.ProposalLookup' ),
			$services->get( 'BenangMerah.ScreeningReasons' )
		);
	},

	'BenangMerah.DecisionCache' => static function ( MediaWikiServices $services ): DecisionCache {
		$config = $services->getMainConfig();
		$registry = ExtensionRegistry::getInstance();
		$logger = LoggerFactory::getInstance( 'BenangMerah' );
		$setting = static fn ( string $name ) => $config->has( $name ) ? $config->get( $name ) : null;
		// Where FlaggedRevs reviews only the pages a reviewer protected
		// ($wgFlaggedRevsProtection), that protection can expire and let a page's
		// latest revision be used, and nothing tells of it: nothing is kept there.
		$cache = null;
		if ( !( $registry->isLoaded( 'FlaggedRevs' ) && $setting( 'FlaggedRevsProtection' ) ) ) {
			try {
				// The database, whatever $wgMainCacheType is, so that what a maintenance
				// script or a job purges is what web requests read.
				$cache = new WANObjectCache( [
					'cache' => $services->getObjectCacheFactory()->getInstance( CACHE_DB ),
					'logger' => $logger,
				] );
			} catch ( InvalidArgumentException $e ) {
				$logger->warning(
					'No database cache to keep decisions in: {message}', [ 'message' => $e->getMessage() ]
				);
			}
		}
		return new DecisionCache(
			$cache,
			$services->get( 'BenangMerah.ReadingIndex' ),
			$services->getConnectionProvider(),
			$services->getJobQueueGroup(),
			$logger,
			// What decides, besides the wiki's pages: this version of Benang Merah, the
			// extensions that review pages and Semantic MediaWiki, and the settings of
			// all of them and of MediaWiki that decide (see DecisionCache::SETTINGS).
			DecisionCache::settingsHash(
				$setting,
				static fn ( string $name ) => $GLOBALS[$name] ?? null,
				$registry->getAllThings()['BenangMerah']['version'] ?? '',
				array_values( array_filter(
					[ ...ReviewedRevisions::EXTENSIONS, 'SemanticMediaWiki' ], [ $registry, 'isLoaded' ]
				) )
			),
			// Only a web request keeps what it decides, told from a job runner or a
			// maintenance script as MediaWiki tells them apart, and only while it is
			// young, which PHP tells from when the request began.
			DecisionCache::mayKeep( MW_ENTRY_POINT, defined( 'MEDIAWIKI_JOB_RUNNER' ), PHP_SAPI ),
			(float)( $_SERVER['REQUEST_TIME_FLOAT'] ?? microtime( true ) )
		);
	},

	'BenangMerah.MovedPages' => static function ( MediaWikiServices $services ): MovedPages {
		return new MovedPages( $services->getConnectionProvider(), $services->getTitleFactory() );
	},

	'BenangMerah.ProposalLookup' => static function (
		MediaWikiServices $services
	) use ( $newExporter ): ProposalLookup {
		// Views read the words of proposals where exportResponses.php does. Without
		// Semantic MediaWiki, they quote nobody.
		return new ProposalLookup(
			$services->get( 'BenangMerah.ProposalPolicy' ),
			$services->get( 'BenangMerah.MovedPages' ),
			$services->getLinkBatchFactory(),
			$services->getTitleFactory(),
			$services->getPageStore(),
			$services->getRevisionLookup(),
			$newExporter( $services ),
			LoggerFactory::getInstance( 'BenangMerah' ),
			(bool)$services->getMainConfig()->get( 'BenangMerahSubobjects' ),
			$services->get( 'BenangMerah.DecisionCache' )
		);
	},

	'BenangMerah.ProposalPolicy' => static function ( MediaWikiServices $services ): ProposalPolicy {
		$config = $services->getMainConfig();
		$category = $config->get( 'BenangMerahProposalCategory' );
		$registry = ExtensionRegistry::getInstance();
		return new ProposalPolicy(
			new ProposalPages(
				$config->get( 'BenangMerahProposalNamespaces' ),
				// No category, the default, leaves the namespaces to say which pages are proposals.
				$category === null || $category === false || $category === '' ? null : new CategorySetting(
					'$wgBenangMerahProposalCategory',
					$category,
					$services->getTitleFactory(),
					$services->getConnectionProvider(),
					$services->getLinksMigration()
				),
				$services->getNamespaceInfo(),
				$services->getContentLanguage()
			),
			$services->get( 'BenangMerah.ConsentPolicy' ),
			new ReviewedRevisions(
				array_filter( ReviewedRevisions::EXTENSIONS, [ $registry, 'isLoaded' ] ),
				$services->getConnectionProvider(),
				LoggerFactory::getInstance( 'BenangMerah' )
			),
			new GuardianRecord(
				$config->get( 'BenangMerahGuardianRecord' ),
				$services->get( 'BenangMerah.ConsentLog' ),
				$services->get( 'BenangMerah.AgeBands' )
			)
		);
	},

	'BenangMerah.ReadingIndex' => static function ( MediaWikiServices $services ): ReadingIndex {
		return new ReadingIndex( $services->getConnectionProvider(), $services->getTitleFactory() );
	},

	'BenangMerah.RevisionAnswers' => static function ( MediaWikiServices $services ): RevisionAnswers {
		return new RevisionAnswers( $services->getConnectionProvider(), $services->get( 'BenangMerah.DecisionCache' ) );
	},

	'BenangMerah.RevisionData' => static function ( MediaWikiServices $services ): RevisionData {
		return new RevisionData(
			$services->getRevisionLookup(),
			$services->getParserOutputAccess(),
			$services->getWikiPageFactory(),
			LoggerFactory::getInstance( 'BenangMerah' )
		);
	},

	'BenangMerah.ScreeningReasons' => static function ( MediaWikiServices $services ): ScreeningReasons {
		return new ScreeningReasons( $services->getConnectionProvider() );
	},

	'BenangMerah.WaitingList' => static function ( MediaWikiServices $services ) use ( $newExporter ): WaitingList {
		return new WaitingList( $services->get( 'BenangMerah.ProposalPolicy' ), $newExporter( $services ) );
	},

	'BenangMerah.WikithonPages' => static function ( MediaWikiServices $services ): WikithonPages {
		return new WikithonPages(
			$services->getRevisionLookup(),
			$services->getConnectionProvider(),
			$services->getTitleFactory(),
			$services->get( 'BenangMerah.ClustersValidator' ),
			// The object cache, or the database where a wiki has none, as for the parser cache.
			$services->getObjectCacheFactory()->getInstance( CACHE_ANYTHING )
		);
	},
];
