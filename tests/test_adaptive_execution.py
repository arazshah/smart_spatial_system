"""Adaptive execution checks against real registered vector capabilities."""


def fc(values):
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [v, 0]},
                "properties": {"value": v},
            }
            for v in values
        ],
        "metadata": {"crs": "EPSG:32639"},
    }


def test_execution_port_reuses_registered_dag_capability():
    from orchestrator.capability_registry import CapabilityRegistry
    from orchestrator.planning.dag import DagNode
    from smart_spatial_system.adaptive.execution import StepExecutionPort

    registry = CapabilityRegistry.from_plugin_modules(["plugins.spatial_query_filter"])
    port = StepExecutionPort(registry)
    node = DagNode(
        id="filtered",
        capability_name="filter_features",
        inputs={"features": "$inputs.sites"},
        static_params={"where": {"field": "value", "op": "gt", "value": 10}},
        metadata={"logical_op": "filter_attribute"},
        produces="vector",
    )
    outcome = port.execute(node, initial_inputs={"sites": fc([1, 20])}, state={})
    assert outcome.success
    assert len(outcome.output.features) == 1
    assert outcome.trace[0].capability_name == "filter_features"


def test_hard_distance_check_rejects_unknown_crs_before_invocation():
    from orchestrator.planning.dag import DagNode
    from smart_spatial_system.adaptive.evaluation import evaluate_inputs

    node = DagNode(
        id="nearest",
        capability_name="find_nearest_neighbors",
        metadata={"logical_op": "spatial_nearest"},
    )
    unknown = fc([1])
    unknown.pop("metadata")
    assessment = evaluate_inputs(node, {"source": unknown, "target": unknown}, {})
    assert assessment["status"] == "inconclusive"
    assert "unknown_crs" in assessment["reason_codes"]


def test_empty_filter_is_accepted_and_evidenced():
    from orchestrator.planning.dag import DagNode
    from smart_spatial_system.adaptive.evaluation import evaluate_output

    node = DagNode(
        id="filtered",
        capability_name="filter_features",
        produces="vector",
        metadata={"logical_op": "filter_attribute"},
    )
    assessment = evaluate_output(node, {"features": fc([1]),
                                        "where": {"field": "value", "op": "gt", "value": 10}}, fc([]), {})
    assert assessment["status"] == "passed"
    assert assessment["metrics"]["output_feature_count"] == 0


def test_embedded_plugin_failure_cannot_be_accepted():
    from orchestrator.planning.dag import DagNode
    from smart_spatial_system.adaptive.evaluation import evaluate_output

    node = DagNode(id="report", capability_name="build_report")
    assessment = evaluate_output(node, {}, {"success": False, "errors": ["missing"]}, {})
    assert assessment["status"] == "rejected"


def make_service(tmp_path, registry=None):
    from orchestrator.capability_registry import CapabilityRegistry
    from smart_spatial_system.adaptive.controller import AdaptiveRunService
    from smart_spatial_system.adaptive.store import SQLiteRunStore

    registry = registry or CapabilityRegistry.from_plugin_modules(["plugins.spatial_query_filter"])
    store = SQLiteRunStore(tmp_path / "runs.db", "test-context")
    return AdaptiveRunService(store, registry, tmp_path / "artifacts", "test-context")


def provider_test_policy():
    from smart_spatial_system.adaptive.contracts import RunPolicy

    return RunPolicy(provider_data_policy={
        "enabled": True,
        "field_allowlist": ["available_inputs", "input_layers", "input_extent",
                            "allowed_capabilities", "plan_revision", "goal_revision",
                            "current_plan", "preferences", "observation_id", "reason_codes",
                            "metrics", "affected_requirements", "step_id"],
        "regions": ["test"],
        "destination_region": "test",
    })


def filter_spec(threshold=10):
    return {
        "raw_query": "filter sites",
        "goal": "filter_sites",
        "entities": [{"ref": "sites", "kind": "vector"}],
        "operations": [
            {
                "op": "filter_attribute",
                "inputs": {"vector": "sites"},
                "params": {"where": {"field": "value", "op": "gt", "value": threshold}},
                "output": "filtered",
            }
        ],
        "outputs": [{"kind": "vector", "source": "filtered"}],
    }


def drain(service, run_id):
    for _ in range(20):
        run = service.process_next(run_id)
        if run["state"] in {"succeeded", "failed", "blocked", "cancelled", "waiting_for_input"}:
            return run
    raise AssertionError("run did not terminate")


def test_controller_snapshots_and_restores_accepted_output(tmp_path):
    service = make_service(tmp_path)
    inputs = {"sites": fc([1, 20])}
    run = service.submit("filter sites", inputs, query_spec=filter_spec(), idempotency_key="one")
    inputs["sites"]["features"].clear()
    run = drain(service, run["run_id"])
    assert run["state"] == "succeeded"
    resumed = make_service(tmp_path)
    result = resumed.result(run["run_id"])
    assert result["success"]
    assert len(result["outputs"]["filtered"]["features"]) == 1
    assert service.store.records(run["run_id"], "assessments")[0]["status"] == "passed"


def test_cancelled_run_never_executes(tmp_path):
    service = make_service(tmp_path)
    run = service.submit("filter sites", {"sites": fc([20])}, query_spec=filter_spec())
    service.cancel(run["run_id"])
    run = service.process_next(run["run_id"])
    assert run["state"] == "cancelled"
    assert not service.store.records(run["run_id"], "attempts")


def test_patch_cannot_relax_threshold_or_use_stale_revision(tmp_path):
    import pytest

    from smart_spatial_system.adaptive.store import ConflictError

    service = make_service(tmp_path)
    run = service.submit("filter sites", {"sites": fc([20])}, query_spec=filter_spec())
    run = service.process_next(run["run_id"])
    with pytest.raises(ValueError, match="goal|semantic"):
        service.apply_patch(run["run_id"], filter_spec(0), expected_revision=run["revision"])
    with pytest.raises(ConflictError):
        service.apply_patch(run["run_id"], filter_spec(), expected_revision=run["revision"] - 1)


def test_restart_does_not_reexecute_committed_step(tmp_path):
    service = make_service(tmp_path)
    run = service.submit("filter sites", {"sites": fc([20])}, query_spec=filter_spec())
    run = service.process_next(run["run_id"])
    run = service.process_next(run["run_id"])
    assert len(run["accepted"]) == 1
    service = make_service(tmp_path)
    run = drain(service, run["run_id"])
    assert run["state"] == "succeeded"
    assert len(service.store.records(run["run_id"], "attempts")) == 1


def test_unknown_mandatory_requirement_never_becomes_satisfied(tmp_path):
    service = make_service(tmp_path)
    goal = {
        "original_query": "filter sites",
        "requirements": [
            {
                "requirement_id": "population",
                "text": "population-weighted access",
                "mandatory": True,
            }
        ],
    }
    run = service.submit("filter sites", {"sites": fc([20])}, goal=goal, query_spec=filter_spec())
    run = drain(service, run["run_id"])
    assert run["state"] != "succeeded"
    assert run["coverage"].get("population") != "satisfied"


def test_initial_plan_cannot_ignore_explicit_predicate(tmp_path):
    service = make_service(tmp_path)
    goal = {
        "original_query": "filter sites",
        "requirements": [
            {
                "requirement_id": "selection",
                "text": "value above 100",
                "constraints": {
                    "output_source": "filtered",
                    "where": {"field": "value", "op": "gt", "value": 100},
                },
            }
        ],
    }
    run = service.submit("filter sites", {"sites": fc([20])}, goal=goal, query_spec=filter_spec(10))
    run = drain(service, run["run_id"])
    assert run["state"] != "succeeded"
    assert run.get("invocations", 0) == 0


def test_distance_output_with_missing_distance_is_rejected():
    from orchestrator.planning.dag import DagNode
    from smart_spatial_system.adaptive.evaluation import evaluate_output

    node = DagNode(
        id="n",
        capability_name="find_nearest_neighbors",
        produces="vector",
        metadata={"logical_op": "spatial_nearest"},
    )
    assessment = evaluate_output(node, {"source": fc([1]), "target": fc([2])}, fc([1]), {})
    assert assessment["status"] == "rejected"


def test_concurrent_tick_and_cancel_cannot_duplicate_invocation(tmp_path):
    import time
    from concurrent.futures import ThreadPoolExecutor

    entered, finish, calls = (tmp_path / name for name in ("entered", "finish", "calls"))

    def handler(**kwargs):
        calls.open("a").write("call\n")
        entered.touch()
        deadline = time.monotonic() + 5
        while not finish.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        assert finish.exists()
        return kwargs["features"]

    class Registry:
        def resolve(self, name):
            return handler

    service = make_service(tmp_path, Registry())
    run = service.submit("filter sites", {"sites": fc([20])}, query_spec=filter_spec())
    run = service.process_next(run["run_id"])
    with ThreadPoolExecutor() as pool:
        future = pool.submit(service.process_next, run["run_id"])
        deadline = time.monotonic() + 5
        while not entered.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        assert entered.exists()
        service.process_next(run["run_id"])
        service.cancel(run["run_id"])
        finish.touch()
        run = future.result(5)
    assert calls.read_text().splitlines() == ["call"]
    assert run["state"] == "cancelled"
    assert not run.get("accepted")


def test_configured_decision_and_typed_planner_repair_a_rejected_step(tmp_path):
    from smart_spatial_system.adaptive.contracts import PlanPatch
    from smart_spatial_system.adaptive.providers import JevDecisionProvider

    def transport(payload):
        candidates = payload["questions"]["next_action"]["criteria"]
        return {
            "model": "jev-1.14.0",
            "answers": {
                "next_action": {
                    "type": "choice",
                    "choice": "PATCH_PLAN",
                    "confidence": 1,
                    "probabilities": {key: float(key == "PATCH_PLAN") for key in candidates},
                }
            },
        }

    class Planner:
        def propose(self, goal, context, evidence=None):
            assert goal.original_query == "filter sites"
            return PlanPatch(
                context["plan_revision"],
                (
                    {
                        "op": "replace_parameter",
                        "step_id": "filtered",
                        "value": {"name": "metadata", "value": {"fixed": True}},
                    },
                ),
                (evidence["observation_id"],),
            )

    calls = []

    def handler(**kwargs):
        calls.append(1)
        return kwargs["features"] if kwargs.get("metadata", {}).get("fixed") else {"success": False}

    class Registry:
        def resolve(self, name):
            return handler

    service = make_service(tmp_path, Registry())
    service.decision_provider = JevDecisionProvider(
        transport,
        calibration_profile=__import__(
            "smart_spatial_system.adaptive.providers", fromlist=["CalibrationProfile"]
        ).CalibrationProfile(
            "fixture", "adaptive_next_action", "jev-1.14.0", "adaptive_decision_v1", "und"
        ),
        threshold=0.9,
    )
    service.planning_provider = Planner()
    service.policy = provider_test_policy()
    run = service.submit("filter sites", {"sites": fc([20])}, query_spec=filter_spec())
    for _ in range(12):
        run = service.process_next(run["run_id"])
        if run["state"] in {"succeeded", "failed", "blocked"}:
            break
    assert run["state"] == "waiting_for_input"
    assert run["patch_count"] == 0


def test_typed_clarification_updates_only_explicitly_bound_plan_parameter(tmp_path):
    service = make_service(tmp_path)
    goal = {"goal_id": "g-slot", "revision": 1, "original_query": "filter sites",
            "requirements": [{"requirement_id": "r-filter", "text": "filter sites",
                "mandatory": True, "constraints": {"output_source": "filtered",
                    "slot_bindings": {"threshold": {"operation": "filtered",
                        "parameter": ["where", "value"], "value_type": "number"}}}}]}
    run = service.submit("filter sites", {"sites": fc([20])}, goal=goal, query_spec=filter_spec())
    run = service.store.transition(run["run_id"], run["revision"], "waiting_for_input",
        epoch=run["epoch"], question={"question_id": "q-slot", "kind": "clarification"},
        query_spec=run["payload"]["query_spec"], plan_revision=1, plan_hashes=[])
    updated = service.clarify(run["run_id"], "q-slot", run["revision"], {
        "requirement_id": "r-filter", "slot": "threshold", "value": 25})
    assert updated["goal"]["revision"] == 2
    assert updated["query_spec"]["operations"][0]["params"]["where"]["value"] == 25
    assert updated["accepted"] == {}


def test_typed_clarification_rejects_unbound_parameter(tmp_path):
    import pytest

    service = make_service(tmp_path)
    goal = {"goal_id": "g-slot", "revision": 1, "original_query": "filter sites",
            "requirements": [{"requirement_id": "r-filter", "text": "filter sites",
                "mandatory": True, "constraints": {"output_source": "filtered"}}]}
    run = service.submit("filter sites", {"sites": fc([20])}, goal=goal, query_spec=filter_spec())
    run = service.store.transition(run["run_id"], run["revision"], "waiting_for_input",
        epoch=run["epoch"], question={"question_id": "q-slot", "kind": "clarification"},
        query_spec=run["payload"]["query_spec"], plan_revision=1, plan_hashes=[])
    with pytest.raises(ValueError, match="explicit plan binding"):
        service.clarify(run["run_id"], "q-slot", run["revision"], {
            "requirement_id": "r-filter", "slot": "threshold", "value": 25})
