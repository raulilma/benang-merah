<?php
// SPDX-License-Identifier: GPL-2.0-or-later

use MediaWiki\Extension\BenangMerah\Clusters\ClustersValidator;
use MediaWiki\Extension\BenangMerah\Clusters\SchemaValidator;
use MediaWiki\Extension\BenangMerah\CurationService;
use MediaWiki\Extension\BenangMerah\OptOut;
use MediaWiki\Extension\BenangMerah\WikithonPages;
use MediaWiki\MediaWikiServices;

/** @phpcs-require-sorted-array */
return [
	'BenangMerah.ClustersValidator' => static function ( MediaWikiServices $services ): ClustersValidator {
		return new ClustersValidator( new SchemaValidator( dirname( __DIR__ ) . '/schema/clusters.schema.json' ) );
	},

	'BenangMerah.CurationService' => static function ( MediaWikiServices $services ): CurationService {
		return new CurationService(
			$services->get( 'BenangMerah.WikithonPages' ),
			$services->getWikiPageFactory(),
			$services->getMessageFormatterFactory()->getTextFormatter(
				$services->getContentLanguage()->getCode()
			)
		);
	},

	'BenangMerah.OptOut' => static function ( MediaWikiServices $services ): OptOut {
		return new OptOut(
			(string)$services->getMainConfig()->get( 'BenangMerahOptOutCategory' ),
			$services->getTitleFactory()
		);
	},

	'BenangMerah.WikithonPages' => static function ( MediaWikiServices $services ): WikithonPages {
		return new WikithonPages(
			$services->getRevisionLookup(),
			$services->getConnectionProvider(),
			$services->getTitleFactory()
		);
	},
];
