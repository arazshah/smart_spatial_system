"""Separate uncertainty dimensions without interpreting model confidence."""
from dataclasses import dataclass

from .problem_contracts import UncertaintyDimension


@dataclass(frozen=True)
class UncertaintyAssessment:
    dimensions: dict[str, UncertaintyDimension]
    missing: dict[str, float | int | None]
    provider_confidence: None = None


def _dimension(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 1:
        return UncertaintyDimension(float(value), "quantified")
    return UncertaintyDimension(None, "unknown")


def propagate_uncertainty(inputs, method, assessment):
    missing_count = inputs.get("missing_count")
    total = inputs.get("total_count")
    valid_missing = (type(missing_count) is int and type(total) is int and total > 0
                     and 0 <= missing_count <= total)
    fraction = missing_count / total if valid_missing else None
    dimensions = {
        "understanding": _dimension(inputs.get("understanding_uncertainty")),
        "data": UncertaintyDimension(float(fraction), "quantified") if fraction is not None else UncertaintyDimension(None, "unknown"),
        "method": _dimension(method.get("method_uncertainty")),
        "computation": _dimension(assessment.get("computation_uncertainty")),
    }
    missing = {"count": missing_count if valid_missing else None,
               "denominator": total if valid_missing else None,
               "fraction": fraction}
    return UncertaintyAssessment(dimensions, missing)
