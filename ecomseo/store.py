"""Audit history store for the E-commerce SEO Auditor.

Snapshots of past audits live in one JSON file (default
``.ecomseo-store.json`` in the working directory). Writes are atomic:
the new content goes to a ``.bak``-suffixed temp file first, then the
file is replaced, and the previous version is kept as ``.bak`` — the
same pattern the daily project's other tools use.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _atomic_write(path: str, data: dict) -> None:
    """Write JSON atomically, keeping the previous copy as .bak."""
    tmp_path = f"{path}.tmp-{os.getpid()}"
    with open(tmp_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=True)
        fh.write("\n")
    if os.path.exists(path):
        os.replace(path, f"{path}.bak")
    os.replace(tmp_path, path)


class AuditStore:
    """A tiny append-only store of audit snapshots."""

    def __init__(self, path: str):
        self.path = os.path.abspath(path)
        self.data: dict = {"version": 1, "snapshots": []}
        self.load()

    def load(self) -> None:
        if os.path.isfile(self.path):
            with open(self.path, encoding="utf-8") as fh:
                loaded = json.load(fh)
            if isinstance(loaded, dict) and "snapshots" in loaded:
                self.data = loaded

    def save(self) -> None:
        _atomic_write(self.path, self.data)

    def add_snapshot(self, site_url: str, score: int, grade: str,
                     stats: dict, issue_counts: dict) -> dict:
        """Record one audit run; returns the snapshot dict."""
        snapshot = {
            "id": uuid.uuid4().hex[:8],
            "date": _utc_now(),
            "site_url": site_url,
            "score": score,
            "grade": grade,
            "stats": stats,
            "issues": issue_counts,
        }
        self.data["snapshots"].append(snapshot)
        self.save()
        return snapshot

    def snapshots(self) -> list[dict]:
        return list(self.data["snapshots"])

    def latest(self) -> dict | None:
        snaps = self.data["snapshots"]
        return snaps[-1] if snaps else None

    def find(self, snapshot_id: str) -> dict | None:
        for snap in self.data["snapshots"]:
            if snap["id"] == snapshot_id:
                return snap
        return None


def compare_snapshots(older: dict, newer: dict) -> dict:
    """Diff two snapshots: score movement and issue-count movement."""
    score_delta = newer["score"] - older["score"]
    issue_delta = {}
    keys = set(older.get("issues", {})) | set(newer.get("issues", {}))
    for key in sorted(keys):
        before = older.get("issues", {}).get(key, 0)
        after = newer.get("issues", {}).get(key, 0)
        if before != after:
            issue_delta[key] = {"before": before, "after": after}
    verdict = "improved" if score_delta > 0 else "regressed" if score_delta < 0 else "unchanged"
    return {
        "older_id": older["id"],
        "newer_id": newer["id"],
        "older_date": older["date"],
        "newer_date": newer["date"],
        "score_before": older["score"],
        "score_after": newer["score"],
        "score_delta": score_delta,
        "verdict": verdict,
        "issue_delta": issue_delta,
    }
