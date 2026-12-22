"""Atomic per-scope invocation and spend reservations backed by SQLite."""

import math
import sqlite3
import time
from pathlib import Path


class BudgetExceeded(RuntimeError):
    pass


class BudgetLedger:
    def __init__(self, path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS budget_usage(
              scope TEXT PRIMARY KEY, invocations INTEGER NOT NULL, reserved REAL NOT NULL,
              spent REAL NOT NULL, revision INTEGER NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS budget_reservations(
              id TEXT PRIMARY KEY, scope TEXT NOT NULL, amount REAL NOT NULL,
              state TEXT NOT NULL, created REAL NOT NULL, price_version TEXT)""")
            reservation_columns = {row[1] for row in db.execute("PRAGMA table_info(budget_reservations)")}
            if "price_version" not in reservation_columns:
                db.execute("ALTER TABLE budget_reservations ADD COLUMN price_version TEXT")
            db.execute("""CREATE TABLE IF NOT EXISTS budget_settlements(
              reservation_id TEXT PRIMARY KEY, actual_cost REAL, input_tokens INTEGER,
              output_tokens INTEGER, price_version TEXT, settled_at REAL NOT NULL)""")

    def reserve(self, scope, reservation_id, amount, *, max_invocations, max_cost,
                price_version=None):
        if (not scope or not reservation_id or not math.isfinite(amount) or amount < 0
                or max_invocations < 1 or not math.isfinite(max_cost) or max_cost < 0):
            raise ValueError("invalid budget reservation")
        with sqlite3.connect(self.path, isolation_level="IMMEDIATE") as db:
            db.execute("INSERT OR IGNORE INTO budget_usage VALUES(?,0,0,0,0)", (scope,))
            if db.execute("SELECT 1 FROM budget_reservations WHERE id=?", (reservation_id,)).fetchone():
                raise ValueError("duplicate reservation")
            invocations, reserved, spent, _ = db.execute(
                "SELECT invocations,reserved,spent,revision FROM budget_usage WHERE scope=?", (scope,)
            ).fetchone()
            if invocations >= max_invocations or spent + reserved + amount > max_cost:
                raise BudgetExceeded("budget exhausted")
            db.execute("UPDATE budget_usage SET invocations=invocations+1,reserved=reserved+?,revision=revision+1 WHERE scope=?", (amount, scope))
            db.execute("INSERT INTO budget_reservations(id,scope,amount,state,created,price_version) VALUES(?,?,?,'reserved',?,?)",
                       (reservation_id, scope, amount, time.time(), price_version))

    def settle(self, reservation_id, actual_cost, *, input_tokens=None, output_tokens=None,
               price_version=None):
        if actual_cost is not None and (not math.isfinite(actual_cost) or actual_cost < 0):
            raise ValueError("actual cost cannot be negative")
        for value in (input_tokens, output_tokens):
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError("token usage must be nonnegative integers")
        with sqlite3.connect(self.path, isolation_level="IMMEDIATE") as db:
            row = db.execute("SELECT scope,amount,state,price_version FROM budget_reservations WHERE id=?", (reservation_id,)).fetchone()
            if row is None or row[2] != "reserved":
                raise ValueError("unknown or settled reservation")
            scope, reserved, _, reserved_price_version = row
            db.execute("UPDATE budget_usage SET reserved=reserved-?,spent=spent+?,revision=revision+1 WHERE scope=?", (reserved, actual_cost or 0, scope))
            db.execute("UPDATE budget_reservations SET state='settled' WHERE id=?", (reservation_id,))
            db.execute("INSERT INTO budget_settlements VALUES(?,?,?,?,?,?)",
                       (reservation_id, actual_cost, input_tokens, output_tokens,
                        price_version or reserved_price_version, time.time()))
            return {"scope": scope, "reserved": reserved, "actual": actual_cost}

    def reserved_amount(self, reservation_id):
        with sqlite3.connect(self.path) as db:
            row = db.execute("SELECT amount FROM budget_reservations WHERE id=? AND state='reserved'",
                             (reservation_id,)).fetchone()
        if row is None:
            raise ValueError("unknown or settled reservation")
        return row[0]

    def recover_orphaned(self, scope, *, older_than, owner_confirmed_dead):
        """Settle dead-owner reservations at their ceiling; never refund unknown calls."""
        if owner_confirmed_dead is not True:
            raise ValueError("reservation owner must be confirmed dead")
        with sqlite3.connect(self.path) as db:
            rows = db.execute(
                "SELECT id,amount,price_version FROM budget_reservations "
                "WHERE scope=? AND state='reserved' AND created<=?",
                (scope, older_than),
            ).fetchall()
        return [
            self.settle(reservation_id, amount, price_version=price_version)
            for reservation_id, amount, price_version in rows
        ]
