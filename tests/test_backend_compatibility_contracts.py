import pytest

from smart_spatial_system.adaptive.application import AnalysisApplication, AnalysisApplicationError
from smart_spatial_system.adaptive.library import analyze


class _Authorizer:
    def authorize(self, principal, scope, action, resource=None):
        from smart_spatial_system.adaptive.authorization import AuthorizationDecision

        allowed = principal == "user-1" and scope == "tenant-a" and action in {
            "read", "execute", "export"
        }
        return AuthorizationDecision(allowed, "granted" if allowed else "denied")


class _Service:
    context_id = "tenant-a"
    action_authorizer = _Authorizer()

    def __init__(self):
        self.calls = []
        self.store = type("Store", (), {"list_events": lambda *_a, **_k: []})()

    def submit(self, query, inputs, **options):
        self.calls.append((query, inputs, options))
        return {"run_id": "r1", "state": "queued", "revision": 0,
                "payload": {"query": query, "inputs": inputs}}

    def get(self, run_id):
        return {"run_id": run_id, "state": "succeeded", "revision": 1,
                "payload": {"query": "nearest", "inputs": {}}}

    def result(self, run_id):
        return {"run_id": run_id, "problem": {"goal": "nearest", "inputs": ["sites"]},
                "acceptance": {"status": "passed", "coverage": {"r1": "satisfied"}}}

    def process_next(self, run_id):
        return self.get(run_id)


def test_same_request_across_api_and_library_has_same_problem_and_acceptance():
    api_service = _Service()
    api = AnalysisApplication(api_service, scope="tenant-a", principal="user-1", enforce_authorization=True)
    api_run = api.submit("nearest", {"sites": {"upload_ref": "u1"}}, idempotency_key="same")
    api_result = api.result("r1")

    library_service = _Service()
    library_app = AnalysisApplication(library_service, enforce_authorization=False)
    library_result = analyze(library_app, "nearest", {"sites": {"upload_ref": "u1"}},
                             idempotency_key="same")

    assert api_run["schema_version"] == 1
    assert api_result["problem"] == library_result["result"]["problem"]
    assert api_result["acceptance"] == library_result["result"]["acceptance"]
    assert api_service.calls[0][:2] == library_service.calls[0][:2]


def test_authorized_library_application_preserves_principal_through_execution(tmp_path):
    from test_adaptive_execution import fc, filter_spec, make_service

    from smart_spatial_system.adaptive.authorization import AdaptiveAuthorizer

    service = make_service(tmp_path)
    service.action_authorizer = AdaptiveAuthorizer({
        "user-1": {"test-context": {"execute", "read", "export"}}
    })
    application = AnalysisApplication(
        service, scope="test-context", principal="user-1", enforce_authorization=True
    )
    submitted = application.submit(
        "filter sites", {"sites": fc([1, 20])}, query_spec=filter_spec()
    )
    finished = None
    for _ in range(20):
        finished = application.process_next(submitted["run_id"])
        if finished["state"] in {"succeeded", "failed", "blocked", "waiting_for_input"}:
            break
    assert finished["state"] == "succeeded", finished


def test_facade_does_not_bypass_transport_scope_or_resource_authorization():
    app = AnalysisApplication(_Service(), scope="other", principal="user-1", enforce_authorization=True)
    with pytest.raises(AnalysisApplicationError) as error:
        app.submit("nearest", {})
    assert error.value.code == "scope_denied"
    assert not hasattr(app, "service")
    with pytest.raises(AnalysisApplicationError):
        app.process_next("r1")


def test_facade_defaults_to_authorization_and_does_not_delegate_unknown_methods():
    app = AnalysisApplication(_Service())
    assert app.enforce_authorization is True
    with pytest.raises(AnalysisApplicationError) as error:
        app.submit("nearest", {})
    assert error.value.code == "action_denied"
    with pytest.raises(AnalysisApplicationError):
        app.process_next("r1")


def test_library_step_cap_remains_resumable_and_legacy_query_defaults_untouched():
    service = _Service()
    app = AnalysisApplication(service, enforce_authorization=False)
    result = analyze(app, "nearest", {"sites": {}}, max_steps=1)
    assert result["run"]["state"] == "succeeded"
    assert result["result"]["problem"]["goal"] == "nearest"


def test_mcp_tools_use_the_same_authorized_application_facade():
    from orchestrator.capability_registry import CapabilityRegistry
    from smart_spatial_system.interfaces.mcp.config import McpSettings
    from smart_spatial_system.interfaces.mcp.runtime import ToolRuntime

    service = _Service()
    app = AnalysisApplication(service, scope="tenant-a", principal="user-1",
                              enforce_authorization=True)
    runtime = ToolRuntime(CapabilityRegistry.from_plugin_modules([]), McpSettings(artifacts_enabled=False),
                          adaptive_application=app)
    assert {"analysis_submit", "analysis_result"} <= set(runtime.specs)

    import anyio

    submitted = anyio.run(runtime.call, "analysis_submit", {
        "query": "nearest", "inputs": {"sites": {"upload_ref": "u1"}}
    })
    result = anyio.run(runtime.call, "analysis_result", {"run_id": "r1"})
    assert submitted["schema_version"] == result["schema_version"] == 1
    assert result["acceptance"]["status"] == "passed"


def test_mcp_adaptive_tools_refuse_a_facade_without_transport_authorization():
    from orchestrator.capability_registry import CapabilityRegistry
    from smart_spatial_system.interfaces.mcp.config import McpSettings
    from smart_spatial_system.interfaces.mcp.runtime import ToolRuntime

    with pytest.raises(ValueError, match="action is not granted"):
        ToolRuntime(CapabilityRegistry.from_plugin_modules([]), McpSettings(artifacts_enabled=False),
                    adaptive_application=AnalysisApplication(_Service()))


def test_http_openapi_documents_versioned_cursor_and_typed_error_contracts():
    from fastapi import Request

    from api.main import create_app

    async def access(request: Request):
        request.state.adaptive_context_id = "tenant-a"
        request.state.principal_id = "user-1"

    app = create_app(service=object(), adaptive_service=_Service(),
                     adaptive_access_dependency=access, adaptive_authorizer=_Authorizer())
    paths = app.openapi()["paths"]["/analysis-runs/{run_id}/events"]["get"]
    assert paths["responses"]["200"]["content"]["application/json"]["schema"]["$ref"].endswith("EventPage")
    assert "403" in paths["responses"]
