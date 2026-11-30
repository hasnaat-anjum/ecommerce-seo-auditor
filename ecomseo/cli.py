"""Command-line interface for the E-commerce SEO Auditor.

Subcommands:

* audit      crawl a store and score it (live sitemap/URL, or a local
             folder of HTML). Writes terminal + file reports and saves a
             snapshot to the history store.
* compare    diff two snapshots (default: the two most recent).
* history    list saved snapshots.
* dashboard  latest audit summary plus the score trend.

Examples:

    python -m ecomseo audit --sitemap https://example.com/sitemap.xml
    python -m ecomseo audit --url https://example.com --max-pages 100
    python -m ecomseo audit --local-dir examples/demo-store --out-dir out
    python -m ecomseo compare
    python -m ecomseo history
"""

from __future__ import annotations

import argparse
import os
import sys

from .checks import audit_crawl
from .crawler import crawl_live, crawl_local
from .reports import (csv_report, html_report, json_report,
                      markdown_report, terminal_report)
from .store import AuditStore, compare_snapshots

DEFAULT_STORE = ".ecomseo-store.json"


def _write_reports(audit, out_dir: str, formats: list[str]) -> dict[str, str]:
    """Write the requested report files; returns {format: path}."""
    os.makedirs(out_dir, exist_ok=True)
    writers = {
        "md": ("audit.md", markdown_report),
        "json": ("audit.json", json_report),
        "csv": ("audit.csv", csv_report),
        "html": ("audit.html", html_report),
    }
    written: dict[str, str] = {}
    for fmt in formats:
        filename, writer = writers[fmt]
        path = os.path.join(out_dir, filename)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(writer(audit))
        written[fmt] = path
    return written


def _issue_counts(audit) -> dict:
    return {
        "total": len(audit.issues),
        "critical": audit.stats.get("critical", 0),
        "high": audit.stats.get("high", 0),
        "medium": audit.stats.get("medium", 0),
        "low": audit.stats.get("low", 0),
    }


def cmd_audit(args: argparse.Namespace) -> int:
    if args.local_dir:
        crawl = crawl_local(args.local_dir)
    else:
        start = args.url
        if args.sitemap:
            start = args.sitemap.replace("sitemap.xml", "").rstrip("/") or args.sitemap
            if not args.url:
                # Derive the store root from the sitemap URL.
                from urllib.parse import urlparse
                parsed = urlparse(args.sitemap)
                start = f"{parsed.scheme}://{parsed.netloc}/"
        crawl = crawl_live(start, sitemap_url=args.sitemap,
                           max_pages=args.max_pages, delay=args.delay)
    audit = audit_crawl(crawl)

    print(terminal_report(audit))
    print()

    store = AuditStore(args.store)
    snapshot = store.add_snapshot(audit.site_url, audit.score, audit.grade,
                                  audit.stats, _issue_counts(audit))
    print(f"Snapshot saved: {snapshot['id']} ({snapshot['date']})")

    if args.out_dir:
        written = _write_reports(audit, args.out_dir, args.format)
        for fmt, path in written.items():
            print(f"  {fmt}: {path}")
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    store = AuditStore(args.store)
    snaps = store.snapshots()
    if len(snaps) < 2 and not (args.a and args.b):
        print("Need at least two snapshots to compare. Run `audit` twice first.")
        return 1
    older = store.find(args.a) if args.a else snaps[-2]
    newer = store.find(args.b) if args.b else snaps[-1]
    if older is None or newer is None:
        print("Snapshot id not found. Run `history` to see saved ids.")
        return 1
    diff = compare_snapshots(older, newer)
    print(f"Compare {diff['older_id']} ({diff['older_date']}) "
          f"-> {diff['newer_id']} ({diff['newer_date']})")
    print(f"Score: {diff['score_before']} -> {diff['score_after']} "
          f"({diff['score_delta']:+d}) — {diff['verdict']}")
    if diff["issue_delta"]:
        print("Issue changes:")
        for key, change in diff["issue_delta"].items():
            print(f"  {key}: {change['before']} -> {change['after']}")
    else:
        print("No issue-count changes.")
    return 0


def cmd_history(args: argparse.Namespace) -> int:
    store = AuditStore(args.store)
    snaps = store.snapshots()
    if not snaps:
        print("No snapshots yet. Run `audit` first.")
        return 0
    print(f"{'ID':<10} {'Date':<21} {'Score':<7} {'Grade':<6} Site")
    for snap in snaps:
        print(f"{snap['id']:<10} {snap['date']:<21} "
              f"{snap['score']:<7} {snap['grade']:<6} {snap['site_url']}")
    return 0


def cmd_dashboard(args: argparse.Namespace) -> int:
    store = AuditStore(args.store)
    latest = store.latest()
    if latest is None:
        print("No snapshots yet. Run `audit` first.")
        return 0
    print(f"Latest audit: {latest['site_url']}")
    print(f"Score: {latest['score']}/100 (Grade {latest['grade']}) — {latest['date']}")
    print(f"Issues: {latest['issues']}")
    snaps = store.snapshots()
    if len(snaps) > 1:
        print("\nScore trend (oldest -> newest):")
        print("  " + " -> ".join(str(s["score"]) for s in snaps))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ecomseo",
        description="Audit an online store's SEO: product pages, categories, "
                    "faceted URLs, Product schema, duplicates and orphans.")
    sub = parser.add_subparsers(dest="command", required=True)

    audit = sub.add_parser("audit", help="Crawl a store and score its SEO.")
    group = audit.add_mutually_exclusive_group(required=True)
    group.add_argument("--sitemap", help="Sitemap URL to seed the crawl from.")
    group.add_argument("--url", help="Store home page URL to crawl from.")
    group.add_argument("--local-dir", help="Folder of saved HTML files to audit offline.")
    audit.add_argument("--max-pages", type=int, default=200,
                       help="Maximum pages to crawl (default 200).")
    audit.add_argument("--delay", type=float, default=0.2,
                       help="Seconds between requests (default 0.2).")
    audit.add_argument("--out-dir", default="",
                       help="Write md/json/csv/html reports into this folder.")
    audit.add_argument("--format", nargs="+", default=["md", "json", "csv", "html"],
                       choices=["md", "json", "csv", "html"],
                       help="Report formats to write (default: all).")
    audit.add_argument("--store", default=DEFAULT_STORE,
                       help="History store file (default .ecomseo-store.json).")
    audit.set_defaults(func=cmd_audit)

    compare = sub.add_parser("compare", help="Diff two saved snapshots.")
    compare.add_argument("--a", help="Older snapshot id (default: second newest).")
    compare.add_argument("--b", help="Newer snapshot id (default: newest).")
    compare.add_argument("--store", default=DEFAULT_STORE)
    compare.set_defaults(func=cmd_compare)

    history = sub.add_parser("history", help="List saved snapshots.")
    history.add_argument("--store", default=DEFAULT_STORE)
    history.set_defaults(func=cmd_history)

    dashboard = sub.add_parser("dashboard", help="Latest audit + score trend.")
    dashboard.add_argument("--store", default=DEFAULT_STORE)
    dashboard.set_defaults(func=cmd_dashboard)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
