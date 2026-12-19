"""Versioned problem and independent acceptance contracts."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import Mapping

SCHEMA_VERSION = 1


@dataclass(frozen=True)
class AcceptanceBinding:
    dataset_ref: str
    method_ref: str
    output_ref: str


def bind_acceptance(problem, bindings):
    requirements = {requirement.id: requirement for requirement in problem.requirements}
    if set(bindings) != set(requirements):
        raise ValueError("acceptance binding must cover every requirement")
    checks = {}
    for requirement_id, requirement in requirements.items():
        binding = bindings[requirement_id]
        if not isinstance(binding, AcceptanceBinding) or not all((binding.dataset_ref, binding.method_ref, binding.output_ref)):
            raise ValueError("incomplete acceptance binding")
        if requirement.method and binding.method_ref != requirement.method:
            raise ValueError("acceptance method binding mismatch")
        checks[requirement_id] = (AcceptanceCheck(
            requirement_id=requirement_id,
            criterion=requirement.predicate,
            dataset_ref=binding.dataset_ref,
            method_ref=binding.method_ref,
            output_ref=binding.output_ref,
        ),)
    return AcceptanceContract(schema_version=problem.schema_version, goal_id=problem.goal_id,
                              revision=problem.revision, checks=checks,
                              requirement_ids=tuple(requirements))


def contract_to_wire(contract):
    if not isinstance(contract, AcceptanceContract):
        raise TypeError("expected AcceptanceContract")
    return {
        "schema_version": contract.schema_version,
        "goal_id": contract.goal_id,
        "revision": contract.revision,
        "requirement_ids": list(contract.requirement_ids),
        "checks": {
            key: [
                {
                    "requirement_id": check.requirement_id,
                    "criterion": check.criterion,
                    "dataset_ref": check.dataset_ref,
                    "method_ref": check.method_ref,
                    "output_ref": check.output_ref,
                }
                for check in checks
            ]
            for key, checks in contract.checks.items()
        },
    }


@dataclass(frozen=True)
class AcceptanceCheck:
    requirement_id: str
    criterion: str
    dataset_ref: str
    method_ref: str
    output_ref: str

    def __post_init__(self) -> None:
        if not all((self.requirement_id, self.criterion, self.dataset_ref, self.method_ref, self.output_ref)):
            raise ValueError("incomplete acceptance check")


def _version(version: int) -> None:
    if version != SCHEMA_VERSION:
        raise ValueError("unsupported schema version")


@dataclass(frozen=True)
class RequirementContract:
    id: str
    source_span: tuple[int, int]
    subject: str
    predicate: str
    unit: str | None
    method: str | None
    mandatory: bool
    unresolved_slots: tuple[str, ...] = ()
    source_text: str = ""

    def __post_init__(self) -> None:
        if not self.id or not self.subject or not self.predicate:
            raise ValueError("requirement fields required")
        if len(self.source_span) != 2 or self.source_span[0] < 0 or self.source_span[1] <= self.source_span[0]:
            raise ValueError("invalid source span")
        object.__setattr__(self, "unresolved_slots", tuple(self.unresolved_slots))


@dataclass(frozen=True)
class ProblemContract:
    schema_version: int
    goal_id: str
    revision: int
    original_query: str
    requirements: tuple[RequirementContract, ...]
    assumptions: tuple[str, ...] = ()
    ambiguities: tuple[str, ...] = ()
    requested_outputs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _version(self.schema_version)
        if not self.goal_id or self.revision < 1 or not self.original_query.strip():
            raise ValueError("invalid goal")
        bound = []
        for requirement in self.requirements:
            start, end = requirement.source_span
            if end > len(self.original_query):
                raise ValueError("source span outside query")
            source = self.original_query[start:end]
            if requirement.source_text and requirement.source_text != source:
                raise ValueError("source span mismatch")
            bound.append(replace(requirement, source_text=source))
        if len({r.id for r in bound}) != len(bound):
            raise ValueError("duplicate requirement id")
        object.__setattr__(self, "requirements", tuple(bound))
        for name in ("assumptions", "ambiguities", "requested_outputs"):
            object.__setattr__(self, name, tuple(getattr(self, name)))


@dataclass(frozen=True)
class AcceptanceContract:
    schema_version: int
    goal_id: str
    revision: int
    checks: Mapping[str, tuple[AcceptanceCheck, ...]]
    requirement_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        _version(self.schema_version)
        if not self.goal_id or self.revision < 1:
            raise ValueError("invalid goal")
        ids = tuple(self.requirement_ids)
        if len(ids) != len(set(ids)) or set(self.checks) != set(ids) or any(not checks for checks in self.checks.values()):
            raise ValueError("acceptance requirement binding mismatch")
        if any(not isinstance(check, AcceptanceCheck) or check.requirement_id != requirement_id for requirement_id, checks in self.checks.items() for check in checks):
            raise ValueError("acceptance check requirement mismatch")
        object.__setattr__(self, "requirement_ids", ids)
        object.__setattr__(self, "checks", MappingProxyType({key: tuple(value) for key, value in self.checks.items()}))


@dataclass(frozen=True)
class EvidenceRef:
    artifact_id: str
    artifact_version: str
    content_hash: str

    def __post_init__(self) -> None:
        if not all((self.artifact_id, self.artifact_version, self.content_hash)):
            raise ValueError("incomplete evidence reference")


@dataclass(frozen=True)
class OutcomeAssessment:
    requirement_id: str
    outcome: str
    evidence: tuple[EvidenceRef, ...] = field(default_factory=tuple)
    uncertainty: Mapping | None = None

    def __post_init__(self) -> None:
        if not self.requirement_id or self.outcome not in {"satisfied", "unmet", "unsupported", "unknown"}:
            raise ValueError("invalid outcome")
        object.__setattr__(self, "evidence", tuple(self.evidence))
        if self.uncertainty is not None:
            if not isinstance(self.uncertainty, Mapping):
                raise ValueError("uncertainty assessment must be a mapping")
            if self.uncertainty.get("provider_confidence") is not None:
                raise ValueError("provider confidence is not scientific uncertainty")
            dimensions = self.uncertainty.get("dimensions", {})
            if set(dimensions) != {"understanding", "data", "method", "computation"}:
                raise ValueError("uncertainty dimensions incomplete")
            frozen_dimensions = {}
            for dimension in dimensions.values():
                if not isinstance(dimension, Mapping) or dimension.get("status") not in {"quantified", "unknown"}:
                    raise ValueError("invalid uncertainty dimension")
                value = dimension.get("value")
                if dimension["status"] == "unknown" and value is not None:
                    raise ValueError("unknown uncertainty cannot carry a numeric value")
                if dimension["status"] == "quantified" and value is None:
                    raise ValueError("quantified uncertainty requires a numeric value")
                if value is not None and (type(value) not in (int, float)
                                          or not 0 <= value <= 1):
                    raise ValueError("uncertainty value must be in [0, 1]")
            for name, dimension in dimensions.items():
                copied = dict(dimension)
                if "evidence" in copied:
                    copied["evidence"] = tuple(copied["evidence"])
                frozen_dimensions[name] = MappingProxyType(copied)
            missing = self.uncertainty.get("missing")
            if not isinstance(missing, Mapping) or set(missing) != {"count", "denominator", "fraction"}:
                raise ValueError("missing-data aggregate incomplete")
            count, denominator, fraction = missing["count"], missing["denominator"], missing["fraction"]
            if count is None or denominator is None:
                if count is not None or denominator is not None or fraction is not None:
                    raise ValueError("unknown missing-data aggregate is inconsistent")
            elif (type(count) is not int or type(denominator) is not int or denominator <= 0
                  or not 0 <= count <= denominator or type(fraction) not in (int, float)
                  or not 0 <= fraction <= 1 or abs(fraction - count / denominator) > 1e-12):
                raise ValueError("missing-data aggregate is inconsistent")
            object.__setattr__(self, "uncertainty", MappingProxyType({
                "dimensions": MappingProxyType(frozen_dimensions),
                "missing": MappingProxyType(dict(missing)),
                "provider_confidence": None,
            }))


@dataclass(frozen=True)
class UncertaintyDimension:
    value: float | None
    status: str
    evidence: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.status not in {"quantified", "unknown"}:
            raise ValueError("invalid uncertainty status")
        if self.status == "unknown" and self.value is not None:
            raise ValueError("unknown uncertainty cannot carry a numeric value")
        if self.value is not None and (type(self.value) not in (int, float) or not 0 <= self.value <= 1):
            raise ValueError("uncertainty value must be in [0, 1]")
        object.__setattr__(self, "evidence", tuple(self.evidence))
