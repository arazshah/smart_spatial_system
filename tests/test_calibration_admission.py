import pytest

from smart_spatial_system.adaptive.calibration import admit_profile, evaluate_provider


def test_synthetic_or_wrong_scope_calibration_cannot_enable_auto_act():
    tuning = {"dataset_hash": "d" * 64, "split": "tuning", "locale": "fa", "cases": [
        {"request": {"request_id": "r1", "observation_id": "o1", "state": {},
                     "candidates": {"CONTINUE": "go", "ABSTAIN": "wait"}},
         "expected": "CONTINUE"}
    ]}
    report = evaluate_provider(tuning, lambda _: {
        "selected": "CONTINUE", "probabilities": {"CONTINUE": 0.9, "ABSTAIN": 0.1},
        "latency_ms": 12, "cost_usd": 0.001,
    }, model="jev-1.16", prompt_hash="p" * 64, schema="adaptive_decision_v1")
    holdout = {**tuning, "split": "holdout"}
    verification = evaluate_provider(holdout, lambda _: {
        "selected": "CONTINUE", "probabilities": {"CONTINUE": 0.9, "ABSTAIN": 0.1},
        "latency_ms": 10, "cost_usd": 0.001,
    }, model="jev-1.16", prompt_hash="p" * 64, schema="adaptive_decision_v1")

    assert report.synthetic is True
    assert verification.synthetic is True
    with pytest.raises(ValueError, match="synthetic"):
        admit_profile(report, verification, scope="tenant-a", minimum_holdout=1,
                      max_false_acceptance_rate=0.0)


def test_synthetic_report_missing_provider_evidence_cannot_be_admitted():
    report = {"synthetic": True, "model": "jev-1.16", "report_hash": "x"}
    with pytest.raises((ValueError, TypeError)):
        admit_profile(report, report, scope="tenant-a", minimum_holdout=1,
                      max_false_acceptance_rate=0.0)


def test_synthetic_provider_evaluations_are_never_admitted():
    dataset = {"dataset_hash": "d" * 64, "split": "tuning", "locale": "fa", "cases": [
        {"request": {"request_id": "r1", "observation_id": "o1", "state": {},
                     "candidates": {"CONTINUE": "go", "ABSTAIN": "wait"}},
         "expected": "CONTINUE"}
    ]}
    report = evaluate_provider(dataset, lambda _: {"status": "ok", "selected": "CONTINUE",
        "cost_usd": 0.001}, model="jev-1.16", prompt_hash="p" * 64,
        schema="adaptive_decision_v1")
    with pytest.raises(ValueError, match="synthetic"):
        admit_profile(report, report, scope="tenant-a", minimum_holdout=1,
                      max_false_acceptance_rate=0.0)
