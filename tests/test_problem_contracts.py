import json
from pathlib import Path

import pytest
from jsonschema import ValidationError, validate
from pydantic import TypeAdapter

from smart_spatial_system.adaptive.problem_contracts import (
    AcceptanceBinding,
    AcceptanceContract,
    EvidenceRef,
    OutcomeAssessment,
    ProblemContract,
    RequirementContract,
    bind_acceptance,
    contract_to_wire,
)


def test_requirements_preserve_source_spans_and_unknown_units():
    query = "زمین‌های بالای ۵۰۰ مترمربع و نزدیک درمانگاه"
    area = RequirementContract(
        id="area", source_span=(0, 27), subject="land", predicate="area > 500",
        unit="m2", method=None, mandatory=True, unresolved_slots=(),
    )
    proximity = RequirementContract(
        id="proximity", source_span=(30, len(query)), subject="land",
        predicate="near clinic", unit=None, method=None, mandatory=True,
        unresolved_slots=("distance_kind", "threshold"),
    )
    problem = ProblemContract(schema_version=1, goal_id="g", revision=1,
                              original_query=query, requirements=(area, proximity))
    assert problem.requirements[0].source_text == query[0:27]
    assert problem.requirements[1].unit is None
    assert problem.requirements[1].unresolved_slots == ("distance_kind", "threshold")
    with pytest.raises(ValueError, match="schema"):
        ProblemContract(schema_version=99, goal_id="g", revision=1,
                        original_query=query, requirements=(area,))


def test_invalid_span_and_unbound_acceptance_are_rejected():
    query = "area > 10"
    with pytest.raises(ValueError, match="span"):
        ProblemContract(schema_version=1, goal_id="g", revision=1,
                        original_query=query, requirements=(RequirementContract(
                            id="a", source_span=(0, 100), subject="land", predicate="area > 10",
                            unit=None, method=None, mandatory=True),))
    with pytest.raises(ValueError, match="requirement"):
        AcceptanceContract(schema_version=1, goal_id="g", revision=1,
                           checks={"other": ("check",)}, requirement_ids=("a",))


def test_outcome_status_is_distinct_from_run_status():
    assert OutcomeAssessment(requirement_id="a", outcome="unknown").outcome == "unknown"
    with pytest.raises(ValueError, match="outcome"):
        OutcomeAssessment(requirement_id="a", outcome="succeeded")


def test_versioned_json_schemas_are_published():
    import json
    from pathlib import Path

    root = Path(__file__).parents[1] / "smart_spatial_system/adaptive/schemas"
    for name, cls in (
        ("problem_v1.json", ProblemContract),
        ("acceptance_v1.json", AcceptanceContract),
        ("outcome_v1.json", OutcomeAssessment),
        ("evidence_ref_v1.json", EvidenceRef),
    ):
        schema = json.loads((root / name).read_text(encoding="utf-8"))
        assert schema["$id"].endswith(name)
        assert schema["properties"]
        assert set(TypeAdapter(cls).json_schema()["required"]) <= set(schema["required"])


def test_acceptance_criterion_comes_from_problem_and_requires_data_method_output():
    query = "area > 10"
    problem = ProblemContract(schema_version=1, goal_id="g", revision=1,
                              original_query=query, requirements=(RequirementContract(
                                  id="area", source_span=(0, len(query)), subject="parcels",
                                  predicate="area > 10", unit="m2", method="filter_attribute",
                                  mandatory=True),))
    with pytest.raises(ValueError, match="binding"):
        bind_acceptance(problem, {"area": AcceptanceBinding(dataset_ref="data-v1", method_ref="", output_ref="filtered")})
    contract = bind_acceptance(problem, {"area": AcceptanceBinding(dataset_ref="data-v1", method_ref="filter_attribute", output_ref="filtered")})
    assert contract.checks["area"][0].criterion == "area > 10"
    assert contract.checks["area"][0].dataset_ref == "data-v1"
    assert contract.checks["area"][0].method_ref == "filter_attribute"
    assert contract.checks["area"][0].output_ref == "filtered"


def test_acceptance_wire_round_trip_preserves_binding_and_rejects_unknown_schema():
    query = "area > 10"
    problem = ProblemContract(1, "g", 1, query, (RequirementContract(
        "area", (0, len(query)), "parcels", "area > 10", "m2", "filter_attribute", True),))
    contract = bind_acceptance(problem, {"area": AcceptanceBinding("data-v1", "filter_attribute", "filtered")})
    wire = contract_to_wire(contract)
    schema = json.loads((Path(__file__).parents[1] / "smart_spatial_system/adaptive/schemas/acceptance_v1.json").read_text())
    validate(wire, schema)
    assert TypeAdapter(AcceptanceContract).validate_json(json.dumps(wire)) == contract
    wire["schema_version"] = 2
    with pytest.raises(ValueError, match="schema"):
        TypeAdapter(AcceptanceContract).validate_json(json.dumps(wire))
    with pytest.raises(ValidationError):
        validate(wire, schema)


def test_evidence_schema_rejects_empty_reference():
    schema = json.loads((Path(__file__).parents[1] / "smart_spatial_system/adaptive/schemas/evidence_ref_v1.json").read_text())
    validate({"artifact_id": "a", "artifact_version": "1", "content_hash": "abc"}, schema)
    with pytest.raises(ValidationError):
        validate({"artifact_id": "", "artifact_version": "1", "content_hash": "abc"}, schema)
