"""PostgreSQL connection policy for hosted multi-worker deployments.

The optional psycopg dependency is loaded only when this backend is selected.
No SQLite-to-PostgreSQL implicit migration or dual-write is performed.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import uuid
from contextlib import contextmanager
from urllib.parse import urlparse

from smart_spatial_system.adaptive.store import ConflictError


class PostgreSQLUnavailable(RuntimeError):
    pass


class PostgreSQLConnectionFactory:
    """Create short-lived psycopg connections with TLS verification enabled."""

    def __init__(self, dsn: str, *, connect_timeout: int = 5):
        if not isinstance(dsn, str) or not dsn.strip():
            raise ValueError("PostgreSQL DSN is required")
        if not 1 <= connect_timeout <= 60:
            raise ValueError("connect_timeout must be between 1 and 60 seconds")
        self.dsn = dsn
        self.connect_timeout = connect_timeout

    def connect(self):
        try:
            import psycopg
        except ImportError as exc:
            raise PostgreSQLUnavailable("Install the postgis extra to enable PostgreSQL") from exc
        # sslmode=verify-full is required in hosted use. Enforce rather than
        # silently downgrading an operator-provided DSN.
        if "sslmode=verify-full" not in self.dsn:
            local_url = urlparse(self.dsn).hostname in {"localhost", "127.0.0.1", "::1"}
            local_keyword = bool(re.search(r"(?:^|\s)host=(?:localhost|127\.0\.0\.1|::1)(?:\s|$)", self.dsn))
            if "sslmode=disable" not in self.dsn or not (local_url or local_keyword):
                raise ValueError("PostgreSQL DSN must use sslmode=verify-full outside loopback testing")
        return psycopg.connect(self.dsn, connect_timeout=self.connect_timeout)

    @contextmanager
    def connection(self):
        connection = self.connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()


class PostgreSQLRunStore:
    """PostgreSQL implementation of the run/event/record repository contract."""

    def __init__(self, dsn: str, context_id: str, *, connect_timeout: int = 5):
        if not context_id:
            raise ValueError("context_id required")
        self.context_id = context_id
        self._factory = PostgreSQLConnectionFactory(dsn, connect_timeout=connect_timeout)
        with self._factory.connection() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS adaptive_runs (
                  context TEXT NOT NULL, id TEXT NOT NULL, idem TEXT, digest TEXT NOT NULL,
                  data TEXT NOT NULL, PRIMARY KEY(context,id), UNIQUE(context,idem));
                CREATE TABLE IF NOT EXISTS adaptive_events (
                  seq BIGSERIAL PRIMARY KEY, context TEXT NOT NULL, run TEXT NOT NULL, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS adaptive_records (
                  seq BIGSERIAL, context TEXT NOT NULL, run TEXT NOT NULL, kind TEXT NOT NULL, id TEXT NOT NULL,
                  data TEXT NOT NULL, PRIMARY KEY(context,run,kind,id));
            """)

    @staticmethod
    def _json(value):
        return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)

    def _get(self, db, run_id, *, lock=False):
        cursor = db.execute(
            "SELECT data FROM adaptive_runs WHERE context=%s AND id=%s" + (" FOR UPDATE" if lock else ""),
            (self.context_id, run_id),
        )
        row = cursor.fetchone()
        if row is None:
            raise KeyError(run_id)
        return json.loads(row[0])

    def _event(self, db, run_id, event):
        db.execute("INSERT INTO adaptive_events(context,run,data) VALUES(%s,%s,%s)",
                   (self.context_id, run_id, self._json(event)))

    def create_run(self, payload, idempotency_key=None, run_id=None):
        encoded = self._json(payload)
        digest = hashlib.sha256(encoded.encode()).hexdigest()
        with self._factory.connection() as db:
            if idempotency_key is not None:
                row = db.execute("SELECT id,digest FROM adaptive_runs WHERE context=%s AND idem=%s FOR UPDATE",
                                 (self.context_id, idempotency_key)).fetchone()
                if row:
                    if row[1] != digest:
                        raise ConflictError("idempotency payload mismatch")
                    return self._get(db, row[0])
            data = {"run_id": run_id or str(uuid.uuid4()), "context_id": self.context_id,
                    "state": "queued", "revision": 0, "payload": payload, "epoch": 0,
                    "submitted_at": time.time()}
            try:
                db.execute("INSERT INTO adaptive_runs VALUES(%s,%s,%s,%s,%s)",
                           (self.context_id, data["run_id"], idempotency_key, digest, self._json(data)))
            except Exception as exc:
                if type(exc).__name__ == "UniqueViolation":
                    raise ConflictError("run already exists") from exc
                raise
            self._event(db, data["run_id"], {"state": "queued", "revision": 0})
            return data

    def find_idempotent(self, payload, idempotency_key):
        if idempotency_key is None:
            return None
        encoded = self._json(payload)
        digest = hashlib.sha256(encoded.encode()).hexdigest()
        with self._factory.connection() as db:
            row = db.execute("SELECT id,digest FROM adaptive_runs WHERE context=%s AND idem=%s",
                             (self.context_id, idempotency_key)).fetchone()
            if row is None:
                return None
            if row[1] != digest:
                raise ConflictError("idempotency payload mismatch")
            return self._get(db, row[0])

    def get_run(self, run_id):
        with self._factory.connection() as db:
            return self._get(db, run_id)

    def transition(self, run_id, expected_revision, state, *, epoch=None, **updates):
        with self._factory.connection() as db:
            data = self._get(db, run_id, lock=True)
            if data["revision"] != expected_revision or (epoch is not None and data["epoch"] != epoch):
                raise ConflictError("stale revision or fencing epoch")
            if set(updates) & {"run_id", "context_id", "revision", "epoch", "state", "payload"}:
                raise ValueError("reserved update field")
            data.update(updates, state=state, revision=expected_revision + 1)
            db.execute("UPDATE adaptive_runs SET data=%s WHERE context=%s AND id=%s",
                       (self._json(data), self.context_id, run_id))
            self._event(db, run_id, {"state": state, "revision": data["revision"]})
            return data

    def append_record(self, run_id, kind, record_id, payload):
        encoded = self._json(payload)
        with self._factory.connection() as db:
            self._get(db, run_id, lock=True)
            row = db.execute("SELECT data FROM adaptive_records WHERE context=%s AND run=%s AND kind=%s AND id=%s",
                             (self.context_id, run_id, kind, record_id)).fetchone()
            if row:
                if row[0] != encoded:
                    raise ConflictError("immutable record conflict")
                return
            db.execute("INSERT INTO adaptive_records(context,run,kind,id,data) VALUES(%s,%s,%s,%s,%s)",
                       (self.context_id, run_id, kind, record_id, encoded))
            self._event(db, run_id, {"kind": kind, "record_id": record_id})

    def append_record_once(self, run_id, kind, record_id, payload):
        """Atomically create a unique claim record; return False if it already exists."""
        encoded = self._json(payload)
        with self._factory.connection() as db:
            self._get(db, run_id, lock=True)
            result = db.execute(
                "INSERT INTO adaptive_records(context,run,kind,id,data) VALUES(%s,%s,%s,%s,%s) "
                "ON CONFLICT(context,run,kind,id) DO NOTHING RETURNING id",
                (self.context_id, run_id, kind, record_id, encoded),
            ).fetchone()
            if result:
                self._event(db, run_id, {"kind": kind, "record_id": record_id})
                return True
            row = db.execute(
                "SELECT data FROM adaptive_records WHERE context=%s AND run=%s AND kind=%s AND id=%s",
                (self.context_id, run_id, kind, record_id),
            ).fetchone()
            if row and row[0] != encoded:
                raise ConflictError("immutable record conflict")
            return False

    def records(self, run_id, kind):
        with self._factory.connection() as db:
            self._get(db, run_id)
            rows = db.execute("SELECT data FROM adaptive_records WHERE context=%s AND run=%s AND kind=%s ORDER BY seq",
                              (self.context_id, run_id, kind)).fetchall()
            return [json.loads(row[0]) for row in rows]

    def list_events(self, run_id, after=0, limit=100):
        if after < 0 or not 1 <= limit <= 1000:
            raise ValueError("invalid event pagination")
        with self._factory.connection() as db:
            self._get(db, run_id)
            rows = db.execute("SELECT seq,data FROM adaptive_events WHERE context=%s AND run=%s AND seq>%s ORDER BY seq LIMIT %s",
                              (self.context_id, run_id, after, limit)).fetchall()
            return [dict(json.loads(row[1]), sequence=row[0]) for row in rows]

    def list_runs(self, states=None):
        with self._factory.connection() as db:
            rows = db.execute("SELECT data FROM adaptive_runs WHERE context=%s ORDER BY id",
                              (self.context_id,)).fetchall()
        runs = [json.loads(row[0]) for row in rows]
        return [run for run in runs if states is None or run["state"] in states]

    def claim(self, run_id, owner):
        with self._factory.connection() as db:
            data = self._get(db, run_id, lock=True)
            if data.get("owner") and data["owner"] != owner:
                raise ConflictError("run has an owner; explicit reconciliation required")
            data.update(owner=owner, epoch=data["epoch"] + 1)
            db.execute("UPDATE adaptive_runs SET data=%s WHERE context=%s AND id=%s",
                       (self._json(data), self.context_id, run_id))
            self._event(db, run_id, {"owner": owner, "epoch": data["epoch"]})
            return data["epoch"]

    def commit_step(self, run_id, expected_revision, state, *, records, epoch=None, **updates):
        with self._factory.connection() as db:
            data = self._get(db, run_id, lock=True)
            if data["revision"] != expected_revision or (epoch is not None and data["epoch"] != epoch):
                raise ConflictError("stale revision or fencing epoch")
            if set(updates) & {"run_id", "context_id", "revision", "epoch", "state", "payload", "owner"}:
                raise ValueError("reserved update field")
            record_ids = []
            for kind, record_id, payload in records:
                encoded = self._json(payload)
                row = db.execute("SELECT data FROM adaptive_records WHERE context=%s AND run=%s AND kind=%s AND id=%s FOR UPDATE",
                                 (self.context_id, run_id, kind, record_id)).fetchone()
                if row and row[0] != encoded:
                    raise ConflictError("immutable record conflict")
                if row is None:
                    db.execute("INSERT INTO adaptive_records(context,run,kind,id,data) VALUES(%s,%s,%s,%s,%s)",
                               (self.context_id, run_id, kind, record_id, encoded))
                record_ids.append(record_id)
            data.update(updates, state=state, revision=expected_revision + 1)
            db.execute("UPDATE adaptive_runs SET data=%s WHERE context=%s AND id=%s",
                       (self._json(data), self.context_id, run_id))
            self._event(db, run_id, {"state": state, "revision": data["revision"], "record_ids": record_ids})
            return data

    def snapshot(self):
        with self._factory.connection() as db:
            runs = [list(row) for row in db.execute(
                "SELECT context,id,idem,digest,data FROM adaptive_runs WHERE context=%s ORDER BY id",
                (self.context_id,)).fetchall()]
            events = [list(row) for row in db.execute(
                "SELECT context,run,data FROM adaptive_events WHERE context=%s ORDER BY seq",
                (self.context_id,)).fetchall()]
            records = [list(row) for row in db.execute(
                "SELECT context,run,kind,id,data FROM adaptive_records WHERE context=%s ORDER BY seq",
                (self.context_id,)).fetchall()]
        body = {"format_version": 1, "context_id": self.context_id,
                "runs": runs, "events": events, "records": records}
        encoded = self._json(body).encode()
        return {**body, "sha256": hashlib.sha256(encoded).hexdigest()}

    def restore(self, snapshot, *, before_commit=None):
        if not isinstance(snapshot, dict) or snapshot.get("format_version") != 1:
            raise ValueError("unsupported snapshot format")
        if snapshot.get("context_id") != self.context_id:
            raise ValueError("snapshot context mismatch")
        body = {key: value for key, value in snapshot.items() if key != "sha256"}
        if hashlib.sha256(self._json(body).encode()).hexdigest() != snapshot.get("sha256"):
            raise ValueError("snapshot checksum mismatch")
        if set(body) != {"format_version", "context_id", "runs", "events", "records"}:
            raise ValueError("invalid snapshot tables")
        with self._factory.connection() as db:
            existing = any(db.execute(f"SELECT 1 FROM {table} WHERE context=%s LIMIT 1",
                                      (self.context_id,)).fetchone()
                           for table in ("adaptive_runs", "adaptive_events", "adaptive_records"))
            if existing:
                raise ValueError("restore target must be empty")
            for row in body["runs"]:
                if len(row) != 5 or row[0] != self.context_id:
                    raise ValueError("invalid snapshot rows")
                db.execute("INSERT INTO adaptive_runs VALUES(%s,%s,%s,%s,%s)", row)
            for row in body["events"]:
                # SQLite snapshots carry their local sequence as the first field;
                # PostgreSQL assigns a fresh global sequence on import.
                if len(row) == 4:
                    row = row[1:]
                if len(row) != 3 or row[0] != self.context_id:
                    raise ValueError("invalid snapshot rows")
                db.execute("INSERT INTO adaptive_events(context,run,data) VALUES(%s,%s,%s)", row)
            for row in body["records"]:
                if len(row) != 5 or row[0] != self.context_id:
                    raise ValueError("invalid snapshot rows")
                db.execute("INSERT INTO adaptive_records(context,run,kind,id,data) VALUES(%s,%s,%s,%s,%s)", row)
            if before_commit is not None:
                before_commit()

    def recover_claim(self, run_id, previous_owner, new_owner, *, owner_confirmed_dead=False):
        if owner_confirmed_dead is not True or not previous_owner or not new_owner:
            raise ConflictError("explicit dead-owner reconciliation required")
        with self._factory.connection() as db:
            data = self._get(db, run_id, lock=True)
            if data.get("owner") != previous_owner:
                raise ConflictError("owner changed during reconciliation")
            data.update(owner=new_owner, epoch=data["epoch"] + 1)
            db.execute("UPDATE adaptive_runs SET data=%s WHERE context=%s AND id=%s",
                       (self._json(data), self.context_id, run_id))
            self._event(db, run_id, {"owner": new_owner, "epoch": data["epoch"],
                                    "reconciled_dead_owner": previous_owner})
            return data["epoch"]
