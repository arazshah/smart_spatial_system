"""Explicit retention selection that preserves pinned and live references."""

from dataclasses import dataclass


@dataclass(frozen=True)
class GCReport:
    eligible: tuple[str, ...]
    preserved: tuple[str, ...]


def collect_garbage(artifacts, *, live_refs, reference_lock, pinned_refs=(),
                    older_than_seconds=30 * 86400, now=None):
    """Collect only while caller holds the same lock as reference writers."""
    if reference_lock is None:
        raise ValueError("shared writer/reference lock is required")
    with reference_lock:
        resolved = live_refs() if callable(live_refs) else live_refs
        live = set(resolved) | set(pinned_refs)
        removed = artifacts.cleanup_orphans(
            [dict(sha256=item, kind="json", size_bytes=0, context_id=artifacts.context_id)
             for item in live],
            retention_seconds=older_than_seconds,
            now=now,
        )
    return GCReport(tuple(removed), tuple(sorted(live)))
