/*
 * SPDX-License-Identifier: GPL-2.0-or-later
 *
 * A wide table sits in a box that scrolls sideways on a narrow screen (see
 * ClustersRenderer::scrollBox). The box is a tab stop, so that it can be
 * scrolled with the keyboard. Where the table fits, as on a wide screen,
 * nothing scrolls, and the tab stop would only be one more stop on the way
 * through the page; so a box keeps its tab stop only while it can scroll.
 * Without JavaScript, every box keeps it.
 */
( function () {
	'use strict';

	function update( box ) {
		if ( box.scrollWidth > box.clientWidth ) {
			box.setAttribute( 'tabindex', '0' );
		} else {
			box.removeAttribute( 'tabindex' );
		}
	}

	mw.hook( 'wikipage.content' ).add( ( $content ) => {
		const boxes = Array.from( $content[ 0 ].querySelectorAll( '.ext-benangmerah-scroll' ) );
		if ( !boxes.length ) {
			return;
		}
		boxes.forEach( update );
		if ( !( 'ResizeObserver' in window ) ) {
			window.addEventListener( 'resize', () => boxes.forEach( update ) );
			return;
		}
		// The box changes size with the window, the table with its fonts.
		const observer = new ResizeObserver( ( entries ) => {
			entries.forEach( ( entry ) => update( entry.target.closest( '.ext-benangmerah-scroll' ) ) );
		} );
		boxes.forEach( ( box ) => {
			observer.observe( box );
			if ( box.firstElementChild ) {
				observer.observe( box.firstElementChild );
			}
		} );
	} );
}() );
