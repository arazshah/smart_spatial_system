import json
from pathlib import Path

import pytest

from scripts.run_m0_baseline import (
    adaptive_runner,
    input_layers,
    legacy_runner,
    llm_runner,
    rule_runner,
)


def test_reference_input_layers_preserve_expected_feature_identity():
    manifest = json.loads((Path(__file__).parent / "fixtures/backend_intelligence/manifest.json").read_text())
    case = next(s for s in manifest["scenarios"] if s["operation"] == "filter" and s["kind"] == "ordinary")
    layers = input_layers(case)
    assert set(layers) == {"parcels"}
    assert {f["id"] for f in layers["parcels"]["features"]} == {"feature-a", "feature-b"}
    assert layers["parcels"]["features"][1]["properties"]["area_m2"] > 100


def test_edge_quality_issue_changes_materialized_input():
    manifest = json.loads((Path(__file__).parent / "fixtures/backend_intelligence/manifest.json").read_text())
    edge = [s for s in manifest["scenarios"] if s["operation"] == "filter" and s["kind"] == "edge"]
    by_issue = {s["input"]["quality_issue"]: input_layers(s)["parcels"] for s in edge}
    assert "metadata" not in by_issue["invalid_crs"]
    assert by_issue["invalid_geometry"]["features"][0]["geometry"] is None
    assert by_issue["missing_value"]["features"][0]["properties"]["area_m2"] is None
    assert by_issue["outside_coverage"]["features"] == []
    duplicate_ids = [f["id"] for f in by_issue["duplicate_id"]["features"]]
    assert len(duplicate_ids) != len(set(duplicate_ids))


def test_ranking_inputs_expose_factors_not_precomputed_answer():
    manifest = json.loads((Path(__file__).parent / "fixtures/backend_intelligence/manifest.json").read_text())
    case = next(s for s in manifest["scenarios"] if s["operation"] == "ranking" and s["kind"] == "ordinary")
    rows = input_layers(case)["parcels"]["features"]
    assert rows[0]["properties"] == {"value": 0.2, "risk": 0.1}
    assert rows[1]["properties"] == {"value": 0.8, "risk": 0.3}


def test_rule_baseline_records_clarification_without_fabricated_requirement_coverage():
    manifest = json.loads((Path(__file__).parent / "fixtures/backend_intelligence/manifest.json").read_text())
    case = next(s for s in manifest["scenarios"] if s["operation"] == "filter" and s["kind"] == "ordinary")
    result = rule_runner(case)
    assert result["action"] in {"ask_user", "plan_only"}
    assert result["requirement_ids"] == []
    assert result["latency_ms"] >= 0


def test_existing_adaptive_and_legacy_paths_do_not_invent_requirement_coverage(monkeypatch):
    for name in ("OPENAI_API_KEY", "AVALAI_API_KEY", "LLM_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    manifest = json.loads((Path(__file__).parent / "fixtures/backend_intelligence/manifest.json").read_text())
    case = next(s for s in manifest["scenarios"] if s["operation"] == "filter" and s["kind"] == "ordinary")
    for runner in (adaptive_runner, legacy_runner):
        result = runner(case)
        assert result["action"] in {"answer", "ask_user", "unsupported", "error"}
        assert result["requirement_ids"] == []
        assert result["latency_ms"] >= 0


def test_llm_intent_probe_never_claims_verified_answer(monkeypatch):
    from orchestrator import llm_intent_planner

    monkeypatch.setattr(llm_intent_planner, "plan_intent_with_llm", lambda **kwargs: {
        "ok": True, "intent": {"intent_name": "vector_filter"}, "model": "test-model"
    })
    manifest = json.loads((Path(__file__).parent / "fixtures/backend_intelligence/manifest.json").read_text())
    result = llm_runner(manifest["scenarios"][0])
    assert result["action"] == "plan_only"
    assert result["requirement_ids"] == []
    assert result["cost_usd"] is None


def test_legacy_baseline_rejects_loaded_paid_provider_credentials(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "secret-test-value")
    manifest = json.loads((Path(__file__).parent / "fixtures/backend_intelligence/manifest.json").read_text())
    with pytest.raises(RuntimeError, match="offline"):
        legacy_runner(manifest["scenarios"][0])
