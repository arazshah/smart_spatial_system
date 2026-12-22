from fastapi import HTTPException, Request
from fastapi.testclient import TestClient

from api.main import create_app
from smart_spatial_system.adaptive.authorization import AdaptiveAuthorizer


def _allow_all_authorizer():
    actions = {"read", "execute", "resume", "probe", "cancel", "export", "provider"}
    return AdaptiveAuthorizer({"test-user": {"private": actions}})


class FakeAdaptive:
    context_id = "private"

    def submit(self, **kwargs):
        return {"run_id": "r1", "state": "queued", "revision": 0,
                "payload": {"principal_id": kwargs.get("principal_id")}}

    def get(self, run_id):
        if run_id != "r1":
            raise KeyError(run_id)
        return {"run_id": run_id, "state": "queued", "revision": 0,
                "payload": {"principal_id": "user-1"}}

    def result(self, run_id):
        raise ValueError("Run is not terminal")

    def save_preferences(self, conversation_id, preferences, *, opt_out=False):
        self.saved = (conversation_id, preferences, opt_out)

    def get_preferences(self, conversation_id):
        return {"preferred_unit": "hectare"} if conversation_id == "c1" else {}

    def delete_preferences(self, conversation_id):
        return int(conversation_id == "c1")

    def pin_run(self, run_id, pinned=True):
        return {"run_id": run_id, "pinned": pinned}


def test_adaptive_routes_disabled_by_default():
    app = create_app(service=object())
    assert (
        TestClient(app).post("/analysis-runs", json={"query": "x", "inputs": {}}).status_code == 404
    )


def test_adaptive_requires_explicit_access_dependency():
    import pytest

    with pytest.raises(ValueError, match="access"):
        create_app(service=object(), adaptive_service=FakeAdaptive())


def test_adaptive_startup_rejects_missing_action_authorizer():
    import pytest

    async def access(request: Request):
        request.state.adaptive_context_id = "private"
        request.state.principal_id = "test-user"

    with pytest.raises(ValueError, match="authorizer"):
        create_app(service=object(), adaptive_service=FakeAdaptive(),
                   adaptive_access_dependency=access)


def test_adaptive_submit_uses_trusted_context_and_reports_pending():
    async def access(request: Request):
        request.state.adaptive_context_id = "private"
        request.state.principal_id = "test-user"

    app = create_app(
        service=object(), adaptive_service=FakeAdaptive(), adaptive_access_dependency=access,
        adaptive_authorizer=_allow_all_authorizer()
    )
    with TestClient(app) as client:
        response = client.post("/analysis-runs", json={"query": "rank sites", "inputs": {}})
        assert response.status_code == 202
        assert response.json()["state"] == "queued"
        assert "principal_id" not in response.json()["payload"]
        assert client.get("/analysis-runs/r1/result").status_code == 409
        assert client.put("/analysis-runs/r1/pin", json={"pinned": True}).json()["pinned"] is True
        assert client.get("/analysis-runs/unknown").status_code == 404


def test_adaptive_denies_scope_spoofing_and_unknown_fields():
    async def wrong_scope(request: Request):
        request.state.adaptive_context_id = "other"

    app = create_app(
        service=object(), adaptive_service=FakeAdaptive(), adaptive_access_dependency=wrong_scope,
        adaptive_authorizer=_allow_all_authorizer()
    )
    client = TestClient(app)
    assert (
        client.post(
            "/analysis-runs", json={"query": "x", "inputs": {}, "context_id": "private"}
        ).status_code
        == 403
    )
    denial = client.post(
        "/analysis-runs", json={"query": "x", "inputs": {}, "context_id": "private"}
    ).json()
    assert denial["detail"]["code"] == "scope_denied"
    assert denial["detail"]["message"]


def test_adaptive_authorization_denies_before_submission():
    async def deny(request: Request):
        raise HTTPException(403)

    app = create_app(
        service=object(), adaptive_service=FakeAdaptive(), adaptive_access_dependency=deny,
        adaptive_authorizer=_allow_all_authorizer()
    )
    assert (
        TestClient(app).post("/analysis-runs", json={"query": "x", "inputs": {}}).status_code == 403
    )


def test_full_shared_queue_returns_retry_after():
    from smart_spatial_system.adaptive.scheduler import ResourceBusyError

    class Busy(FakeAdaptive):
        def submit(self, **kwargs):
            raise ResourceBusyError("resource_busy")

    async def access(request: Request):
        request.state.adaptive_context_id = "private"
        request.state.principal_id = "test-user"

    client = TestClient(create_app(
        service=object(), adaptive_service=Busy(), adaptive_access_dependency=access,
        adaptive_authorizer=_allow_all_authorizer(), run_adaptive_dispatcher=False,
    ))
    response = client.post("/analysis-runs", json={"query": "x", "inputs": {}})
    assert response.status_code == 429
    assert response.headers["retry-after"] == "5"


def test_host_authorizer_checks_server_principal_and_operation_action():
    from smart_spatial_system.adaptive.authorization import AdaptiveAuthorizer

    async def access(request: Request):
        request.state.adaptive_context_id = "private"
        request.state.principal_id = "user-1"

    authorizer = AdaptiveAuthorizer({"user-1": {"private": {"read"}}})
    app = create_app(service=object(), adaptive_service=FakeAdaptive(),
                     adaptive_access_dependency=access, adaptive_authorizer=authorizer)
    client = TestClient(app)
    assert client.get("/analysis-runs/r1").status_code == 200
    assert client.post("/analysis-runs", json={"query": "x", "inputs": {}}).status_code == 403


def test_resource_revocation_blocks_result_export_route():
    async def access(request: Request):
        request.state.adaptive_context_id = "private"
        request.state.principal_id = "test-user"

    class ResourceRun(FakeAdaptive):
        def get(self, run_id):
            run = super().get(run_id)
            run["payload"]["authorized_resources"] = ["upload-1"]
            return run

    authorizer = AdaptiveAuthorizer(
        {"test-user": {"private": {"read", "export"}}},
        resource_policy=lambda *_args: False,
    )
    app = create_app(service=object(), adaptive_service=ResourceRun(),
                     adaptive_access_dependency=access, adaptive_authorizer=authorizer)
    client = TestClient(app)
    response = client.get("/analysis-runs/r1/result")
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "resource_denied"
    assert client.get("/analysis-runs/r1/artifacts/a1").status_code == 403


def test_detail_hides_authorized_source_references():
    async def access(request: Request):
        request.state.adaptive_context_id = "private"
        request.state.principal_id = "test-user"

    class ResourceRun(FakeAdaptive):
        def get(self, run_id):
            run = super().get(run_id)
            run["payload"]["authorized_resources"] = ["upload-1"]
            return run

    authorizer = AdaptiveAuthorizer(
        {"test-user": {"private": {"read"}}}, resource_policy=lambda *_args: True
    )
    app = create_app(service=object(), adaptive_service=ResourceRun(),
                     adaptive_access_dependency=access, adaptive_authorizer=authorizer)
    payload = TestClient(app).get("/analysis-runs/r1").json()["payload"]
    assert "authorized_resources" not in payload
    assert "principal_id" not in payload


def test_legacy_query_uses_shared_adaptive_admission(tmp_path):
    from smart_spatial_system.adaptive.scheduler import Scheduler

    class LegacyService:
        calls = 0

        def handle_query(self, **_kwargs):
            self.calls += 1
            return {"success": True}

    async def access(request: Request):
        request.state.adaptive_context_id = "private"
        request.state.principal_id = "test-user"

    legacy = LegacyService()
    adaptive = FakeAdaptive()
    scheduler = Scheduler(tmp_path / "legacy-shared.sqlite", per_context_cap=1)
    scheduler.enqueue("private", "adaptive-pending")
    app = create_app(
        service=legacy, adaptive_service=adaptive, adaptive_scheduler=scheduler,
        adaptive_access_dependency=access, adaptive_authorizer=_allow_all_authorizer(),
        run_adaptive_dispatcher=False,
    )
    response = TestClient(app).post(
        "/query", json={"query": "filter sites", "inputs": {"sites": []}}
    )
    assert response.status_code == 429
    assert response.headers["retry-after"] == "5"
    assert legacy.calls == 0


def test_dispatcher_services_all_receive_required_action_authorizer():
    primary = FakeAdaptive()

    class Secondary(FakeAdaptive):
        context_id = "secondary"

    secondary = Secondary()

    async def access(request: Request):
        request.state.adaptive_context_id = "private"
        request.state.principal_id = "test-user"

    app = create_app(
        service=object(), adaptive_service=primary, adaptive_services={
            "private": primary, "secondary": secondary,
        }, adaptive_access_dependency=access,
        adaptive_authorizer=_allow_all_authorizer(), run_adaptive_dispatcher=False,
    )
    assert primary.require_action_authorizer is True
    assert secondary.require_action_authorizer is True
    assert secondary.action_authorizer is app.state.adaptive_authorizer


def test_scoped_conversation_preferences_api():
    async def access(request: Request):
        request.state.adaptive_context_id = "private"
        request.state.principal_id = "test-user"

    service = FakeAdaptive()
    client = TestClient(create_app(service=object(), adaptive_service=service,
        adaptive_access_dependency=access, adaptive_authorizer=_allow_all_authorizer()))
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
        request.state.principal_id = "test-user"

    async def policy(request: Request):
        hints.append(request.state.smart_spatial_operation)

    client = TestClient(
        create_app(
            service=object(),
            adaptive_service=FakeAdaptive(),
            adaptive_access_dependency=access,
            adaptive_authorizer=_allow_all_authorizer(),
            policy_dependency=policy,
        )
    )
    client.post("/analysis-runs", json={"query": "x", "inputs": {}})
    client.get("/analysis-runs/r1")
    client.get("/analysis-runs/r1/result")
    assert hints == ["analysis-runs.execute", "analysis-runs.read", "analysis-runs.export"]


def test_adaptive_rejects_whitespace_and_deep_inputs():
    async def access(request: Request):
        request.state.adaptive_context_id = "private"
        request.state.principal_id = "test-user"

    client = TestClient(
        create_app(
            service=object(), adaptive_service=FakeAdaptive(), adaptive_access_dependency=access,
            adaptive_authorizer=_allow_all_authorizer()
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
        request.state.principal_id = "test-user"

    client = TestClient(
        create_app(service=object(), adaptive_service=Broken(), adaptive_access_dependency=access,
                   adaptive_authorizer=_allow_all_authorizer())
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
            return {"state": "running"}

    async def access(request: Request):
        request.state.adaptive_context_id = "private"
        request.state.principal_id = "test-user"

    app = create_app(
        service=object(), adaptive_service=Scheduled(), adaptive_access_dependency=access,
        adaptive_authorizer=_allow_all_authorizer()
    )
    with TestClient(app):
        assert processed.wait(1)
    assert app.state.adaptive_dispatcher.stop()


def test_real_adaptive_http_run_executes_registered_plugin(tmp_path):
    import time

    from orchestrator.capability_registry import CapabilityRegistry
    from smart_spatial_system.adaptive.contracts import RunPolicy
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
        policy=RunPolicy(provider_data_policy={
            "enabled": True,
            "field_allowlist": ["available_inputs", "input_layers", "input_extent",
                                "allowed_capabilities", "plan_revision", "goal_revision",
                                "current_plan", "preferences", "observation_id", "reason_codes",
                                "metrics", "affected_requirements", "step_id"],
            "regions": ["test"], "destination_region": "test",
        }),
        planning_provider=Planner(),
    )

    async def access(request: Request):
        request.state.adaptive_context_id = "private"
        request.state.principal_id = "test-user"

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
    app = create_app(service=object(), adaptive_service=service, adaptive_access_dependency=access,
                     adaptive_authorizer=_allow_all_authorizer())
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
        request.state.principal_id = "test-user"

    app = create_app(service=object(), adaptive_service=Active(), adaptive_access_dependency=access,
                     adaptive_authorizer=_allow_all_authorizer())
    response = TestClient(app).patch("/plugins/buffer_analysis", json={"enabled": False})
    assert response.status_code == 409
    assert "active" in response.json()["detail"].lower()
