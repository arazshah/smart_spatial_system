"""Durable intent/receipt protocol for private exports and controlled effects.

This module intentionally provides no generic exactly-once claim. Once dispatch
is recorded, a missing receipt is ambiguous and can only be reconciled explicitly.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass


class EffectConflict(ValueError):
    pass


@dataclass(frozen=True)
class EffectAuthorization:
    allowed: bool
    reason: str
    scope: str
    resource: str


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode()


def _key(intent):
    return hashlib.sha256(_canonical(intent)).hexdigest()


def _latest(store, run_id, effect_id):
    rows = store.records(run_id, "effects")
    matching = [row for row in rows if row.get("effect_id") == effect_id]
    return matching[-1] if matching else None


def prepare_effect(store, run_id: str, intent: dict, authorization) -> dict:
    """Persist a private export intent after a live export authorization decision."""
    if not getattr(authorization, "allowed", False):
        raise PermissionError("effect authorization denied")
    if not isinstance(intent, dict) or intent.get("kind") != "private_export":
        raise PermissionError("only private export effects are enabled")
    if intent.get("destination_scope") != store.context_id:
        raise PermissionError("export destination must match the private run scope")
    if (getattr(authorization, "scope", None) != store.context_id
            or getattr(authorization, "resource", None) != intent.get("artifact_ref")):
        raise PermissionError("effect authorization is not bound to this scope and artifact")
    if intent.get("external_write") is True or intent.get("sql_write") is True:
        raise PermissionError("external and SQL writes are disabled")
    key = _key(intent)
    effect_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{run_id}:{key}"))
    existing = _latest(store, run_id, effect_id)
    if existing:
        if existing.get("intent_hash") != key:
            raise EffectConflict("effect intent mismatch")
        return existing
    record = {"effect_id": effect_id, "intent_hash": key, "intent": intent,
              "state": "prepared", "idempotency_key": key, "receipt": None}
    store.append_record(run_id, "effects", effect_id + ":prepared", record)
    return record


def dispatch_private_export(store, run_id: str, effect_id: str, authorization, exporter) -> dict:
    """Dispatch once; any exception after the durable dispatch marker requires reconciliation."""
    current = _latest(store, run_id, effect_id)
    if not current or current.get("state") != "prepared":
        raise EffectConflict("effect is not in prepared state; replay is forbidden")
    _authorize_intent(store, current["intent"], authorization)
    dispatched = {**current, "state": "dispatched", "receipt": None}
    if not store.append_record_once(run_id, "effects", effect_id + ":dispatched", dispatched):
        raise EffectConflict("effect has already been dispatched; reconciliation is required")
    receipt = exporter(current["intent"], current["idempotency_key"])
    if not isinstance(receipt, dict) or not receipt.get("receipt_id"):
        raise ValueError("exporter must return a durable receipt_id")
    completed = {**dispatched, "state": "completed", "receipt": receipt}
    store.append_record(run_id, "effects", effect_id + ":receipt", completed)
    return completed


def reconcile_effect(store, run_id: str, effect_id: str, *, resolution: dict, authorization) -> dict:
    """Record operator/system reconciliation evidence; never invoke the exporter."""
    current = _latest(store, run_id, effect_id)
    if not current or current.get("state") != "dispatched":
        raise EffectConflict("only ambiguous dispatched effects require reconciliation")
    _authorize_intent(store, current["intent"], authorization)
    if not isinstance(resolution, dict) or resolution.get("outcome") not in {
        "effect_confirmed", "effect_absent", "manual_review"
    } or not resolution.get("evidence_ref"):
        raise ValueError("reconciliation requires an outcome and evidence_ref")
    state = {"effect_confirmed": "completed", "effect_absent": "not_applied",
             "manual_review": "reconciliation_required"}[resolution["outcome"]]
    record = {**current, "state": state, "reconciliation": resolution}
    store.append_record(run_id, "effects", effect_id + ":reconciliation:" + str(uuid.uuid4()), record)
    return record


def _authorize_intent(store, intent, authorization):
    if (not getattr(authorization, "allowed", False)
            or getattr(authorization, "scope", None) != store.context_id
            or getattr(authorization, "resource", None) != intent.get("artifact_ref")
            or intent.get("destination_scope") != store.context_id):
        raise PermissionError("effect authorization is not bound to this scope and artifact")
