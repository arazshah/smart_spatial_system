"""Temporal and source provenance independent of file timestamps."""
from dataclasses import asdict, dataclass
from datetime import datetime


@dataclass(frozen=True)
class DatasetProvenance:
    source: str | None
    version: str | None
    license: str | None
    observed_at: datetime | None
    valid_from: datetime | None
    valid_to: datetime | None
    method: str | None

    def to_wire(self):
        return {key: value.isoformat() if isinstance(value, datetime) else value
                for key, value in asdict(self).items()}


def provenance_from_wire(value):
    if not isinstance(value, dict):
        return DatasetProvenance(None, None, None, None, None, None, None)
    dates = {}
    for key in ("observed_at", "valid_from", "valid_to"):
        raw = value.get(key)
        try:
            dates[key] = datetime.fromisoformat(raw.replace("Z", "+00:00")) if isinstance(raw, str) else None
        except ValueError:
            dates[key] = None
    return DatasetProvenance(value.get("source"), value.get("version"), value.get("license"),
                             dates["observed_at"], dates["valid_from"], dates["valid_to"],
                             value.get("method"))


@dataclass(frozen=True)
class FeasibilityAssessment:
    status: str
    reasons: tuple[str, ...]
    evidence: tuple[str, ...] = ()


def assess_temporal_compatibility(problem, provenance):
    if not problem.get("requires_current"):
        return FeasibilityAssessment("feasible", (), ("temporal_requirement_not_current",))
    as_of = problem.get("as_of")
    if not isinstance(as_of, datetime) or not isinstance(provenance.observed_at, datetime):
        return FeasibilityAssessment("unknown", ("observation_time_unknown",))
    if (as_of.tzinfo is None) != (provenance.observed_at.tzinfo is None):
        return FeasibilityAssessment("unknown", ("timezone_incomparable",))
    for boundary in (provenance.valid_from, provenance.valid_to):
        if boundary is not None and (boundary.tzinfo is None) != (as_of.tzinfo is None):
            return FeasibilityAssessment("unknown", ("validity_timezone_incomparable",))
    if provenance.valid_from is not None and provenance.valid_to is not None and provenance.valid_from > provenance.valid_to:
        return FeasibilityAssessment("unknown", ("invalid_validity_interval",))
    if provenance.observed_at > as_of:
        return FeasibilityAssessment("unknown", ("observation_after_requested_time",))
    if provenance.valid_to is not None and as_of > provenance.valid_to:
        return FeasibilityAssessment("infeasible", ("source_expired",), ("valid_to",))
    if provenance.valid_from is not None and as_of < provenance.valid_from:
        return FeasibilityAssessment("infeasible", ("source_not_yet_valid",), ("valid_from",))
    if provenance.valid_to is None:
        return FeasibilityAssessment("unknown", ("validity_end_unknown",), ("observed_at",))
    return FeasibilityAssessment("feasible", (), ("validity_interval_contains_as_of",))
