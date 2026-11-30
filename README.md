# E-commerce SEO Auditor

**Audit a whole online store's SEO from the terminal — free, local, no API key, no signup.**

Point it at a store's sitemap and get a 0–100 score plus a prioritised fix list for every product and category page: missing Product schema, thin or copied descriptions, duplicate titles, faceted-URL traps, orphan products, broken links, redirect chains, out-of-stock contradictions and more. Save snapshots to track the score over time.

## The problem it fills

Store owners either pay $50–200/month for Ahrefs, SEMrush or Screaming Frog, or they use free web checkers that look at **one page at a time** — and the newer free options need Claude Code or a browser extension. Nothing free runs a **whole-store** audit locally from the terminal, offline, with history: product pages, category pages, faceted navigation, Product schema and duplicate detection in one run, with nothing uploaded anywhere.

## What it checks

**Product pages (20 checks)** — Product JSON-LD schema (missing, no price, no currency, no availability, no image, no reviews), price visible in page text, stock text vs. schema contradiction (says "out of stock" but schema says `InStock`), thin descriptions (< 50 words), duplicate titles / meta descriptions, missing or multiple H1s, missing alt text, missing/wrong canonical, variant URLs (`?variant=…`), missing breadcrumbs, `noindex` on a product.

**Category pages (9 checks)** — thin category copy (< 150 words), no products linked, links to filtered URLs, filtered (faceted) pages themselves, pagination canonicals, duplicate titles/meta, H1 and canonical problems.

**Site-wide (10 checks)** — near-duplicate product descriptions (word-shingle similarity), orphan products (in the sitemap, linked from nowhere), pages missing from the sitemap, filtered URLs sitting in the sitemap, broken pages and broken internal links, redirect chains, products more than 3 clicks from home, missing `robots.txt`, plain HTTP.

**Scoring** — starts at 100, loses 10 points per critical issue, 6 per high, 3 per medium, 1 per low. Grades: A ≥ 90, B ≥ 80, C ≥ 70, D ≥ 60, F < 60.

## Who it helps

- **Small online stores and eBay/Shopify/WooCommerce sellers** who cannot justify a paid SEO suite but lose sales to invisible product pages.
- **Freelance SEOs and marketers** who need a repeatable store audit they can run for every client and diff month to month.
- **Developers** shipping a store redesign — run it before launch and again after, and compare.

## Quick start

No dependencies — Python 3.9+ standard library only.

```bash
git clone https://github.com/hasnaat-anjum/ecommerce-seo-auditor.git
cd ecommerce-seo-auditor

# Audit a live store from its sitemap
python -m ecomseo audit --sitemap https://example.com/sitemap.xml

# Or crawl from the home page (up to 200 pages by default)
python -m ecomseo audit --url https://example.com --max-pages 100

# Or audit a folder of saved HTML files, fully offline
python -m ecomseo audit --local-dir examples/demo-store --out-dir out
```

Reports are printed to the terminal and, with `--out-dir`, written as Markdown, JSON, CSV and self-contained HTML. Every run saves a snapshot to `.ecomseo-store.json`:

```bash
python -m ecomseo compare     # diff the two most recent audits
python -m ecomseo history     # list saved snapshots
python -m ecomseo dashboard   # latest score + trend
```

The crawler is polite: a real User-Agent, 0.2s between requests, honours `robots.txt`, follows at most 5 redirect hops, and never leaves the store's own host.

## Demo

`examples/demo-store/` is a tiny fictional coffee shop ("Bean & Leaf") with deliberately broken SEO: a product with no schema at all, a product whose schema has no price, a page that says "out of stock" while its schema says `InStock`, two products sharing a title and a copied description, a faceted URL in the sitemap, an orphan product, and a thin category page.

```bash
python -m ecomseo audit --local-dir examples/demo-store
# Score: 0/100 (Grade F) — 12 pages, 6 products, 64 issues
# (5 critical, 26 high, 20 medium, 13 low)
```

See [`examples/demo-report.md`](examples/demo-report.md) for the full generated report.

## Project structure

```
ecomseo/
  __init__.py      public API (audit_crawl, crawl_live, crawl_local, AuditStore)
  __main__.py      python -m ecomseo entry point
  cli.py           subcommands: audit / compare / history / dashboard
  htmlparse.py     stdlib HTML parsing: title, meta, JSON-LD, images, links, text
  crawler.py       live fetching (redirect chains, robots.txt, sitemaps) + local mode
  checks.py        page classification, all audit checks, scoring
  store.py         atomic JSON snapshot store (with .bak) + snapshot diffing
  reports.py       terminal / Markdown / JSON / CSV / HTML report writers
tests/             61 unit + integration tests (incl. a live local HTTP server)
examples/
  demo-store/      fictional shop with deliberate SEO flaws
  demo-report.md   full audit report generated from the demo store
```

## Tests

```bash
python -m unittest discover -s tests
# 61 tests, all passing
```

## Limitations (honest ones)

- It reads the HTML a server returns — pages rendered by JavaScript after load are not executed.
- It follows server redirects only, not JavaScript or meta-refresh redirects.
- It checks the pages it is given (sitemap, crawl, or folder); it does not guess URLs that exist nowhere.
- Keyword positions and backlinks need search data this tool deliberately does not fetch — pair it with Google Search Console for that half of SEO.

## License

MIT — see [LICENSE](LICENSE).
