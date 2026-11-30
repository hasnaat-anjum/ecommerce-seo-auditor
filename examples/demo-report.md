# E-commerce SEO Audit — http://demo.local/

**Score: 0/100 (Grade F)**

| Metric | Value |
|---|---|
| Pages crawled | 12 |
| Product pages | 6 |
| Category pages | 5 |
| Other pages | 1 |
| URLs in sitemap | 8 |
| Total issues | 64 |
| Critical | 5 |
| High | 26 |
| Medium | 20 |
| Low | 13 |

## Fix list (worst first)

### [CRITICAL] P_SCHEMA_MISSING

- **Page:** http://demo.local/products/decaf.html
- **Problem:** No Product structured data — the page cannot win product rich results.
- **Fix:** Add JSON-LD Product schema with name, image, offers (price, currency, availability).

### [CRITICAL] P_SCHEMA_MISSING

- **Page:** http://demo.local/products/french-press.html
- **Problem:** No Product structured data — the page cannot win product rich results.
- **Fix:** Add JSON-LD Product schema with name, image, offers (price, currency, availability).

### [CRITICAL] P_SCHEMA_MISSING

- **Page:** http://demo.local/products/french-press.html?variant=1l
- **Problem:** No Product structured data — the page cannot win product rich results.
- **Fix:** Add JSON-LD Product schema with name, image, offers (price, currency, availability).

### [CRITICAL] P_SCHEMA_PRICE

- **Page:** http://demo.local/products/pour-over-set.html
- **Problem:** Product schema has no offers.price — price rich results are impossible.
- **Fix:** Add offers.price (and priceCurrency) to the Product schema.

### [CRITICAL] P_STOCK_CONTRADICTION

- **Page:** http://demo.local/products/ceramic-set.html
- **Problem:** Page text says out of stock but the schema says InStock — Google may flag it as misleading.
- **Fix:** Set offers.availability to OutOfStock in the schema until stock returns.

### [HIGH] C_FACETED_PAGE

- **Page:** http://demo.local/categories/coffee.html?roast=dark
- **Problem:** This is a filtered URL — filter combinations can be indexed as duplicate pages.
- **Fix:** Canonical filtered URLs to the clean category URL, or noindex them.

### [HIGH] C_FACETED_PAGE

- **Page:** http://demo.local/categories/coffee.html?roast=light
- **Problem:** This is a filtered URL — filter combinations can be indexed as duplicate pages.
- **Fix:** Canonical filtered URLs to the clean category URL, or noindex them.

### [HIGH] C_FACETED_PAGE

- **Page:** http://demo.local/categories/coffee.html?sort=price
- **Problem:** This is a filtered URL — filter combinations can be indexed as duplicate pages.
- **Fix:** Canonical filtered URLs to the clean category URL, or noindex them.

### [HIGH] C_THIN

- **Page:** http://demo.local/categories/coffee.html
- **Problem:** Only 29 words of text — thin category pages rarely outrank competitors.
- **Fix:** Add 150+ words of useful category copy: what the range covers, how to choose, top picks.

### [HIGH] C_THIN

- **Page:** http://demo.local/categories/coffee.html?roast=dark
- **Problem:** Only 29 words of text — thin category pages rarely outrank competitors.
- **Fix:** Add 150+ words of useful category copy: what the range covers, how to choose, top picks.

### [HIGH] C_THIN

- **Page:** http://demo.local/categories/coffee.html?roast=light
- **Problem:** Only 29 words of text — thin category pages rarely outrank competitors.
- **Fix:** Add 150+ words of useful category copy: what the range covers, how to choose, top picks.

### [HIGH] C_THIN

- **Page:** http://demo.local/categories/coffee.html?sort=price
- **Problem:** Only 29 words of text — thin category pages rarely outrank competitors.
- **Fix:** Add 150+ words of useful category copy: what the range covers, how to choose, top picks.

### [HIGH] P_CANONICAL_MISSING

- **Page:** http://demo.local/products/french-press.html
- **Problem:** No canonical tag — duplicate versions of this page can split ranking signals.
- **Fix:** Add <link rel="canonical"> pointing at this page's own URL.

### [HIGH] P_CANONICAL_MISSING

- **Page:** http://demo.local/products/french-press.html?variant=1l
- **Problem:** No canonical tag — duplicate versions of this page can split ranking signals.
- **Fix:** Add <link rel="canonical"> pointing at this page's own URL.

### [HIGH] P_DESC_THIN

- **Page:** http://demo.local/products/decaf.html
- **Problem:** Only 12 words of text — thin product pages rarely rank.
- **Fix:** Write at least 100 words: what it is, who it is for, materials, size, care, what's in the box.

### [HIGH] P_DESC_THIN

- **Page:** http://demo.local/products/french-press.html
- **Problem:** Only 27 words of text — thin product pages rarely rank.
- **Fix:** Write at least 100 words: what it is, who it is for, materials, size, care, what's in the box.

### [HIGH] P_DESC_THIN

- **Page:** http://demo.local/products/french-press.html?variant=1l
- **Problem:** Only 27 words of text — thin product pages rarely rank.
- **Fix:** Write at least 100 words: what it is, who it is for, materials, size, care, what's in the box.

### [HIGH] S_DESC_DUPLICATE

- **Page:** http://demo.local/products/ceramic-set.html
- **Problem:** Product description is near-identical to another product's.
- **Fix:** Rewrite the description so each product page is unique (copied supplier text is the usual cause).

### [HIGH] S_DESC_DUPLICATE

- **Page:** http://demo.local/products/french-press.html
- **Problem:** Product description is near-identical to another product's.
- **Fix:** Rewrite the description so each product page is unique (copied supplier text is the usual cause).

### [HIGH] S_DESC_DUPLICATE

- **Page:** http://demo.local/products/french-press.html?variant=1l
- **Problem:** Product description is near-identical to another product's.
- **Fix:** Rewrite the description so each product page is unique (copied supplier text is the usual cause).

### [HIGH] S_DESC_DUPLICATE

- **Page:** http://demo.local/products/pour-over-set.html
- **Problem:** Product description is near-identical to another product's.
- **Fix:** Rewrite the description so each product page is unique (copied supplier text is the usual cause).

### [HIGH] S_FACETED_IN_SITEMAP

- **Page:** http://demo.local/categories/coffee.html?roast=dark
- **Problem:** A filtered URL is listed in the sitemap — filter combinations should never be submitted for indexing.
- **Fix:** Remove filtered URLs from the sitemap.

### [HIGH] S_ORPHAN_PRODUCT

- **Page:** http://demo.local/products/ceramic-set.html
- **Problem:** Product is in the sitemap but no crawled page links to it — crawlers may never find it.
- **Fix:** Link the product from its category page and from related products.

### [HIGH] S_TITLE_DUPLICATE

- **Page:** http://demo.local/categories/coffee.html
- **Problem:** Title is shared by 4 pages: "coffee beans — bean & leaf".
- **Fix:** Give every page a unique title.

### [HIGH] S_TITLE_DUPLICATE

- **Page:** http://demo.local/categories/coffee.html?roast=dark
- **Problem:** Title is shared by 4 pages: "coffee beans — bean & leaf".
- **Fix:** Give every page a unique title.

### [HIGH] S_TITLE_DUPLICATE

- **Page:** http://demo.local/categories/coffee.html?roast=light
- **Problem:** Title is shared by 4 pages: "coffee beans — bean & leaf".
- **Fix:** Give every page a unique title.

### [HIGH] S_TITLE_DUPLICATE

- **Page:** http://demo.local/categories/coffee.html?sort=price
- **Problem:** Title is shared by 4 pages: "coffee beans — bean & leaf".
- **Fix:** Give every page a unique title.

### [HIGH] S_TITLE_DUPLICATE

- **Page:** http://demo.local/products/ceramic-set.html
- **Problem:** Title is shared by 2 pages: "ceramic pour over set — bean & leaf".
- **Fix:** Give every page a unique title.

### [HIGH] S_TITLE_DUPLICATE

- **Page:** http://demo.local/products/french-press.html
- **Problem:** Title is shared by 2 pages: "french press 1l — bean & leaf".
- **Fix:** Give every page a unique title.

### [HIGH] S_TITLE_DUPLICATE

- **Page:** http://demo.local/products/french-press.html?variant=1l
- **Problem:** Title is shared by 2 pages: "french press 1l — bean & leaf".
- **Fix:** Give every page a unique title.

### [HIGH] S_TITLE_DUPLICATE

- **Page:** http://demo.local/products/pour-over-set.html
- **Problem:** Title is shared by 2 pages: "ceramic pour over set — bean & leaf".
- **Fix:** Give every page a unique title.

### [MEDIUM] C_FACET_LINKS

- **Page:** http://demo.local/categories/coffee.html
- **Problem:** Links to 3 filtered URLs (?color=, ?sort=...) — crawlers can wander into endless filter combinations.
- **Fix:** Add rel=nofollow to filter links, or noindex/canonical the filtered URLs.

### [MEDIUM] C_FACET_LINKS

- **Page:** http://demo.local/categories/coffee.html?roast=dark
- **Problem:** Links to 3 filtered URLs (?color=, ?sort=...) — crawlers can wander into endless filter combinations.
- **Fix:** Add rel=nofollow to filter links, or noindex/canonical the filtered URLs.

### [MEDIUM] C_FACET_LINKS

- **Page:** http://demo.local/categories/coffee.html?roast=light
- **Problem:** Links to 3 filtered URLs (?color=, ?sort=...) — crawlers can wander into endless filter combinations.
- **Fix:** Add rel=nofollow to filter links, or noindex/canonical the filtered URLs.

### [MEDIUM] C_FACET_LINKS

- **Page:** http://demo.local/categories/coffee.html?sort=price
- **Problem:** Links to 3 filtered URLs (?color=, ?sort=...) — crawlers can wander into endless filter combinations.
- **Fix:** Add rel=nofollow to filter links, or noindex/canonical the filtered URLs.

### [MEDIUM] G_TITLE_LONG

- **Page:** http://demo.local/
- **Problem:** Title is 63 characters — Google truncates past ~60.
- **Fix:** Shorten the title to under 60 characters, keeping the keyword and brand.

### [MEDIUM] P_IMG_ALT_MISSING

- **Page:** http://demo.local/products/decaf.html
- **Problem:** 1 of 1 images have no alt text.
- **Fix:** Write descriptive alt text for every product image (it feeds image search and accessibility).

### [MEDIUM] P_META_MISSING

- **Page:** http://demo.local/products/decaf.html
- **Problem:** No meta description — Google writes its own snippet.
- **Fix:** Add a 120-155 character meta description with the keyword and a reason to click.

### [MEDIUM] P_PRICE_HIDDEN

- **Page:** http://demo.local/products/decaf.html
- **Problem:** No price is visible in the page text — shoppers (and AI assistants) cannot see what it costs.
- **Fix:** Show the price as plain text on the page, not only inside an image or script.

### [MEDIUM] P_VARIANT_URL

- **Page:** http://demo.local/products/french-press.html?variant=1l
- **Problem:** This is a variant URL (?variant=...) — each variant can rank as a duplicate page.
- **Fix:** Canonical variant URLs to the main product page, or noindex them.

### [MEDIUM] S_META_DUPLICATE

- **Page:** http://demo.local/categories/coffee.html
- **Problem:** Meta description is shared by 4 pages.
- **Fix:** Write a unique meta description per page.

### [MEDIUM] S_META_DUPLICATE

- **Page:** http://demo.local/categories/coffee.html?roast=dark
- **Problem:** Meta description is shared by 4 pages.
- **Fix:** Write a unique meta description per page.

### [MEDIUM] S_META_DUPLICATE

- **Page:** http://demo.local/categories/coffee.html?roast=light
- **Problem:** Meta description is shared by 4 pages.
- **Fix:** Write a unique meta description per page.

### [MEDIUM] S_META_DUPLICATE

- **Page:** http://demo.local/categories/coffee.html?sort=price
- **Problem:** Meta description is shared by 4 pages.
- **Fix:** Write a unique meta description per page.

### [MEDIUM] S_META_DUPLICATE

- **Page:** http://demo.local/products/french-press.html
- **Problem:** Meta description is shared by 2 pages.
- **Fix:** Write a unique meta description per page.

### [MEDIUM] S_META_DUPLICATE

- **Page:** http://demo.local/products/french-press.html?variant=1l
- **Problem:** Meta description is shared by 2 pages.
- **Fix:** Write a unique meta description per page.

### [MEDIUM] S_NOT_IN_SITEMAP

- **Page:** http://demo.local/categories/coffee.html?roast=light
- **Problem:** Product/category page is not in the sitemap.
- **Fix:** Add it to the sitemap so search engines discover it.

### [MEDIUM] S_NOT_IN_SITEMAP

- **Page:** http://demo.local/categories/coffee.html?sort=price
- **Problem:** Product/category page is not in the sitemap.
- **Fix:** Add it to the sitemap so search engines discover it.

### [MEDIUM] S_NOT_IN_SITEMAP

- **Page:** http://demo.local/products/decaf.html
- **Problem:** Product/category page is not in the sitemap.
- **Fix:** Add it to the sitemap so search engines discover it.

### [MEDIUM] S_NOT_IN_SITEMAP

- **Page:** http://demo.local/products/french-press.html?variant=1l
- **Problem:** Product/category page is not in the sitemap.
- **Fix:** Add it to the sitemap so search engines discover it.

### [MEDIUM] S_PRODUCT_DEEP

- **Page:** http://demo.local/products/ceramic-set.html
- **Problem:** Product is ? clicks from the home page.
- **Fix:** Link it from its category page and the home page's featured products.

### [LOW] C_TITLE_SHORT

- **Page:** http://demo.local/categories/coffee.html
- **Problem:** Title is only 26 characters — thin titles win fewer clicks.
- **Fix:** Expand the title with the product/category benefit or a key feature.

### [LOW] C_TITLE_SHORT

- **Page:** http://demo.local/categories/coffee.html?roast=dark
- **Problem:** Title is only 26 characters — thin titles win fewer clicks.
- **Fix:** Expand the title with the product/category benefit or a key feature.

### [LOW] C_TITLE_SHORT

- **Page:** http://demo.local/categories/coffee.html?roast=light
- **Problem:** Title is only 26 characters — thin titles win fewer clicks.
- **Fix:** Expand the title with the product/category benefit or a key feature.

### [LOW] C_TITLE_SHORT

- **Page:** http://demo.local/categories/coffee.html?sort=price
- **Problem:** Title is only 26 characters — thin titles win fewer clicks.
- **Fix:** Expand the title with the product/category benefit or a key feature.

### [LOW] P_BREADCRUMB_MISSING

- **Page:** http://demo.local/products/ceramic-set.html
- **Problem:** No BreadcrumbList schema — the page loses breadcrumb rich results.
- **Fix:** Add BreadcrumbList JSON-LD (Home > Category > Product).

### [LOW] P_BREADCRUMB_MISSING

- **Page:** http://demo.local/products/decaf.html
- **Problem:** No BreadcrumbList schema — the page loses breadcrumb rich results.
- **Fix:** Add BreadcrumbList JSON-LD (Home > Category > Product).

### [LOW] P_BREADCRUMB_MISSING

- **Page:** http://demo.local/products/french-press.html
- **Problem:** No BreadcrumbList schema — the page loses breadcrumb rich results.
- **Fix:** Add BreadcrumbList JSON-LD (Home > Category > Product).

### [LOW] P_BREADCRUMB_MISSING

- **Page:** http://demo.local/products/french-press.html?variant=1l
- **Problem:** No BreadcrumbList schema — the page loses breadcrumb rich results.
- **Fix:** Add BreadcrumbList JSON-LD (Home > Category > Product).

### [LOW] P_SCHEMA_REVIEW

- **Page:** http://demo.local/products/ceramic-set.html
- **Problem:** No review or rating data in the Product schema.
- **Fix:** Add aggregateRating once the product has reviews — it powers star snippets.

### [LOW] P_SCHEMA_REVIEW

- **Page:** http://demo.local/products/pour-over-set.html
- **Problem:** No review or rating data in the Product schema.
- **Fix:** Add aggregateRating once the product has reviews — it powers star snippets.

### [LOW] P_TITLE_SHORT

- **Page:** http://demo.local/products/decaf.html
- **Problem:** Title is only 12 characters — thin titles win fewer clicks.
- **Fix:** Expand the title with the product/category benefit or a key feature.

### [LOW] P_TITLE_SHORT

- **Page:** http://demo.local/products/french-press.html
- **Problem:** Title is only 29 characters — thin titles win fewer clicks.
- **Fix:** Expand the title with the product/category benefit or a key feature.

### [LOW] P_TITLE_SHORT

- **Page:** http://demo.local/products/french-press.html?variant=1l
- **Problem:** Title is only 29 characters — thin titles win fewer clicks.
- **Fix:** Expand the title with the product/category benefit or a key feature.

## Issues per page

| Page | Type | Issues |
|---|---|---|
| http://demo.local/ | other | 1 |
| http://demo.local/categories/coffee.html | category | 5 |
| http://demo.local/categories/coffee.html?roast=dark | category | 7 |
| http://demo.local/categories/coffee.html?roast=light | category | 7 |
| http://demo.local/categories/coffee.html?sort=price | category | 7 |
| http://demo.local/categories/gear.html | category | 0 |
| http://demo.local/products/ceramic-set.html | product | 7 |
| http://demo.local/products/decaf.html | product | 8 |
| http://demo.local/products/espresso-blend.html | product | 0 |
| http://demo.local/products/french-press.html | product | 8 |
| http://demo.local/products/french-press.html?variant=1l | product | 10 |
| http://demo.local/products/pour-over-set.html | product | 4 |
