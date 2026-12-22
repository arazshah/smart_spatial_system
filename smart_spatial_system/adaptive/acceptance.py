"""Independent requirement-to-producer binding and evidence coverage."""

from __future__ import annotations

import re
from dataclasses import dataclass
from types import MappingProxyType

from .problem_contracts import OutcomeAssessment

_VALIDATED_METHODS = frozenset({"filter_attribute", "spatial_nearest", "nearest_neighbor",
                                "distance_to", "filter_by_distance", "score_features",
                                "rank_features"})


@dataclass(frozen=True)
class AcceptanceBinding:
    requirement_id: str
    criterion: str
    dataset_ref: str
    method_ref: str
    output_ref: str

@dataclass(frozen=True)
class AcceptanceContract:
    goal_id: str
    revision: int
    bindings: object

    def __post_init__(self):
        object.__setattr__(self, "bindings", MappingProxyType(dict(self.bindings)))

    @property
    def checks(self):
        return {key: (value,) for key, value in self.bindings.items()}


def _operations(spec):
    if isinstance(spec, dict):
        operations = spec.get("operations") or []
        outputs = spec.get("outputs") or []
    else:
        operations = getattr(spec, "operations", ())
        outputs = getattr(spec, "outputs", ())
    return operations, outputs


def _get(item, key, default=None):
    return item.get(key, default) if isinstance(item, dict) else getattr(item, key, default)


def bind_acceptance(problem, spec, method_contracts):
    operations, outputs = _operations(spec)
    if len(operations) > 256:
        raise ValueError("coverage plan exceeds bounded operation count")
    producers = {_get(op, "output"): op for op in operations}
    declared = {_get(out, "source") for out in outputs}

    def ancestors(ref, seen=None):
        seen = set() if seen is None else seen
        if ref in seen:
            raise ValueError("cyclic producer graph")
        op = producers.get(ref)
        if op is None:
            return {ref}
        refs = set()
        for parent in (_get(op, "inputs", {}) or {}).values():
            refs.update(ancestors(parent, seen | {ref}))
        return refs

    def reaches_declared(ref):
        return any(ref == final or ref in _all_ancestors(final) for final in declared)

    def _all_ancestors(ref, seen=None):
        seen = set() if seen is None else seen
        if ref in seen or ref not in producers:
            return set()
        result = set()
        for parent in (_get(producers[ref], "inputs", {}) or {}).values():
            result.add(parent)
            result.update(_all_ancestors(parent, seen | {ref}))
        return result
    bindings = {}
    for requirement in problem.requirements:
        if requirement.unresolved_slots:
            raise ValueError(f"unresolved requirement: {requirement.id}")
        matching = []
        for ref, op in producers.items():
            method = _get(op, "op")
            params = _get(op, "params", {}) or {}
            where = params.get("where", {}) if isinstance(params, dict) else {}
            field_name = where.get("field") if isinstance(where, dict) else None
            predicate = requirement.predicate.lower()
            if requirement.method and method != requirement.method:
                continue
            if requirement.subject not in ancestors(ref) or not reaches_declared(ref):
                continue
            match = re.fullmatch(r"\s*([\w\u200c]+)\s+(gt|gte|lt|lte|>|>=|<|<=)\s+([-+]?\d+(?:\.\d+)?)\s*", predicate)
            if match and field_name:
                expected_field, expected_op, expected_value = match.groups()
                expected_op = {">": "gt", ">=": "gte", "<": "lt", "<=": "lte"}.get(expected_op, expected_op)
                if (set(where) != {"field", "op", "value"} or
                    field_name != expected_field or where.get("op") != expected_op or
                    not isinstance(where.get("value"), (int, float)) or
                    float(where["value"]) != float(expected_value)):
                    continue
                matching.append((ref, op))
        if len(matching) != 1:
            raise ValueError(f"coverage missing or ambiguous for requirement: {requirement.id}")
        ref, op = matching[0]
        method = _get(op, "op")
        contract = {"independent_validator": method in _VALIDATED_METHODS,
                    **(method_contracts or {}).get(method, {})}
        dataset = requirement.subject
        if not dataset:
            raise ValueError(f"dataset binding missing for requirement: {requirement.id}")
        if contract.get("independent_validator") is not True:
            raise ValueError(f"method has no independent validator: {method}")
        bindings[requirement.id] = AcceptanceBinding(
            requirement_id=requirement.id,
            criterion=requirement.predicate,
            dataset_ref=str(dataset),
            method_ref=method,
            output_ref=str(ref),
        )
    if any(binding.output_ref not in producers for binding in bindings.values()):
        raise ValueError("coverage output is not produced by plan")
    return AcceptanceContract(problem.goal_id, problem.revision, bindings)


def assess_coverage(contract, assessments):
    by_id = {}
    for assessment in assessments:
        if assessment.requirement_id in by_id:
            raise ValueError("duplicate coverage assessment")
        by_id[assessment.requirement_id] = assessment
    unknown_ids = set(by_id) - set(contract.bindings)
    if unknown_ids:
        raise ValueError("assessment for unknown requirement")
    result = {}
    for requirement_id in contract.bindings:
        assessment = by_id.get(requirement_id)
        if assessment is None:
            result[requirement_id] = OutcomeAssessment(requirement_id, "unmet")
            continue
        if assessment.outcome == "satisfied" and not assessment.evidence:
            result[requirement_id] = OutcomeAssessment(requirement_id, "unknown")
        else:
            result[requirement_id] = assessment
    return MappingProxyType(result)
