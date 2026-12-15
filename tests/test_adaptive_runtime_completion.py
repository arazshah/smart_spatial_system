from test_adaptive_execution import fc, filter_spec, make_service

from smart_spatial_system.adaptive.execution import StepOutcome


def test_transient_retry_is_durable_and_bounded(tmp_path):
    service = make_service(tmp_path)
    run = service.submit("filter sites", {"sites": fc([20])}, query_spec=filter_spec())
    run = service.process_next(run["run_id"])
    service.port.execute = lambda *a, **k: StepOutcome(
        False, None, [], structured_error={"retryable": True, "code": "timeout"}
    )
    run = service.process_next(run["run_id"])
    assert run["state"] == "running"
    assert run["retry_counts"]
    assert run["retry_not_before"] > 0
    assert service.process_next(run["run_id"])["invocations"] == 1


def test_goal_clarification_versions_preserve_original_request(tmp_path):
    service = make_service(tmp_path)
    run = service.submit("filter sites", {"sites": fc([20])})
    run = service.process_next(run["run_id"])
    goal = dict(run["payload"]["goal"])
    goal["requirements"] = [
        {
            "requirement_id": "filtered",
            "text": "filtered output",
            "mandatory": True,
            "constraints": {"output_source": "filtered", "output_kind": "vector"},
        }
    ]
    updated = service.clarify(
        run["run_id"], "plan", run["revision"], {"goal": goal, "query_spec": filter_spec()}
    )
    assert updated["goal"]["revision"] == 2
    assert updated["payload"]["goal"]["revision"] == 1


def test_plain_filter_goal_executes_without_model(tmp_path):
    service = make_service(tmp_path)
    run = service.submit("sites value > 10", {"sites": fc([1, 20])})
    for _ in range(5):
        run = service.process_next(run["run_id"])
    assert run["state"] == "succeeded"


def test_plain_clarification_names_missing_intent(tmp_path):
    service = make_service(tmp_path)
    run = service.submit("help", {"sites": fc([1])})
    run = service.process_next(run["run_id"])
    assert run["question"]["text"]
    run = service.clarify(run["run_id"], "plan", run["revision"], {"text": "sites value > 10"})
    assert run["goal"]["revision"] == 2


def test_configuration_change_stops_before_execution(tmp_path, monkeypatch):
    service = make_service(tmp_path)
    config = tmp_path / "effective.yaml"
    config.write_text("threshold: 1")
    monkeypatch.setattr(service, "_configuration_files", lambda: [config])
    run = service.submit("filter sites", {"sites": fc([20])}, query_spec=filter_spec())
    run = service.process_next(run["run_id"])
    config.write_text("threshold: 2")
    run = service.process_next(run["run_id"])
    assert run["state"] == "blocked"
    assert run["reason"] == "runtime_version_changed"
