"""Tests for ecomseo.checks — classification, page checks, site checks, scoring."""

import unittest

from ecomseo.checks import (audit_crawl, check_category_page,
                            check_product_page, classify_page, grade_for)
from ecomseo.crawler import CrawlResult
from ecomseo.htmlparse import PageData, parse_html


def make_page(url, html, status=200):
    page = parse_html(url, html)
    page.status = status
    page.final_url = url
    return page


GOOD_PRODUCT = """
<title>Espresso Blend 500g — Bean &amp; Leaf Coffee</title>
<meta name="description" content="House espresso blend, chocolate and hazelnut, 500g bag, freshly roasted weekly and shipped fast.">
<link rel="canonical" href="https://shop.example.com/products/espresso">
<script type="application/ld+json">
{"@type": "Product", "name": "Espresso Blend",
 "image": "https://shop.example.com/i.jpg",
 "offers": {"price": "18.00", "priceCurrency": "USD", "availability": "https://schema.org/InStock"},
 "aggregateRating": {"@type": "AggregateRating", "ratingValue": "4.8", "reviewCount": "12"}}
</script>
<script type="application/ld+json">
{"@type": "BreadcrumbList", "itemListElement": []}
</script>
<h1>Espresso Blend 500g</h1>
<p>$18.00 — In stock. Add to cart.</p>
<img src="/i.jpg" alt="Espresso beans">
<p>""" + " ".join(["Smooth chocolate and hazelnut notes in every cup."] * 12) + "</p>"


class TestClassification(unittest.TestCase):
    def test_product_by_schema(self):
        page = make_page("https://shop.example.com/thing", GOOD_PRODUCT)
        self.assertEqual(classify_page(page), "product")

    def test_product_by_url_hint(self):
        page = make_page("https://shop.example.com/products/widget",
                         "<title>Widget</title><h1>Widget</h1>")
        self.assertEqual(classify_page(page), "product")

    def test_product_by_price_and_buy_button(self):
        page = make_page("https://shop.example.com/buy",
                         "<title>Buy</title><p>$9.99 Add to cart</p>")
        self.assertEqual(classify_page(page), "product")

    def test_category_by_url_hint(self):
        page = make_page("https://shop.example.com/categories/coffee",
                         "<title>Coffee</title><h1>Coffee</h1>")
        self.assertEqual(classify_page(page), "category")

    def test_other_by_default(self):
        page = make_page("https://shop.example.com/about",
                         "<title>About us</title><h1>About</h1>")
        self.assertEqual(classify_page(page), "other")


class TestProductChecks(unittest.TestCase):
    def test_good_product_has_no_issues(self):
        page = make_page("https://shop.example.com/products/espresso", GOOD_PRODUCT)
        issues = []
        check_product_page(page, issues)
        self.assertEqual(issues, [], [i.code for i in issues])

    def test_missing_schema_is_critical(self):
        page = make_page("https://shop.example.com/products/plain",
                         "<title>Plain Mug — Shop Example Store</title>"
                         '<meta name="description" content="A plain mug for your kitchen, dishwasher safe and sturdy.">'
                         '<link rel="canonical" href="https://shop.example.com/products/plain">'
                         "<h1>Plain Mug</h1><p>$12.00 Add to cart.</p>"
                         '<img src="/m.jpg" alt="Plain mug">'
                         "<p>" + " ".join(["A sturdy everyday mug."] * 20) + "</p>")
        issues = []
        check_product_page(page, issues)
        codes = {i.code for i in issues}
        self.assertIn("P_SCHEMA_MISSING", codes)
        self.assertEqual(
            [i for i in issues if i.code == "P_SCHEMA_MISSING"][0].severity,
            "critical")

    def test_schema_without_price_is_critical(self):
        html = GOOD_PRODUCT.replace('"price": "18.00", ', "")
        page = make_page("https://shop.example.com/products/espresso", html)
        issues = []
        check_product_page(page, issues)
        self.assertIn("P_SCHEMA_PRICE", {i.code for i in issues})

    def test_stock_contradiction_is_critical(self):
        html = GOOD_PRODUCT.replace("In stock.", "Out of stock.")
        page = make_page("https://shop.example.com/products/espresso", html)
        issues = []
        check_product_page(page, issues)
        self.assertIn("P_STOCK_CONTRADICTION", {i.code for i in issues})

    def test_thin_description(self):
        html = GOOD_PRODUCT.replace(
            " ".join(["Smooth chocolate and hazelnut notes in every cup."] * 12),
            "Tastes nice.")
        page = make_page("https://shop.example.com/products/espresso", html)
        issues = []
        check_product_page(page, issues)
        self.assertIn("P_DESC_THIN", {i.code for i in issues})

    def test_noindex_product(self):
        html = GOOD_PRODUCT.replace(
            "</title>",
            '</title><meta name="robots" content="noindex">')
        page = make_page("https://shop.example.com/products/espresso", html)
        issues = []
        check_product_page(page, issues)
        self.assertIn("P_NOINDEX", {i.code for i in issues})

    def test_variant_url_flagged(self):
        page = make_page("https://shop.example.com/products/espresso?variant=250g",
                         GOOD_PRODUCT)
        issues = []
        check_product_page(page, issues)
        self.assertIn("P_VARIANT_URL", {i.code for i in issues})

    def test_missing_alt_text(self):
        html = GOOD_PRODUCT.replace('alt="Espresso beans"', "")
        page = make_page("https://shop.example.com/products/espresso", html)
        issues = []
        check_product_page(page, issues)
        self.assertIn("P_IMG_ALT_MISSING", {i.code for i in issues})


class TestCategoryChecks(unittest.TestCase):
    def _category(self, body):
        return make_page("https://shop.example.com/categories/coffee",
                         "<title>Coffee Beans — Shop Example</title>"
                         '<meta name="description" content="Freshly roasted coffee beans, espresso and filter roasts, shipped fast.">'
                         '<link rel="canonical" href="https://shop.example.com/categories/coffee">'
                         "<h1>Coffee Beans</h1>" + body)

    def test_thin_category(self):
        page = self._category("<p>Our beans.</p>")
        issues = []
        check_category_page(page, issues)
        self.assertIn("C_THIN", {i.code for i in issues})

    def test_facet_links_flagged(self):
        page = self._category(
            "<p>" + " ".join(["Fresh beans roasted weekly."] * 30) + "</p>"
            '<a href="/categories/coffee?color=dark">Dark</a>'
            '<a href="/products/a">A</a>')
        issues = []
        check_category_page(page, issues)
        self.assertIn("C_FACET_LINKS", {i.code for i in issues})

    def test_no_products_flagged(self):
        page = self._category(
            "<p>" + " ".join(["Fresh beans roasted weekly."] * 30) + "</p>")
        issues = []
        check_category_page(page, issues)
        self.assertIn("C_NO_PRODUCTS", {i.code for i in issues})

    def test_faceted_page_flagged(self):
        page = make_page("https://shop.example.com/categories/coffee?sort=price",
                         "<title>Coffee Beans — Shop Example</title>"
                         '<meta name="description" content="Freshly roasted coffee beans, espresso and filter roasts, shipped fast.">'
                         '<link rel="canonical" href="https://shop.example.com/categories/coffee?sort=price">'
                         "<h1>Coffee Beans</h1>"
                         "<p>" + " ".join(["Fresh beans roasted weekly."] * 30) + "</p>"
                         '<a href="/products/a">A</a>')
        issues = []
        check_category_page(page, issues)
        self.assertIn("C_FACETED_PAGE", {i.code for i in issues})


class TestSiteChecksAndScoring(unittest.TestCase):
    def _crawl(self, pages, sitemap=(), start="https://shop.example.com/"):
        crawl = CrawlResult(start)
        crawl.pages = pages
        crawl.sitemap_urls = list(sitemap)
        crawl.robots_found = True
        return crawl

    def test_duplicate_titles_flagged(self):
        a = make_page("https://shop.example.com/products/a", GOOD_PRODUCT)
        b = make_page("https://shop.example.com/products/b", GOOD_PRODUCT)
        audit = audit_crawl(self._crawl({"https://shop.example.com/products/a": a,
                                         "https://shop.example.com/products/b": b}))
        self.assertIn("S_TITLE_DUPLICATE",
                      {i.code for i in audit.issues})

    def test_orphan_product_flagged(self):
        home = make_page("https://shop.example.com/",
                         "<title>Shop</title><h1>Shop</h1>")
        orphan = make_page("https://shop.example.com/products/orphan", GOOD_PRODUCT)
        audit = audit_crawl(self._crawl(
            {"https://shop.example.com/": home,
             "https://shop.example.com/products/orphan": orphan},
            sitemap=["https://shop.example.com/",
                     "https://shop.example.com/products/orphan"]))
        self.assertIn("S_ORPHAN_PRODUCT", {i.code for i in audit.issues})

    def test_faceted_url_in_sitemap_flagged(self):
        home = make_page("https://shop.example.com/",
                         "<title>Shop</title><h1>Shop</h1>")
        audit = audit_crawl(self._crawl(
            {"https://shop.example.com/": home},
            sitemap=["https://shop.example.com/",
                     "https://shop.example.com/categories/c?sort=price"]))
        self.assertIn("S_FACETED_IN_SITEMAP", {i.code for i in audit.issues})

    def test_page_missing_from_sitemap_flagged(self):
        home = make_page("https://shop.example.com/",
                         "<title>Shop Example Store Home Page Title</title>"
                         '<meta name="description" content="Welcome to our example store, shop coffee and gear.">'
                         '<link rel="canonical" href="https://shop.example.com/">'
                         "<h1>Shop</h1><p>Welcome to our store.</p>")
        prod = make_page("https://shop.example.com/products/a", GOOD_PRODUCT)
        audit = audit_crawl(self._crawl(
            {"https://shop.example.com/": home,
             "https://shop.example.com/products/a": prod},
            sitemap=["https://shop.example.com/"]))
        self.assertIn("S_NOT_IN_SITEMAP", {i.code for i in audit.issues})

    def test_broken_page_flagged(self):
        broken = make_page("https://shop.example.com/products/gone",
                           "<title>Gone</title>", status=404)
        audit = audit_crawl(self._crawl(
            {"https://shop.example.com/products/gone": broken}))
        self.assertIn("S_BROKEN_PAGE", {i.code for i in audit.issues})

    def test_score_and_grade(self):
        self.assertEqual(grade_for(95), "A")
        self.assertEqual(grade_for(85), "B")
        self.assertEqual(grade_for(75), "C")
        self.assertEqual(grade_for(65), "D")
        self.assertEqual(grade_for(10), "F")
        home = make_page("https://shop.example.com/",
                         "<title>Shop Example Store Home Page Title Here</title>"
                         '<meta name="description" content="Welcome to our example store — shop small-batch coffee beans and brewing gear, roasted weekly and shipped fresh.">'
                         '<link rel="canonical" href="https://shop.example.com/">'
                         "<h1>Shop</h1><p>Welcome.</p>")
        audit = audit_crawl(self._crawl({"https://shop.example.com/": home}))
        self.assertEqual(audit.score, 100)
        self.assertEqual(audit.grade, "A")
        self.assertEqual(audit.issues, [])

    def test_issues_sorted_worst_first(self):
        a = make_page("https://shop.example.com/products/a", GOOD_PRODUCT)
        b = make_page("https://shop.example.com/products/b", GOOD_PRODUCT)
        audit = audit_crawl(self._crawl({"https://shop.example.com/products/a": a,
                                         "https://shop.example.com/products/b": b}))
        severities = [i.severity for i in audit.issues]
        order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        self.assertEqual(severities, sorted(severities, key=order.get))


if __name__ == "__main__":
    unittest.main()
