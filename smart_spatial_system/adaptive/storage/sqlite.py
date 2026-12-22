"""SQLite metadata backend and explicit, resumable snapshot migration helpers."""

import json
import os
import tempfile
from pathlib import Path

from smart_spatial_system.adaptive.store import ConflictError, SQLiteRunStore


class SnapshotMigrationService:
    """Versioned export/import; caller chooses target and performs recovery."""

    def export(self, repository: SQLiteRunStore, destination: str | Path) -> dict:
        snapshot = repository.snapshot()
        target = Path(destination)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".migration-", dir=target.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(snapshot, stream, sort_keys=True, ensure_ascii=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return {"format_version": snapshot["format_version"], "sha256": snapshot["sha256"]}

    def import_snapshot(self, repository: SQLiteRunStore, source: str | Path, *, before_commit=None):
        with Path(source).open(encoding="utf-8") as stream:
            snapshot = json.load(stream)
        repository.restore(snapshot, before_commit=before_commit)
        return {"format_version": snapshot["format_version"], "run_count": len(snapshot["runs"])}

__all__ = ["ConflictError", "SQLiteRunStore", "SnapshotMigrationService"]
