"""E-commerce SEO Auditor — audit a whole online store's SEO from the terminal.

Free, local-first, no API key: crawl a store from its sitemap, score every
product and category page, and get a prioritised fix list.
"""

from .checks import audit_crawl, grade_for
from .crawler import crawl_live, crawl_local
from .store import AuditStore

__all__ = ["audit_crawl", "grade_for", "crawl_live", "crawl_local", "AuditStore"]
__version__ = "1.0.0"
