"""Independent order and missing-value checks for explicit ranking policies."""

from __future__ import annotations

import itertools
import json
import math

from smart_spatial_system.adaptive.contracts import Assessment


def weight_sensitivity(factor_scores, weight_ranges):
    """Check every bounded weight corner; unknown or degenerate ranges stay inconclusive."""
    if not factor_scores or not weight_ranges or len(weight_ranges) > 10:
        return {"status": "inconclusive", "reason": "sensitivity_scope_unknown"}
    names = tuple(weight_ranges)
    if any(len(scores) != len(names) for scores in factor_scores.values()):
        return {"status": "inconclusive", "reason": "factor_dimension_mismatch"}
    endpoints = []
    for name in names:
        pair = weight_ranges[name]
        if (len(pair) != 2 or any(isinstance(v, bool) or not isinstance(v, (int, float))
                                  or not math.isfinite(v) or v < 0 for v in pair)
                or pair[0] > pair[1]):
            return {"status": "inconclusive", "reason": "invalid_weight_range"}
        endpoints.append(pair)
    winners = set()
    for weights in itertools.product(*endpoints):
        total = sum(weights)
        if total <= 0:
            return {"status": "inconclusive", "reason": "zero_total_weight"}
        scored = {name: sum(value * weight for value, weight in zip(scores, weights)) / total
                  for name, scores in factor_scores.items()}
        maximum = max(scored.values())
        winners.update(name for name, value in scored.items() if math.isclose(value, maximum, abs_tol=1e-12))
    return {"status": "stable" if len(winners) == 1 else "sensitive",
            "possible_winners": sorted(winners), "corners_checked": 2 ** len(names)}


def validate_ranking(check_context):
    try:
        source = check_context["source"]["features"]
        output = check_context["output"]["features"]
        field = check_context["score_field"]
        if check_context.get("missing_policy") != "last":
            return Assessment("inconclusive", ("missing_policy_unknown",))
        weights = check_context.get("weights") or {}
        if any(not isinstance(value, (int, float)) or value < 0 or not math.isfinite(value)
               for value in weights.values()):
            return Assessment("rejected", ("invalid_weight",))
        descending = check_context.get("descending", True)
        if source and all((row.get("properties") or {}).get(field) is None for row in source):
            return Assessment("inconclusive", ("all_ranking_scores_missing",))
        def sort_key(index_row):
            index, row = index_row
            value = row["properties"].get(field)
            if value is None:
                return (1, 0, index)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError("invalid score")
            return (0, -value if descending else value, index)
        expected = [row for _, row in sorted(enumerate(source), key=sort_key)]
        limit = check_context.get("limit")
        if limit is not None:
            if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
                return Assessment("rejected", ("invalid_limit",))
            expected = expected[:limit]
        def identity(row):
            props = {key: value for key, value in row["properties"].items()
                     if key != check_context.get("rank_field", "rank")}
            return json.dumps({"geometry": row.get("geometry"), "properties": props},
                              sort_keys=True, ensure_ascii=False, allow_nan=False)
        if [identity(row) for row in expected] != [identity(row) for row in output]:
            return Assessment("rejected", ("ranking_order_mismatch",))
        rank_field = check_context.get("rank_field", "rank")
        if any(rank_field in row["properties"] and row["properties"][rank_field] != index
               for index, row in enumerate(output, start=1)):
            return Assessment("rejected", ("ranking_position_mismatch",))
        return Assessment("passed")
    except (KeyError, TypeError, ValueError):
        return Assessment("inconclusive", ("ranking_unverifiable",))


def validate_scoring(check_context):
    """Recompute bounded weighted scores for explicit numeric policies."""
    try:
        source = check_context["source"]["features"]
        output = check_context["output"]["features"]
        spec = check_context["scoring_spec"]
        factors = spec["factors"]
        if not factors or len(source) != len(output):
            return Assessment("rejected", ("scoring_membership_mismatch",))
        weights = [factor.get("weight", 1) for factor in factors]
        if any(isinstance(w, bool) or not isinstance(w, (int, float)) or not math.isfinite(w) or w < 0 for w in weights):
            return Assessment("rejected", ("invalid_weight",))
        total = sum(weights)
        if total <= 0:
            return Assessment("inconclusive", ("zero_total_weight",))
        scale = spec.get("scale", 100)
        field = spec.get("output_field", "score")
        normalize = spec.get("normalize_weights", True)
        factor_scores = {}
        for before, after in zip(source, output):
            if before.get("geometry") != after.get("geometry") or any(
                after.get("properties", {}).get(key) != value
                for key, value in (before.get("properties") or {}).items() if key != field):
                return Assessment("rejected", ("scoring_source_mismatch",))
            weighted = 0.0
            scores = []
            for factor, weight in zip(factors, weights):
                value = (before.get("properties") or {}).get(factor["field"])
                kind = factor["type"]
                if factor.get("normalization") == "minmax":
                    lower, upper = factor.get("min"), factor.get("max")
                    if lower is None or upper is None or upper <= lower:
                        return Assessment("inconclusive", ("zero_or_unknown_normalization_domain",))
                    return Assessment("inconclusive", ("normalization_policy_unsupported",))
                if value is None:
                    return Assessment("inconclusive", ("scoring_input_missing",))
                if kind in {"direct", "numeric"}:
                    score = max(0.0, min(1.0, float(value)))
                elif kind == "inverse_numeric":
                    score = max(0.0, min(1.0, 1.0 - float(value)))
                elif kind == "inverse_distance":
                    maximum = factor.get("max_distance", factor.get("max_distance_m"))
                    if maximum is None or maximum <= 0:
                        return Assessment("inconclusive", ("distance_scale_unknown",))
                    score = max(0.0, min(1.0, 1.0 - float(value) / maximum))
                elif kind in {"boolean", "boolean_bonus"}:
                    score = float(bool(value))
                else:
                    return Assessment("inconclusive", ("scoring_factor_unsupported",))
                weighted += score * weight
                scores.append(score)
            expected = round(max(0.0, min(1.0, weighted / total if normalize else weighted)) * scale, 6)
            actual = (after.get("properties") or {}).get(field)
            if isinstance(actual, bool) or not isinstance(actual, (int, float)) or not math.isclose(actual, expected, abs_tol=1e-5):
                return Assessment("rejected", ("scoring_value_mismatch",))
            identity = (before.get("properties") or {}).get("id")
            if identity is None or identity in factor_scores:
                if spec.get("weight_ranges"):
                    return Assessment("inconclusive", ("sensitivity_identity_missing",))
            else:
                factor_scores[identity] = tuple(scores)
        if spec.get("weight_ranges"):
            ranges = spec["weight_ranges"]
            fields = [factor.get("field") for factor in factors]
            if len(set(fields)) != len(fields) or set(ranges) != set(fields):
                return Assessment("inconclusive", ("sensitivity_factor_mapping_unknown",))
            report = weight_sensitivity(factor_scores, {field: ranges[field] for field in fields})
            if report["status"] != "stable":
                return Assessment("inconclusive", (report.get("reason", "ranking_weight_sensitive"),))
        return Assessment("passed")
    except (KeyError, TypeError, ValueError, OverflowError):
        return Assessment("inconclusive", ("scoring_unverifiable",))
