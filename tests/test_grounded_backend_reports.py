import pytest

from smart_spatial_system.adaptive.reporting import compose_grounded_result


def test_report_rejects_unsupported_numeric_claim_and_lists_unknowns():
    result = compose_grounded_result(
        run_id="r1", claims=[{"text": "18 of 240", "value": 18, "denominator": 240,
                               "evidence_ref": "artifact-1", "assessment_ref": "assess-1",
                               "assessment": "passed"}],
        unknowns=["coverage unavailable"], artifacts=["artifact-1"], assessments=["assess-1"])
    assert result["claims"][0]["value"] == 18
    assert result["unknowns"] == ["coverage unavailable"]
    with pytest.raises(ValueError, match="unsupported"):
        compose_grounded_result(run_id="r1", claims=[{"text": "20", "value": 20,
            "evidence_ref": None, "assessment_ref": None, "assessment": "passed"}], unknowns=[], artifacts=[])


def test_report_rejects_claim_without_accepted_assessment():
    with pytest.raises(ValueError, match="unsupported"):
        compose_grounded_result(run_id="r", claims=[{"text": "count", "value": 2,
            "evidence_ref": "a", "assessment_ref": "missing", "assessment": "passed"}],
            unknowns=[], artifacts=["a"], assessments=[])
