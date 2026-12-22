"""Scope-bound cache keys that include data, method, plugin, goal, and ACL hashes."""

import hashlib
import json
import sqlite3
import tempfile
from pathlib import Path


def cache_key(manifest_subset, *, scope_id, acl_revision):
    required = {"data_hash", "method_hash", "plugin_hash", "goal_hash"}
    if not scope_id or not acl_revision or not required <= set(manifest_subset):
        raise ValueError("cache identity requires scope, ACL revision, and all hashes")
    value = {**manifest_subset, "scope_id": scope_id, "acl_revision": acl_revision}
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class ScopedCache:
    def __init__(self, path=":memory:"):
        self._tempdir = tempfile.TemporaryDirectory() if str(path) == ":memory:" else None
        self.path = (str(Path(self._tempdir.name) / "cache.sqlite")
                     if self._tempdir else str(path))
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS cache_entries(
                key TEXT PRIMARY KEY, scope TEXT NOT NULL, acl_revision TEXT NOT NULL,
                data_hash TEXT NOT NULL, artifact_ref TEXT NOT NULL)""")

    def put(self, key, *, scope_id, acl_revision, data_hash, artifact_ref):
        if (not isinstance(artifact_ref, dict) or artifact_ref.get("context_id") != scope_id
                or not isinstance(artifact_ref.get("sha256"), str)):
            raise ValueError("cache entries must reference a scope-bound artifact")
        with sqlite3.connect(self.path, isolation_level="IMMEDIATE") as db:
            db.execute("INSERT OR REPLACE INTO cache_entries VALUES(?,?,?,?,?)",
                       (key, scope_id, acl_revision, data_hash,
                        json.dumps(artifact_ref, sort_keys=True, separators=(",", ":"))))

    def get(self, key, *, scope_id, acl_revision, data_hash, authorized):
        if not authorized:
            return None
        with sqlite3.connect(self.path) as db:
            row = db.execute(
                """SELECT artifact_ref FROM cache_entries WHERE key=? AND scope=?
                AND acl_revision=? AND data_hash=?""",
                (key, scope_id, acl_revision, data_hash),
            ).fetchone()
        return json.loads(row[0]) if row else None
