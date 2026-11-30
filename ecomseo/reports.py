"""Report writers for the E-commerce SEO Auditor.

Five outputs from one AuditResult: a terminal summary, Markdown, JSON,
CSV (one row per issue) and a self-contained HTML report (inline CSS,
no JavaScript, no external assets).
"""

from __future__ import annotations

import csv
import html
import io
import json
from collections import Counter

from .checks import AuditResult, Issue

_SEVERITY_LABEL = {
    "critical": "CRITICAL",
    "high": "HIGH",
    "medium": "MEDIUM",
    "low": "LOW",
}


def issue_to_dict(issue: Issue) -> dict:
    return {
        "severity": issue.severity,
        "code": issue.code,
        "page_url": issue.page_url,
        "message": issue.message,
        "fix": issue.fix,
    }


def audit_to_dict(audit: AuditResult) -> dict:
    return {
        "site_url": audit.site_url,
        "score": audit.score,
        "grade": audit.grade,
        "stats": audit.stats,
        "page_types": audit.page_types,
        "issues": [issue_to_dict(i) for i in audit.issues],
    }


# ---------------------------------------------------------------- terminal

def terminal_report(audit: AuditResult) -> str:
    lines = [
        f"E-commerce SEO audit: {audit.site_url}",
        f"Score: {audit.score}/100  (Grade {audit.grade})",
        f"Pages: {audit.stats.get('pages_crawled', 0)} "
        f"({audit.stats.get('products', 0)} products, "
        f"{audit.stats.get('categories', 0)} categories, "
        f"{audit.stats.get('other_pages', 0)} other)",
        f"Issues: {audit.stats.get('total_issues', 0)} "
        f"({audit.stats.get('critical', 0)} critical, "
        f"{audit.stats.get('high', 0)} high, "
        f"{audit.stats.get('medium', 0)} medium, "
        f"{audit.stats.get('low', 0)} low)",
        "",
    ]
    if not audit.issues:
        lines.append("No issues found — the store is in great shape.")
        return "\n".join(lines)
    lines.append("Top issues (worst first):")
    for issue in audit.issues[:25]:
        lines.append(f"  [{_SEVERITY_LABEL[issue.severity]}] {issue.code} — {issue.page_url}")
        lines.append(f"      {issue.message}")
        lines.append(f"      Fix: {issue.fix}")
    if len(audit.issues) > 25:
        lines.append(f"  ... and {len(audit.issues) - 25} more (see the full report).")
    return "\n".join(lines)


# ---------------------------------------------------------------- markdown

def markdown_report(audit: AuditResult) -> str:
    out = io.StringIO()
    out.write(f"# E-commerce SEO Audit — {audit.site_url}\n\n")
    out.write(f"**Score: {audit.score}/100 (Grade {audit.grade})**\n\n")
    out.write("| Metric | Value |\n|---|---|\n")
    out.write(f"| Pages crawled | {audit.stats.get('pages_crawled', 0)} |\n")
    out.write(f"| Product pages | {audit.stats.get('products', 0)} |\n")
    out.write(f"| Category pages | {audit.stats.get('categories', 0)} |\n")
    out.write(f"| Other pages | {audit.stats.get('other_pages', 0)} |\n")
    out.write(f"| URLs in sitemap | {audit.stats.get('sitemap_urls', 0)} |\n")
    out.write(f"| Total issues | {audit.stats.get('total_issues', 0)} |\n")
    out.write(f"| Critical | {audit.stats.get('critical', 0)} |\n")
    out.write(f"| High | {audit.stats.get('high', 0)} |\n")
    out.write(f"| Medium | {audit.stats.get('medium', 0)} |\n")
    out.write(f"| Low | {audit.stats.get('low', 0)} |\n\n")
    if not audit.issues:
        out.write("No issues found — the store is in great shape.\n")
        return out.getvalue()

    # Fix list, grouped by severity, worst first.
    out.write("## Fix list (worst first)\n\n")
    for issue in audit.issues:
        out.write(f"### [{_SEVERITY_LABEL[issue.severity]}] {issue.code}\n\n")
        out.write(f"- **Page:** {issue.page_url}\n")
        out.write(f"- **Problem:** {issue.message}\n")
        out.write(f"- **Fix:** {issue.fix}\n\n")

    # Per-page summary table.
    out.write("## Issues per page\n\n")
    out.write("| Page | Type | Issues |\n|---|---|---|\n")
    counts = Counter(i.page_url for i in audit.issues)
    for url in sorted(audit.pages):
        out.write(f"| {url} | {audit.page_types.get(url, '?')} | {counts.get(url, 0)} |\n")
    return out.getvalue()


# ---------------------------------------------------------------- json / csv

def json_report(audit: AuditResult) -> str:
    return json.dumps(audit_to_dict(audit), indent=2, sort_keys=True) + "\n"


def csv_report(audit: AuditResult) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["severity", "code", "page_url", "message", "fix"])
    for issue in audit.issues:
        writer.writerow([issue.severity, issue.code, issue.page_url,
                         issue.message, issue.fix])
    return out.getvalue()


# ---------------------------------------------------------------- html

_HTML_CSS = """
body { font-family: system-ui, -apple-system, sans-serif; max-width: 960px;
  margin: 0 auto; padding: 24px; color: #1a1a1a; line-height: 1.5; }
h1 { font-size: 1.6em; } h2 { margin-top: 2em; border-bottom: 1px solid #ddd;
  padding-bottom: 4px; }
.score { font-size: 2.4em; font-weight: bold; }
.grade-A { color: #15803d; } .grade-B { color: #4d7c0f; }
.grade-C { color: #b45309; } .grade-D { color: #c2410c; }
.grade-F { color: #b91c1c; }
table { border-collapse: collapse; width: 100%; margin: 12px 0; }
th, td { border: 1px solid #ddd; padding: 8px; text-align: left;
  vertical-align: top; }
th { background: #f3f4f6; }
.sev-critical { color: #b91c1c; font-weight: bold; }
.sev-high { color: #c2410c; font-weight: bold; }
.sev-medium { color: #b45309; } .sev-low { color: #6b7280; }
code { background: #f3f4f6; padding: 1px 4px; border-radius: 3px; }
"""

def html_report(audit: AuditResult) -> str:
    esc = html.escape
    out = io.StringIO()
    out.write("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n")
    out.write(f"<title>E-commerce SEO Audit — {esc(audit.site_url)}</title>\n")
    out.write(f"<style>{_HTML_CSS}</style>\n</head>\n<body>\n")
    out.write(f"<h1>E-commerce SEO Audit</h1>\n<p>{esc(audit.site_url)}</p>\n")
    out.write(f"<p class=\"score grade-{audit.grade}\">{audit.score}/100 "
              f"(Grade {audit.grade})</p>\n")
    out.write("<h2>Summary</h2>\n<table>\n")
    for key in ("pages_crawled", "products", "categories", "other_pages",
                "sitemap_urls", "total_issues", "critical", "high",
                "medium", "low"):
        out.write(f"<tr><th>{esc(key.replace('_', ' ').title())}</th>"
                  f"<td>{audit.stats.get(key, 0)}</td></tr>\n")
    out.write("</table>\n")
    if audit.issues:
        out.write("<h2>Issues (worst first)</h2>\n<table>\n")
        out.write("<tr><th>Severity</th><th>Code</th><th>Page</th>"
                  "<th>Problem</th><th>Fix</th></tr>\n")
        for issue in audit.issues:
            out.write(
                f"<tr><td class=\"sev-{issue.severity}\">"
                f"{_SEVERITY_LABEL[issue.severity]}</td>"
                f"<td><code>{esc(issue.code)}</code></td>"
                f"<td>{esc(issue.page_url)}</td>"
                f"<td>{esc(issue.message)}</td>"
                f"<td>{esc(issue.fix)}</td></tr>\n"
            )
        out.write("</table>\n")
    else:
        out.write("<p>No issues found — the store is in great shape.</p>\n")
    out.write("<p><small>Generated by the E-commerce SEO Auditor "
              "(free, open source, no API key needed).</small></p>\n")
    out.write("</body>\n</html>\n")
    return out.getvalue()
