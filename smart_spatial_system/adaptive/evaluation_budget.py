"""Persistent worst-case spending cap for paid evaluation requests."""

from __future__ import annotations

import math
import os
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from pathlib import Path

_NANODOLLARS = 1_000_000_000
_TOKENS_PER_MILLION = 1_000_000


class EvaluationBudgetExceeded(RuntimeError):
    """The next request could exceed the configured total spending cap."""


@dataclass(frozen=True)
class EvaluationReservation:
    reservation_id: str
    reserved_usd: float


class EvaluationBudget:
    """Reserve a conservative input-token upper bound before provider I/O.

    The UTF-8 byte length is used as the token upper bound. Successful
    responses settle to provider-reported input usage. Failed/uncertain calls
    retain the full reservation because the provider may still have billed.
    Reservations are shared across processes through one SQLite file.
    """

    def __init__(self, path: str | Path, *, cap_usd: float,
                 input_usd_per_million: float):
        if (isinstance(cap_usd, bool) or not isinstance(cap_usd, (int, float))
                or not math.isfinite(cap_usd) or cap_usd <= 0):
            raise ValueError("cap_usd must be finite and positive")
        if (isinstance(input_usd_per_million, bool)
                or not isinstance(input_usd_per_million, (int, float))
                or not math.isfinite(input_usd_per_million)
                or input_usd_per_million <= 0):
            raise ValueError("input price must be finite and positive")
        self.path = Path(path)
        if self.path.is_symlink():
            raise ValueError("evaluation budget ledger must not be a symlink")
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self._cap_nanos = _to_cap_nanos(cap_usd)
        self._price_nanos_per_million = _to_nanos(input_usd_per_million)
        with self._connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS budget_config (key TEXT PRIMARY KEY, value INTEGER NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS reservations ("
                       "reservation_id TEXT PRIMARY KEY, amount_nanos INTEGER NOT NULL, "
                       "status TEXT NOT NULL CHECK(status IN ('reserved', 'settled')))" )
            # Serialize first-time initialization across threads/processes. With
            # autocommit, another constructor could otherwise observe the first
            # config row before the second row has been inserted.
            db.execute("BEGIN IMMEDIATE")
            configured = dict(db.execute("SELECT key, value FROM budget_config"))
            expected = {"cap_nanos": self._cap_nanos,
                        "price_nanos_per_million": self._price_nanos_per_million}
            if configured and configured != expected:
                raise ValueError("evaluation budget configuration cannot change after initialization")
            if not configured:
                db.executemany("INSERT INTO budget_config(key, value) VALUES (?, ?)",
                               expected.items())
            db.commit()
        os.chmod(self.path, 0o600)

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        db.execute("PRAGMA busy_timeout=30000")
        try:
            yield db
        finally:
            db.close()

    @property
    def exposure_usd(self) -> float:
        with self._connect() as db:
            row = db.execute("SELECT COALESCE(SUM(amount_nanos), 0) FROM reservations").fetchone()
        return row[0] / _NANODOLLARS

    @property
    def cap_usd(self) -> float:
        return self._cap_nanos / _NANODOLLARS

    def reserve_request(self, payload: bytes) -> EvaluationReservation:
        if not isinstance(payload, bytes) or not payload:
            raise ValueError("provider payload must be nonempty UTF-8 bytes")
        # A text token cannot contain more bytes than its UTF-8 representation.
        worst_case_tokens = len(payload)
        amount = _ceil_div(worst_case_tokens * self._price_nanos_per_million,
                           _TOKENS_PER_MILLION)
        reservation_id = uuid.uuid4().hex
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute("SELECT COALESCE(SUM(amount_nanos), 0) FROM reservations").fetchone()[0]
            if current + amount > self._cap_nanos:
                db.rollback()
                raise EvaluationBudgetExceeded("evaluation cost cap would be exceeded")
            db.execute("INSERT INTO reservations VALUES (?, ?, 'reserved')",
                       (reservation_id, amount))
            db.commit()
        return EvaluationReservation(reservation_id, amount / _NANODOLLARS)

    def settle_success(self, reservation: EvaluationReservation, *, input_tokens: int) -> None:
        if (not isinstance(reservation, EvaluationReservation)
                or isinstance(input_tokens, bool) or not isinstance(input_tokens, int)
                or input_tokens < 0):
            raise ValueError("invalid evaluation settlement")
        actual = _ceil_div(input_tokens * self._price_nanos_per_million,
                           _TOKENS_PER_MILLION)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT amount_nanos, status FROM reservations WHERE reservation_id=?",
                             (reservation.reservation_id,)).fetchone()
            if row is None or row[1] != "reserved":
                db.rollback()
                raise ValueError("unknown or already settled evaluation reservation")
            if actual > row[0]:
                # Preserve the larger reservation. Do not silently undercount.
                db.rollback()
                raise ValueError("reported usage exceeds reserved worst-case cost")
            db.execute("UPDATE reservations SET amount_nanos=?, status='settled' WHERE reservation_id=?",
                       (actual, reservation.reservation_id))
            db.commit()


def _to_nanos(value: float) -> int:
    amount = Decimal(str(value)) * _NANODOLLARS
    return int(amount.to_integral_value(rounding=ROUND_CEILING))


def _to_cap_nanos(value: float) -> int:
    amount = Decimal(str(value)) * _NANODOLLARS
    return int(amount.to_integral_value(rounding=ROUND_FLOOR))


def _ceil_div(numerator: int, denominator: int) -> int:
    return (numerator + denominator - 1) // denominator
