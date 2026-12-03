<?php
/**
 * Plugin Name: Link Blocks (rule-based internal link blocks)
 * Description: Four template blocks as shortcodes: [lb_related], [lb_topic_card], [lb_siblings], [lb_mentions].
 * Version:     1.0.0
 * Author:      Lazarina Stoy, MLforSEO Academy
 * License:     MIT
 *
 * ---------------------------------------------------------------------------------------------
 * INSTALL
 *   1. Edit your topic cards in lb_default_card_items() below (items with an empty url are ignored).
 *   2. Upload this file to wp-content/mu-plugins/link-blocks.php (create the mu-plugins folder if
 *      it does not exist). Must-use plugins load on their own: there is nothing to activate.
 *   3. Place the shortcodes:
 *      - Block theme:   Appearance > Editor > Templates > Single Posts > add a Shortcode block.
 *      - Classic theme: in single.php (child theme), echo do_shortcode( '[lb_related]' );
 *      - One post only: a Shortcode block inside that post.
 *   4. Purge your page cache and check a few posts.
 *
 * UNDO
 *   Remove the shortcodes from your templates, then delete this file. That is all: the plugin adds
 *   no tables and no options. Cached lists are transients that expire on their own. Shortcodes you
 *   forget to remove will show as plain text, e.g. "[lb_related]". The post meta written by
 *   build_mentions.py stays (unused) until you delete it:
 *      wp eval "delete_post_meta_by_key('_lb_mentions'); delete_post_meta_by_key('_lb_card');"
 *
 * SHORTCODES (full reference in README.md)
 *   [lb_related count="3" post_type="post" taxonomy="category" top_up="post_tag" heading="Related reading"]
 *   [lb_topic_card eyebrow="Recommended next" item=""]
 *   [lb_siblings taxonomy="category" limit="9" heading="More in {term}" all_url=""]
 *   [lb_mentions meta_key="_lb_mentions" heading="Where {title} shows up" max="6"]
 *   Every shortcode also takes id="123" to render for a post other than the current one.
 *
 * FILTERS
 *   lb_card_items            the topic card items (see lb_default_card_items)
 *   lb_card_taxonomies       taxonomies whose term names are checked for card keywords
 *   lb_meta_post_types       post types that get _lb_card and _lb_mentions in the REST API
 *   lb_mentions_labels       group key => heading for [lb_mentions]
 *   lb_auto_append           return true to add [lb_related] to the end of single posts
 *   lb_auto_append_post_types, lb_auto_append_atts
 *   lb_primary_term          choose the term [lb_siblings] uses
 *   lb_cache_ttl             seconds a list is cached (default 6 hours, 0 = no cache)
 *   lb_css                   the small default stylesheet (return '' to drop it)
 * ---------------------------------------------------------------------------------------------
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

/* =============================================================================================
 * 1. YOUR TOPIC CARDS: edit this array (or filter it with lb_card_items).
 *
 * Each item: key => title, url, blurb, keywords[].
 * - The key is what you type into the _lb_card override field (e.g. "internal-linking").
 *   Use "none" as the override to hide the card on one post.
 * - Order matters. The card picks the FIRST item whose keyword is in the post title; if none,
 *   the first item whose keyword is in the post's category or tag names; if none, "default".
 * - Keywords match whole words, case-insensitive ("link" does not match "linkedin").
 * - An item with an empty url is skipped, so nothing shows until you fill in your own pages.
 * ============================================================================================= */
function lb_default_card_items() {
	return array(
		'internal-linking' => array(
			'title'    => 'The internal linking playbook',
			'url'      => '', // e.g. home_url( '/internal-linking-guide/' )
			'blurb'    => 'How to find the pages that need links, choose anchors and keep it tidy.',
			'keywords' => array( 'internal link', 'internal links', 'internal linking', 'anchor text', 'orphan pages', 'site architecture' ),
		),
		'keyword-research' => array(
			'title'    => 'Keyword research, start to finish',
			'url'      => '',
			'blurb'    => 'From seed list to clustered, intent-labelled keyword map.',
			'keywords' => array( 'keyword', 'keywords', 'search intent', 'serp', 'query', 'queries' ),
		),
		'technical' => array(
			'title'    => 'Technical SEO checklist',
			'url'      => '',
			'blurb'    => 'Crawling, indexing and rendering, one check at a time.',
			'keywords' => array( 'crawl', 'crawling', 'indexing', 'robots.txt', 'sitemap', 'canonical' ),
		),
		'default' => array( // shown when nothing above matches; delete it to show no card instead
			'title'    => 'Get the newsletter',
			'url'      => '',
			'blurb'    => 'One practical idea a week, straight to your inbox.',
			'keywords' => array(),
		),
	);
}

/** Post types that expose _lb_card and _lb_mentions to the REST API (for build_mentions.py). */
function lb_meta_post_types() {
	return (array) apply_filters( 'lb_meta_post_types', array( 'post', 'page' ) );
}

/* =============================================================================================
 * 2. Shared helpers
 * ============================================================================================= */

/** The post a block is about: id="" attribute, else the post in the loop, else the queried post. */
function lb_post_id( $id = 0 ) {
	$id = absint( $id );
	if ( ! $id ) {
		$id = (int) get_the_ID();
	}
	if ( ! $id && is_singular() ) {
		$id = (int) get_queried_object_id();
	}
	return $id;
}

/**
 * Cache a list of post IDs in a transient keyed by post id + its modified time + the arguments,
 * so editing the post refreshes its own lists. Other new posts show up when the cache expires.
 */
function lb_cached_ids( $name, $id, $args, $build ) {
	$ttl = (int) apply_filters( 'lb_cache_ttl', 6 * HOUR_IN_SECONDS );
	if ( $ttl <= 0 ) {
		return array_map( 'intval', (array) call_user_func( $build ) );
	}
	$key = 'lb_' . $name . '_' . $id . '_' . md5( wp_json_encode( $args ) . '|' . get_post_modified_time( 'U', true, $id ) );
	$ids = get_transient( $key );
	if ( is_array( $ids ) ) {
		return $ids;
	}
	$ids = array_map( 'intval', (array) call_user_func( $build ) );
	set_transient( $key, $ids, $ttl );
	return $ids;
}

/** Turn cached IDs into {title,url}: published, viewable, not password-protected, never the current post. */
function lb_items_from_ids( $ids, $current ) {
	if ( ! $ids ) {
		return array();
	}
	if ( function_exists( '_prime_post_caches' ) ) {
		_prime_post_caches( $ids, false, false ); // one query instead of one per post
	}
	$items = array();
	foreach ( $ids as $pid ) {
		$pid = (int) $pid;
		$p   = get_post( $pid );
		if ( ! $p || $pid === (int) $current || 'publish' !== $p->post_status || '' !== $p->post_password || ! is_post_type_viewable( $p->post_type ) ) {
			continue;
		}
		$items[] = array( 'title' => get_the_title( $p ), 'url' => get_permalink( $p ) );
	}
	return $items;
}

/** Plain text for headings and anchors: strip tags, decode entities (esc_html encodes again). */
function lb_text( $s ) {
	return trim( html_entity_decode( wp_strip_all_tags( (string) $s ), ENT_QUOTES, 'UTF-8' ) );
}

/** One <ul> of links. */
function lb_list( $items ) {
	$li = '';
	foreach ( $items as $it ) {
		$li .= '<li><a href="' . esc_url( $it['url'] ) . '">' . esc_html( lb_text( $it['title'] ) ) . '</a></li>';
	}
	return '<ul class="lb-list">' . $li . '</ul>';
}

/** A <section> with an optional h2. Output is one line so wpautop() leaves it alone. */
function lb_section( $class, $heading, $body ) {
	lb_enqueue_css();
	$heading = lb_text( $heading );
	if ( '' === $heading ) {
		return '<section class="lb-block ' . esc_attr( $class ) . '">' . $body . '</section>';
	}
	$hid = wp_unique_id( 'lb-h-' );
	return '<section class="lb-block ' . esc_attr( $class ) . '" aria-labelledby="' . esc_attr( $hid ) . '">'
		. '<h2 class="lb-heading" id="' . esc_attr( $hid ) . '">' . esc_html( $heading ) . '</h2>' . $body . '</section>';
}

/** Whole-word, case-insensitive keyword test (works for "robots.txt", "C++", accents). */
function lb_has_keyword( $haystack, $keyword ) {
	$keyword = trim( (string) $keyword );
	if ( '' === $keyword ) {
		return false;
	}
	return (bool) preg_match( '/(?<![\p{L}\p{N}])' . preg_quote( $keyword, '/' ) . '(?![\p{L}\p{N}])/iu', (string) $haystack );
}

/** Remember which blocks already rendered for a post in this request (stops duplicates). */
function lb_rendered( $block, $id, $mark = false ) {
	static $seen = array();
	if ( $mark ) {
		$seen[ $block . ':' . $id ] = true;
	}
	return isset( $seen[ $block . ':' . $id ] );
}

/* =============================================================================================
 * 3. [lb_related]: same category newest first, topped up from shared tags, never the current post.
 * ============================================================================================= */
function lb_related_ids( $id, $count, $types, $taxonomies ) {
	// Rounds, each topping up the last: the primary category, the post's other categories, shared tags.
	$rounds = array();
	foreach ( $taxonomies as $i => $tax ) {
		if ( '' === $tax || ! taxonomy_exists( $tax ) ) {
			continue;
		}
		$terms = wp_get_post_terms( $id, $tax, array( 'fields' => 'ids' ) );
		if ( is_wp_error( $terms ) || ! $terms ) {
			continue;
		}
		$terms = array_map( 'intval', $terms );
		if ( 'category' === $tax ) { // "Uncategorized" is not a topic
			$terms = array_values( array_diff( $terms, array( (int) get_option( 'default_category' ) ) ) );
		}
		if ( 0 === $i && count( $terms ) > 1 ) {
			$primary  = lb_primary_term( $id, $tax );
			$rounds[] = array( $tax, array( (int) $primary->term_id ) );
		}
		$rounds[] = array( $tax, $terms );
	}
	$found = array();
	foreach ( $rounds as $round ) {
		list( $tax, $terms ) = $round;
		if ( count( $found ) >= $count || ! $terms ) {
			continue;
		}
		$more  = get_posts(
			array(
				'post_type'      => $types,
				'post_status'    => 'publish',
				'has_password'   => false,
				'posts_per_page' => $count - count( $found ),
				'post__not_in'   => array_merge( array( $id ), $found ),
				'orderby'        => 'date',
				'order'          => 'DESC',
				'fields'         => 'ids',
				'tax_query'      => array( array( 'taxonomy' => $tax, 'terms' => array_values( $terms ) ) ), // phpcs:ignore WordPress.DB.SlowDBQuery
			)
		);
		$found = array_merge( $found, array_map( 'intval', $more ) );
	}
	return $found;
}

function lb_related_shortcode( $atts = array() ) {
	$a  = shortcode_atts(
		array(
			'count'     => 3,
			'post_type' => 'post',
			'taxonomy'  => 'category',
			'top_up'    => 'post_tag',
			'heading'   => 'Related reading',
			'id'        => 0,
		),
		$atts,
		'lb_related'
	);
	$id = lb_post_id( $a['id'] );
	if ( ! $id ) {
		return '';
	}
	lb_rendered( 'related', $id, true );
	$count = max( 1, min( 12, absint( $a['count'] ) ) );
	$types = array_values( array_filter( array_map( 'sanitize_key', explode( ',', (string) $a['post_type'] ) ) ) );
	$taxes = array( sanitize_key( $a['taxonomy'] ), sanitize_key( $a['top_up'] ) );
	$ids   = lb_cached_ids(
		'rel',
		$id,
		array( $count, $types, $taxes ),
		function () use ( $id, $count, $types, $taxes ) {
			return lb_related_ids( $id, $count, $types, $taxes );
		}
	);
	$items = lb_items_from_ids( $ids, $id );
	return $items ? lb_section( 'lb-related', $a['heading'], lb_list( $items ) ) : '';
}
add_shortcode( 'lb_related', 'lb_related_shortcode' );

/* =============================================================================================
 * 4. [lb_topic_card]: override meta -> title keywords -> category/tag keywords -> default.
 * ============================================================================================= */
function lb_card_items() {
	$items = (array) apply_filters( 'lb_card_items', lb_default_card_items() );
	return array_filter(
		$items,
		function ( $it ) {
			return is_array( $it ) && ! empty( $it['url'] ) && ! empty( $it['title'] );
		}
	);
}

/** Which item key to show for a post. First match wins. Returns '' for no card. */
function lb_card_pick( $id, $items ) {
	$override = sanitize_key( (string) get_post_meta( $id, '_lb_card', true ) );
	if ( 'none' === $override ) {
		return '';
	}
	if ( '' !== $override && isset( $items[ $override ] ) ) {
		return $override;
	}
	$names = array();
	foreach ( (array) apply_filters( 'lb_card_taxonomies', array( 'category', 'post_tag' ) ) as $tax ) {
		$t = taxonomy_exists( $tax ) ? wp_get_post_terms( $id, $tax, array( 'fields' => 'names' ) ) : array();
		if ( ! is_wp_error( $t ) ) {
			$names = array_merge( $names, $t );
		}
	}
	$haystacks = array( lb_text( get_the_title( $id ) ), lb_text( implode( ' | ', $names ) ) );
	foreach ( $haystacks as $hay ) {
		foreach ( $items as $key => $it ) {
			foreach ( (array) ( isset( $it['keywords'] ) ? $it['keywords'] : array() ) as $kw ) {
				if ( lb_has_keyword( $hay, $kw ) ) {
					return (string) $key;
				}
			}
		}
	}
	return isset( $items['default'] ) ? 'default' : '';
}

function lb_topic_card_shortcode( $atts = array() ) {
	$a     = shortcode_atts(
		array(
			'eyebrow' => 'Recommended next',
			'item'    => '',
			'id'      => 0,
		),
		$atts,
		'lb_topic_card'
	);
	$id    = lb_post_id( $a['id'] );
	$items = lb_card_items();
	if ( '' !== $a['item'] ) {
		$key = sanitize_key( $a['item'] );
	} else {
		$key = $id ? lb_card_pick( $id, $items ) : ( isset( $items['default'] ) ? 'default' : '' );
	}
	if ( '' === $key || ! isset( $items[ $key ] ) ) {
		return '';
	}
	$it = $items[ $key ];
	if ( $id && untrailingslashit( (string) $it['url'] ) === untrailingslashit( (string) get_permalink( $id ) ) ) {
		return ''; // never recommend a page to itself
	}
	lb_enqueue_css();
	$eyebrow = lb_text( $a['eyebrow'] );
	return '<aside class="lb-block lb-card lb-card--' . esc_attr( $key ) . '" aria-label="' . esc_attr( '' !== $eyebrow ? $eyebrow : lb_text( $it['title'] ) ) . '">'
		. ( '' !== $eyebrow ? '<p class="lb-card__eyebrow">' . esc_html( $eyebrow ) . '</p>' : '' )
		. '<p class="lb-card__title"><a href="' . esc_url( $it['url'] ) . '">' . esc_html( lb_text( $it['title'] ) ) . '</a></p>'
		. ( ! empty( $it['blurb'] ) ? '<p class="lb-card__blurb">' . esc_html( lb_text( $it['blurb'] ) ) . '</p>' : '' )
		. '</aside>';
}
add_shortcode( 'lb_topic_card', 'lb_topic_card_shortcode' );

/* =============================================================================================
 * 5. [lb_siblings]: other items in the post's (primary) term, A to Z, with "See all N".
 * ============================================================================================= */

/** The term to use: Rank Math / Yoast primary term if set, else the first term (not Uncategorized). */
function lb_primary_term( $id, $tax ) {
	$terms = get_the_terms( $id, $tax );
	if ( ! $terms || is_wp_error( $terms ) ) {
		return null;
	}
	$primary = 0;
	foreach ( array( 'rank_math_primary_' . $tax, '_yoast_wpseo_primary_' . $tax ) as $meta ) {
		$primary = (int) get_post_meta( $id, $meta, true );
		if ( $primary ) {
			break;
		}
	}
	$primary = (int) apply_filters( 'lb_primary_term', $primary, $id, $tax );
	foreach ( $terms as $t ) {
		if ( (int) $t->term_id === $primary ) {
			return $t;
		}
	}
	if ( 'category' === $tax && count( $terms ) > 1 ) {
		$default = (int) get_option( 'default_category' );
		$terms   = array_values(
			array_filter(
				$terms,
				function ( $t ) use ( $default ) {
					return (int) $t->term_id !== $default;
				}
			)
		);
	}
	return $terms[0];
}

function lb_siblings_shortcode( $atts = array() ) {
	$a   = shortcode_atts(
		array(
			'taxonomy'  => 'category',
			'limit'     => 9,
			'heading'   => 'More in {term}',
			'all_text'  => 'See all {count} in {term}',
			'all_url'   => '', // optional hub URL instead of the term archive, e.g. /glossary/?cat={slug}
			'post_type' => '', // default: the current post's type
			'id'        => 0,
		),
		$atts,
		'lb_siblings'
	);
	$id  = lb_post_id( $a['id'] );
	$tax = sanitize_key( $a['taxonomy'] );
	if ( ! $id || ! taxonomy_exists( $tax ) ) {
		return '';
	}
	$term = lb_primary_term( $id, $tax );
	if ( ! $term ) {
		return '';
	}
	$limit = max( 1, min( 50, absint( $a['limit'] ) ) );
	$type  = '' !== $a['post_type'] ? sanitize_key( $a['post_type'] ) : get_post_type( $id );
	$tid   = (int) $term->term_id;
	$ids   = lb_cached_ids(
		'sib',
		$id,
		array( $tax, $tid, $limit, $type ),
		function () use ( $id, $tax, $tid, $limit, $type ) {
			return get_posts(
				array(
					'post_type'      => $type,
					'post_status'    => 'publish',
					'has_password'   => false,
					'posts_per_page' => $limit,
					'post__not_in'   => array( $id ),
					'orderby'        => 'title',
					'order'          => 'ASC',
					'fields'         => 'ids',
					'tax_query'      => array( array( 'taxonomy' => $tax, 'terms' => $tid ) ), // phpcs:ignore WordPress.DB.SlowDBQuery
				)
			);
		}
	);
	$items = lb_items_from_ids( $ids, $id );
	if ( ! $items ) {
		return '';
	}
	$name  = lb_text( $term->name );
	$total = (int) $term->count; // published items in the term, the current one included
	$more  = '';
	if ( $total - 1 > $limit ) {
		if ( '' !== $a['all_url'] ) {
			$url = str_replace( array( '{slug}', '{term_id}' ), array( rawurlencode( $term->slug ), $tid ), $a['all_url'] );
		} else {
			$url = get_term_link( $term );
		}
		if ( ! is_wp_error( $url ) && $url ) {
			$text = str_replace( array( '{count}', '{term}' ), array( $total, $name ), $a['all_text'] );
			$more = '<p class="lb-more"><a href="' . esc_url( $url ) . '">' . esc_html( lb_text( $text ) ) . '</a></p>';
		}
	}
	return lb_section( 'lb-siblings', str_replace( '{term}', $name, $a['heading'] ), lb_list( $items ) . $more );
}
add_shortcode( 'lb_siblings', 'lb_siblings_shortcode' );

/* =============================================================================================
 * 6. [lb_mentions]: the offline index from build_mentions.py, stored as JSON in post meta:
 *    {"posts": [{"id": 12, "title": "...", "url": "..."}], "resources": [...]}
 * ============================================================================================= */
function lb_mention_item( $row, $current ) {
	$pid = 0;
	if ( is_numeric( $row ) ) {
		$pid = (int) $row;
	} elseif ( is_array( $row ) && ! empty( $row['id'] ) ) {
		$pid = (int) $row['id'];
	}
	if ( $pid ) { // prefer the live title and permalink; skip anything no longer published
		$found = lb_items_from_ids( array( $pid ), $current );
		return $found ? $found[0] : null;
	}
	if ( ! is_array( $row ) || empty( $row['url'] ) || empty( $row['title'] ) ) {
		return null;
	}
	if ( untrailingslashit( (string) $row['url'] ) === untrailingslashit( (string) get_permalink( $current ) ) ) {
		return null;
	}
	return array( 'title' => $row['title'], 'url' => $row['url'] );
}

function lb_mentions_shortcode( $atts = array() ) {
	$a   = shortcode_atts(
		array(
			'meta_key' => '_lb_mentions', // phpcs:ignore WordPress.DB.SlowDBQuery
			'heading'  => 'Where {title} shows up',
			'max'      => 6,
			'id'       => 0,
		),
		$atts,
		'lb_mentions'
	);
	$id  = lb_post_id( $a['id'] );
	$key = (string) $a['meta_key'];
	// Only keys you allow can be read, so an author cannot print some other private field.
	if ( ! $id || ! in_array( $key, (array) apply_filters( 'lb_mentions_meta_keys', array( '_lb_mentions' ) ), true ) ) {
		return '';
	}
	$data = json_decode( (string) get_post_meta( $id, $key, true ), true );
	if ( ! is_array( $data ) || ! $data ) {
		return '';
	}
	$labels = (array) apply_filters(
		'lb_mentions_labels',
		array(
			'posts'     => 'Articles',
			'pages'     => 'Pages',
			'resources' => 'Resources',
			'lessons'   => 'Lessons',
			'courses'   => 'Courses',
		)
	);
	$max    = max( 1, min( 20, absint( $a['max'] ) ) );
	$body   = '';
	foreach ( $data as $group => $rows ) {
		if ( ! is_array( $rows ) ) {
			continue;
		}
		$ids = array();
		foreach ( $rows as $r ) {
			if ( is_array( $r ) && ! empty( $r['id'] ) ) {
				$ids[] = (int) $r['id'];
			}
		}
		if ( $ids && function_exists( '_prime_post_caches' ) ) {
			_prime_post_caches( $ids, false, false );
		}
		$items = array();
		foreach ( $rows as $r ) {
			if ( count( $items ) >= $max ) {
				break;
			}
			$it = lb_mention_item( $r, $id );
			if ( $it ) {
				$items[] = $it;
			}
		}
		if ( ! $items ) {
			continue;
		}
		$label = isset( $labels[ $group ] ) ? $labels[ $group ] : ucwords( str_replace( array( '_', '-' ), ' ', (string) $group ) );
		$body .= '<div class="lb-mentions__group"><h3 class="lb-subheading">' . esc_html( lb_text( $label ) ) . '</h3>' . lb_list( $items ) . '</div>';
	}
	if ( '' === $body ) {
		return '';
	}
	return lb_section( 'lb-mentions', str_replace( '{title}', lb_text( get_the_title( $id ) ), $a['heading'] ), $body );
}
add_shortcode( 'lb_mentions', 'lb_mentions_shortcode' );

/* =============================================================================================
 * 7. Post meta in the REST API, so build_mentions.py can write it with an application password.
 *    Keys starting with "_" are "protected": without an auth_callback WordPress refuses every
 *    REST write with a 403. The REST API also only shows meta for post types that support
 *    "custom-fields", so that support is added to the post types listed in lb_meta_post_types().
 * ============================================================================================= */
function lb_meta_auth( $allowed, $meta_key, $post_id ) {
	return current_user_can( 'edit_post', (int) $post_id );
}

function lb_sanitize_card( $value ) {
	return sanitize_key( (string) $value );
}

function lb_sanitize_mentions( $value ) {
	$data = json_decode( (string) $value, true );
	if ( ! is_array( $data ) ) {
		return '';
	}
	$clean = array();
	foreach ( $data as $group => $rows ) {
		$group = sanitize_key( (string) $group );
		if ( '' === $group || ! is_array( $rows ) ) {
			continue;
		}
		foreach ( $rows as $r ) {
			if ( is_numeric( $r ) ) {
				$clean[ $group ][] = array( 'id' => (int) $r );
			} elseif ( is_array( $r ) ) {
				$clean[ $group ][] = array(
					'id'    => isset( $r['id'] ) ? (int) $r['id'] : 0,
					'title' => isset( $r['title'] ) ? sanitize_text_field( (string) $r['title'] ) : '',
					'url'   => isset( $r['url'] ) ? esc_url_raw( (string) $r['url'] ) : '',
				);
			}
		}
	}
	return $clean ? wp_json_encode( $clean, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE ) : '';
}

function lb_register_meta() {
	foreach ( lb_meta_post_types() as $type ) {
		if ( ! post_type_exists( $type ) ) {
			continue;
		}
		if ( ! post_type_supports( $type, 'custom-fields' ) ) {
			add_post_type_support( $type, 'custom-fields' );
		}
		$common = array(
			'type'          => 'string',
			'single'        => true,
			'default'       => '',
			'show_in_rest'  => true,
			'auth_callback' => 'lb_meta_auth',
		);
		register_post_meta( $type, '_lb_card', $common + array( 'sanitize_callback' => 'lb_sanitize_card' ) );
		register_post_meta( $type, '_lb_mentions', $common + array( 'sanitize_callback' => 'lb_sanitize_mentions' ) );
	}
}
add_action( 'init', 'lb_register_meta', 99 ); // late, so custom post types already exist

/* =============================================================================================
 * 8. Optional automatic placement (off by default). Turn it on from a snippet or functions.php:
 *      add_filter( 'lb_auto_append', '__return_true' );
 *    If [lb_related] is already in the template, the automatic copy is skipped.
 * ============================================================================================= */
function lb_auto_append( $content ) {
	if ( ! apply_filters( 'lb_auto_append', false ) ) {
		return $content;
	}
	if ( ! is_singular( (array) apply_filters( 'lb_auto_append_post_types', array( 'post' ) ) ) || ! in_the_loop() || ! is_main_query() ) {
		return $content;
	}
	if ( lb_rendered( 'related', get_the_ID() ) ) {
		return $content;
	}
	return $content . lb_related_shortcode( (array) apply_filters( 'lb_auto_append_atts', array() ) );
}
add_filter( 'the_content', 'lb_auto_append', 20 ); // after wpautop (10) and shortcodes (11)

/* =============================================================================================
 * 9. A small stylesheet, printed once and only on pages that use a block. Every rule sits inside
 *    :where(), so it has zero specificity and any rule in your theme wins.
 * ============================================================================================= */
function lb_enqueue_css() {
	static $done = false;
	if ( $done ) {
		return;
	}
	$done = true;
	$css  = (string) apply_filters(
		'lb_css',
		':where(.lb-block){margin:2.5rem 0;padding:1.25rem 1.5rem;border:1px solid rgba(127,127,127,.35);border-radius:12px}'
		. ':where(.lb-block .lb-heading){margin:0 0 .75rem;font-size:1.25rem;line-height:1.3}'
		. ':where(.lb-block .lb-subheading){margin:1rem 0 .35rem;font-size:1rem}'
		. ':where(.lb-block .lb-list){margin:0;padding-left:1.2em}'
		. ':where(.lb-block .lb-list > li){margin:.35em 0}'
		. ':where(.lb-block .lb-more){margin:.9rem 0 0}'
		. ':where(.lb-card__eyebrow){margin:0 0 .25rem;font-size:.8rem;letter-spacing:.06em;text-transform:uppercase;opacity:.75}'
		. ':where(.lb-card__title){margin:0 0 .35rem;font-size:1.15rem;font-weight:700}'
		. ':where(.lb-card__blurb){margin:0}'
	);
	if ( '' === trim( $css ) ) {
		return;
	}
	// A style handle with no file: the CSS is printed inline (in the footer if the page head was already sent).
	wp_register_style( 'link-blocks', false, array(), '1.0.0' );
	wp_enqueue_style( 'link-blocks' );
	wp_add_inline_style( 'link-blocks', $css );
}
