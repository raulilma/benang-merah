<?php
// SPDX-License-Identifier: GPL-2.0-or-later

namespace MediaWiki\Extension\BenangMerah;

use MediaWiki\Extension\BenangMerah\Consent\CategorySetting;
use MediaWiki\Language\Language;
use MediaWiki\Title\NamespaceInfo;
use MediaWiki\Title\Title;
use Wikimedia\Message\MessageValue;

/**
 * Where a wiki keeps its proposal pages: the namespaces that hold them
 * ($wgBenangMerahProposalNamespaces) and, when the wiki names one, a category
 * they are in ($wgBenangMerahProposalCategory). Only those pages are
 * proposals. Any other page that carries the Wikithon property, such as a user
 * page that uses the response template, is neither exported, named nor quoted.
 *
 * A setting that names no namespace, a namespace this wiki does not have, or
 * a category without a page is a problem, as with the consent settings: no
 * proposal is used until it is fixed, so that a typo never lets every page in
 * or quietly keeps every proposal out.
 */
class ProposalPages {

	public const NAMESPACES_SETTING = '$wgBenangMerahProposalNamespaces';

	/** @var mixed */
	private $namespacesSetting;

	private ?CategorySetting $category;

	private NamespaceInfo $namespaceInfo;

	private Language $contentLanguage;

	/** @var array{0:int[],1:string[]}|null|false False until the setting is read */
	private $read = false;

	/**
	 * @param mixed $namespacesSetting The value of $wgBenangMerahProposalNamespaces
	 * @param CategorySetting|null $category The proposal category, or null when the
	 *  wiki names none ($wgBenangMerahProposalCategory)
	 * @param NamespaceInfo $namespaceInfo
	 * @param Language $contentLanguage
	 */
	public function __construct(
		$namespacesSetting,
		?CategorySetting $category,
		NamespaceInfo $namespaceInfo,
		Language $contentLanguage
	) {
		$this->namespacesSetting = $namespacesSetting;
		$this->category = $category;
		$this->namespaceInfo = $namespaceInfo;
		$this->contentLanguage = $contentLanguage;
	}

	/**
	 * @return int[] The namespaces that hold proposal pages, as the setting names them
	 */
	public function getNamespaces(): array {
		return $this->read()[0] ?? [];
	}

	/**
	 * @return Title|null The category proposal pages are in, when the wiki names one
	 */
	public function getCategory(): ?Title {
		return $this->category ? $this->category->getTitle() : null;
	}

	/**
	 * @return MessageValue[] What makes the settings unusable; empty when they are fine
	 */
	public function getProblems(): array {
		$problems = [];
		$read = $this->read();
		if ( $read === null ) {
			$problems[] = MessageValue::new( 'benangmerah-pages-error-list' )
				->plaintextParams( self::NAMESPACES_SETTING );
		} else {
			foreach ( $read[1] as $entry ) {
				$problems[] = MessageValue::new( 'benangmerah-pages-error-namespace' )
					->plaintextParams( self::NAMESPACES_SETTING, $entry );
			}
		}
		$problem = $this->category ? $this->category->getProblem() : null;
		if ( $problem ) {
			$problems[] = $problem;
		}
		return $problems;
	}

	/**
	 * Reads the category links of only the pages asked about, and only when the
	 * wiki names a category, so a view costs the same however many pages a wiki holds.
	 *
	 * @param Title[] $pages Pages, by any keys
	 * @return array<int,true> The ids of those that exist and are proposal pages
	 */
	public function getMembersAmong( array $pages ): array {
		$namespaces = $this->getNamespaces();
		$members = [];
		foreach ( $pages as $page ) {
			$id = $page->getArticleID();
			if ( $id > 0 && in_array( $page->getNamespace(), $namespaces, true ) ) {
				$members[$id] = true;
			}
		}
		if ( !$this->category || !$members ) {
			return $members;
		}
		return array_intersect_key( $members, $this->category->getMembersAmong( array_keys( $members ) ) );
	}

	/**
	 * @return array{0:int[],1:string[]}|null See ProposalRule::namespaces()
	 */
	private function read(): ?array {
		if ( $this->read === false ) {
			$this->read = ProposalRule::namespaces( $this->namespacesSetting, function ( $entry ): ?int {
				if ( is_int( $entry ) ) {
					// Special and Media hold no pages.
					return $entry >= 0 && $this->namespaceInfo->exists( $entry ) ? $entry : null;
				}
				// A name, in the wiki's language or the canonical English one, with
				// spaces or underscores; the main namespace is the empty name.
				$index = $this->contentLanguage->getNsIndex( str_replace( ' ', '_', trim( $entry ) ) );
				return is_int( $index ) && $index >= 0 ? $index : null;
			} );
		}
		return $this->read;
	}
}
