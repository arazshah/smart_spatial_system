"""Offline provider-to-controller integration through the real vector registry."""

import json
from copy import deepcopy

from orchestrator.capability_registry import CapabilityRegistry
from smart_spatial_system.adaptive.contracts import RunPolicy
from smart_spatial_system.adaptive.controller import AdaptiveRunService
from smart_spatial_system.adaptive.providers import (
    CalibrationProfile,
    JevDecisionProvider,
    LLMPlanningProvider,
)
from smart_spatial_system.adaptive.store import SQLiteRunStore


def test_injected_planner_initial_and_typed_repair_execute_real_plugin(tmp_path, monkeypatch):
    registry = CapabilityRegistry.from_plugin_modules(["plugins.spatial_query_filter"])
    actual = registry.resolve("filter_features")
    invocations = tmp_path / "invocations.txt"

    def interrupted_once(**kwargs):
        with invocations.open("a", encoding="utf-8") as stream:
            stream.write(str(bool(kwargs.get("case_sensitive"))) + "\n")
        if not kwargs.get("case_sensitive"):
            return {"success": False}
        return actual.callable(**kwargs)

    real_resolve = registry.resolve
    monkeypatch.setattr(
        registry,
        "resolve",
        lambda name: interrupted_once if name == "filter_features" else real_resolve(name),
    )
    messages_seen = []

    class Client:
        def complete(self, messages, **kwargs):
            messages_seen.append(deepcopy(messages))
            assert kwargs["max_tokens"] == 4096
            if len(messages_seen) == 1:
                return json.dumps(
                    {
                        "goal": "filter_sites",
                        "operations": [
                            {
                                "op": "filter_attribute",
                                "inputs": {"vector": "sites"},
                                "params": {"where": {"field": "value", "op": "gt", "value": 10}},
                                "output": "filtered",
                            }
                        ],
                        "outputs": [{"kind": "vector", "source": "filtered"}],
                    }
                )
            data = json.loads(messages[-1]["content"])
            return json.dumps(
                {
                    "base_revision": data["context"]["plan_revision"],
                    "edits": [
                        {
                            "op": "replace_parameter",
                            "step_id": "filtered",
                            "value": {"name": "case_sensitive", "value": True},
                        }
                    ],
                    "evidence_refs": [data["evidence"]["observation_id"]],
                }
            )

    def decision(payload):
        choices = payload["questions"]["next_action"]["criteria"]
        return {
            "model": "jev-1.14.0",
            "answers": {
                "next_action": {
                    "type": "choice",
                    "choice": "PATCH_PLAN",
                    "confidence": 0.4,
                    "probabilities": {key: float(key == "PATCH_PLAN") for key in choices},
                }
            },
        }

    service = AdaptiveRunService(
        SQLiteRunStore(tmp_path / "runs.db", "provider-test"),
        registry,
        tmp_path / "artifacts",
        "provider-test",
        policy=RunPolicy(provider_data_policy={
            "enabled": True,
            "field_allowlist": ["available_inputs", "input_layers", "input_extent",
                                "allowed_capabilities", "plan_revision", "goal_revision",
                                "current_plan", "preferences", "observation_id", "reason_codes",
                                "metrics", "affected_requirements", "step_id"],
            "regions": ["test"], "destination_region": "test",
        }),
        planning_provider=LLMPlanningProvider(Client()),
        decision_provider=JevDecisionProvider(
            decision,
            threshold=0.9,
            calibration_profile=CalibrationProfile(
                "offline-fixture",
                "adaptive_next_action",
                "jev-1.14.0",
                "adaptive_decision_v1",
                "und",
            ),
        ),
    )
    source = {
        "type": "FeatureCollection",
        "metadata": {"crs": "EPSG:32639"},
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [v, 0]},
                "properties": {"value": v},
            }
            for v in [1, 20]
        ],
    }
    run = service.submit(
        "filter sites",
        {"sites": source},
        goal={
            "goal_id": "g",
            "revision": 1,
            "original_query": "filter sites",
            "requirements": [
                {
                    "requirement_id": "result",
                    "text": "vector filtered",
                    "mandatory": True,
                    "constraints": {"output_source": "filtered", "output_kind": "vector"},
                }
            ],
        },
    )
    original_goal = deepcopy(run["payload"]["goal"])
    for _ in range(25):
        run = service.process_next(run["run_id"])
        if run["state"] in {"succeeded", "failed", "blocked"}:
            break
    assert run["state"] == "waiting_for_input", run.get("reason")
    assert run["patch_count"] == 0
    assert run["payload"]["goal"] == original_goal
    assert len(messages_seen) == 1
    assert invocations.read_text().splitlines() == ["False"]
    assert "coordinates" not in json.dumps(
        [m for batch in messages_seen for m in batch if m["role"] == "user"]
    )
