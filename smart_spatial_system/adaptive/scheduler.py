"""Durable fair run queue with per-context admission and fenced leases."""

from __future__ import annotations

import sqlite3
import tempfile
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import Event, Thread


class ResourceBusyError(RuntimeError):
    """Admission cap reached; callers should return a retryable response."""


@dataclass(frozen=True)
class Lease:
    context_id: str
    run_id: str
    worker_id: str
    fencing_token: int
    expires_at: float
    enqueued_at: float = 0.0
    claimed_at: float = 0.0


class Scheduler:
    def __init__(self, path=":memory:", *, per_context_cap=5, lease_seconds=30):
        if per_context_cap < 1 or lease_seconds <= 0:
            raise ValueError("invalid scheduler limits")
        self.per_context_cap = per_context_cap
        self.lease_seconds = lease_seconds
        self._tempdir = tempfile.TemporaryDirectory() if str(path) == ":memory:" else None
        self.path = str(Path(self._tempdir.name) / "queue.sqlite") if self._tempdir else str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS queue(
                  seq INTEGER PRIMARY KEY AUTOINCREMENT, context TEXT NOT NULL, run TEXT NOT NULL UNIQUE,
                  state TEXT NOT NULL, worker TEXT, expires REAL, token INTEGER NOT NULL DEFAULT 0,
                  created REAL NOT NULL DEFAULT 0, kind TEXT NOT NULL DEFAULT 'adaptive');
                CREATE TABLE IF NOT EXISTS scheduler_meta(key TEXT PRIMARY KEY, value TEXT);
            """)
            columns = {row[1] for row in db.execute("PRAGMA table_info(queue)")}
            if "created" not in columns:
                db.execute("ALTER TABLE queue ADD COLUMN created REAL NOT NULL DEFAULT 0")
            if "kind" not in columns:
                db.execute("ALTER TABLE queue ADD COLUMN kind TEXT NOT NULL DEFAULT 'adaptive'")

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=30, isolation_level="IMMEDIATE")
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def enqueue(self, context_id, run_id, *, kind="adaptive"):
        if not context_id or not run_id or kind not in {"adaptive", "legacy"}:
            raise ValueError("context and run are required")
        with self._connect() as db:
            existing = db.execute("SELECT context,state,kind FROM queue WHERE run=?", (run_id,)).fetchone()
            if existing:
                if existing["context"] != context_id or existing["kind"] != kind:
                    raise ValueError("queued work binding cannot change")
                if existing["state"] == "done":
                    db.execute("UPDATE queue SET state='queued',worker=NULL,expires=NULL,created=? WHERE run=?", (time.time(), run_id))
                    return {"context_id": context_id, "run_id": run_id, "accepted": True}
                return {"context_id": context_id, "run_id": run_id, "accepted": False}
            count = db.execute("SELECT count(*) FROM queue WHERE context=? AND state IN ('queued','leased','reconciliation')", (context_id,)).fetchone()[0]
            if count >= self.per_context_cap:
                raise ResourceBusyError("resource_busy")
            try:
                db.execute("INSERT INTO queue(context,run,state,created,kind) VALUES(?,?,'queued',?,?)", (context_id, run_id, time.time(), kind))
            except sqlite3.IntegrityError as exc:
                raise ValueError("run already queued") from exc
        return {"context_id": context_id, "run_id": run_id, "accepted": True}

    def discard_unstarted(self, context_id, run_id):
        with self._connect() as db:
            return db.execute(
                "DELETE FROM queue WHERE context=? AND run=? AND state='queued'",
                (context_id, run_id),
            ).rowcount == 1

    def claim_ready(self, worker_id, *, now=None, contexts=None, kind="adaptive", run_id=None):
        if not worker_id:
            raise ValueError("worker id required")
        if kind not in {"adaptive", "legacy"}:
            raise ValueError("invalid queued work kind")
        now = time.time() if now is None else now
        contexts = tuple(contexts or ())
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("UPDATE queue SET state='queued',worker=NULL,expires=NULL "
                       "WHERE state='leased' AND kind='adaptive' AND expires<=?", (now,))
            db.execute("UPDATE queue SET state='reconciliation',worker=NULL,expires=NULL "
                       "WHERE state='leased' AND kind='legacy' AND expires<=?", (now,))
            last = db.execute("SELECT value FROM scheduler_meta WHERE key='last_context'").fetchone()
            last_context = last[0] if last else ""
            context_clause = " AND q.context IN (%s)" % ",".join("?" for _ in contexts) if contexts else ""
            run_clause = " AND q.run=?" if run_id is not None else ""
            row = db.execute(f"""
                SELECT q.* FROM queue q WHERE q.state='queued' AND q.kind=?
                  {context_clause}
                  {run_clause}
                  AND NOT EXISTS (SELECT 1 FROM queue active WHERE active.context=q.context
                                  AND active.state IN ('leased','reconciliation'))
                  AND q.seq=(SELECT min(x.seq) FROM queue x WHERE x.context=q.context
                             AND x.state='queued' AND x.kind=q.kind)
                ORDER BY CASE WHEN q.context!=? THEN 0 ELSE 1 END, q.seq LIMIT 1
            """, (kind, *contexts, *((run_id,) if run_id is not None else ()), last_context)).fetchone()
            if row is None:
                return None
            token = row["token"] + 1
            expires = now + self.lease_seconds
            db.execute("UPDATE queue SET state='leased',worker=?,expires=?,token=? WHERE run=?", (worker_id, expires, token, row["run"]))
            db.execute("INSERT INTO scheduler_meta(key,value) VALUES('last_context',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (row["context"],))
            return Lease(row["context"], row["run"], worker_id, token, expires,
                         row["created"], now)

    def run_inline(self, context_id, operation_id, callback):
        """Run legacy synchronous work through the shared execution lease."""
        run_id = "legacy:" + str(operation_id)
        worker_id = "legacy-inline:" + str(operation_id)
        self.enqueue(context_id, run_id, kind="legacy")
        lease = self.claim_ready(worker_id, contexts=(context_id,), kind="legacy", run_id=run_id)
        if lease is None:
            self.discard_unstarted(context_id, run_id)
            raise ResourceBusyError("resource_busy")
        stop, lost = Event(), Event()

        def renew():
            nonlocal lease
            while not stop.wait(max(0.1, self.lease_seconds / 3)):
                try:
                    lease = self.renew(lease)
                except Exception:
                    lost.set()
                    return

        heartbeat = Thread(target=renew, name="legacy-admission-heartbeat", daemon=True)
        heartbeat.start()
        try:
            return callback()
        finally:
            stop.set()
            heartbeat.join(timeout=1)
            # A synchronous legacy handler is not replayed after an exception;
            # plugin side effects may already have occurred.
            if not lost.is_set():
                self.ack(lease, terminal=True)

    def resolve_legacy_reconciliation(self, context_id, operation_id, *, outcome,
                                      owner_confirmed_dead):
        if owner_confirmed_dead is not True or outcome not in {"completed", "abandoned"}:
            raise ValueError("confirmed-dead owner and explicit outcome required")
        run_id = "legacy:" + str(operation_id)
        with self._connect() as db:
            updated = db.execute(
                "UPDATE queue SET state='done',worker=NULL,expires=NULL "
                "WHERE context=? AND run=? AND kind='legacy' AND state='reconciliation'",
                (context_id, run_id),
            ).rowcount
        if not updated:
            raise ValueError("legacy reconciliation record not found")
        return {"context_id": context_id, "run_id": run_id, "outcome": outcome}

    def renew(self, lease, *, now=None):
        now = time.time() if now is None else now
        with self._connect() as db:
            updated = db.execute("UPDATE queue SET expires=? WHERE run=? AND state='leased' AND worker=? AND token=? AND expires>?", (now + self.lease_seconds, lease.run_id, lease.worker_id, lease.fencing_token, now)).rowcount
            if not updated:
                raise ValueError("stale lease")
            return Lease(lease.context_id, lease.run_id, lease.worker_id,
                         lease.fencing_token, now + self.lease_seconds,
                         lease.enqueued_at, now)

    def ack(self, lease, *, now=None, terminal=True):
        now = time.time() if now is None else now
        with self._connect() as db:
            state = "done" if terminal else "queued"
            updated = db.execute("UPDATE queue SET state=?,worker=NULL,expires=NULL WHERE run=? AND state='leased' AND worker=? AND token=? AND expires>?", (state, lease.run_id, lease.worker_id, lease.fencing_token, now)).rowcount
            if not updated:
                raise ValueError("stale lease")
            return True
