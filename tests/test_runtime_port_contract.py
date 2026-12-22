from smart_spatial_system.adaptive.runtime_ports import RuntimeBridge, RuntimeVersionError


def test_one_runtime_authority_per_run():
    calls = []

    def execute(request):
        calls.append(request.attempt_id)
        return {"result": request.step_id}

    bridge = RuntimeBridge(execute, runtime_version="1")
    request = bridge.request(run_id="r1", attempt_id="a1", step_id="s1", runtime_version="1")
    assert bridge.execute_once(request) == {"result": "s1"}
    assert bridge.execute_once(request) == {"result": "s1"}
    assert calls == ["a1"]


def test_incompatible_runtime_fails_closed():
    bridge = RuntimeBridge(lambda request: {}, runtime_version="2")
    request = bridge.request(run_id="r1", attempt_id="a1", step_id="s1", runtime_version="1")
    try:
        bridge.execute_once(request)
    except RuntimeVersionError:
        pass
    else:
        raise AssertionError("runtime version mismatch was accepted")


def test_attempt_identity_cannot_be_reused_for_another_step():
    bridge = RuntimeBridge(lambda request: {"step": request.step_id}, runtime_version="1")
    first = bridge.request(run_id="r1", attempt_id="a1", step_id="s1", runtime_version="1")
    second = bridge.request(run_id="r1", attempt_id="a1", step_id="s2", runtime_version="1")
    bridge.execute_once(first)
    try:
        bridge.execute_once(second)
    except ValueError as exc:
        assert "reused" in str(exc)
    else:
        raise AssertionError("attempt key collision was accepted")
