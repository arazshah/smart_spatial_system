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


def test_plan_manifest_is_committed_with_immutable_plan(tmp_path):
    service = make_service(tmp_path)
    run = service.submit("filter sites", {"sites": fc([20])}, query_spec=filter_spec())
    run = service.process_next(run["run_id"])
    manifests = service.store.records(run["run_id"], "manifests")
    assert len(manifests) == 1
    assert manifests[0]["data_hashes"] == [run["payload"]["inputs"]["sha256"]]
    assert "api_key" not in str(manifests[0]).lower()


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


def test_explicit_plan_with_weaker_threshold_cannot_certify_text_goal(tmp_path):
    service = make_service(tmp_path)
    from test_adaptive_execution import filter_spec

    plan = filter_spec(10)
    plan["raw_query"] = "sites value > 100"
    run = service.submit("sites value > 100", {"sites": fc([20])}, query_spec=plan)
    for _ in range(5):
        run = service.process_next(run["run_id"])
        if run["state"] in {"blocked", "succeeded", "waiting_for_input"}:
            break
    assert run["state"] != "succeeded"
    assert run.get("invocations", 0) == 0


def test_ambiguous_text_with_extra_clause_waits_even_with_explicit_spec(tmp_path):
    service = make_service(tmp_path)
    run = service.submit("sites value > 10 and help", {"sites": fc([20])},
                         query_spec=filter_spec(10))
    run = service.process_next(run["run_id"])
    assert run["state"] == "waiting_for_input"
    assert run.get("invocations", 0) == 0


def test_generic_filter_spec_must_use_named_layer(tmp_path):
    service = make_service(tmp_path)
    plan = filter_spec(10)
    plan["operations"][0]["inputs"] = {"vector": "other"}
    run = service.submit("filter sites", {"sites": fc([20]), "other": fc([20])},
                         query_spec=plan)
    run = service.process_next(run["run_id"])
    assert run["state"] == "waiting_for_input"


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
