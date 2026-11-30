"""Fetching and crawling for the E-commerce SEO Auditor.

Two modes:

* live  -- fetch real URLs with urllib, following redirects manually so
  chains and loops are recorded, honouring robots.txt, seeding from a
  sitemap or a start URL.
* local -- read a folder of saved HTML files (plus an optional
  sitemap.xml / robots.txt in the same folder). Used by the demo store,
  tests and CI runs where no network is wanted.

Only the standard library is used. Every fetch is polite: a real
User-Agent, a short delay between requests, a page cap and a hop cap.
"""

from __future__ import annotations

import os
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import deque

from .htmlparse import PageData, normalise_url, parse_html

USER_AGENT = (
    "EcommerceSEO-Auditor/1.0 "
    "(+https://github.com/hasnaat-anjum/ecommerce-seo-auditor)"
)
DEFAULT_TIMEOUT = 12
DEFAULT_MAX_PAGES = 200
DEFAULT_DELAY = 0.2
MAX_REDIRECT_HOPS = 5


class FetchResult:
    """Outcome of fetching one URL."""

    def __init__(self, url: str):
        self.url = url
        self.status = 0
        self.final_url = url
        self.chain: list[tuple[int, str]] = []  # (status, url) per hop
        self.html = ""
        self.content_type = ""
        self.error = ""

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300 and bool(self.html)


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Stop urllib from following redirects so we can record the chain."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _build_opener() -> urllib.request.OpenerDirector:
    opener = urllib.request.build_opener(_NoRedirectHandler())
    opener.addheaders = [("User-Agent", USER_AGENT)]
    return opener


def fetch_url(url: str, opener=None, timeout: int = DEFAULT_TIMEOUT) -> FetchResult:
    """Fetch one URL, following redirects manually (max 5 hops)."""
    opener = opener or _build_opener()
    result = FetchResult(url)
    current = url
    for _ in range(MAX_REDIRECT_HOPS + 1):
        request = urllib.request.Request(current, method="GET")
        try:
            with opener.open(request, timeout=timeout) as response:
                status = response.status
                result.chain.append((status, current))
                if status in (301, 302, 303, 307, 308):
                    location = response.headers.get("Location")
                    if not location:
                        result.status = status
                        result.final_url = current
                        result.error = "redirect without Location header"
                        return result
                    current = urllib.parse.urljoin(current, location)
                    continue
                result.status = status
                result.final_url = current
                result.content_type = response.headers.get("Content-Type", "")
                if "html" in result.content_type.lower() or status == 200:
                    raw = response.read()
                    charset = response.headers.get_content_charset() or "utf-8"
                    result.html = raw.decode(charset, errors="replace")
                return result
        except urllib.error.HTTPError as exc:
            result.chain.append((exc.code, current))
            result.status = exc.code
            result.final_url = current
            if exc.code in (301, 302, 303, 307, 308):
                location = exc.headers.get("Location") if exc.headers else None
                if location:
                    current = urllib.parse.urljoin(current, location)
                    continue
            result.error = f"HTTP {exc.code}"
            return result
        except Exception as exc:  # network error, timeout, bad SSL, ...
            result.status = 0
            result.final_url = current
            result.error = f"{type(exc).__name__}: {exc}"
            return result
    result.status = 0
    result.error = "redirect loop: more than 5 hops"
    return result


def fetch_page(url: str, opener=None, timeout: int = DEFAULT_TIMEOUT) -> PageData:
    """Fetch a URL and parse it into a PageData (empty on failure)."""
    result = fetch_url(url, opener=opener, timeout=timeout)
    page = PageData(url)
    page.status = result.status
    page.final_url = result.final_url
    page.redirect_chain = result.chain
    page.fetch_error = result.error
    if result.ok:
        parsed = parse_html(result.final_url, result.html)
        parsed.status = result.status
        parsed.final_url = result.final_url
        parsed.redirect_chain = result.chain
        return parsed
    return page


# ---------------------------------------------------------------- robots.txt

def parse_robots_txt(text: str, user_agent: str = "*") -> tuple[set[str], list[str]]:
    """Return (disallowed path prefixes, sitemap URLs) for our crawler.

    Only the rules that apply to "*" (or our own user-agent token) are
    honoured. Comment lines and empty lines are ignored.
    """
    disallowed: set[str] = set()
    sitemaps: list[str] = []
    current_agents: list[str] = []
    applies = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, _, value = line.partition(":")
        key = key.strip().lower()
        value = value.strip()
        if key == "user-agent":
            current_agents = [a.strip().lower() for a in value.split()]
            applies = "*" in current_agents or "ecommerceseo-auditor" in " ".join(current_agents)
        elif key == "disallow" and applies and value:
            disallowed.add(value)
        elif key == "sitemap" and value:
            sitemaps.append(value)
    return disallowed, sitemaps


def is_disallowed(path: str, disallowed: set[str]) -> bool:
    """True when a robots.txt prefix rule blocks this path."""
    for prefix in disallowed:
        if path.startswith(prefix):
            return True
    return False


# ---------------------------------------------------------------- sitemaps

def parse_sitemap_xml(text: str) -> tuple[list[str], list[str]]:
    """Parse a sitemap or sitemap index.

    Returns (page URLs, child sitemap URLs). Namespaces are ignored by
    matching on the local tag name.
    """
    pages: list[str] = []
    children: list[str] = []
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return pages, children

    def local(tag: str) -> str:
        return tag.rsplit("}", 1)[-1]

    if local(root.tag) == "sitemapindex":
        for node in root:
            if local(node.tag) != "sitemap":
                continue
            for child in node:
                if local(child.tag) == "loc" and child.text:
                    children.append(child.text.strip())
    else:
        for node in root:
            if local(node.tag) != "url":
                continue
            for child in node:
                if local(child.tag) == "loc" and child.text:
                    pages.append(child.text.strip())
    return pages, children


def fetch_sitemap_urls(sitemap_url: str, opener=None,
                       max_sitemaps: int = 10) -> list[str]:
    """Follow a sitemap (or index) and return every page URL it lists."""
    opener = opener or _build_opener()
    pages: list[str] = []
    queue = deque([sitemap_url])
    seen: set[str] = set()
    while queue and len(seen) < max_sitemaps:
        current = queue.popleft()
        if current in seen:
            continue
        seen.add(current)
        result = fetch_url(current, opener=opener)
        if not result.ok:
            continue
        found, children = parse_sitemap_xml(result.html)
        pages.extend(found)
        queue.extend(children)
    # De-duplicate, keep order.
    return list(dict.fromkeys(pages))


# ---------------------------------------------------------------- crawling

class CrawlResult:
    """Everything one crawl run found."""

    def __init__(self, start_url: str):
        self.start_url = start_url
        self.pages: dict[str, PageData] = {}
        self.sitemap_urls: list[str] = []
        self.robots_disallowed: set[str] = set()
        self.robots_sitemaps: list[str] = []
        self.robots_found = False
        self.skipped_disallowed: list[str] = []
        self.errors: list[str] = []
        self.local_mode = False  # True when crawling saved files, not the web

    @property
    def is_https(self) -> bool:
        return urllib.parse.urlparse(self.start_url).scheme == "https"


def _same_host(url: str, base: str) -> bool:
    return urllib.parse.urlparse(url).netloc == urllib.parse.urlparse(base).netloc


def crawl_live(start_url: str, sitemap_url: str | None = None,
               max_pages: int = DEFAULT_MAX_PAGES,
               delay: float = DEFAULT_DELAY,
               timeout: int = DEFAULT_TIMEOUT) -> CrawlResult:
    """Crawl a live store: seed from sitemap (or the start page), BFS."""
    result = CrawlResult(start_url)
    opener = _build_opener()
    host = urllib.parse.urlparse(start_url).netloc

    # robots.txt first: it tells us what not to fetch and where sitemaps live.
    robots_url = f"{urllib.parse.urlparse(start_url).scheme}://{host}/robots.txt"
    robots = fetch_url(robots_url, opener=opener, timeout=timeout)
    if robots.ok:
        result.robots_found = True
        result.robots_disallowed, result.robots_sitemaps = parse_robots_txt(robots.html)

    seeds: list[str] = []
    if sitemap_url:
        result.sitemap_urls = fetch_sitemap_urls(sitemap_url, opener=opener)
        seeds.extend(result.sitemap_urls)
    elif result.robots_sitemaps:
        for sm in result.robots_sitemaps:
            result.sitemap_urls.extend(fetch_sitemap_urls(sm, opener=opener))
        seeds.extend(result.sitemap_urls)
    seeds.append(start_url)

    queue: deque[str] = deque()
    queued: set[str] = set()
    for seed in seeds:
        norm = normalise_url(seed)
        if norm not in queued and _same_host(norm, start_url):
            queue.append(norm)
            queued.add(norm)

    while queue and len(result.pages) < max_pages:
        url = queue.popleft()
        path = urllib.parse.urlparse(url).path or "/"
        if is_disallowed(path, result.robots_disallowed):
            result.skipped_disallowed.append(url)
            continue
        page = fetch_page(url, opener=opener, timeout=timeout)
        result.pages[page.final_url] = page
        if page.fetch_error:
            result.errors.append(f"{url}: {page.fetch_error}")
        for link in sorted(page.internal_links):
            if link not in queued and link not in result.pages and _same_host(link, start_url):
                queue.append(link)
                queued.add(link)
        if delay:
            time.sleep(delay)
    return result


def crawl_local(directory: str) -> CrawlResult:
    """Crawl a folder of saved HTML files (no network at all).

    Files map to URLs under http://demo.local/ — e.g. products/a.html
    becomes http://demo.local/products/a.html. A sitemap.xml and a
    robots.txt in the folder are honoured the same way as live ones.
    """
    base = "http://demo.local"
    result = CrawlResult(base + "/")
    result.local_mode = True
    directory = os.path.abspath(directory)

    robots_path = os.path.join(directory, "robots.txt")
    if os.path.isfile(robots_path):
        result.robots_found = True
        with open(robots_path, encoding="utf-8", errors="replace") as fh:
            result.robots_disallowed, result.robots_sitemaps = parse_robots_txt(fh.read())

    sitemap_path = os.path.join(directory, "sitemap.xml")
    if os.path.isfile(sitemap_path):
        with open(sitemap_path, encoding="utf-8", errors="replace") as fh:
            pages, _children = parse_sitemap_xml(fh.read())
        result.sitemap_urls = pages

    html_files: dict[str, str] = {}  # url -> filesystem path
    for root, _dirs, files in os.walk(directory):
        for name in files:
            if not name.lower().endswith((".html", ".htm")):
                continue
            full = os.path.join(root, name)
            rel = os.path.relpath(full, directory).replace(os.sep, "/")
            if rel == "index.html":
                url = base + "/"
            else:
                url = base + "/" + rel
            html_files[normalise_url(url)] = full

    for url, path in sorted(html_files.items()):
        if is_disallowed(urllib.parse.urlparse(url).path,
                         result.robots_disallowed):
            result.skipped_disallowed.append(url)
            continue
        with open(path, encoding="utf-8", errors="replace") as fh:
            html = fh.read()
        page = parse_html(url, html)
        page.status = 200
        page.final_url = url
        result.pages[url] = page

    # A link such as /products/french-press.html?variant=1l is a distinct
    # URL a live crawler would fetch separately, so give it its own page
    # entry with the same file content (this is what makes variant-URL
    # and faceted-URL checks fire in local mode too).
    extra: dict[str, PageData] = {}
    for page in list(result.pages.values()):
        for link in page.internal_links:
            parsed = urllib.parse.urlparse(link)
            if not parsed.query:
                continue
            plain = normalise_url(
                urllib.parse.urlunparse(parsed._replace(query="")))
            if plain in html_files and link not in result.pages:
                with open(html_files[plain], encoding="utf-8",
                          errors="replace") as fh:
                    html = fh.read()
                variant_page = parse_html(link, html)
                variant_page.status = 200
                variant_page.final_url = link
                extra[link] = variant_page
    result.pages.update(extra)
    return result
