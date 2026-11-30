"""Tests for ecomseo.crawler / store / reports / cli, incl. a live HTTP server."""

import json
import os
import tempfile
import threading
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from ecomseo.checks import audit_crawl
from ecomseo.cli import main
from ecomseo.crawler import (crawl_live, crawl_local, fetch_url,
                             parse_robots_txt, parse_sitemap_xml)
from ecomseo.reports import (csv_report, html_report, json_report,
                             markdown_report, terminal_report)
from ecomseo.store import AuditStore, compare_snapshots

DEMO_DIR = os.path.join(os.path.dirname(__file__), "..", "examples", "demo-store")


class TestRobotsAndSitemap(unittest.TestCase):
    def test_parse_robots_txt(self):
        text = ("User-agent: *\nDisallow: /admin/\nDisallow: /cart\n"
                "Sitemap: https://x.example.com/sitemap.xml\n")
        disallowed, sitemaps = parse_robots_txt(text)
        self.assertIn("/admin/", disallowed)
        self.assertIn("/cart", disallowed)
        self.assertEqual(sitemaps, ["https://x.example.com/sitemap.xml"])

    def test_parse_robots_txt_ignores_other_agents(self):
        text = "User-agent: Googlebot\nDisallow: /secret/\nUser-agent: *\nDisallow: /tmp/\n"
        disallowed, _ = parse_robots_txt(text)
        self.assertEqual(disallowed, {"/tmp/"})

    def test_parse_sitemap_urlset(self):
        xml = ('<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
               "<url><loc>https://x.example.com/a</loc></url>"
               "<url><loc>https://x.example.com/b</loc></url></urlset>")
        pages, children = parse_sitemap_xml(xml)
        self.assertEqual(pages, ["https://x.example.com/a", "https://x.example.com/b"])
        self.assertEqual(children, [])

    def test_parse_sitemap_index(self):
        xml = ('<?xml version="1.0"?><sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
               "<sitemap><loc>https://x.example.com/s1.xml</loc></sitemap></sitemapindex>")
        pages, children = parse_sitemap_xml(xml)
        self.assertEqual(pages, [])
        self.assertEqual(children, ["https://x.example.com/s1.xml"])

    def test_parse_broken_sitemap(self):
        pages, children = parse_sitemap_xml("<urlset><unclosed>")
        self.assertEqual((pages, children), ([], []))


class TestLocalCrawl(unittest.TestCase):
    def test_demo_store_crawl(self):
        crawl = crawl_local(DEMO_DIR)
        self.assertTrue(crawl.robots_found)
        # 8 files + 4 query-string variants a live crawler would fetch
        # separately (3 faceted category URLs + 1 product variant URL).
        self.assertEqual(len(crawl.pages), 12)
        self.assertIn("http://demo.local/products/espresso-blend.html", crawl.pages)
        self.assertIn("http://demo.local/products/french-press.html?variant=1l",
                      crawl.pages)
        self.assertIn("http://demo.local/categories/coffee.html?roast=dark",
                      crawl.pages)
        self.assertEqual(len(crawl.sitemap_urls), 8)

    def test_demo_store_audit_finds_known_problems(self):
        audit = audit_crawl(crawl_local(DEMO_DIR))
        codes = {i.code for i in audit.issues}
        for expected in ("P_SCHEMA_MISSING", "P_SCHEMA_PRICE",
                         "P_STOCK_CONTRADICTION", "S_ORPHAN_PRODUCT",
                         "S_FACETED_IN_SITEMAP", "S_NOT_IN_SITEMAP",
                         "P_VARIANT_URL", "C_THIN", "C_FACET_LINKS",
                         "S_TITLE_DUPLICATE", "S_DESC_DUPLICATE",
                         "P_DESC_THIN", "S_PRODUCT_DEEP"):
            self.assertIn(expected, codes, f"missing {expected}")
        self.assertEqual(audit.page_types["http://demo.local/products/espresso-blend.html"],
                         "product")
        self.assertEqual(audit.page_types["http://demo.local/categories/coffee.html"],
                         "category")
        self.assertEqual(audit.page_types["http://demo.local/"], "other")
        # The good product page itself should be clean.
        clean = audit.issues_for("http://demo.local/products/espresso-blend.html")
        self.assertEqual(clean, [], [i.code for i in clean])
        self.assertLess(audit.score, 60)
        self.assertEqual(audit.grade, "F")
        self.assertEqual(audit.stats["products"], 6)
        # 2 category files + 3 faceted category URLs.
        self.assertEqual(audit.stats["categories"], 5)


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/old":
            self.send_response(301)
            self.send_header("Location", "/new")
            self.end_headers()
            return
        if self.path == "/new":
            self.send_response(301)
            self.send_header("Location", "/final")
            self.end_headers()
            return
        if self.path == "/loop":
            self.send_response(301)
            self.send_header("Location", "/loop")
            self.end_headers()
            return
        super().do_GET()


class TestLiveFetch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        handler = partial(_QuietHandler, directory=DEMO_DIR)
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_fetch_ok_page(self):
        result = fetch_url(f"{self.base}/index.html")
        self.assertEqual(result.status, 200)
        self.assertIn("Bean", result.html)

    def test_fetch_404(self):
        result = fetch_url(f"{self.base}/nope.html")
        self.assertEqual(result.status, 404)
        self.assertFalse(result.ok)

    def test_redirect_chain_recorded(self):
        result = fetch_url(f"{self.base}/old")
        # /old -> /new -> /final; /final is not a real file, so the chain
        # ends in a 404 — the chain itself is what we assert here.
        self.assertEqual(result.status, 404)
        self.assertEqual(result.final_url, f"{self.base}/final")
        self.assertEqual([s for s, _ in result.chain], [301, 301, 404])

    def test_redirect_loop_errors(self):
        result = fetch_url(f"{self.base}/loop")
        self.assertEqual(result.status, 0)
        self.assertIn("loop", result.error)

    def test_crawl_live_from_start_url(self):
        crawl = crawl_live(f"{self.base}/", max_pages=20, delay=0)
        # Demo store files link with absolute / paths, so the live crawl
        # follows them on the test server.
        self.assertGreaterEqual(len(crawl.pages), 5)
        self.assertIn(f"{self.base}/products/espresso-blend.html", crawl.pages)


class TestStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "store.json")
        self.store = AuditStore(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_and_list(self):
        snap = self.store.add_snapshot("https://x.example.com", 82, "B",
                                       {"pages_crawled": 5},
                                       {"total": 4, "critical": 0})
        self.assertEqual(len(self.store.snapshots()), 1)
        self.assertEqual(self.store.latest()["id"], snap["id"])
        self.assertEqual(self.store.find(snap["id"])["score"], 82)

    def test_atomic_write_keeps_bak(self):
        self.store.add_snapshot("https://x.example.com", 82, "B", {}, {"total": 1})
        self.store.add_snapshot("https://x.example.com", 90, "A", {}, {"total": 0})
        self.assertTrue(os.path.isfile(self.path + ".bak"))
        with open(self.path, encoding="utf-8") as fh:
            data = json.load(fh)
        self.assertEqual(len(data["snapshots"]), 2)

    def test_compare_snapshots(self):
        older = {"id": "aaa", "date": "2026-11-29T00:00:00Z", "score": 70,
                 "issues": {"total": 10, "critical": 2}}
        newer = {"id": "bbb", "date": "2026-11-30T00:00:00Z", "score": 85,
                 "issues": {"total": 4, "critical": 0}}
        diff = compare_snapshots(older, newer)
        self.assertEqual(diff["score_delta"], 15)
        self.assertEqual(diff["verdict"], "improved")
        self.assertEqual(diff["issue_delta"]["total"], {"before": 10, "after": 4})


class TestReports(unittest.TestCase):
    def setUp(self):
        self.audit = audit_crawl(crawl_local(DEMO_DIR))

    def test_terminal_report(self):
        text = terminal_report(self.audit)
        self.assertIn("Score:", text)
        self.assertIn("P_SCHEMA_MISSING", text)

    def test_markdown_report(self):
        text = markdown_report(self.audit)
        self.assertIn("# E-commerce SEO Audit", text)
        self.assertIn("## Fix list", text)
        self.assertIn("P_STOCK_CONTRADICTION", text)

    def test_json_report_roundtrip(self):
        data = json.loads(json_report(self.audit))
        self.assertEqual(data["site_url"], self.audit.site_url)
        self.assertEqual(len(data["issues"]), len(self.audit.issues))

    def test_csv_report(self):
        text = csv_report(self.audit)
        lines = text.strip().splitlines()
        self.assertEqual(lines[0], "severity,code,page_url,message,fix")
        self.assertEqual(len(lines) - 1, len(self.audit.issues))

    def test_html_report(self):
        text = html_report(self.audit)
        self.assertIn("<!DOCTYPE html>", text)
        self.assertIn("S_ORPHAN_PRODUCT", text)
        self.assertNotIn("<script", text)


class TestCli(unittest.TestCase):
    def test_audit_local_dir_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = os.path.join(tmp, "out")
            store = os.path.join(tmp, "store.json")
            code = main(["audit", "--local-dir", DEMO_DIR,
                         "--out-dir", out_dir, "--store", store])
            self.assertEqual(code, 0)
            for name in ("audit.md", "audit.json", "audit.csv", "audit.html"):
                self.assertTrue(os.path.isfile(os.path.join(out_dir, name)))
            self.assertTrue(os.path.isfile(store))
            # Second run + compare + history + dashboard all work.
            self.assertEqual(main(["audit", "--local-dir", DEMO_DIR,
                                   "--store", store]), 0)
            self.assertEqual(main(["compare", "--store", store]), 0)
            self.assertEqual(main(["history", "--store", store]), 0)
            self.assertEqual(main(["dashboard", "--store", store]), 0)

    def test_compare_needs_two_snapshots(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = os.path.join(tmp, "store.json")
            self.assertEqual(main(["compare", "--store", store]), 1)
            self.assertEqual(main(["history", "--store", store]), 0)
            self.assertEqual(main(["dashboard", "--store", store]), 0)


if __name__ == "__main__":
    unittest.main()
