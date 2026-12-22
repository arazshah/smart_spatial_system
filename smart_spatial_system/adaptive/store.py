"""Private SQLite metadata store with atomic events and optimistic revisions."""

import hashlib
import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path


class ConflictError(ValueError):
    pass


class SQLiteRunStore:
    def __init__(self, path, context_id):
        if not context_id:
            raise ValueError("context_id required")
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.context_id = context_id
        with self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS runs (
                  context TEXT, id TEXT, idem TEXT, digest TEXT, data TEXT,
                  PRIMARY KEY(context,id), UNIQUE(context,idem));
                CREATE TABLE IF NOT EXISTS events (
                  seq INTEGER PRIMARY KEY AUTOINCREMENT, context TEXT, run TEXT, data TEXT);
                CREATE TABLE IF NOT EXISTS records (
                  context TEXT, run TEXT, kind TEXT, id TEXT, data TEXT,
                  PRIMARY KEY(context,run,kind,id));
            """)

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        try:
            db.execute("PRAGMA journal_mode=WAL")
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _json(value):
        return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)

    def _get(self, db, run_id):
        row = db.execute(
            "SELECT data FROM runs WHERE context=? AND id=?", (self.context_id, run_id)
        ).fetchone()
        if row is None:
            raise KeyError(run_id)
        return json.loads(row[0])

    def _event(self, db, run_id, event):
        db.execute(
            "INSERT INTO events(context,run,data) VALUES(?,?,?)",
            (self.context_id, run_id, self._json(event)),
        )

    def create_run(self, payload, idempotency_key=None, run_id=None):
        encoded = self._json(payload)
        digest = hashlib.sha256(encoded.encode()).hexdigest()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if idempotency_key is not None:
                row = db.execute(
                    "SELECT id,digest FROM runs WHERE context=? AND idem=?",
                    (self.context_id, idempotency_key),
                ).fetchone()
                if row:
                    if row[1] != digest:
                        raise ConflictError("idempotency payload mismatch")
                    return self._get(db, row[0])
            data = dict(
                run_id=run_id or str(uuid.uuid4()),
                context_id=self.context_id,
                state="queued",
                revision=0,
                payload=payload,
                epoch=0,
                submitted_at=time.time(),
            )
            try:
                db.execute(
                    "INSERT INTO runs VALUES(?,?,?,?,?)",
                    (self.context_id, data["run_id"], idempotency_key, digest, self._json(data)),
                )
            except sqlite3.IntegrityError as exc:
                raise ConflictError("run already exists") from exc
            self._event(db, data["run_id"], {"state": "queued", "revision": 0})
            return data

    def find_idempotent(self, payload, idempotency_key):
        if idempotency_key is None:
            return None
        encoded = self._json(payload)
        digest = hashlib.sha256(encoded.encode()).hexdigest()
        with self._connect() as db:
            row = db.execute("SELECT id,digest FROM runs WHERE context=? AND idem=?",
                             (self.context_id, idempotency_key)).fetchone()
            if row is None:
                return None
            if row[1] != digest:
                raise ConflictError("idempotency payload mismatch")
            return self._get(db, row[0])

    def get_run(self, run_id):
        with self._connect() as db:
            return self._get(db, run_id)

    def transition(self, run_id, expected_revision, state, *, epoch=None, **updates):
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            data = self._get(db, run_id)
            if data["revision"] != expected_revision or (
                epoch is not None and data["epoch"] != epoch
            ):
                raise ConflictError("stale revision or fencing epoch")
            if set(updates) & {"run_id", "context_id", "revision", "epoch", "state", "payload"}:
                raise ValueError("reserved update field")
            data.update(updates)
            data.update(state=state, revision=expected_revision + 1)
            db.execute(
                "UPDATE runs SET data=? WHERE context=? AND id=?",
                (self._json(data), self.context_id, run_id),
            )
            self._event(db, run_id, {"state": state, "revision": data["revision"]})
            return data

    def claim(self, run_id, owner):
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            data = self._get(db, run_id)
            if data.get("owner") and data["owner"] != owner:
                raise ConflictError("run has an owner; explicit reconciliation required")
            data["owner"] = owner
            data["epoch"] += 1
            db.execute(
                "UPDATE runs SET data=? WHERE context=? AND id=?",
                (self._json(data), self.context_id, run_id),
            )
            self._event(db, run_id, {"owner": owner, "epoch": data["epoch"]})
            return data["epoch"]

    def list_events(self, run_id, after=0, limit=100):
        if after < 0 or not 1 <= limit <= 1000:
            raise ValueError("invalid event pagination")
        with self._connect() as db:
            self._get(db, run_id)
            return [
                dict(json.loads(data), sequence=seq)
                for seq, data in db.execute(
                    "SELECT seq,data FROM events WHERE context=? AND run=? AND seq>? ORDER BY seq LIMIT ?",
                    (self.context_id, run_id, after, limit),
                )
            ]

    def append_record(self, run_id, kind, record_id, payload):
        encoded = self._json(payload)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._get(db, run_id)
            row = db.execute(
                "SELECT data FROM records WHERE context=? AND run=? AND kind=? AND id=?",
                (self.context_id, run_id, kind, record_id),
            ).fetchone()
            if row:
                if row[0] != encoded:
                    raise ConflictError("immutable record conflict")
                return
            db.execute(
                "INSERT INTO records VALUES(?,?,?,?,?)",
                (self.context_id, run_id, kind, record_id, encoded),
            )
            self._event(db, run_id, {"kind": kind, "record_id": record_id})

    def append_record_once(self, run_id, kind, record_id, payload):
        """Atomically create a unique claim record; return False if it already exists."""
        encoded = self._json(payload)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._get(db, run_id)
            cursor = db.execute(
                "INSERT OR IGNORE INTO records(context,run,kind,id,data) VALUES(?,?,?,?,?)",
                (self.context_id, run_id, kind, record_id, encoded),
            )
            if cursor.rowcount:
                self._event(db, run_id, {"kind": kind, "record_id": record_id})
                return True
            row = db.execute(
                "SELECT data FROM records WHERE context=? AND run=? AND kind=? AND id=?",
                (self.context_id, run_id, kind, record_id),
            ).fetchone()
            if row and row[0] != encoded:
                raise ConflictError("immutable record conflict")
            return False

    def records(self, run_id, kind):
        with self._connect() as db:
            self._get(db, run_id)
            return [
                json.loads(row[0])
                for row in db.execute(
                    "SELECT data FROM records WHERE context=? AND run=? AND kind=? ORDER BY rowid",
                    (self.context_id, run_id, kind),
                )
            ]

    def list_runs(self, states=None):
        with self._connect() as db:
            runs = [
                json.loads(row[0])
                for row in db.execute(
                    "SELECT data FROM runs WHERE context=? ORDER BY rowid", (self.context_id,)
                )
            ]
        return [run for run in runs if states is None or run["state"] in states]

    def commit_step(self, run_id, expected_revision, state, *, records, epoch=None, **updates):
        """Commit step records, manifest references and state as one SQLite transaction."""
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            data = self._get(db, run_id)
            if data["revision"] != expected_revision or (
                epoch is not None and data["epoch"] != epoch
            ):
                raise ConflictError("stale revision or fencing epoch")
            if set(updates) & {
                "run_id",
                "context_id",
                "revision",
                "epoch",
                "state",
                "payload",
                "owner",
            }:
                raise ValueError("reserved update field")
            ids = []
            for kind, record_id, payload in records:
                encoded = self._json(payload)
                row = db.execute(
                    "SELECT data FROM records WHERE context=? AND run=? AND kind=? AND id=?",
                    (self.context_id, run_id, kind, record_id),
                ).fetchone()
                if row and row[0] != encoded:
                    raise ConflictError("immutable record conflict")
                if row is None:
                    db.execute(
                        "INSERT INTO records VALUES(?,?,?,?,?)",
                        (self.context_id, run_id, kind, record_id, encoded),
                    )
                ids.append(record_id)
            data.update(updates)
            data.update(state=state, revision=expected_revision + 1)
            db.execute(
                "UPDATE runs SET data=? WHERE context=? AND id=?",
                (self._json(data), self.context_id, run_id),
            )
            self._event(
                db, run_id, {"state": state, "revision": data["revision"], "record_ids": ids}
            )
            return data

    def recover_claim(self, run_id, previous_owner, new_owner, *, owner_confirmed_dead=False):
        """Trusted recovery only: lease expiry alone is not proof of process death."""
        if owner_confirmed_dead is not True or not previous_owner or not new_owner:
            raise ConflictError("explicit dead-owner reconciliation required")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            data = self._get(db, run_id)
            if data.get("owner") != previous_owner:
                raise ConflictError("owner changed during reconciliation")
            data.update(owner=new_owner, epoch=data["epoch"] + 1)
            db.execute(
                "UPDATE runs SET data=? WHERE context=? AND id=?",
                (self._json(data), self.context_id, run_id),
            )
            self._event(
                db,
                run_id,
                {
                    "owner": new_owner,
                    "epoch": data["epoch"],
                    "reconciled_dead_owner": previous_owner,
                },
            )
            return data["epoch"]

    def snapshot(self):
        """Return a versioned, checksummed metadata snapshot for explicit migration."""
        with self._connect() as db:
            tables = {}
            for name in ("runs", "events", "records"):
                tables[name] = [list(row) for row in db.execute(f"SELECT * FROM {name}")]
        body = {"format_version": 1, "context_id": self.context_id, **tables}
        encoded = self._json(body).encode()
        return {**body, "sha256": hashlib.sha256(encoded).hexdigest()}

    def restore(self, snapshot, *, before_commit=None):
        """Atomically restore a validated snapshot; failures leave target unchanged."""
        if not isinstance(snapshot, dict) or snapshot.get("format_version") != 1:
            raise ValueError("unsupported snapshot format")
        if snapshot.get("context_id") != self.context_id:
            raise ValueError("snapshot context mismatch")
        body = {key: value for key, value in snapshot.items() if key != "sha256"}
        encoded = self._json(body).encode()
        if not hashlib.sha256(encoded).hexdigest() == snapshot.get("sha256"):
            raise ValueError("snapshot checksum mismatch")
        if set(body) != {"format_version", "context_id", "runs", "events", "records"}:
            raise ValueError("invalid snapshot tables")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = sum(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                           for table in ("runs", "events", "records"))
            if existing:
                raise ValueError("restore target must be empty")
            for table, expected_width in (("runs", 5), ("records", 5)):
                rows = body[table]
                if not isinstance(rows, list) or any(
                    not isinstance(row, list) or len(row) != expected_width for row in rows
                ):
                    raise ValueError("invalid snapshot rows")
                placeholders = ",".join("?" for _ in range(expected_width))
                db.executemany(f"INSERT INTO {table} VALUES({placeholders})", rows)
            events = body["events"]
            if not isinstance(events, list):
                raise ValueError("invalid snapshot rows")
            for row in events:
                if not isinstance(row, list):
                    raise ValueError("invalid snapshot rows")
                if len(row) == 4:
                    db.execute("INSERT INTO events VALUES(?,?,?,?)", row)
                elif len(row) == 3 and row[0] == self.context_id:
                    db.execute("INSERT INTO events(context,run,data) VALUES(?,?,?)", row)
                else:
                    raise ValueError("invalid snapshot rows")
            if before_commit is not None:
                before_commit()
