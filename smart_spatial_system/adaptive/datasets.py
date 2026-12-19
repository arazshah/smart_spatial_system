"""Private, immutable dataset references with bounded batch reads."""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import sqlite3
import stat
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from .execution import canonical


@dataclass(frozen=True)
class DatasetRef:
    id: str
    version: int
    content_hash: str
    schema_ref: str
    provenance_ref: str
    scope: str
    count: int

    def to_wire(self):
        return vars(self).copy()


@dataclass(frozen=True)
class Batch:
    features: tuple[dict, ...]
    next_cursor: int | None


@dataclass(frozen=True)
class DatasetSource:
    """Trusted resolver result that exposes features as an iterator, not a FC."""
    features: object
    schema_ref: str
    provenance_ref: str
    metadata: dict
    provenance: dict


class DatasetRegistry:
    def __init__(self, root, *, scope, max_features=5_000_000, max_bytes=5_000_000_000,
                 max_storage_bytes=20_000_000_000, max_feature_bytes=8_000_000,
                 integrity_chunk_bytes=1_000_000, max_batch_bytes=64_000_000):
        if not isinstance(scope, str) or not scope:
            raise ValueError("scope required")
        if type(max_features) is not int or max_features < 1 or type(max_bytes) is not int or max_bytes < 1:
            raise ValueError("positive dataset resource limits required")
        if any(type(value) is not int or value < 1 for value in
               (max_storage_bytes, max_feature_bytes, integrity_chunk_bytes)):
            raise ValueError("positive storage and integrity limits required")
        if type(max_batch_bytes) is not int or max_batch_bytes < 1:
            raise ValueError("positive batch byte limit required")
        if max_feature_bytes > max_batch_bytes or max_bytes > max_storage_bytes:
            raise ValueError("per-record and per-dataset limits must fit enclosing budgets")
        self.root = Path(root).absolute()
        if any(part.is_symlink() for part in (self.root, *self.root.parents)):
            raise ValueError("unsafe dataset root")
        self.root.mkdir(parents=True, exist_ok=True)
        os.chmod(self.root, 0o700)
        self.scope = scope
        self.max_features = max_features
        self.max_bytes = max_bytes
        self.max_storage_bytes = max_storage_bytes
        self.max_feature_bytes = max_feature_bytes
        self.integrity_chunk_bytes = integrity_chunk_bytes
        self.max_batch_bytes = max_batch_bytes
        self.db_path = self.root / "datasets.db"
        if self.db_path.is_symlink():
            raise ValueError("unsafe dataset database")
        if not self.db_path.exists():
            fd = os.open(self.db_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            os.close(fd)
        os.chmod(self.db_path, 0o600)
        with sqlite3.connect(self.db_path) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS datasets (
                scope TEXT NOT NULL, id TEXT NOT NULL, version INTEGER NOT NULL,
                hash TEXT NOT NULL, schema_ref TEXT NOT NULL, provenance_ref TEXT NOT NULL,
                count INTEGER NOT NULL, PRIMARY KEY(scope,id,version))""")
            db.execute("""CREATE TABLE IF NOT EXISTS dataset_lineage (
                scope TEXT NOT NULL, child_id TEXT NOT NULL, child_version INTEGER NOT NULL,
                parent_id TEXT NOT NULL, parent_version INTEGER NOT NULL, parent_hash TEXT NOT NULL,
                operation TEXT NOT NULL, metadata TEXT NOT NULL,
                PRIMARY KEY(scope,child_id,child_version))""")
            db.execute("""CREATE TABLE IF NOT EXISTS dataset_metadata (
                scope TEXT NOT NULL, id TEXT NOT NULL, version INTEGER NOT NULL,
                metadata TEXT NOT NULL, PRIMARY KEY(scope,id,version))""")
            db.execute("""CREATE TABLE IF NOT EXISTS dataset_provenance (
                scope TEXT NOT NULL, id TEXT NOT NULL, version INTEGER NOT NULL,
                provenance TEXT NOT NULL, PRIMARY KEY(scope,id,version))""")
            db.execute("""CREATE TABLE IF NOT EXISTS dataset_chunks (
                scope TEXT NOT NULL, id TEXT NOT NULL, version INTEGER NOT NULL,
                chunk_no INTEGER NOT NULL, start_row INTEGER NOT NULL, row_count INTEGER NOT NULL,
                byte_offset INTEGER NOT NULL, byte_size INTEGER NOT NULL, hash TEXT NOT NULL,
                PRIMARY KEY(scope,id,version,chunk_no))""")
            db.execute("CREATE TABLE IF NOT EXISTS snapshot_sizes (hash TEXT PRIMARY KEY, size INTEGER NOT NULL)")
            db.execute("BEGIN IMMEDIATE")
            for snapshot in self.root.glob("*.jsonl"):
                if snapshot.is_symlink() or not snapshot.is_file():
                    continue
                digest = snapshot.stem
                if len(digest) == 64 and all(ch in "0123456789abcdef" for ch in digest):
                    db.execute("INSERT OR IGNORE INTO snapshot_sizes VALUES(?,?)",
                               (digest, snapshot.stat().st_size))

    def _path(self, digest):
        if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
            raise ValueError("invalid dataset hash")
        return self.root / (digest + ".jsonl")

    @contextmanager
    def _registration_lock(self):
        path = self.root / ".registration.lock"
        fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def register(self, name, features, *, schema_ref, provenance_ref, metadata=None, provenance=None,
                 parent_ref=None, lineage_operation=None, lineage_metadata=None):
        with self._registration_lock():
            return self._register_locked(name, features, schema_ref=schema_ref,
                                         provenance_ref=provenance_ref, metadata=metadata,
                                         provenance=provenance, parent_ref=parent_ref,
                                         lineage_operation=lineage_operation,
                                         lineage_metadata=lineage_metadata)

    def _register_locked(self, name, features, *, schema_ref, provenance_ref, metadata=None,
                         provenance=None, parent_ref=None, lineage_operation=None,
                         lineage_metadata=None):
        if not isinstance(name, str) or not name or len(name) > 128:
            raise ValueError("dataset identity and references required")
        self._validate_reference(schema_ref, "schema reference")
        self._validate_reference(provenance_ref, "provenance reference")
        parent = self.resolve_dataset(parent_ref) if parent_ref is not None else None
        if (parent is None) != (lineage_operation is None):
            raise ValueError("lineage parent and operation must be supplied together")
        fd, temporary = tempfile.mkstemp(prefix=".dataset-", dir=self.root)
        hasher = hashlib.sha256()
        count = 0
        total_bytes = 0
        chunk_hash = hashlib.sha256()
        chunk_records = []
        chunk_rows = 0
        chunk_size = 0
        chunk_offset = 0
        try:
            with os.fdopen(fd, "wb") as stream:
                for feature in features:
                    line = canonical(feature) + b"\n"
                    if len(line) > self.max_feature_bytes:
                        raise ValueError("dataset feature byte limit exceeded")
                    if count >= self.max_features:
                        raise ValueError("dataset feature limit exceeded")
                    if total_bytes + len(line) > self.max_bytes:
                        raise ValueError("dataset byte limit exceeded")
                    if chunk_rows and (chunk_size + len(line) > self.max_batch_bytes
                                       or chunk_size >= self.integrity_chunk_bytes):
                        chunk_records.append((count - chunk_rows, chunk_rows, chunk_offset,
                                              chunk_size, chunk_hash.hexdigest()))
                        chunk_offset += chunk_size
                        chunk_hash = hashlib.sha256()
                        chunk_rows = 0
                        chunk_size = 0
                    stream.write(line)
                    hasher.update(line)
                    count += 1
                    total_bytes += len(line)
                    chunk_hash.update(line)
                    chunk_rows += 1
                    chunk_size += len(line)
                    if chunk_size >= self.integrity_chunk_bytes:
                        chunk_records.append((count - chunk_rows, chunk_rows, chunk_offset,
                                              chunk_size, chunk_hash.hexdigest()))
                        chunk_offset += chunk_size
                        chunk_hash = hashlib.sha256()
                        chunk_rows = 0
                        chunk_size = 0
                if chunk_rows:
                    chunk_records.append((count - chunk_rows, chunk_rows, chunk_offset,
                                          chunk_size, chunk_hash.hexdigest()))
                stream.flush()
                os.fsync(stream.fileno())
            digest = hasher.hexdigest()
            target = self._path(digest)
            created_snapshot = False
            if target.is_symlink():
                raise ValueError("unsafe dataset snapshot path")
            try:
                with sqlite3.connect(self.db_path) as db:
                    db.execute("BEGIN IMMEDIATE")
                    created_snapshot = not target.exists()
                    if created_snapshot:
                        used = db.execute("SELECT COALESCE(SUM(size),0) FROM snapshot_sizes").fetchone()[0]
                        if used + total_bytes > self.max_storage_bytes:
                            raise ValueError("dataset aggregate storage budget exceeded")
                        os.replace(temporary, target)
                        db.execute("INSERT INTO snapshot_sizes VALUES(?,?)", (digest, total_bytes))
                    version = db.execute("SELECT COALESCE(MAX(version),0)+1 FROM datasets WHERE scope=? AND id=?",
                                         (self.scope, name)).fetchone()[0]
                    db.execute("INSERT INTO datasets VALUES(?,?,?,?,?,?,?)",
                               (self.scope, name, version, digest, schema_ref, provenance_ref, count))
                    safe_metadata = metadata if isinstance(metadata, dict) else {}
                    safe_metadata = {key: value for key, value in safe_metadata.items()
                                     if key in {"crs", "geometry_type"} and isinstance(value, str)
                                     and len(value) <= 128 and not any(ord(ch) < 32 for ch in value)}
                    geometry_types = metadata.get("geometry_types") if isinstance(metadata, dict) else None
                    if isinstance(geometry_types, (list, tuple)) and len(geometry_types) <= 32:
                        safe_metadata["geometry_types"] = [value for value in geometry_types
                                                            if isinstance(value, str) and len(value) <= 64]
                    db.execute("INSERT INTO dataset_metadata VALUES(?,?,?,?)",
                               (self.scope, name, version,
                                json.dumps(safe_metadata, sort_keys=True, separators=(",", ":"))))
                    safe_provenance = self._safe_provenance(provenance)
                    db.execute("INSERT INTO dataset_provenance VALUES(?,?,?,?)",
                               (self.scope, name, version,
                                json.dumps(safe_provenance, sort_keys=True, separators=(",", ":"))))
                    for chunk_no, (start_row, row_count, byte_offset, byte_size, chunk_digest) in enumerate(chunk_records):
                        db.execute("INSERT INTO dataset_chunks VALUES(?,?,?,?,?,?,?,?,?)",
                                   (self.scope, name, version, chunk_no, start_row, row_count,
                                    byte_offset, byte_size, chunk_digest))
                    if parent is not None:
                        db.execute("INSERT INTO dataset_lineage VALUES(?,?,?,?,?,?,?,?)",
                                   (self.scope, name, version, parent.id, parent.version, parent.content_hash,
                                    lineage_operation, json.dumps(lineage_metadata or {}, sort_keys=True,
                                                                 separators=(",", ":"))))
            except Exception:
                if created_snapshot and target.exists():
                    target.unlink()
                raise
            return DatasetRef(name, version, digest, schema_ref, provenance_ref, self.scope, count)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def resolve_dataset(self, reference):
        ref = reference if isinstance(reference, DatasetRef) else DatasetRef(**reference)
        if ref.scope != self.scope:
            raise ValueError("dataset scope mismatch")
        with sqlite3.connect(self.db_path) as db:
            row = db.execute("SELECT hash,schema_ref,provenance_ref,count FROM datasets WHERE scope=? AND id=? AND version=?",
                             (self.scope, ref.id, ref.version)).fetchone()
        if row != (ref.content_hash, ref.schema_ref, ref.provenance_ref, ref.count):
            raise ValueError("dataset reference mismatch")
        if not self._path(ref.content_hash).is_file() or self._path(ref.content_hash).is_symlink():
            raise ValueError("dataset snapshot missing")
        return ref

    def latest(self, name):
        with sqlite3.connect(self.db_path) as db:
            row = db.execute("""SELECT version,hash,schema_ref,provenance_ref,count FROM datasets
                                WHERE scope=? AND id=? ORDER BY version DESC LIMIT 1""",
                             (self.scope, name)).fetchone()
        if row is None:
            raise KeyError(name)
        return DatasetRef(name, row[0], row[1], row[2], row[3], self.scope, row[4])

    def metadata(self, reference):
        ref = self.resolve_dataset(reference)
        with sqlite3.connect(self.db_path) as db:
            row = db.execute("SELECT metadata FROM dataset_metadata WHERE scope=? AND id=? AND version=?",
                             (self.scope, ref.id, ref.version)).fetchone()
        return json.loads(row[0]) if row else {}

    @staticmethod
    def _safe_provenance(provenance):
        if not isinstance(provenance, dict):
            return {}
        safe = {}
        for key in ("source", "version", "license", "observed_at", "valid_from", "valid_to", "method"):
            value = provenance.get(key)
            if value is None:
                safe[key] = None
            elif isinstance(value, str) and len(value) <= 512 and not any(ord(ch) < 32 for ch in value):
                if key in {"source", "version", "license", "method"}:
                    # Provenance fields are identifiers/labels, never URLs, DSNs, or credentials.
                    sensitive = re.search(r"(?i)(password|secret|token|credential|api[_ -]?key|dsn)", value)
                    if re.fullmatch(r"[\w][\w .-]{0,255}", value, flags=re.UNICODE) and not sensitive:
                        safe[key] = value
                    else:
                        safe[key] = None
                elif key in {"observed_at", "valid_from", "valid_to"}:
                    try:
                        from datetime import datetime
                        safe[key] = datetime.fromisoformat(value.replace("Z", "+00:00")).isoformat()
                    except ValueError:
                        safe[key] = None
        return safe

    def provenance(self, reference):
        ref = self.resolve_dataset(reference)
        with sqlite3.connect(self.db_path) as db:
            row = db.execute("SELECT provenance FROM dataset_provenance WHERE scope=? AND id=? AND version=?",
                             (self.scope, ref.id, ref.version)).fetchone()
        return json.loads(row[0]) if row else {}

    @staticmethod
    def _validate_reference(value, label):
        if (not isinstance(value, str) or not re.fullmatch(r"[\w.:-]{1,512}", value, flags=re.UNICODE)):
            raise ValueError(f"invalid {label}")
        if re.search(r"(?i)(password|secret|token|credential|api[_ -]?key|dsn)", value):
            raise ValueError(f"unsafe {label}")

    def lineage(self, reference):
        ref = self.resolve_dataset(reference)
        with sqlite3.connect(self.db_path) as db:
            rows = db.execute("""SELECT parent_id,parent_version,parent_hash,operation,metadata
                                 FROM dataset_lineage WHERE scope=? AND child_id=? AND child_version=?""",
                              (self.scope, ref.id, ref.version)).fetchall()
        return [{"parent_id": row[0], "parent_version": row[1], "parent_hash": row[2],
                 "operation": row[3], "metadata": json.loads(row[4])} for row in rows]

    def read_batch(self, reference, *, cursor=0, limit=128):
        ref = self.resolve_dataset(reference)
        if type(cursor) is not int or not 0 <= cursor <= ref.count or type(limit) is not int or not 1 <= limit <= 10000:
            raise ValueError("invalid batch cursor or limit")
        chunks = self._chunks(ref)
        if not chunks and ref.count:
            # Compatibility for references registered before chunk indexes existed.
            rows = []
            size = 0
            for index, row in enumerate(self.iter_features(ref)):
                if cursor <= index < cursor + limit:
                    row_size = len(canonical(row)) + 1
                    if size + row_size > self.max_batch_bytes:
                        raise ValueError("dataset batch byte limit exceeded")
                    rows.append(row)
                    size += row_size
        else:
            rows = []
            size = 0
            start, end = cursor, min(cursor + limit, ref.count)
            for chunk in chunks:
                chunk_start, chunk_count, offset, byte_size, expected_hash = chunk
                if chunk_start >= end or chunk_start + chunk_count <= start:
                    continue
                payload = self._read_chunk(ref, offset, byte_size, expected_hash)
                lines = payload.splitlines(keepends=True)
                if len(lines) != chunk_count:
                    raise ValueError("dataset chunk row count mismatch")
                for local_index, line in enumerate(lines):
                    index = chunk_start + local_index
                    if start <= index < end:
                        size += len(line)
                        if size > self.max_batch_bytes:
                            raise ValueError("dataset batch byte limit exceeded")
                        rows.append(json.loads(line))
        if len(rows) != min(limit, ref.count - cursor):
            raise ValueError("dataset chunk index incomplete")
        return Batch(tuple(rows), cursor + len(rows) if cursor + len(rows) < ref.count else None)

    def iter_features(self, reference):
        ref = self.resolve_dataset(reference)
        chunks = self._chunks(ref)
        if chunks:
            digest = hashlib.sha256()
            count = 0
            for _, row_count, offset, byte_size, expected_hash in chunks:
                payload = self._read_chunk(ref, offset, byte_size, expected_hash)
                digest.update(payload)
                lines = payload.splitlines()
                if len(lines) != row_count:
                    raise ValueError("dataset chunk row count mismatch")
                for line in lines:
                    count += 1
                    yield json.loads(line)
            if count != ref.count or digest.hexdigest() != ref.content_hash:
                raise ValueError("dataset snapshot hash mismatch")
            return
        fd = os.open(self._path(ref.content_hash), os.O_RDONLY | os.O_NOFOLLOW)
        digest = hashlib.sha256()
        count = 0
        with os.fdopen(fd, "rb") as stream:
            for line in stream:
                digest.update(line)
                count += 1
            if count != ref.count or digest.hexdigest() != ref.content_hash:
                raise ValueError("dataset snapshot hash mismatch")
            stream.seek(0)
            for line in stream:
                yield json.loads(line)

    def _chunks(self, ref):
        with sqlite3.connect(self.db_path) as db:
            return db.execute("""SELECT start_row,row_count,byte_offset,byte_size,hash
                                 FROM dataset_chunks WHERE scope=? AND id=? AND version=? ORDER BY chunk_no""",
                              (self.scope, ref.id, ref.version)).fetchall()

    def _read_chunk(self, ref, offset, size, expected_hash):
        fd = os.open(self._path(ref.content_hash), os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError("unsafe dataset snapshot")
            stream.seek(offset)
            payload = stream.read(size)
        if len(payload) != size or hashlib.sha256(payload).hexdigest() != expected_hash:
            raise ValueError("dataset chunk integrity failure")
        return payload
