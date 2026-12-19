"""SQLite-backed scoped conversational preferences with TTL and opt-out."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path


class ScopedConversationStore:
    _ALLOWED_PREFERENCES = {"preferred_unit", "preferred_language", "preferred_output_format"}
    def __init__(self, path, *, ttl=timedelta(days=30)):
        if ttl <= timedelta(0):
            raise ValueError("TTL must be positive")
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.ttl = ttl
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS memory(scope TEXT, conversation TEXT, data TEXT, expires REAL, PRIMARY KEY(scope,conversation))")

    @staticmethod
    def _time(value):
        value = value or datetime.now(timezone.utc)
        if value.tzinfo is None:
            raise ValueError("timezone-aware time required")
        return value.timestamp()

    def save(self, scope, conversation_id, context, *, now=None, opt_out=False):
        if not scope or not conversation_id or not isinstance(context, dict):
            raise ValueError("scope, conversation and mapping required")
        if opt_out:
            with sqlite3.connect(self.path) as db:
                db.execute("DELETE FROM memory WHERE scope=? AND conversation=?", (scope, conversation_id))
            return
        if set(context) - self._ALLOWED_PREFERENCES or any(
            not isinstance(value, str) or not value or len(value) > 80
            for value in context.values()
        ):
            raise ValueError("only bounded preference values may be stored")
        with sqlite3.connect(self.path) as db:
            expiry = self._time(now) + self.ttl.total_seconds()
            db.execute("INSERT INTO memory VALUES(?,?,?,?) ON CONFLICT(scope,conversation) DO UPDATE SET data=excluded.data,expires=excluded.expires", (scope, conversation_id, json.dumps(context, ensure_ascii=False, allow_nan=False), expiry))

    def load_context(self, scope, conversation_id, *, now=None):
        timestamp = self._time(now)
        with sqlite3.connect(self.path) as db:
            row = db.execute("SELECT data,expires FROM memory WHERE scope=? AND conversation=?", (scope, conversation_id)).fetchone()
            if row is None:
                return {}
            if row[1] <= timestamp:
                db.execute("DELETE FROM memory WHERE scope=? AND conversation=?", (scope, conversation_id))
                return {}
            return json.loads(row[0])

    def expire_context(self, *, now=None):
        timestamp = self._time(now)
        with sqlite3.connect(self.path) as db:
            cursor = db.execute("DELETE FROM memory WHERE expires<=?", (timestamp,))
            return cursor.rowcount

    def delete(self, scope, conversation_id):
        with sqlite3.connect(self.path) as db:
            cursor = db.execute("DELETE FROM memory WHERE scope=? AND conversation=?", (scope, conversation_id))
            return cursor.rowcount
