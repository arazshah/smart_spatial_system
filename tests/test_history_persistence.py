import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from orchestrator.service import OrchestratorService, OrchestratorServiceConfig


def make_service(root):
    assert "history_path" in OrchestratorServiceConfig.__dataclass_fields__
    return OrchestratorService(
        OrchestratorServiceConfig(
            plugin_modules=["plugins.buffer_analysis"],
            runtime_dir=root,
            weights_path=root / "weights.json",
            plugin_state_path=root / "plugin_state.json",
            history_path=root / "history.json",
        )
    )


def test_history_survives_restart_and_contexts_do_not_mix(tmp_path):
    a, b = (make_service(tmp_path / name) for name in ["a", "b"])
    for service, value in [(a, "one"), (b, "two")]:
        service._remember(
            request_id="same",
            record={
                "query": value,
                "production_response": {"status": "success"},
                "feedback": {"comment": value},
            },
        )
        service.update_plugin_state("buffer_analysis", enabled=value == "one")
    for name, value in [("a", "one"), ("b", "two")]:
        restored = make_service(tmp_path / name)
        assert restored.get_request("same")["query"] == value
        assert restored.get_request("same")["feedback"]["comment"] == value
        assert restored.get_plugin("buffer_analysis")["enabled"] == (value == "one")


def test_concurrent_history_writes_are_atomic_and_retained(tmp_path):
    service = make_service(tmp_path)
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(
            pool.map(
                lambda n: service._remember(request_id=str(n), record={"query": str(n)}), range(40)
            )
        )
    assert len(make_service(tmp_path).list_requests()) == 40
    with pytest.raises((TypeError, ValueError)):
        service._remember(request_id="bad", record={"secret": object()})
    assert make_service(tmp_path).get_request("bad") is None


def test_corrupt_or_unknown_history_fails_explicitly(tmp_path):
    make_service(tmp_path)
    path = tmp_path / "history.json"
    for content in ["not json", json.dumps({"version": "future", "records": {}})]:
        path.write_text(content)
        with pytest.raises(ValueError, match="history"):
            make_service(tmp_path)
