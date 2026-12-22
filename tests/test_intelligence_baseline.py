import json
from pathlib import Path

import pytest

from scripts.evaluate_backend_intelligence import (
    evaluate_paths,
    evaluate_suite,
    make_run_manifest,
    validate_manifest,
)

MANIFEST = Path(__file__).parent / "fixtures/backend_intelligence/manifest.json"


def test_reference_split_has_no_source_family_leakage():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    validate_manifest(manifest)
    scenarios = manifest["scenarios"]
    assert len(scenarios) == 120
    assert {s: sum(x["split"] == s for x in scenarios) for s in ("development", "tuning", "holdout")} == {"development": 60, "tuning": 20, "holdout": 40}
    for operation in ("filter", "nearest", "distance", "ranking"):
        assert sum(x["operation"] == operation for x in scenarios) == 30
        for kind in ("ordinary", "ambiguous", "edge"):
            assert sum(x["operation"] == operation and x["kind"] == kind for x in scenarios) == 10
    families = {}
    for scenario in scenarios:
        families.setdefault(scenario["source_family"], set()).add(scenario["split"])
    assert all(len(splits) == 1 for splits in families.values())
    assert all(s["source_template_id"] == s["source_family"] for s in scenarios)
    assert all(s["split"] not in s["source_template_id"] for s in scenarios)
    assert all(sum(x["source_template_id"] == s["source_template_id"] for x in scenarios) <= 3 for s in scenarios)
    for operation in ("filter", "nearest", "distance", "ranking"):
        edge = [s for s in scenarios if s["operation"] == operation and s["kind"] == "edge"]
        assert {s["input"]["quality_issue"] for s in edge} == {
            "invalid_crs", "invalid_geometry", "missing_value", "outside_coverage", "duplicate_id"
        }
    for scenario in scenarios:
        if scenario["kind"] != "ordinary":
            continue
        if scenario["operation"] in {"nearest", "distance"}:
            assert scenario["input"]["measurement_method"] == "straight_line"
        if scenario["operation"] == "ranking":
            assert scenario["input"]["weights"] == {"value": 0.6, "risk": 0.4}
            assert scenario["input"]["directions"] == {"value": "higher", "risk": "lower"}


def test_split_leakage_is_rejected():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest["scenarios"][0]["source_family"] = manifest["scenarios"][-1]["source_family"]
    manifest["scenarios"][0]["source_template_id"] = manifest["scenarios"][-1]["source_template_id"]
    with pytest.raises(ValueError, match="source family"):
        validate_manifest(manifest)


def test_holdout_template_leakage_is_rejected_even_when_split_sizes_match():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    dev = next(s for s in manifest["scenarios"] if s["split"] == "development")
    holdout = next(s for s in manifest["scenarios"] if s["split"] == "holdout")
    dev["split"], holdout["split"] = holdout["split"], dev["split"]
    with pytest.raises(ValueError, match="source family"):
        validate_manifest(manifest)


def test_source_template_identity_cannot_disagree_with_family():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest["scenarios"][0]["source_template_id"] = "other-template"
    with pytest.raises(ValueError, match="template"):
        validate_manifest(manifest)


def test_false_acceptance_and_unsupported_are_distinct():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    case = next(x for x in manifest["scenarios"] if x["expected"]["action"] == "unsupported")
    report = evaluate_suite({**manifest, "scenarios": [case]}, lambda _: {"action": "unsupported", "requirement_ids": case["expected"]["requirement_ids"]}, validate=False)
    assert report["correct_actions"] == 1
    bad = evaluate_suite({**manifest, "scenarios": [case]}, lambda _: {"action": "answer", "requirement_ids": case["expected"]["requirement_ids"]}, validate=False)
    assert bad["false_acceptances"] == 1


def test_answer_missing_requirement_is_false_acceptance():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    case = next(x for x in manifest["scenarios"] if x["expected"]["action"] == "answer")
    report = evaluate_suite(
        {**manifest, "scenarios": [case]},
        lambda _: {"action": "answer", "feature_ids": case["expected"]["feature_ids"], "requirement_ids": []},
        validate=False,
    )
    assert report["false_acceptances"] == 1
    assert report["requirement_recall"] == 0


def test_baseline_paths_record_missing_runner_without_fabricated_score():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    sample = {**manifest, "scenarios": manifest["scenarios"][:1]}
    report = evaluate_paths(sample, {"rule": lambda _: {"action": "ask_user", "requirement_ids": []}}, validate=False)
    assert set(report["paths"]) == {"rule", "llm", "legacy", "adaptive"}
    assert report["paths"]["rule"]["status"] == "measured"
    assert report["paths"]["llm"] == {"status": "not_run", "reason": "runner_unavailable"}


def test_baseline_reports_clarification_repair_latency_and_cost():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    case = next(x for x in manifest["scenarios"] if x["expected"]["action"] == "ask_user")
    report = evaluate_suite(
        {**manifest, "scenarios": [case]},
        lambda _: {"action": "ask_user", "requirement_ids": case["expected"]["requirement_ids"],
                   "repair_success": False, "latency_ms": 25.0, "cost_usd": 0.001},
        validate=False,
    )
    assert report["clarifications"] == 1
    assert report["repair_successes"] == 0
    assert report["latency_ms_total"] == 25.0
    assert report["cost_usd_total"] == 0.001


def test_run_manifest_records_versions_and_never_serializes_secret(tmp_path):
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    code = tmp_path / "runner.py"
    code.write_text("x = 1\n")
    record = make_run_manifest(
        manifest, provider="chabokan", model="openai/gpt-4o-mini",
        config={"base_url": "https://ai.chabokan.net/v1", "timeout_seconds": 60,
                "api_key": "secret-marker"}, code_paths=[code], git_revision="954493d",
    )
    assert record["git_revision"] == "954493d"
    assert record["model"] == "openai/gpt-4o-mini"
    assert record["splits"]["holdout"]["count"] == 40
    assert record["code_hashes"][str(code)]
    assert "secret-marker" not in json.dumps(record)
