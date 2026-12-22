from concurrent.futures import ThreadPoolExecutor

import pytest

from smart_spatial_system.adaptive.effects import (
    EffectAuthorization,
    EffectConflict,
    dispatch_private_export,
    prepare_effect,
    reconcile_effect,
)
from smart_spatial_system.adaptive.store import SQLiteRunStore


def test_crash_after_effect_before_receipt_requires_reconciliation_not_replay(tmp_path):
    store = SQLiteRunStore(tmp_path / "runs.db", "tenant-a")
    run = store.create_run({"query": "export"})
    intent = {"kind": "private_export", "destination_scope": "tenant-a",
              "artifact_ref": "artifact-1", "external_write": False, "sql_write": False}
    auth = EffectAuthorization(True, "granted", "tenant-a", "artifact-1")
    prepared = prepare_effect(store, run["run_id"], intent, auth)
    effects = []

    def crash_after_commit(effect_intent, idempotency_key):
        effects.append((effect_intent["artifact_ref"], idempotency_key))
        raise RuntimeError("crash after external effect and before receipt")

    with pytest.raises(RuntimeError, match="crash after"):
        dispatch_private_export(store, run["run_id"], prepared["effect_id"], auth,
                                crash_after_commit)
    assert len(effects) == 1
    with pytest.raises(EffectConflict, match="replay is forbidden"):
        dispatch_private_export(store, run["run_id"], prepared["effect_id"], auth,
                                crash_after_commit)
    assert len(effects) == 1
    reconciled = reconcile_effect(
        store, run["run_id"], prepared["effect_id"],
        resolution={"outcome": "effect_confirmed", "evidence_ref": "host-export-ledger:123"},
        authorization=auth,
    )
    assert reconciled["state"] == "completed"
    assert len(effects) == 1


def test_effect_preparation_fails_closed_for_external_or_unauthorized_writes(tmp_path):
    store = SQLiteRunStore(tmp_path / "runs.db", "tenant-a")
    run = store.create_run({"query": "export"})
    denied = EffectAuthorization(False, "grant_missing", "tenant-a", "a")
    intent = {"kind": "private_export", "destination_scope": "tenant-a", "artifact_ref": "a"}
    with pytest.raises(PermissionError):
        prepare_effect(store, run["run_id"], intent, denied)
    with pytest.raises(PermissionError):
        prepare_effect(store, run["run_id"], {**intent, "external_write": True},
                       EffectAuthorization(True, "granted", "tenant-a", "a"))


def test_concurrent_dispatch_claim_allows_only_one_external_call(tmp_path):
    store = SQLiteRunStore(tmp_path / "runs.db", "tenant-a")
    run = store.create_run({"query": "export"})
    auth = EffectAuthorization(True, "granted", "tenant-a", "a")
    prepared = prepare_effect(store, run["run_id"], {
        "kind": "private_export", "destination_scope": "tenant-a", "artifact_ref": "a",
    }, auth)
    calls = []

    def exporter(intent, key):
        calls.append(key)
        return {"receipt_id": "receipt-1"}

    def dispatch():
        try:
            return dispatch_private_export(store, run["run_id"], prepared["effect_id"], auth,
                                           exporter)["state"]
        except EffectConflict:
            return "already_claimed"

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(lambda _i: dispatch(), range(2)))
    assert sorted(outcomes) == ["already_claimed", "completed"]
    assert len(calls) == 1


def test_controller_requires_live_run_export_authorization_for_effects(tmp_path):
    from orchestrator.capability_registry import CapabilityRegistry
    from smart_spatial_system.adaptive.authorization import AdaptiveAuthorizer
    from smart_spatial_system.adaptive.controller import AdaptiveRunService

    store = SQLiteRunStore(tmp_path / "runs.db", "tenant-a")
    service = AdaptiveRunService(store, CapabilityRegistry.from_plugin_modules([]),
                                 tmp_path / "artifacts", "tenant-a")
    run = store.create_run({"query": "export", "principal_id": "user-1"})
    digest = "a" * 64
    run = store.transition(run["run_id"], run["revision"], "failed", accepted={
        "node-1": {"artifact": {"sha256": digest, "context_id": "tenant-a"}}
    })
    service.action_authorizer = AdaptiveAuthorizer(
        {"user-1": {"tenant-a": {"export"}}}, resource_policy=lambda *_args: True
    )
    intent = {"kind": "private_export", "destination_scope": "tenant-a", "artifact_ref": digest}
    with pytest.raises(PermissionError):
        service.prepare_effect(run["run_id"], {**intent, "artifact_ref": "unaccepted-artifact"})
    prepared = service.prepare_effect(run["run_id"], intent)
    service.action_authorizer = AdaptiveAuthorizer({})
    with pytest.raises(PermissionError):
        service.dispatch_effect(run["run_id"], prepared["effect_id"],
                                lambda *_args: {"receipt_id": "never"})
