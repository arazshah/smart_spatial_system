from __future__ import annotations

import inspect
import re

from fastapi import HTTPException, Request
from fastapi.testclient import TestClient

from api.main import APIConfig, create_app


class NoSideEffects:
    def __getattr__(self, name):
        raise AssertionError(f"Unexpected service side effect: {name}")


def test_host_auth_and_policy_protect_every_nonpublic_route():
    assert "auth_dependency" in inspect.signature(create_app).parameters
    events = []

    async def auth(request: Request):
        events.append("auth")
        if request.cookies.get("session") != "verified":
            raise HTTPException(401, "Host session required.")
        request.state.identity = "server-verified"

    def policy(request: Request):
        events.append("policy")
        assert request.state.identity == "server-verified"
        raise HTTPException(403, "Denied by host policy.")

    app = create_app(
        service=NoSideEffects(),
        api_config=APIConfig(api_key="server-only"),
        auth_dependency=auth,
        policy_dependency=policy,
    )
    client = TestClient(app)
    checked = 0
    for route, operations in app.openapi()["paths"].items():
        if route in {"/", "/health"}:
            continue
        path = re.sub(r"\{[^}]+\}", "sample", route)
        for method in operations:
            if method not in {"get", "post", "patch", "put", "delete"}:
                continue
            events.clear()
            assert client.request(method, path, json={}).status_code == 401, (method, path)
            assert events == []
            assert (
                client.request(
                    method,
                    path,
                    json={},
                    headers={"X-API-Key": "server-only", "Cookie": "session=verified"},
                ).status_code
                == 403
            ), (method, path)
            assert events == ["auth", "policy"]
            checked += 1
    assert checked >= 40
    assert client.get("/").status_code == 200


def test_browser_tenant_header_does_not_satisfy_host_identity():
    assert "auth_dependency" in inspect.signature(create_app).parameters

    def auth(request: Request):
        if not getattr(request.state, "trusted_identity", None):
            raise HTTPException(401, "Host session required.")

    client = TestClient(
        create_app(
            service=NoSideEffects(), api_config=APIConfig(api_key=None), auth_dependency=auth
        )
    )
    assert (
        client.get("/projects", headers={"tenant_id": "other", "X-Tenant-ID": "other"}).status_code
        == 401
    )


def test_runtime_policy_also_covers_system_status_query():
    def policy(request: Request):
        if getattr(request.state, "smart_spatial_operation", None) == "runtime.read":
            raise HTTPException(403, "Runtime access denied.")
        raise HTTPException(418, "Operation was not classified.")

    client = TestClient(
        create_app(
            service=NoSideEffects(), api_config=APIConfig(api_key=None), policy_dependency=policy
        )
    )
    assert client.get("/settings/runtime").status_code == 403
    assert client.post("/query", json={"query": "system status", "inputs": {}}).status_code == 403


def test_connector_preview_requires_connection_permission():
    def policy(request: Request):
        if request.state.smart_spatial_operation == "data-sources.connect":
            raise HTTPException(403, "Connection access denied.")
        raise HTTPException(418, "Wrong operation.")

    client = TestClient(
        create_app(
            service=NoSideEffects(), api_config=APIConfig(api_key=None), policy_dependency=policy
        )
    )
    assert (
        client.post("/connectors/preview", json={"capability": "fetch_postgis_layer"}).status_code
        == 403
    )


def test_inferred_llm_runtime_intent_cannot_bypass_host_runtime_policy(tmp_path, monkeypatch):
    from orchestrator.service import OrchestratorService, OrchestratorServiceConfig

    service = OrchestratorService(
        OrchestratorServiceConfig(
            plugin_modules=["plugins.buffer_analysis"],
            runtime_dir=tmp_path,
            weights_path=tmp_path / "w",
            query_spec_planning_enabled=False,
        )
    )
    monkeypatch.setattr(
        service, "_maybe_plan_llm_intent", lambda query: {"intent_name": "health_check"}
    )

    def policy(request: Request):
        if request.state.smart_spatial_operation == "runtime.read":
            raise HTTPException(403, "Runtime access denied.")

    client = TestClient(
        create_app(service=service, api_config=APIConfig(api_key=None), policy_dependency=policy)
    )
    response = client.post("/query", json={"query": "Are you operational?", "inputs": {}})
    assert response.status_code == 200
    assert response.json().get("result", {}).get("type") != "system_status"
    assert "runtime" not in response.json().get("result", {})


def test_host_policy_handles_asgi_root_path_and_mounts():
    from fastapi import FastAPI

    def policy(request: Request):
        if request.state.smart_spatial_operation == "runtime.read":
            raise HTTPException(403, "Runtime access denied.")
        raise HTTPException(418, "Wrong operation.")

    inner = create_app(
        service=NoSideEffects(), api_config=APIConfig(api_key=None), policy_dependency=policy
    )
    client = TestClient(inner, root_path="/host/api")
    assert client.get("/host/api/settings/runtime").status_code == 403
    outer = FastAPI()
    outer.mount("/core", inner)
    assert TestClient(outer).get("/core/settings/runtime").status_code == 403
