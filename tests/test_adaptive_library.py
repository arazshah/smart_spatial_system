import pytest

from smart_spatial_system.adaptive.library import analyze


class Service:
    def __init__(self, states):
        self.states = iter(states)
        self.run = {"run_id": "r", "state": "queued"}
        self.calls = []

    def submit(self, query, inputs, **options):
        self.calls.append(("submit", query, inputs, options))
        return self.run.copy()

    def process_next(self, run_id):
        self.calls.append(("process", run_id))
        self.run = {"run_id": run_id, "state": next(self.states)}
        return self.run.copy()

    def get(self, run_id):
        return self.run.copy()

    def result(self, run_id):
        self.calls.append(("result", run_id))
        return {"success": self.run["state"] == "succeeded"}


def test_library_drives_same_service_and_forwards_options():
    service = Service(["running", "succeeded"])
    output = analyze(service, "q", {"sites": {}}, max_steps=3, idempotency_key="key")
    assert output["run"]["state"] == "succeeded"
    assert output["result"] == {"success": True}
    assert not output["step_limit_reached"]
    assert service.calls[0] == ("submit", "q", {"sites": {}}, {"idempotency_key": "key"})


@pytest.mark.parametrize(
    "state", ["waiting_for_input", "blocked", "failed", "cancelled", "partially_succeeded"]
)
def test_library_stops_without_extra_invocation(state):
    service = Service([state])
    output = analyze(service, "q", {})
    assert output["run"]["state"] == state
    assert len([c for c in service.calls if c[0] == "process"]) == 1
    if state == "waiting_for_input":
        assert output["result"] is None


def test_library_step_cap_does_not_forge_terminal_state():
    service = Service(["running", "evaluating"])
    output = analyze(service, "q", {}, max_steps=2)
    assert output["step_limit_reached"]
    assert output["run"]["state"] == "evaluating"
    assert output["result"] is None


@pytest.mark.parametrize("limit", [0, -1, True, 1.5])
def test_invalid_step_limit_does_not_submit(limit):
    service = Service([])
    with pytest.raises(ValueError):
        analyze(service, "q", {}, max_steps=limit)
    assert not service.calls


def test_s3geo_exports_adaptive_analyze():
    import s3geo
    from smart_spatial_system.adaptive.library import analyze

    assert s3geo.analyze is analyze


def test_library_drives_eligible_automatic_repair_before_waiting():
    service = Service(['waiting_for_input', 'running', 'succeeded'])
    service.decision_provider = object()
    service.planning_provider = object()
    original = service.process_next

    def process(run_id):
        run = original(run_id)
        if run['state'] == 'waiting_for_input':
            service.run['question'] = {'kind': 'repair_plan'}
            run = service.run.copy()
        return run

    service.process_next = process
    assert analyze(service, 'q', {})['run']['state'] == 'succeeded'
