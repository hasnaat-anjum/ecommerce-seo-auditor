"""Tests for ecomseo.htmlparse — extraction, signals and similarity helpers."""

import unittest

from ecomseo.htmlparse import (is_faceted_url, is_variant_url, jaccard,
                               normalise_url, parse_html, word_shingles)

PRODUCT_HTML = """
<!DOCTYPE html><html><head>
<title>Espresso Blend 500g — Bean &amp; Leaf</title>
<meta name="description" content="House espresso blend, 500g, $18.00.">
<meta name="robots" content="index, follow">
<link rel="canonical" href="https://shop.example.com/products/espresso-blend">
<script type="application/ld+json">
{"@context": "https://schema.org", "@type": "Product", "name": "Espresso Blend",
 "image": "https://shop.example.com/img.jpg",
 "offers": {"@type": "Offer", "price": "18.00", "priceCurrency": "USD",
            "availability": "https://schema.org/InStock"},
 "aggregateRating": {"@type": "AggregateRating", "ratingValue": "4.8", "reviewCount": "10"}}
</script>
</head><body>
<h1>Espresso Blend 500g</h1>
<h2>How to brew</h2>
<p>$18.00 — In stock. <button>Add to cart</button></p>
<img src="/img.jpg" alt="Espresso beans">
<img src="/img2.jpg">
<a href="/products/decaf">Decaf</a>
<a href="https://other.example.com/page">External</a>
<a href="#top">Same page</a>
<p>Rich chocolate and hazelnut notes in every cup.</p>
</body></html>
"""


class TestParseHtml(unittest.TestCase):
    def setUp(self):
        self.page = parse_html("https://shop.example.com/products/espresso-blend",
                               PRODUCT_HTML)

    def test_title_and_meta(self):
        self.assertEqual(self.page.title, "Espresso Blend 500g — Bean & Leaf")
        self.assertTrue(self.page.meta_description.startswith("House espresso"))
        self.assertEqual(self.page.meta_robots, "index, follow")

    def test_canonical(self):
        self.assertEqual(
            self.page.canonical,
            "https://shop.example.com/products/espresso-blend")

    def test_headings(self):
        self.assertEqual(self.page.h1s, ["Espresso Blend 500g"])
        self.assertEqual(self.page.h2_count, 1)

    def test_json_ld_and_schema(self):
        self.assertTrue(self.page.has_product_schema)
        self.assertIn("Product", self.page.schema_types)
        block = self.page.product_block
        self.assertEqual(block["name"], "Espresso Blend")
        self.assertEqual(block["offers"]["price"], "18.00")

    def test_images(self):
        self.assertEqual(len(self.page.images), 2)
        self.assertEqual(self.page.images[0]["alt"], "Espresso beans")
        self.assertIsNone(self.page.images[1]["alt"])

    def test_links(self):
        self.assertIn("https://shop.example.com/products/decaf",
                      self.page.internal_links)
        self.assertIn("https://other.example.com/page", self.page.external_links)
        self.assertNotIn("https://shop.example.com/products/espresso-blend#top",
                         self.page.internal_links)

    def test_text_and_signals(self):
        self.assertTrue(self.page.price_visible)
        self.assertTrue(self.page.has_buy_button)
        self.assertFalse(self.page.out_of_stock_text)
        self.assertFalse(self.page.noindex)
        self.assertGreater(self.page.word_count, 10)

    def test_noindex_detection(self):
        page = parse_html("https://x.example.com/a",
                          '<meta name="robots" content="noindex, nofollow">')
        self.assertTrue(page.noindex)

    def test_out_of_stock_text(self):
        page = parse_html("https://x.example.com/a",
                          "<p>Sorry, this item is currently out of stock.</p>")
        self.assertTrue(page.out_of_stock_text)

    def test_bad_json_ld_is_ignored(self):
        page = parse_html("https://x.example.com/a",
                          '<script type="application/ld+json">{not json</script>'
                          "<p>Hello world</p>")
        self.assertEqual(page.json_ld, [])
        self.assertEqual(page.word_count, 2)

    def test_script_and_style_text_excluded(self):
        page = parse_html("https://x.example.com/a",
                          "<style>.a{color:red}</style>"
                          "<script>var secret = 1;</script><p>Visible words here</p>")
        self.assertNotIn("secret", page.text)
        self.assertNotIn("color", page.text)
        self.assertIn("Visible words here", page.text)


class TestUrlHelpers(unittest.TestCase):
    def test_normalise_url(self):
        self.assertEqual(
            normalise_url("HTTPS://Shop.Example.COM/Path#frag"),
            "https://shop.example.com/Path")

    def test_is_faceted_url(self):
        self.assertTrue(is_faceted_url("https://x.example.com/c?color=red&size=m"))
        self.assertTrue(is_faceted_url("https://x.example.com/c?sort=price"))
        self.assertFalse(is_faceted_url("https://x.example.com/c?page=2"))
        self.assertFalse(is_faceted_url("https://x.example.com/products/a"))

    def test_is_variant_url(self):
        self.assertTrue(is_variant_url("https://x.example.com/p/a?variant=250g"))
        self.assertFalse(is_variant_url("https://x.example.com/p/a?color=red"))

    def test_shingles_and_jaccard(self):
        a = word_shingles("the quick brown fox jumps over the lazy dog")
        b = word_shingles("the quick brown fox jumps over the lazy dog")
        self.assertEqual(jaccard(a, b), 1.0)
        c = word_shingles("completely different words here now today")
        self.assertEqual(jaccard(a, c), 0.0)
        self.assertEqual(jaccard(set(), a), 0.0)


if __name__ == "__main__":
    unittest.main()
