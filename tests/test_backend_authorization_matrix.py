import pytest

from smart_spatial_system.adaptive.authorization import AdaptiveAuthorizer, project_provider_data


@pytest.mark.parametrize("action", ["read", "execute", "resume", "probe", "cancel", "export", "provider"])
def test_authorization_matrix_requires_explicit_action_grant(action):
    auth = AdaptiveAuthorizer({"user-1": {"scope-a": {action}}})
    assert auth.authorize("user-1", "scope-a", action).allowed
    assert not auth.authorize("user-2", "scope-a", action).allowed
    assert not auth.authorize("user-1", "scope-b", action).allowed


def test_revocation_and_provider_data_projection_fail_closed():
    auth = AdaptiveAuthorizer({"user-1": {"scope-a": {"read"}}})
    assert not auth.authorize("user-1", "scope-a", "execute").allowed
    packet = {"facts": [1], "raw_geometry": "secret", "unknowns": ["crs"]}
    policy = {"enabled": True, "field_allowlist": ["facts", "unknowns"],
              "regions": ["eu"], "destination_region": "eu"}
    assert project_provider_data(packet, policy) == {"facts": [1], "unknowns": ["crs"]}
    with pytest.raises(PermissionError):
        project_provider_data(packet, {**policy, "regions": ["eu"], "destination_region": "us"})
    with pytest.raises(PermissionError):
        project_provider_data(packet, {"enabled": True, "field_allowlist": ["facts"]})
    with pytest.raises(PermissionError):
        project_provider_data(packet, {**policy, "enabled": False})


def test_revoked_principal_is_stopped_before_next_run_step(tmp_path):
    from test_adaptive_execution import fc, filter_spec, make_service

    grants = {"user": {"test-context": {"execute"}}}
    authorizer = AdaptiveAuthorizer(grants)
    service = make_service(tmp_path)
    service.action_authorizer = authorizer
    run = service.submit(
        "filter sites", {"sites": fc([20])}, query_spec=filter_spec(), principal_id="user"
    )
    grants["user"]["test-context"].clear()
    blocked = service.process_next(run["run_id"])
    assert blocked["state"] == "blocked"
    assert blocked["reason"] == "authorization_revoked"
    assert blocked.get("invocations", 0) == 0


def test_revoked_source_is_stopped_before_next_run_step(tmp_path):
    from test_adaptive_execution import fc, filter_spec, make_service

    from smart_spatial_system.adaptive.context import DataContextService

    allowed_sources = {"upload-1"}
    grants = {"user": {"test-context": {"execute"}}}
    authorizer = AdaptiveAuthorizer(
        grants, resource_policy=lambda principal, scope, action, resource:
        resource in allowed_sources and action == "execute"
    )
    service = make_service(tmp_path)
    service.action_authorizer = authorizer
    service.data_context = DataContextService(resolver=lambda _name, _ref: fc([20]))
    run = service.submit(
        "filter sites", {"sites": {"upload_ref": "upload-1"}}, query_spec=filter_spec(),
        principal_id="user",
    )
    allowed_sources.clear()
    blocked = service.process_next(run["run_id"])
    assert blocked["state"] == "blocked"
    assert blocked["reason"] == "authorization_revoked"
    assert blocked.get("invocations", 0) == 0


def test_planning_provider_requires_live_provider_grant(tmp_path):
    from test_adaptive_execution import fc, make_service

    class PlanningProvider:
        calls = 0

        def propose(self, *_args):
            self.calls += 1
            return None

    provider = PlanningProvider()
    service = make_service(tmp_path)
    service.planning_provider = provider
    service.action_authorizer = AdaptiveAuthorizer({"user": {"test-context": {"execute"}}})
    run = service.submit(
        "summarize these sites", {"sites": fc([20])},
        goal={"original_query": "summarize these sites", "requirements": [
            {"requirement_id": "summary", "text": "summarize sites"}
        ]}, principal_id="user",
    )
    blocked = service.process_next(run["run_id"])
    assert blocked["state"] == "blocked"
    assert blocked["reason"] == "provider_authorization_revoked"
    assert provider.calls == 0
