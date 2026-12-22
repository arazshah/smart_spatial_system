from dataclasses import replace

from test_adaptive_execution import fc, make_service


def test_initial_planning_obeys_zero_model_call_budget(tmp_path):
    calls = []

    class Planner:
        def propose(self, *args):
            calls.append(1)
            raise AssertionError("must not call")

    service = make_service(tmp_path)
    service.policy = replace(service.policy, max_model_calls=0)
    service.planning_provider = Planner()
    run = service.submit("filter sites", {"sites": fc([20])})
    run = service.process_next(run["run_id"])
    assert run["state"] == "waiting_for_input"
    assert calls == []


def test_queue_time_counts_toward_durable_deadline(tmp_path):
    import time

    service = make_service(tmp_path)
    before = time.time()
    run = service.submit("filter sites", {"sites": fc([20])})
    assert before <= run["submitted_at"] <= time.time()
    assert service.store.get_run(run["run_id"])["submitted_at"] == run["submitted_at"]


def test_trusted_storage_budget_applies_before_queued_run_is_created(tmp_path):
    import pytest

    from orchestrator.capability_registry import CapabilityRegistry
    from smart_spatial_system.adaptive.contracts import RunPolicy
    from smart_spatial_system.adaptive.controller import AdaptiveRunService
    from smart_spatial_system.adaptive.store import SQLiteRunStore

    store = SQLiteRunStore(tmp_path / "runs.db", "test-context")
    service = AdaptiveRunService(
        store,
        CapabilityRegistry.from_plugin_modules(["plugins.spatial_query_filter"]),
        tmp_path / "artifacts",
        "test-context",
        policy=RunPolicy(max_artifact_storage_bytes=1),
    )
    with pytest.raises(ValueError, match="budget"):
        service.submit("filter sites", {"sites": fc([20])})
    assert store.list_runs() == []


def test_persian_for_each_source_is_not_reversed():
    from smart_spatial_system.adaptive.goals import resolve_intent

    plan, question = resolve_intent(
        "برای هر sites نزدیک‌ترین hospitals", {"sites": fc([1]), "hospitals": fc([2])}
    )
    assert question is None
    assert plan["operations"][0]["inputs"] == {"source": "sites", "target": "hospitals"}


def test_plan_patch_cannot_rebind_subject_to_a_different_layer(tmp_path):
    import copy

    import pytest
    from test_adaptive_execution import filter_spec

    service = make_service(tmp_path)
    run = service.submit(
        "sites value > 10", {"sites": fc([20]), "other": fc([100])}, query_spec=filter_spec()
    )
    run = service.process_next(run["run_id"])
    changed = copy.deepcopy(run["query_spec"])
    changed["operations"][0]["inputs"]["vector"] = "other"
    with pytest.raises(ValueError, match="lineage|binding|subject"):
        service.apply_patch(run["run_id"], changed, expected_revision=run["revision"])


def test_configuration_environment_drift_blocks_execution(tmp_path, monkeypatch):
    from test_adaptive_execution import filter_spec

    service = make_service(tmp_path)
    config = tmp_path / 'effective.yaml'
    config.write_text('threshold: ${ADAPTIVE_TEST_THRESHOLD:1}')
    monkeypatch.setattr(service, '_configuration_files', lambda: [config])
    monkeypatch.setenv('ADAPTIVE_TEST_THRESHOLD', '1')
    run = service.submit('sites value > 10', {'sites': fc([20])}, query_spec=filter_spec())
    run = service.process_next(run['run_id'])
    monkeypatch.setenv('ADAPTIVE_TEST_THRESHOLD', '2')
    run = service.process_next(run['run_id'])
    assert run['state'] == 'blocked'


def test_rule_parser_does_not_silently_discard_additional_conditions():
    from smart_spatial_system.adaptive.goals import resolve_intent

    for query in ('sites value > 10 and value < 30', 'nearest sites hospitals within 10 km'):
        plan, question = resolve_intent(query, {'sites': fc([20]), 'hospitals': fc([30])})
        assert plan is None
        assert question


def test_english_for_each_target_precedes_source():
    from smart_spatial_system.adaptive.goals import resolve_intent

    for marker in ('for each', 'for every'):
        plan, _ = resolve_intent(f'nearest hospitals {marker} sites', {'sites': fc([1]), 'hospitals': fc([2])})
        assert plan['operations'][0]['inputs'] == {'source': 'sites', 'target': 'hospitals'}
