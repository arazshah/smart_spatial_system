from fastapi import HTTPException, Request
from fastapi.testclient import TestClient

from api.main import create_app


class FakeAdaptive:
    context_id = "private"

    def submit(self, **kwargs):
        return {"run_id": "r1", "state": "queued", "revision": 0}

    def get(self, run_id):
        if run_id != "r1":
            raise KeyError(run_id)
        return {"run_id": run_id, "state": "queued", "revision": 0}

    def result(self, run_id):
        raise ValueError("Run is not terminal")

    def save_preferences(self, conversation_id, preferences, *, opt_out=False):
        self.saved = (conversation_id, preferences, opt_out)

    def get_preferences(self, conversation_id):
        return {"preferred_unit": "hectare"} if conversation_id == "c1" else {}

    def delete_preferences(self, conversation_id):
        return int(conversation_id == "c1")


def test_adaptive_routes_disabled_by_default():
    app = create_app(service=object())
    assert (
        TestClient(app).post("/analysis-runs", json={"query": "x", "inputs": {}}).status_code == 404
    )


def test_adaptive_requires_explicit_access_dependency():
    import pytest

    with pytest.raises(ValueError, match="access"):
        create_app(service=object(), adaptive_service=FakeAdaptive())


def test_adaptive_submit_uses_trusted_context_and_reports_pending():
    async def access(request: Request):
        request.state.adaptive_context_id = "private"

    app = create_app(
        service=object(), adaptive_service=FakeAdaptive(), adaptive_access_dependency=access
    )
    with TestClient(app) as client:
        response = client.post("/analysis-runs", json={"query": "rank sites", "inputs": {}})
        assert response.status_code == 202
        assert response.json()["state"] == "queued"
        assert client.get("/analysis-runs/r1/result").status_code == 409
        assert client.get("/analysis-runs/unknown").status_code == 404


def test_adaptive_denies_scope_spoofing_and_unknown_fields():
    async def wrong_scope(request: Request):
        request.state.adaptive_context_id = "other"

    app = create_app(
        service=object(), adaptive_service=FakeAdaptive(), adaptive_access_dependency=wrong_scope
    )
    client = TestClient(app)
    assert (
        client.post(
            "/analysis-runs", json={"query": "x", "inputs": {}, "context_id": "private"}
        ).status_code
        == 403
    )


def test_adaptive_authorization_denies_before_submission():
    async def deny(request: Request):
        raise HTTPException(403)

    app = create_app(
        service=object(), adaptive_service=FakeAdaptive(), adaptive_access_dependency=deny
    )
    assert (
        TestClient(app).post("/analysis-runs", json={"query": "x", "inputs": {}}).status_code == 403
    )


def test_scoped_conversation_preferences_api():
    async def access(request: Request):
        request.state.adaptive_context_id = "private"

    service = FakeAdaptive()
    client = TestClient(create_app(service=object(), adaptive_service=service,
        adaptive_access_dependency=access))
    saved = client.put("/analysis-runs/conversations/preferences", json={
        "conversation_id": "c1", "preferences": {"preferred_unit": "hectare"}})
    assert saved.status_code == 200
    assert service.saved == ("c1", {"preferred_unit": "hectare"}, False)
    assert client.get("/analysis-runs/conversations/c1/preferences").json() == {"preferred_unit": "hectare"}
    assert client.delete("/analysis-runs/conversations/c1/preferences").json() == {"deleted": 1}
    assert client.put("/analysis-runs/conversations/preferences", json={
        "conversation_id": "c1", "preferences": {"api_key": "secret"}}).status_code == 422


def test_adaptive_operations_have_explicit_policy_hints():
    hints = []

    async def access(request: Request):
        request.state.adaptive_context_id = "private"

    async def policy(request: Request):
        hints.append(request.state.smart_spatial_operation)

    client = TestClient(
        create_app(
            service=object(),
            adaptive_service=FakeAdaptive(),
            adaptive_access_dependency=access,
            policy_dependency=policy,
        )
    )
    client.post("/analysis-runs", json={"query": "x", "inputs": {}})
    client.get("/analysis-runs/r1")
    assert hints == ["analysis-runs.execute", "analysis-runs.read"]


def test_adaptive_rejects_whitespace_and_deep_inputs():
    async def access(request: Request):
        request.state.adaptive_context_id = "private"

    client = TestClient(
        create_app(
            service=object(), adaptive_service=FakeAdaptive(), adaptive_access_dependency=access
        )
    )
    assert client.post("/analysis-runs", json={"query": "   ", "inputs": {}}).status_code == 422
    nested = {}
    for _ in range(25):
        nested = {"x": nested}
    assert client.post("/analysis-runs", json={"query": "x", "inputs": nested}).status_code == 422


def test_adaptive_masks_unexpected_store_errors():
    class Broken(FakeAdaptive):
        def get(self, run_id):
            raise RuntimeError("credential=private-secret")

    async def access(request: Request):
        request.state.adaptive_context_id = "private"

    client = TestClient(
        create_app(service=object(), adaptive_service=Broken(), adaptive_access_dependency=access)
    )
    response = client.get("/analysis-runs/r1")
    assert response.status_code == 500
    assert "private-secret" not in response.text


def test_adaptive_lifespan_starts_and_stops_persistent_dispatcher():
    from threading import Event

    processed = Event()

    class Store:
        def list_runs(self, states=None):
            return [] if processed.is_set() else [{"run_id": "r1"}]

    class Scheduled(FakeAdaptive):
        store = Store()

        def process_next(self, run_id):
            processed.set()

    async def access(request: Request):
        request.state.adaptive_context_id = "private"

    app = create_app(
        service=object(), adaptive_service=Scheduled(), adaptive_access_dependency=access
    )
    with TestClient(app):
        assert processed.wait(1)
    assert app.state.adaptive_dispatcher.stop()


def test_real_adaptive_http_run_executes_registered_plugin(tmp_path):
    import time

    from orchestrator.capability_registry import CapabilityRegistry
    from smart_spatial_system.adaptive.controller import AdaptiveRunService
    from smart_spatial_system.adaptive.store import SQLiteRunStore

    class Planner:
        def propose(self, goal, context, evidence=None):
            return {
                "raw_query": "filter sites",
                "goal": "filter sites",
                "entities": [{"ref": "sites", "kind": "vector"}],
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

    store = SQLiteRunStore(tmp_path / "runs.db", "private")
    service = AdaptiveRunService(
        store,
        CapabilityRegistry.from_plugin_modules(["plugins.spatial_query_filter"]),
        tmp_path / "artifacts",
        "private",
        planning_provider=Planner(),
    )

    async def access(request: Request):
        request.state.adaptive_context_id = "private"

    goal = {
        "original_query": "filter sites",
        "requirements": [
            {
                "requirement_id": "filtered_sites",
                "text": "filtered vector",
                "constraints": {
                    "output_source": "filtered",
                    "output_kind": "vector",
                    "where": {"field": "value", "op": "gt", "value": 10},
                },
            }
        ],
    }
    vector = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [0, 0]},
                "properties": {"value": 20},
            }
        ],
    }
    app = create_app(service=object(), adaptive_service=service, adaptive_access_dependency=access)
    with TestClient(app) as client:
        response = client.post(
            "/analysis-runs",
            json={"query": "filter sites", "inputs": {"sites": vector}, "goal": goal},
        )
        assert response.status_code == 202
        run_id = response.json()["run_id"]
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            result = client.get(f"/analysis-runs/{run_id}/result")
            if result.status_code == 200:
                break
            time.sleep(0.01)
        assert result.status_code == 200
        assert result.json()["success"] is True, result.json()
        assert result.json()["coverage"] == {"filtered_sites": "satisfied"}
        assert len(result.json()["outputs"]["filtered"]["features"]) == 1
        assert client.get(f"/analysis-runs/{run_id}/events").json()
        artifact_id = result.json()["artifacts"][0]["id"]
        download = client.get(f"/analysis-runs/{run_id}/artifacts/{artifact_id}")
        assert download.status_code == 200
        assert download.json()["features"][0]["properties"]["value"] == 20
        assert download.headers["content-type"].startswith("application/geo+json")
        assert "attachment" in download.headers["content-disposition"]
        assert client.get(f"/analysis-runs/{run_id}/artifacts/unknown").status_code == 404


def test_active_adaptive_run_blocks_runtime_configuration_mutation():
    class Store:
        def list_runs(self):
            return [{"state": "running"}]

    class Active(FakeAdaptive):
        store = Store()

    async def access(request: Request):
        request.state.adaptive_context_id = "private"

    app = create_app(service=object(), adaptive_service=Active(), adaptive_access_dependency=access)
    response = TestClient(app).patch("/plugins/buffer_analysis", json={"enabled": False})
    assert response.status_code == 409
    assert "active" in response.json()["detail"].lower()
