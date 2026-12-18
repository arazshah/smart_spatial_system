import pytest
from test_adaptive_execution import fc, filter_spec, make_service

from smart_spatial_system.adaptive.store import ConflictError


def test_rejected_amendment_rolls_back_goal_plan_and_artifacts(tmp_path, monkeypatch):
    service = make_service(tmp_path)
    run = service.submit("sites value > 10", {"sites": fc([1, 20])})
    spec = filter_spec(20)
    spec["raw_query"] = "sites value > 10"
    amendment = {"requirements": [{"requirement_id": "new", "text": "value > 20", "mandatory": True,
                                    "constraints": {"output_source": "filtered", "where": spec["operations"][0]["params"]["where"]}}],
                 "query_spec": spec}
    before = service.get(run["run_id"])
    def fail_event(*args):
        raise OSError("fault after records")
    monkeypatch.setattr(service.store, "_event", fail_event)
    with pytest.raises(OSError):
        service.revise_goal(run["run_id"], before["revision"], amendment)
    assert service.get(run["run_id"]) == before
    assert service.store.records(run["run_id"], "goals") == []
    assert service.store.records(run["run_id"], "plans") == []


def test_stale_amendment_cannot_replace_newer_goal(tmp_path):
    service = make_service(tmp_path)
    run = service.submit("filter sites", {"sites": fc([20])}, query_spec=filter_spec())
    amendment = {"requirements": [{"requirement_id": "new", "text": "filtered output", "mandatory": True,
                                    "constraints": {"output_source": "filtered"}}], "query_spec": filter_spec()}
    updated = service.revise_goal(run["run_id"], run["revision"], amendment)
    assert updated["goal"]["revision"] == 2
    assert service.store.records(run["run_id"], "acceptance")
    assert service.store.records(run["run_id"], "invalidations")
    with pytest.raises(ConflictError):
        service.revise_goal(run["run_id"], run["revision"], amendment)
