from smart_spatial_system.adaptive.uncertainty import propagate_uncertainty


def test_missing_data_and_model_confidence_are_not_numeric_certainty():
    result = propagate_uncertainty({"understanding": "unknown", "missing_count": 2, "total_count": 10,
                                    "provider_confidence": 0.99},
                                   {"method_uncertainty": "unknown"},
                                   {"computation_uncertainty": 0.1})
    assert result.dimensions["understanding"].value is None
    assert result.dimensions["method"].value is None
    assert result.provider_confidence is None
    assert result.missing == {"count": 2, "denominator": 10, "fraction": 0.2}


def test_invalid_missing_denominator_remains_unknown():
    result = propagate_uncertainty({"missing_count": 2, "total_count": 0}, {}, {})
    assert result.missing["fraction"] is None
    assert result.missing["count"] is None


def test_outcome_assessment_carries_validated_uncertainty_dimensions():
    import pytest

    from smart_spatial_system.adaptive.problem_contracts import OutcomeAssessment

    uncertainty = {"dimensions": {name: {"value": None, "status": "unknown"}
                                  for name in ("understanding", "data", "method", "computation")},
                   "missing": {"count": None, "denominator": None, "fraction": None},
                   "provider_confidence": None}
    outcome = OutcomeAssessment("r", "satisfied", uncertainty=uncertainty)
    assert outcome.uncertainty["dimensions"]["method"]["value"] is None
    uncertainty["dimensions"]["method"] = {"value": 0.9, "status": "unknown"}
    with pytest.raises(ValueError, match="unknown uncertainty"):
        OutcomeAssessment("r", "satisfied", uncertainty=uncertainty)
