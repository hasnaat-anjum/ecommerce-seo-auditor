"""Audit checks and scoring for the E-commerce SEO Auditor.

A page is classified as product / category / other, then every page gets
the checks that fit its type, and the whole crawl gets site-level checks
(orphans, sitemap gaps, faceted URLs in the sitemap, broken links,
redirect chains, depth). Each issue carries a severity; the score starts
at 100 and loses points per issue, floored at 0. Grades: A >= 90,
B >= 80, C >= 70, D >= 60, F < 60.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlparse

from .crawler import CrawlResult
from .htmlparse import (PageData, is_faceted_url, is_variant_url, jaccard,
                       normalise_url, word_shingles)

# Points lost per issue, by severity.
SEVERITY_POINTS = {"critical": 10, "high": 6, "medium": 3, "low": 1}
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}

# URL path hints for classification.
_PRODUCT_PATH_HINTS = ("/product/", "/products/", "/item/", "/p/", "/shop/")
_CATEGORY_PATH_HINTS = ("/category/", "/categories/", "/collection/",
                        "/collections/", "/shop/", "/c/")
_PAGINATION_PARAMS = {"page", "p", "pg"}


@dataclass
class Issue:
    """One concrete problem found by the audit."""

    severity: str  # critical | high | medium | low
    code: str
    page_url: str
    message: str
    fix: str

    def sort_key(self):
        return (SEVERITY_ORDER[self.severity], self.code, self.page_url)


@dataclass
class AuditResult:
    """The full outcome of auditing one crawl."""

    site_url: str
    pages: dict[str, PageData]
    page_types: dict[str, str] = field(default_factory=dict)
    issues: list[Issue] = field(default_factory=list)
    score: int = 100
    grade: str = "A"
    stats: dict = field(default_factory=dict)

    def issues_for(self, url: str) -> list[Issue]:
        return [i for i in self.issues if i.page_url == url]

    def by_severity(self, severity: str) -> list[Issue]:
        return [i for i in self.issues if i.severity == severity]


def grade_for(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


# ---------------------------------------------------------------- classification

def classify_page(page: PageData, internal_link_targets: set[str] | None = None) -> str:
    """product / category / other.

    Product wins on Product schema, on a product-like URL, or on a price
    plus a buy button. Category wins on a category-like URL or when the
    page links out to several product-looking pages. Everything else is
    "other" (home, blog, help pages...).
    """
    path = urlparse(page.final_url).path.lower()
    if page.has_product_schema:
        return "product"
    if any(hint in path for hint in _PRODUCT_PATH_HINTS):
        return "product"
    if page.price_visible and page.has_buy_button:
        return "product"
    if any(hint in path for hint in _CATEGORY_PATH_HINTS):
        return "category"
    if internal_link_targets:
        product_links = sum(
            1 for link in page.internal_links
            if any(h in urlparse(link).path.lower() for h in _PRODUCT_PATH_HINTS)
        )
        if product_links >= 3:
            return "category"
    return "other"


def _offer_of(page: PageData) -> dict:
    """The offers object inside the Product schema block (or {})."""
    block = page.product_block
    if not block:
        return {}
    offers = block.get("offers", {})
    if isinstance(offers, list):
        return offers[0] if offers else {}
    return offers if isinstance(offers, dict) else {}


def _availability_of(page: PageData) -> str:
    offers = _offer_of(page)
    value = str(offers.get("availability", ""))
    return value.rsplit("/", 1)[-1].lower()


# ---------------------------------------------------------------- per-page checks

def _check_title(page: PageData, ptype: str, issues: list[Issue]) -> None:
    prefix = {"product": "P", "category": "C"}.get(ptype, "G")
    if not page.title:
        issues.append(Issue("high", f"{prefix}_TITLE_MISSING", page.final_url,
                            "Page has no <title> at all.",
                            "Write a unique title (30-60 characters) with the main keyword first."))
    elif len(page.title) > 60:
        issues.append(Issue("medium", f"{prefix}_TITLE_LONG", page.final_url,
                            f"Title is {len(page.title)} characters — Google truncates past ~60.",
                            "Shorten the title to under 60 characters, keeping the keyword and brand."))
    elif len(page.title) < 30:
        issues.append(Issue("low", f"{prefix}_TITLE_SHORT", page.final_url,
                            f"Title is only {len(page.title)} characters — thin titles win fewer clicks.",
                            "Expand the title with the product/category benefit or a key feature."))


def _check_meta(page: PageData, ptype: str, issues: list[Issue]) -> None:
    prefix = {"product": "P", "category": "C"}.get(ptype, "G")
    if not page.meta_description:
        issues.append(Issue("medium", f"{prefix}_META_MISSING", page.final_url,
                            "No meta description — Google writes its own snippet.",
                            "Add a 120-155 character meta description with the keyword and a reason to click."))
    elif len(page.meta_description) > 160:
        issues.append(Issue("low", f"{prefix}_META_LONG", page.final_url,
                            f"Meta description is {len(page.meta_description)} characters — it gets cut off.",
                            "Trim the meta description to under 160 characters."))
    elif len(page.meta_description) < 70:
        issues.append(Issue("low", f"{prefix}_META_SHORT", page.final_url,
                            f"Meta description is only {len(page.meta_description)} characters.",
                            "Expand the meta description to 120-155 characters."))


def _check_h1(page: PageData, ptype: str, issues: list[Issue]) -> None:
    prefix = {"product": "P", "category": "C"}.get(ptype, "G")
    if not page.h1s:
        issues.append(Issue("high", f"{prefix}_H1_MISSING", page.final_url,
                            "Page has no H1 heading.",
                            "Add one H1 that names the product or category."))
    elif len(page.h1s) > 1:
        issues.append(Issue("low", f"{prefix}_H1_MULTIPLE", page.final_url,
                            f"Page has {len(page.h1s)} H1 headings — one is the rule.",
                            "Keep a single H1; turn the rest into H2s."))
    elif page.title:
        title_words = set(re.findall(r"[a-z0-9]+", page.title.lower()))
        h1_words = set(re.findall(r"[a-z0-9]+", page.h1s[0].lower()))
        if title_words and h1_words and not (title_words & h1_words):
            issues.append(Issue("low", f"{prefix}_H1_TITLE_MISMATCH", page.final_url,
                                "H1 shares no words with the <title> — searchers may land on the wrong promise.",
                                "Make the H1 echo the title's main keyword."))


def _check_canonical(page: PageData, ptype: str, issues: list[Issue]) -> None:
    prefix = {"product": "P", "category": "C"}.get(ptype, "G")
    if not page.canonical:
        issues.append(Issue("high", f"{prefix}_CANONICAL_MISSING", page.final_url,
                            "No canonical tag — duplicate versions of this page can split ranking signals.",
                            "Add <link rel=\"canonical\"> pointing at this page's own URL."))
        return
    if page.canonical.rstrip("/") != page.final_url.rstrip("/"):
        # Canonical to the same path without the query string is correct
        # (e.g. a faceted URL canonicalising to its clean category page).
        canon = urlparse(page.canonical)
        final = urlparse(page.final_url)
        same_path = ((canon.scheme, canon.netloc, canon.path.rstrip("/")) ==
                     (final.scheme, final.netloc, final.path.rstrip("/")))
        if same_path:
            return
        parsed = urlparse(page.final_url)
        if "page=" in (parsed.query or "") or "p=" in (parsed.query or ""):
            issues.append(Issue("medium", f"{prefix}_CANONICAL_PAGINATED", page.final_url,
                                "A paginated page canonicals to a different URL — it should canonical to itself.",
                                "Point the canonical at this page's own URL, not page 1."))
        else:
            issues.append(Issue("medium", f"{prefix}_CANONICAL_MISMATCH", page.final_url,
                                f"Canonical points at {page.canonical}, not at this page.",
                                "Fix the canonical to this page's own URL unless the redirect is intentional."))


def _check_images(page: PageData, ptype: str, issues: list[Issue]) -> None:
    prefix = {"product": "P", "category": "C"}.get(ptype, "G")
    missing = [img for img in page.images if not (img.get("alt") or "").strip()]
    if missing:
        issues.append(Issue("medium", f"{prefix}_IMG_ALT_MISSING", page.final_url,
                            f"{len(missing)} of {len(page.images)} images have no alt text.",
                            "Write descriptive alt text for every product image (it feeds image search and accessibility)."))


def check_product_page(page: PageData, issues: list[Issue]) -> None:
    """All product-specific checks."""
    _check_title(page, "product", issues)
    _check_meta(page, "product", issues)
    _check_h1(page, "product", issues)
    _check_canonical(page, "product", issues)
    _check_images(page, "product", issues)

    if page.noindex:
        issues.append(Issue("critical", "P_NOINDEX", page.final_url,
                            "Product page is noindex — it cannot rank at all.",
                            "Remove the noindex directive unless the product is intentionally hidden."))

    # --- Product schema -------------------------------------------------
    block = page.product_block
    if block is None:
        issues.append(Issue("critical", "P_SCHEMA_MISSING", page.final_url,
                            "No Product structured data — the page cannot win product rich results.",
                            "Add JSON-LD Product schema with name, image, offers (price, currency, availability)."))
    else:
        offers = _offer_of(page)
        if "price" not in offers:
            issues.append(Issue("critical", "P_SCHEMA_PRICE", page.final_url,
                                "Product schema has no offers.price — price rich results are impossible.",
                                "Add offers.price (and priceCurrency) to the Product schema."))
        if "priceCurrency" not in offers:
            issues.append(Issue("high", "P_SCHEMA_CURRENCY", page.final_url,
                                "Product schema has no offers.priceCurrency.",
                                "Add offers.priceCurrency (e.g. USD, PKR) to the Product schema."))
        if "availability" not in offers:
            issues.append(Issue("high", "P_SCHEMA_AVAILABILITY", page.final_url,
                                "Product schema has no offers.availability.",
                                "Add offers.availability (InStock / OutOfStock) to the Product schema."))
        if not block.get("image"):
            issues.append(Issue("high", "P_SCHEMA_IMAGE", page.final_url,
                                "Product schema has no image.",
                                "Add the product image URL to the Product schema."))
        if "aggregateRating" not in block and "review" not in block:
            issues.append(Issue("low", "P_SCHEMA_REVIEW", page.final_url,
                                "No review or rating data in the Product schema.",
                                "Add aggregateRating once the product has reviews — it powers star snippets."))

    # --- price / stock consistency --------------------------------------
    if not page.price_visible:
        issues.append(Issue("medium", "P_PRICE_HIDDEN", page.final_url,
                            "No price is visible in the page text — shoppers (and AI assistants) cannot see what it costs.",
                            "Show the price as plain text on the page, not only inside an image or script."))
    if page.out_of_stock_text:
        availability = _availability_of(page)
        if block is not None and availability == "instock":
            issues.append(Issue("critical", "P_STOCK_CONTRADICTION", page.final_url,
                                "Page text says out of stock but the schema says InStock — Google may flag it as misleading.",
                                "Set offers.availability to OutOfStock in the schema until stock returns."))
        elif block is None:
            issues.append(Issue("high", "P_STOCK_NO_SCHEMA", page.final_url,
                                "Page says out of stock but has no Product schema to tell Google.",
                                "Add Product schema with offers.availability set to OutOfStock."))

    # --- content ---------------------------------------------------------
    if page.word_count < 50:
        issues.append(Issue("high", "P_DESC_THIN", page.final_url,
                            f"Only {page.word_count} words of text — thin product pages rarely rank.",
                            "Write at least 100 words: what it is, who it is for, materials, size, care, what's in the box."))
    if page.is_variant:
        issues.append(Issue("medium", "P_VARIANT_URL", page.final_url,
                            "This is a variant URL (?variant=...) — each variant can rank as a duplicate page.",
                            "Canonical variant URLs to the main product page, or noindex them."))
    if not page.has_breadcrumb_schema:
        issues.append(Issue("low", "P_BREADCRUMB_MISSING", page.final_url,
                            "No BreadcrumbList schema — the page loses breadcrumb rich results.",
                            "Add BreadcrumbList JSON-LD (Home > Category > Product)."))


def check_category_page(page: PageData, issues: list[Issue]) -> None:
    """Category / listing-page checks."""
    _check_title(page, "category", issues)
    _check_meta(page, "category", issues)
    _check_h1(page, "category", issues)
    _check_canonical(page, "category", issues)
    _check_images(page, "category", issues)

    if page.noindex:
        issues.append(Issue("high", "C_NOINDEX", page.final_url,
                            "Category page is noindex — the whole product group loses its ranking page.",
                            "Remove noindex unless this category is intentionally hidden."))
    if page.word_count < 150:
        issues.append(Issue("high", "C_THIN", page.final_url,
                            f"Only {page.word_count} words of text — thin category pages rarely outrank competitors.",
                            "Add 150+ words of useful category copy: what the range covers, how to choose, top picks."))
    product_links = sum(
        1 for link in page.internal_links
        if any(h in urlparse(link).path.lower()
               for h in _PRODUCT_PATH_HINTS)
    )
    if product_links == 0:
        issues.append(Issue("medium", "C_NO_PRODUCTS", page.final_url,
                            "Category page links to no product pages.",
                            "Link the category's products from this page — it is the hub for the range."))
    facet_links = [link for link in page.internal_links if is_faceted_url(link)]
    if facet_links:
        issues.append(Issue("medium", "C_FACET_LINKS", page.final_url,
                            f"Links to {len(facet_links)} filtered URLs (?color=, ?sort=...) — crawlers can wander into endless filter combinations.",
                            "Add rel=nofollow to filter links, or noindex/canonical the filtered URLs."))
    if page.is_faceted:
        issues.append(Issue("high", "C_FACETED_PAGE", page.final_url,
                            "This is a filtered URL — filter combinations can be indexed as duplicate pages.",
                            "Canonical filtered URLs to the clean category URL, or noindex them."))


def check_generic_page(page: PageData, issues: list[Issue]) -> None:
    """Light checks for home / info pages (they still matter)."""
    _check_title(page, "other", issues)
    _check_meta(page, "other", issues)
    _check_h1(page, "other", issues)
    _check_canonical(page, "other", issues)


# ---------------------------------------------------------------- site-level checks

def _duplicate_values(pages: dict[str, PageData], getter) -> dict[str, list[str]]:
    """Map a repeated value (title, meta...) to the URLs that share it."""
    seen: dict[str, list[str]] = {}
    for url, page in pages.items():
        value = getter(page)
        if value:
            seen.setdefault(value.strip().lower(), []).append(url)
    return {v: urls for v, urls in seen.items() if len(urls) > 1}


def _depths_from_home(pages: dict[str, PageData], home_url: str) -> dict[str, int]:
    """Shortest click distance from the home page (BFS over internal links)."""
    depths = {home_url: 0}
    frontier = [home_url]
    while frontier:
        current = frontier.pop(0)
        page = pages.get(current)
        if not page:
            continue
        for link in page.internal_links:
            if link in pages and link not in depths:
                depths[link] = depths[current] + 1
                frontier.append(link)
    return depths


def run_site_checks(crawl: CrawlResult, page_types: dict[str, str],
                    issues: list[Issue]) -> dict:
    """Site-wide checks; returns the stats dict for the report."""
    pages = crawl.pages
    products = [u for u, t in page_types.items() if t == "product"]
    categories = [u for u, t in page_types.items() if t == "category"]

    # Duplicate titles / meta descriptions across the store.
    for value, urls in _duplicate_values(pages, lambda p: p.title).items():
        for url in urls:
            issues.append(Issue("high", "S_TITLE_DUPLICATE", url,
                                f"Title is shared by {len(urls)} pages: \"{value[:60]}\".",
                                "Give every page a unique title."))
    for value, urls in _duplicate_values(pages, lambda p: p.meta_description).items():
        for url in urls:
            issues.append(Issue("medium", "S_META_DUPLICATE", url,
                                f"Meta description is shared by {len(urls)} pages.",
                                "Write a unique meta description per page."))

    # Near-duplicate product descriptions (shingle similarity).
    product_pages = [pages[u] for u in products]
    shingles = {u: word_shingles(pages[u].text) for u in products}
    flagged: set[str] = set()
    for i, url_a in enumerate(products):
        for url_b in products[i + 1:]:
            if jaccard(shingles[url_a], shingles[url_b]) >= 0.8:
                flagged.add(url_a)
                flagged.add(url_b)
    for url in sorted(flagged):
        issues.append(Issue("high", "S_DESC_DUPLICATE", url,
                            "Product description is near-identical to another product's.",
                            "Rewrite the description so each product page is unique (copied supplier text is the usual cause)."))

    # Orphan products: in the sitemap, never linked from any crawled page.
    linked = set()
    for page in pages.values():
        linked.update(page.internal_links)
    sitemap_set = {normalise_url(u) for u in crawl.sitemap_urls}
    # Map final URLs back: a sitemap URL may have redirected.
    final_urls = {p.final_url for p in pages.values()}
    for url in sorted(sitemap_set):
        norm = normalise_url(url)
        if norm in final_urls and norm not in linked and norm != crawl.start_url:
            if page_types.get(norm) == "product":
                issues.append(Issue("high", "S_ORPHAN_PRODUCT", norm,
                                    "Product is in the sitemap but no crawled page links to it — crawlers may never find it.",
                                    "Link the product from its category page and from related products."))
    # Crawled pages missing from the sitemap.
    for url in sorted(final_urls):
        if url not in sitemap_set and crawl.sitemap_urls:
            if page_types.get(url) in ("product", "category"):
                issues.append(Issue("medium", "S_NOT_IN_SITEMAP", url,
                                    "Product/category page is not in the sitemap.",
                                    "Add it to the sitemap so search engines discover it."))
    # Faceted URLs sitting in the sitemap.
    for url in sorted(sitemap_set):
        if is_faceted_url(url):
            issues.append(Issue("high", "S_FACETED_IN_SITEMAP", url,
                                "A filtered URL is listed in the sitemap — filter combinations should never be submitted for indexing.",
                                "Remove filtered URLs from the sitemap."))

    # Broken internal links + redirect chains.
    for url, page in sorted(pages.items()):
        if page.status and page.status >= 400:
            issues.append(Issue("high", "S_BROKEN_PAGE", url,
                                f"This page returns HTTP {page.status}.",
                                "Fix or redirect the page; remove links pointing at it."))
        if len(page.redirect_chain) > 2:
            issues.append(Issue("medium", "S_REDIRECT_CHAIN", url,
                                f"Redirect chain of {len(page.redirect_chain) - 1} hops before reaching this page.",
                                "Point old URLs straight at the final page in one hop."))
        for link in sorted(page.internal_links):
            target = pages.get(link)
            if target is not None and target.status and target.status >= 400:
                issues.append(Issue("high", "S_BROKEN_LINK", url,
                                    f"Links to {link}, which returns HTTP {target.status}.",
                                    "Fix the link target or remove the link."))

    # Click depth of products from the home page.
    home = crawl.start_url
    depths = _depths_from_home(pages, home)
    deep = [u for u in products if depths.get(u, 99) > 3]
    for url in sorted(deep):
        issues.append(Issue("medium", "S_PRODUCT_DEEP", url,
                            f"Product is {depths.get(url, '?')} clicks from the home page.",
                            "Link it from its category page and the home page's featured products."))

    # robots.txt / HTTPS (the HTTPS check is skipped for local folders —
    # saved files have no real scheme).
    if not crawl.robots_found:
        issues.append(Issue("low", "S_ROBOTS_MISSING", crawl.start_url,
                            "No robots.txt found at the site root.",
                            "Add a robots.txt (at minimum one that allows crawling and names the sitemap)."))
    if not crawl.local_mode and not crawl.is_https and crawl.start_url.startswith("http"):
        issues.append(Issue("critical", "S_NOT_HTTPS", crawl.start_url,
                            "Store is served over plain HTTP — browsers warn visitors and rankings suffer.",
                            "Move the store to HTTPS and redirect HTTP to HTTPS."))

    return {
        "pages_crawled": len(pages),
        "products": len(products),
        "categories": len(categories),
        "other_pages": len(pages) - len(products) - len(categories),
        "sitemap_urls": len(crawl.sitemap_urls),
        "orphan_products": sum(1 for i in issues if i.code == "S_ORPHAN_PRODUCT"),
        "broken_pages": sum(1 for i in issues if i.code == "S_BROKEN_PAGE"),
        "broken_links": sum(1 for i in issues if i.code == "S_BROKEN_LINK"),
        "faceted_in_sitemap": sum(1 for i in issues if i.code == "S_FACETED_IN_SITEMAP"),
        "redirect_chains": sum(1 for i in issues if i.code == "S_REDIRECT_CHAIN"),
        "https": crawl.is_https,
        "robots_found": crawl.robots_found,
    }


def audit_crawl(crawl: CrawlResult) -> AuditResult:
    """Run every check over a crawl and score the store."""
    page_types: dict[str, str] = {}
    for url, page in crawl.pages.items():
        page_types[url] = classify_page(page)

    issues: list[Issue] = []
    for url, page in sorted(crawl.pages.items()):
        ptype = page_types[url]
        if ptype == "product":
            check_product_page(page, issues)
        elif ptype == "category":
            check_category_page(page, issues)
        else:
            check_generic_page(page, issues)

    stats = run_site_checks(crawl, page_types, issues)

    lost = sum(SEVERITY_POINTS[i.severity] for i in issues)
    score = max(0, 100 - lost)
    issues.sort(key=lambda i: i.sort_key())
    stats["total_issues"] = len(issues)
    stats["critical"] = sum(1 for i in issues if i.severity == "critical")
    stats["high"] = sum(1 for i in issues if i.severity == "high")
    stats["medium"] = sum(1 for i in issues if i.severity == "medium")
    stats["low"] = sum(1 for i in issues if i.severity == "low")

    return AuditResult(
        site_url=crawl.start_url,
        pages=crawl.pages,
        page_types=page_types,
        issues=issues,
        score=score,
        grade=grade_for(score),
        stats=stats,
    )
