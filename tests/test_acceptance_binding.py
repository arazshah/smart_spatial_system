import pytest

from smart_spatial_system.adaptive.acceptance import assess_coverage, bind_acceptance
from smart_spatial_system.adaptive.problem_contracts import (
    EvidenceRef,
    OutcomeAssessment,
    ProblemContract,
    RequirementContract,
)


def _problem():
    query = "area > 10 and risk < 3"
    return ProblemContract(1, "g", 1, query, (
        RequirementContract("r1", (0, 9), "sites", "area > 10", None, "filter_attribute", True),
        RequirementContract("r2", (14, len(query)), "sites", "risk < 3", None, "filter_attribute", True),
    ))


def test_llm_initial_plan_has_independent_coverage():
    problem = _problem()
    spec = {"operations": [
        {"op": "filter_attribute", "inputs": {"vector": "sites"}, "params": {"where": {"field": "area", "op": "gt", "value": 10}}, "output": "a"},
        {"op": "filter_attribute", "inputs": {"vector": "a"}, "params": {"where": {"field": "risk", "op": "lt", "value": 3}}, "output": "b"},
    ], "outputs": [{"source": "b", "kind": "vector"}]}
    contract = bind_acceptance(problem, spec, {})
    assert set(contract.checks) == {"r1", "r2"}
    assert contract.checks["r1"][0].output_ref == "a"
    assert contract.checks["r2"][0].output_ref == "b"
    # A proposal that drops one of the source requirements is rejected.
    with pytest.raises(ValueError, match="coverage"):
        bind_acceptance(problem, {"operations": [spec["operations"][0]], "outputs": [{"source": "a", "kind": "vector"}]}, {})
    wrong = {**spec, "operations": [{**spec["operations"][0], "params": {"where": {"field": "area", "op": "gt", "value": 5}}}, spec["operations"][1]]}
    with pytest.raises(ValueError, match="coverage"):
        bind_acceptance(problem, wrong, {})
    evidence = EvidenceRef("artifact", "1", "hash")
    result = assess_coverage(contract, (OutcomeAssessment("r1", "satisfied", (evidence,)),))
    assert result["r1"].outcome == "satisfied"
    assert result["r2"].outcome == "unmet"


def test_unresolved_requirement_cannot_be_bound_as_satisfied():
    problem = ProblemContract(1, "g", 1, "best", (RequirementContract(
        "r1", (0, 4), "sites", "best", None, None, True, ("ranking_policy",)),))
    with pytest.raises(ValueError, match="unresolved"):
        bind_acceptance(problem, {"operations": [], "outputs": []}, {})


def test_same_predicate_on_wrong_source_does_not_cover_requirement():
    problem = ProblemContract(1, "g", 1, "area > 10", (RequirementContract(
        "r1", (0, 9), "sites", "area > 10", None, "filter_attribute", True),))
    spec = {"operations": [{"op": "filter_attribute", "inputs": {"vector": "other"},
                             "params": {"where": {"field": "area", "op": "gt", "value": 10}},
                             "output": "filtered"}],
            "outputs": [{"source": "filtered", "kind": "vector"}]}
    with pytest.raises(ValueError, match="coverage"):
        bind_acceptance(problem, spec, {})


def test_matching_step_must_feed_declared_output():
    problem = ProblemContract(1, "g", 1, "area > 10", (RequirementContract(
        "r1", (0, 9), "sites", "area > 10", None, "filter_attribute", True),))
    spec = {"operations": [{"op": "filter_attribute", "inputs": {"vector": "sites"},
                             "params": {"where": {"field": "area", "op": "gt", "value": 10}},
                             "output": "filtered"}],
            "outputs": [{"source": "sites", "kind": "vector"}]}
    with pytest.raises(ValueError, match="coverage"):
        bind_acceptance(problem, spec, {})


def test_hidden_or_branch_cannot_relax_simple_predicate():
    problem = ProblemContract(1, "g", 1, "area > 10", (RequirementContract(
        "r1", (0, 9), "sites", "area > 10", None, "filter_attribute", True),))
    spec = {"operations": [{"op": "filter_attribute", "inputs": {"vector": "sites"},
                             "params": {"where": {"field": "area", "op": "gt", "value": 10,
                                                  "or": [{"field": "area", "op": "gt", "value": 0}]}},
                             "output": "filtered"}],
            "outputs": [{"source": "filtered", "kind": "vector"}]}
    with pytest.raises(ValueError, match="coverage"):
        bind_acceptance(problem, spec, {})
