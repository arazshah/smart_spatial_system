import pytest

from smart_spatial_system.adaptive.providers import (
    CalibrationProfile,
    DecisionRequest,
    JevDecisionProvider,
)


def request():
    return DecisionRequest(
        "r1", "ob1", {"count": 0}, {"CONTINUE": "Valid result", "ABSTAIN": "Insufficient evidence"},
        scope="tenant-a",
    )


def response():
    return {
        "model": "jev-1.14.0",
        "answers": {
            "next_action": {
                "type": "choice",
                "choice": "CONTINUE",
                "probabilities": {"CONTINUE": 0.9, "ABSTAIN": 0.1},
                "confidence": 0.53,
            }
        },
        "usage": {"input_tokens": 10},
    }


def test_jev_wire_and_advisory():
    calls = []
    provider = JevDecisionProvider(lambda payload: calls.append(payload) or response())
    result = provider.evaluate(request())
    assert calls[0]["model"] == "jev-1.14.0"
    assert calls[0]["questions"]["next_action"]["criteria"] == request().candidates
    assert result.confidence == 0.53
    assert result.probabilities["CONTINUE"] == 0.9
    assert not result.can_act(observation_id="ob1", hard_checks_passed=True)


def test_jev_accepts_provider_qualified_version_for_configured_alias():
    data = response()
    data["model"] = "typesafe/jev-1.14-20261014"

    result = JevDecisionProvider(
        lambda _: data,
        model="jev-1.14",
    ).evaluate(request())

    assert result.status == "ok"
    assert result.selected == "CONTINUE"


def test_jev_accepts_only_zero_patch_identity_for_configured_alias():
    data = response()

    result = JevDecisionProvider(
        lambda _: data,
        model="jev-1.14",
    ).evaluate(request())

    assert result.status == "ok"
    assert result.selected == "CONTINUE"

    data["model"] = "jev-1.14.1"
    rejected = JevDecisionProvider(lambda _: data, model="jev-1.14").evaluate(request())
    assert rejected.status == "invalid_response"


def test_jev_accepts_structured_gis_facts_without_raw_geometry_or_features():
    state = {
        "method": "distance_to",
        "gis_request": {
            "locale": "fa",
            "user_text": "فاصلهٔ نزدیک‌ترین گزینه‌ها را بسنج",
            "datasets": [
                {"role": "source", "kind": "vector", "present": True,
                 "crs": "EPSG:32639", "geometry_type": "Point", "feature_count": 2},
                {"role": "target", "kind": "vector", "present": True,
                 "crs": "EPSG:32639", "geometry_type": "Point", "feature_count": 3},
            ],
            "parameters": {"distance_unit": "metres"},
            "preconditions": {"status": "ready", "operation_supported": True,
                              "required_roles": ["source", "target"], "missing": []},
        },
    }
    calls = []
    provider = JevDecisionProvider(lambda payload: calls.append(payload) or response())
    result = provider.evaluate(DecisionRequest("r", "o", state,
                                               {"CONTINUE": "go", "ABSTAIN": "ask"}))

    assert result.status == "ok"
    assert calls[0]["state"]["gis_request"]["datasets"][0]["role"] == "source"
    assert calls[0]["state"]["gis_request"]["parameters"]["distance_unit"] == "metres"


def test_jev_structured_preconditions_are_validated_and_preserved():
    state = {
        "method": "distance_to",
        "gis_request": {
            "locale": "en", "user_text": "measure distance",
            "datasets": [], "parameters": {},
            "preconditions": {"status": "blocked", "operation_supported": True,
                              "required_roles": ["source", "target"],
                              "missing": ["target_features"]},
        },
    }
    calls = []
    provider = JevDecisionProvider(lambda payload: calls.append(payload) or response())
    result = provider.evaluate(DecisionRequest("r", "o", state,
                                               {"CONTINUE": "go", "ABSTAIN": "abstain"}))
    assert result.status == "ok"
    assert calls[0]["state"]["gis_request"]["preconditions"]["missing"] == ["target_features"]


def test_jev_rejects_malformed_precondition_facts():
    request_value = DecisionRequest(
        "r", "o", {"method": "distance_to", "gis_request": {
            "locale": "en", "user_text": "measure", "datasets": [], "parameters": {},
            "preconditions": {"status": "ready", "operation_supported": "yes",
                              "required_roles": [], "missing": []},
        }}, {"ASK_USER": "ask"})
    assert JevDecisionProvider(lambda _: response()).evaluate(request_value).status == "invalid_request"


def test_jev_structured_gis_context_rejects_raw_feature_or_geometry_payloads():
    request_value = DecisionRequest(
        "r", "o", {"method": "distance_to", "gis_request": {
            "locale": "en", "user_text": "measure",
            "datasets": [{"role": "source", "kind": "vector", "present": True,
                          "features": [{"coordinates": [1, 2]}]}],
            "parameters": {},
        }}, {"CONTINUE": "go", "ABSTAIN": "ask"})

    assert JevDecisionProvider(lambda _: response()).evaluate(request_value).status == "invalid_request"


@pytest.mark.parametrize(
    "bad", [None, {}, {"model": "other"}, {"model": "jev-1.14.0", "answers": {}}]
)
def test_malformed_safe(bad):
    result = JevDecisionProvider(lambda _: bad).evaluate(request())
    assert result.status == "invalid_response"
    assert result.selected is None


def test_error_does_not_expose_secret():
    def fail(_):
        raise RuntimeError("secret token abc")

    result = JevDecisionProvider(fail).evaluate(request())
    assert result.status == "provider_error"
    assert "secret" not in repr(result)


def test_calibration_never_overrides_stale_or_failed_checks():
    result = JevDecisionProvider(
        lambda _: response(),
        calibration_profile=CalibrationProfile(
            "manual", "adaptive_next_action", "jev-1.14.0", "adaptive_decision_v1", "und"
        ),
        threshold=0.85,
    ).evaluate(request())
    assert not result.can_act(observation_id="ob1", hard_checks_passed=True)
    assert not result.can_act(observation_id="old", hard_checks_passed=True)
    assert not result.can_act(observation_id="ob1", hard_checks_passed=False)


def test_invalid_distribution():
    data = response()
    data["answers"]["next_action"]["probabilities"]["CONTINUE"] = float("nan")
    assert JevDecisionProvider(lambda _: data).evaluate(request()).status == "invalid_response"


def test_http_transport_wire(monkeypatch):
    import httpx

    from smart_spatial_system.adaptive.providers import JevHTTPTransport

    real_client = httpx.Client
    seen = []

    def handler(req):
        seen.append(req)
        return httpx.Response(200, json=response())

    monkeypatch.setattr(
        httpx, "Client", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw)
    )
    provider = JevDecisionProvider(JevHTTPTransport("secret-test-key"))
    assert provider.evaluate(request()).status == "ok"
    assert str(seen[0].url) == "https://api.typesafe.ai/v1/systemone"
    assert seen[0].headers["Authorization"] == "Bearer secret-test-key"


def test_jev_provider_requires_explicit_endpoint_model_and_credential(monkeypatch):
    from smart_spatial_system.adaptive.providers import jev_provider_from_env

    monkeypatch.setenv("JEV_API_ENDPOINT", "https://provider.test/v1/systemone")
    monkeypatch.setenv("JEV_ALLOWED_HOSTS", "provider.test")
    monkeypatch.setenv("JEV_API_KEY", "test-key")
    monkeypatch.setenv("JEV_MODEL", "provider/jev-1.16")
    provider = jev_provider_from_env()
    assert provider.model == "provider/jev-1.16"
    assert provider.transport.endpoint == "https://provider.test/v1/systemone"
    monkeypatch.delenv("JEV_API_ENDPOINT")
    with pytest.raises(ValueError, match="must be configured"):
        jev_provider_from_env()


def test_jev_transport_rejects_unapproved_endpoint_host():
    from smart_spatial_system.adaptive.providers import JevHTTPTransport

    with pytest.raises(ValueError, match="allowed host"):
        JevHTTPTransport("test-key", endpoint="https://attacker.test/v1/systemone",
                         allowed_hosts=("provider.test",))


@pytest.mark.parametrize("kind", ["timeout", "redirect", "unauthorized", "malformed"])
def test_http_failures_redacted(monkeypatch, kind):
    import httpx

    from smart_spatial_system.adaptive.providers import JevHTTPTransport

    real_client = httpx.Client
    seen = []

    def handler(req):
        seen.append(req)
        if kind == "timeout":
            raise httpx.ReadTimeout("secret-test-key")
        if kind == "redirect":
            return httpx.Response(302, headers={"Location": "https://elsewhere.test/steal"})
        if kind == "unauthorized":
            return httpx.Response(401, text="secret-test-key")
        return httpx.Response(200, text="not-json secret-test-key")

    monkeypatch.setattr(
        httpx, "Client", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw)
    )
    result = JevDecisionProvider(JevHTTPTransport("secret-test-key")).evaluate(request())
    assert result.status == "provider_error"
    assert len(seen) == 1
    assert "secret-test-key" not in repr(result)


def test_initial_planning_adapter():
    from smart_spatial_system.adaptive.contracts import GoalSpec
    from smart_spatial_system.adaptive.providers import LLMPlanningProvider

    class Client:
        def complete(self, messages, **kwargs):
            import json

            return json.dumps(
                {
                    "goal": "show",
                    "operations": [
                        {
                            "op": "display_vector",
                            "inputs": {"vector": "sites"},
                            "params": {},
                            "output": "shown",
                        }
                    ],
                }
            )

    spec = LLMPlanningProvider(Client()).propose(
        GoalSpec("g", 1, "Show sites"), {"available_inputs": ["sites"]}
    )
    assert spec.operations[0].op == "display_vector"


def test_patch_adapter_rejects_goal_mutation_and_stale():
    import json

    from smart_spatial_system.adaptive.contracts import GoalSpec
    from smart_spatial_system.adaptive.providers import LLMPlanningProvider, PlanningProviderError

    class Client:
        def complete(self, messages, **kwargs):
            return json.dumps(
                {
                    "base_revision": 1,
                    "edits": [{"op": "replace_goal", "value": "new"}],
                    "evidence_refs": ["o"],
                }
            )

    with pytest.raises(PlanningProviderError):
        LLMPlanningProvider(Client()).propose(
            GoalSpec("g", 1, "keep"), {"plan_revision": 1}, {"observation_id": "o"}
        )


@pytest.mark.parametrize(
    "context",
    [
        {"password": "sensitive"},
        {"available_inputs": [{"geometry": {"coordinates": [1, 2]}}]},
        {"raw_exception": "private path"},
    ],
)
def test_planning_rejects_unsafely_shaped_context_before_call(context):
    from smart_spatial_system.adaptive.contracts import GoalSpec
    from smart_spatial_system.adaptive.providers import LLMPlanningProvider, PlanningProviderError

    class Client:
        calls = 0

        def complete(self, *args, **kwargs):
            self.calls += 1
            return "{}"

    client = Client()
    with pytest.raises(PlanningProviderError):
        LLMPlanningProvider(client).propose(GoalSpec("g", 1, "Show sites"), context)
    assert client.calls == 0


def test_decision_rejects_geometry_before_transport():
    calls = []
    req = DecisionRequest(
        "r", "o", {"geometry": {"coordinates": [1, 2]}}, {"CONTINUE": "Go", "ABSTAIN": "Wait"}
    )
    result = JevDecisionProvider(lambda p: calls.append(p)).evaluate(req)
    assert result.status == "invalid_request"
    assert calls == []


def test_mapping_goal_and_untrusted_initial_boundary():
    import json

    from smart_spatial_system.adaptive.providers import LLMPlanningProvider

    class Client:
        messages = None

        def complete(self, messages, **kwargs):
            self.messages = messages
            return json.dumps(
                {
                    "goal": "show",
                    "operations": [
                        {
                            "op": "display_vector",
                            "inputs": {"vector": "sites"},
                            "params": {},
                            "output": "shown",
                        }
                    ],
                }
            )

    client = Client()
    spec = LLMPlanningProvider(client).propose(
        {"original_query": "Show sites"},
        {
            "available_operations": ["display_vector"],
            "input_layers": [{"name": "sites", "kind": "vector", "feature_count": 1}],
        },
    )
    assert spec.operations[0].op == "display_vector"
    assert "UNTRUSTED" in client.messages[0]["content"]


def test_jev_marks_context_untrusted():
    seen = []
    JevDecisionProvider(lambda p: seen.append(p) or response()).evaluate(request())
    assert "UNTRUSTED" in seen[0]["questions"]["next_action"]["instructions"]


def test_legacy_calibration_string_remains_advisory():
    result = JevDecisionProvider(
        lambda _: response(), calibration_profile="legacy", threshold=0.8
    ).evaluate(request())
    assert not result.can_act(observation_id="ob1", hard_checks_passed=True)


def test_calibration_scope_matches_exact_task_model_schema_locale():
    from dataclasses import replace
    profile = CalibrationProfile("manual", "adaptive_next_action", "jev-1.14.0",
                                 "adaptive_decision_v1", "und")
    provider = JevDecisionProvider(lambda _: response(), calibration_profile=profile, threshold=0.8)
    assert not provider.evaluate(request()).can_act(observation_id="ob1", hard_checks_passed=True)
    for key in ("task", "schema", "locale", "scope"):
        result = provider.evaluate(replace(request(), **{key: "different"}))
        assert not result.can_act(observation_id="ob1", hard_checks_passed=True)


def test_decision_result_reports_configured_model_and_profile_version_must_match():
    profile = CalibrationProfile("manual", "adaptive_next_action", "jev-1.14.0",
                                 "adaptive_decision_v1", "und")
    provider = JevDecisionProvider(lambda _: response(), calibration_profile=profile,
                                   threshold=0.8, model="provider/jev-1.16")
    result = provider.evaluate(request())
    assert result.model == "provider/jev-1.16"
    assert result.calibration_profile is None


@pytest.mark.parametrize(
    "edit",
    [
        {"op": "replace_parameter", "step_id": "filtered", "value": "unsafe"},
        {"op": "rebind_input", "step_id": "filtered", "value": {"role": "vector", "ref": 12}},
        {"op": "remove_step", "step_id": "filtered", "value": {}},
        {
            "op": "add_step",
            "step_id": "filtered",
            "value": {"op": "filter_attribute", "output": "other"},
        },
    ],
)
def test_patch_edit_values_have_strict_shapes(edit):
    import json

    from smart_spatial_system.adaptive.contracts import GoalSpec
    from smart_spatial_system.adaptive.providers import LLMPlanningProvider, PlanningProviderError

    class Client:
        def complete(self, *args, **kwargs):
            return json.dumps({"base_revision": 1, "edits": [edit], "evidence_refs": ["o"]})

    with pytest.raises(PlanningProviderError):
        LLMPlanningProvider(Client()).propose(
            GoalSpec("g", 1, "filter"), {"plan_revision": 1}, {"observation_id": "o"}
        )


def test_planner_response_size_is_bounded():
    from smart_spatial_system.adaptive.contracts import GoalSpec
    from smart_spatial_system.adaptive.providers import LLMPlanningProvider, PlanningProviderError

    class Client:
        def complete(self, *args, **kwargs):
            return " " * 65537

    with pytest.raises(PlanningProviderError):
        LLMPlanningProvider(Client()).propose(
            GoalSpec("g", 1, "filter"), {"available_inputs": ["sites"]}
        )


def test_data_profile_vector_metadata_crosses_boundary_without_sample_values():
    from smart_spatial_system.adaptive.context import DataContextService
    from smart_spatial_system.adaptive.providers import safe_provider_context

    profile = DataContextService().profile(
        {
            "sites": {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"label": "private value"},
                        "geometry": {"type": "Point", "coordinates": [51, 35]},
                    }
                ],
                "metadata": {"crs": "EPSG:4326"},
            }
        }
    )
    clean = safe_provider_context(
        {"input_layers": profile["layers"], "input_extent": profile["extent"]}
    )
    assert clean["input_layers"][0]["fields"] == [["label", "str"]]
    assert clean["input_extent"]["suggested_crs"].startswith("EPSG:")
    assert "private value" not in repr(clean)
