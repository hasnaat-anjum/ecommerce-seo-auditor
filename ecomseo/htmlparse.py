"""HTML parsing for the E-commerce SEO Auditor.

Uses only the Python standard library (html.parser). Extracts everything
the audit checks need from one page: title, meta description, canonical,
robots directives, headings, JSON-LD structured data, images, links and
visible text. No network access happens here.
"""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

# Words that mark a page as a "buy" page (product) when combined with a
# price or a Product schema block.
_BUY_WORDS = ("add to cart", "buy now", "add to bag", "add to basket")

# Query parameters that almost always mean a filtered / faceted view of a
# listing page rather than a distinct page.
_FACET_PARAMS = {
    "color", "colour", "size", "price", "sort", "order", "orderby",
    "brand", "material", "filter", "min_price", "max_price", "rating",
    "onsale", "in_stock", "category", "tag", "roast", "origin",
}

# Currency symbols / codes we look for when deciding whether a price is
# visible on the page.
_PRICE_RE = re.compile(
    r"(?:[$€£¥₹]|(?:USD|EUR|GBP|PKR|INR|AED|AUD|CAD)\s?)\s?\d[\d,]*(?:\.\d{2})?"
    r"|\d[\d,]*(?:\.\d{2})?\s?(?:USD|EUR|GBP|PKR|INR|AED|AUD|CAD|Rs\.?)",
    re.IGNORECASE,
)

_WORD_RE = re.compile(r"[A-Za-z0-9']+")


def normalise_url(url: str) -> str:
    """Lower-case scheme/host, drop the fragment, keep the rest as-is."""
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    return parsed._replace(scheme=scheme, netloc=netloc, fragment="").geturl()


def is_faceted_url(url: str) -> bool:
    """True when the URL carries filter/sort parameters (a faceted view)."""
    query = urlparse(url).query
    if not query:
        return False
    params = {part.split("=", 1)[0].lower() for part in query.split("&") if part}
    return bool(params & _FACET_PARAMS)


def is_variant_url(url: str) -> bool:
    """True when the URL looks like one variant of a product page."""
    query = urlparse(url).query
    if not query:
        return False
    params = {part.split("=", 1)[0].lower() for part in query.split("&") if part}
    return bool(params & {"variant", "variation", "option", "sku", "pid"})


class PageData:
    """Everything extracted from one fetched page."""

    def __init__(self, url: str):
        self.url = url
        self.status = 0
        self.final_url = url
        self.redirect_chain: list[tuple[int, str]] = []
        self.title = ""
        self.meta_description = ""
        self.meta_robots = ""
        self.canonical = ""
        self.h1s: list[str] = []
        self.h2_count = 0
        self.json_ld: list[dict] = []
        self.schema_types: set[str] = set()
        self.images: list[dict] = []  # {"src": str, "alt": str|None}
        self.internal_links: set[str] = set()
        self.external_links: set[str] = set()
        self.text = ""
        self.word_count = 0
        self.fetch_error = ""

    # -- derived signals -------------------------------------------------
    @property
    def has_product_schema(self) -> bool:
        return "Product" in self.schema_types

    @property
    def product_block(self) -> dict | None:
        for block in self.json_ld:
            if _type_of(block) == "Product":
                return block
        return None

    @property
    def has_breadcrumb_schema(self) -> bool:
        return "BreadcrumbList" in self.schema_types

    @property
    def price_visible(self) -> bool:
        return bool(_PRICE_RE.search(self.text))

    @property
    def out_of_stock_text(self) -> bool:
        lowered = self.text.lower()
        return any(
            phrase in lowered
            for phrase in ("out of stock", "sold out", "currently unavailable",
                           "out-of-stock", "temporarily unavailable")
        )

    @property
    def has_buy_button(self) -> bool:
        lowered = self.text.lower()
        return any(word in lowered for word in _BUY_WORDS)

    @property
    def noindex(self) -> bool:
        return "noindex" in self.meta_robots.lower()

    @property
    def is_faceted(self) -> bool:
        return is_faceted_url(self.final_url)

    @property
    def is_variant(self) -> bool:
        return is_variant_url(self.final_url)


def _type_of(block: dict) -> str:
    value = block.get("@type", "")
    if isinstance(value, list):
        return value[0] if value else ""
    return str(value)


def _collect_types(node, out: set[str]) -> None:
    """Recursively collect every @type value in a JSON-LD document."""
    if isinstance(node, dict):
        t = node.get("@type")
        if isinstance(t, str):
            out.add(t)
        elif isinstance(t, list):
            out.update(str(x) for x in t)
        for value in node.values():
            _collect_types(value, out)
    elif isinstance(node, list):
        for item in node:
            _collect_types(item, out)


class _PageParser(HTMLParser):
    """Single-pass parser filling a PageData object."""

    def __init__(self, page: PageData, base_url: str):
        super().__init__(convert_charrefs=True)
        self.page = page
        self.base_url = base_url
        self._in_title = False
        self._in_h1 = False
        self._in_json_ld = False
        self._json_ld_buf: list[str] = []
        self._skip = False  # inside <script> (non-LD) or <style>
        self._text_parts: list[str] = []
        self._h1_buf: list[str] = []

    # -- tags ------------------------------------------------------------
    def handle_starttag(self, tag, attrs):
        attrs_d = dict(attrs)
        if tag == "title":
            self._in_title = True
        elif tag == "h1":
            self._in_h1 = True
            self._h1_buf = []
        elif tag == "h2":
            self.page.h2_count += 1
        elif tag == "meta":
            name = (attrs_d.get("name") or "").lower()
            prop = (attrs_d.get("property") or "").lower()
            if name == "description":
                self.page.meta_description = attrs_d.get("content", "").strip()
            elif name == "robots":
                self.page.meta_robots = attrs_d.get("content", "").strip()
            elif prop in ("og:title", "og:description"):
                pass  # collected only if title/description are missing
        elif tag == "link":
            rel = (attrs_d.get("rel") or "").lower()
            if rel == "canonical":
                href = attrs_d.get("href", "")
                if href:
                    self.page.canonical = normalise_url(urljoin(self.base_url, href))
        elif tag == "script":
            if (attrs_d.get("type") or "").strip().lower() == "application/ld+json":
                self._in_json_ld = True
                self._json_ld_buf = []
            else:
                self._skip = True
        elif tag == "style":
            self._skip = True
        elif tag == "img":
            self.page.images.append({
                "src": urljoin(self.base_url, attrs_d.get("src", "")),
                "alt": attrs_d.get("alt"),
            })
        elif tag == "a":
            href = attrs_d.get("href", "").strip()
            if href and not href.startswith(("#", "mailto:", "tel:", "javascript:")):
                absolute = normalise_url(urljoin(self.base_url, href))
                if urlparse(absolute).netloc == urlparse(self.base_url).netloc:
                    self.page.internal_links.add(absolute)
                elif urlparse(absolute).scheme in ("http", "https"):
                    self.page.external_links.add(absolute)

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag == "h1":
            self._in_h1 = False
            text = "".join(self._h1_buf).strip()
            if text:
                self.page.h1s.append(text)
        elif tag == "script":
            if self._in_json_ld:
                self._in_json_ld = False
                raw = "".join(self._json_ld_buf).strip()
                if raw:
                    try:
                        data = json.loads(raw)
                    except json.JSONDecodeError:
                        data = None
                    if isinstance(data, dict):
                        self.page.json_ld.append(data)
                        _collect_types(data, self.page.schema_types)
                    elif isinstance(data, list):
                        for item in data:
                            if isinstance(item, dict):
                                self.page.json_ld.append(item)
                                _collect_types(item, self.page.schema_types)
            self._skip = False
        elif tag == "style":
            self._skip = False

    def handle_data(self, data):
        if self._in_json_ld:
            self._json_ld_buf.append(data)
            return
        if self._skip:
            return
        if self._in_title:
            self.page.title += data.strip()
            return
        if self._in_h1:
            self._h1_buf.append(data)
        self._text_parts.append(data)

    def finish(self):
        text = " ".join(part.strip() for part in self._text_parts if part.strip())
        self.page.text = re.sub(r"\s+", " ", text)
        self.page.word_count = len(_WORD_RE.findall(self.page.text))


def parse_html(url: str, html: str) -> PageData:
    """Parse raw HTML into a PageData object."""
    page = PageData(url)
    parser = _PageParser(page, url)
    parser.feed(html)
    parser.close()
    parser.finish()
    return page


def word_shingles(text: str, size: int = 5) -> set[str]:
    """Word n-gram shingles used for near-duplicate detection."""
    words = [w.lower() for w in _WORD_RE.findall(text)]
    if len(words) < size:
        return {" ".join(words)} if words else set()
    return {" ".join(words[i:i + size]) for i in range(len(words) - size + 1)}


def jaccard(a: set, b: set) -> float:
    """Jaccard similarity between two sets (0.0 when either is empty)."""
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)
