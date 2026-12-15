"""Deterministic vector-method acceptance; model confidence never overrides checks."""

from __future__ import annotations

import math
from typing import Any

from pyproj import CRS

from .execution import json_value

ALLOWED_OPS = frozenset(
    {
        "crs_transform",
        "filter_attribute",
        "sort_limit",
        "spatial_nearest",
        "nearest_neighbor",
        "distance_to",
        "filter_by_distance",
        "score_features",
        "rank_features",
        "summarize_vector",
        "display_vector",
        "build_report",
    }
)
DISTANCE_OPS = frozenset(
    {"spatial_nearest", "nearest_neighbor", "distance_to", "filter_by_distance"}
)


def features(value: Any) -> list | None:
    value = json_value(value)
    if isinstance(value, dict) and isinstance(value.get("features"), list):
        return value["features"]
    return None


def _crs(value):
    value = json_value(value)
    if not isinstance(value, dict):
        return None
    raw = (value.get("metadata") or {}).get("crs") or value.get("crs")
    if isinstance(raw, dict):
        raw = (raw.get("properties") or {}).get("name")
    try:
        return CRS.from_user_input(raw) if raw else None
    except (ValueError, TypeError):
        return None


def _result(status="passed", reasons=(), metrics=None):
    return {"status": status, "reason_codes": list(reasons), "metrics": metrics or {}}


def evaluate_inputs(node, kwargs: dict, goal: dict) -> dict:
    op = node.metadata.get("logical_op")
    if op not in ALLOWED_OPS:
        return _result("rejected", ["unsupported_operation"])
    if op in DISTANCE_OPS:
        measurement = goal.get("measurement") or {}
        method = measurement.get("method") or measurement.get("kind")
        if method in {"walking", "network", "travel_time", "driving"}:
            return _result("rejected", ["measurement_method_mismatch"])
        layers = [(k, v) for k, v in kwargs.items() if features(v) is not None]
        if len(layers) != 2:
            return _result("inconclusive", ["distance_input_missing"])
        crss = []
        for name, value in layers:
            declared = kwargs.get(
                "target_crs" if "target" in name or "reference" in name else "source_crs"
            )
            actual = _crs(value)
            if actual is None:
                return _result("inconclusive", ["unknown_crs"])
            if declared and actual != CRS.from_user_input(declared):
                return _result("rejected", ["declared_crs_mismatch"])
            if (
                not actual.is_projected
                or not actual.axis_info
                or any(abs(axis.unit_conversion_factor - 1) > 1e-9 for axis in actual.axis_info[:2])
            ):
                return _result("rejected", ["metric_crs_required"])
            crss.append(actual)
        if crss[0] != crss[1]:
            return _result("rejected", ["crs_mismatch"])
    if op == "crs_transform":
        layer = kwargs.get("features")
        actual = _crs(layer)
        source = kwargs.get("source_crs")
        if actual is None and not source:
            return _result("inconclusive", ["unknown_crs"])
        if actual and source and actual != CRS.from_user_input(source):
            return _result("rejected", ["declared_crs_mismatch"])
    if op == "score_features":
        spec = kwargs.get("scoring_spec") or {}
        factors = spec.get("factors") or kwargs.get("factors") or []
        if not factors:
            return _result("rejected", ["scoring_spec_required"])
        for feature in features(kwargs.get("features")) or []:
            props = feature.get("properties") or {}
            for factor in factors:
                if factor.get("field") and props.get(factor["field"]) is None:
                    return _result("rejected", ["scoring_field_missing"])
    if op == "build_report" and not kwargs.get("report_spec"):
        return _result("rejected", ["explicit_report_spec_required"])
    return _result()


def evaluate_output(node, kwargs: dict, output: Any, goal: dict) -> dict:
    value = json_value(output)
    if isinstance(value, dict) and value.get("success") is False:
        return _result("rejected", ["plugin_reported_failure"])
    rows = features(value)
    metrics = {
        "input_feature_counts": {
            k: len(vv) for k, v in kwargs.items() if (vv := features(v)) is not None
        }
    }
    if node.produces == "vector" and rows is None:
        return _result("rejected", ["vector_output_contract"], metrics)
    if rows is not None:
        metrics["output_feature_count"] = len(rows)
        for row in rows:
            if not isinstance(row, dict) or row.get("type") != "Feature":
                return _result("rejected", ["invalid_feature"], metrics)
        op = node.metadata.get("logical_op")
        if op in DISTANCE_OPS:
            distance_field = kwargs.get("distance_field") or "_nearest_distance"
            distances = [(r.get("properties") or {}).get(distance_field) for r in rows]
            numeric = [
                d for d in distances if isinstance(d, (float, int)) and not isinstance(d, bool)
            ]
            if any(not math.isfinite(d) or d < 0 for d in numeric):
                return _result("rejected", ["invalid_distance"], metrics)
            metrics["distance_field"] = distance_field
            metrics["distance_valid_count"] = len(numeric)
            metrics["distance_missing_count"] = len(distances) - len(numeric)
            if len(numeric) != len(distances):
                return _result("rejected", ["distance_value_missing"], metrics)
            if numeric:
                metrics.update(distance_min=min(numeric), distance_max=max(numeric))
    return _result(metrics=metrics)


def validate_goal_plan(goal: dict, spec) -> None:
    """Reject explicit contract mismatches before computation; unknowns stay unmet."""
    ops = {op.output: op for op in spec.operations}
    measurement = goal.get("measurement") or {}
    if measurement.get("method") in {"walking", "network", "travel_time", "driving"} and any(
        op.op in DISTANCE_OPS for op in spec.operations
    ):
        raise ValueError("Goal measurement method mismatch")
    outputs = {out.source for out in spec.outputs}
    known = {"output_source", "output_kind", "where", "fields", "operation"}
    for requirement in goal.get("requirements", []):
        constraints = requirement.get("constraints") or {}
        if set(constraints) - known:
            raise ValueError("Unsupported goal constraint")
        source = constraints.get("output_source")
        if source and source not in outputs:
            raise ValueError("Goal output missing from plan")
        ancestors = []
        pending = [source]
        visited = set()
        while pending:
            ref = pending.pop()
            if ref in visited or ref not in ops:
                continue
            visited.add(ref)
            ancestors.append(ops[ref])
            pending.extend(ops[ref].inputs.values())
        if constraints.get("where") is not None and not any(
            op.op == "filter_attribute" and op.params.get("where") == constraints["where"]
            for op in ancestors
        ):
            raise ValueError("Goal predicate differs from planned predicate")
        if constraints.get("operation") and not any(
            op.op == constraints["operation"] for op in ancestors
        ):
            raise ValueError("Goal operation missing from plan")


def goal_coverage(goal: dict, spec, outputs: dict) -> dict:
    coverage = {}
    for requirement in goal.get("requirements", []):
        status = "unmet"
        constraints = requirement.get("constraints") or {}
        source = constraints.get("output_source")
        if source and source in outputs:
            value = outputs[source]
            rows = features(value)
            fields = constraints.get("fields") or []
            kind = constraints.get("output_kind")
            if kind in (None, "vector", "map_layer", "vector_layer") and rows is not None:
                if all(
                    all(field in (row.get("properties") or {}) for field in fields) for row in rows
                ):
                    status = "satisfied"
            elif kind in {"report", "table", "json"} and isinstance(value, dict):
                if all(field in value for field in fields):
                    status = "satisfied"
        coverage[requirement["requirement_id"]] = status
    return coverage
