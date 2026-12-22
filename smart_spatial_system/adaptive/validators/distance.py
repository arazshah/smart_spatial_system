"""Exact point-distance oracle for bounded metric fixtures."""

from __future__ import annotations

import hashlib
import math

from smart_spatial_system.adaptive.contracts import Assessment


def verification_plan(source_count, target_count, *, seed=1729, max_pairs=10000):
    """Record exact versus bounded sample scope without upgrading a sample to proof."""
    pair_count = source_count * target_count
    if pair_count <= max_pairs:
        return {"mode": "exact", "seed": seed, "source_count": source_count,
                "target_count": target_count, "pair_count": pair_count, "certifiable": True}
    sample_count = max(1, max_pairs // max(1, target_count))
    indices = sorted(range(source_count), key=lambda index: hashlib.sha256(f"{seed}:{index}".encode()).digest())[:sample_count]
    return {"mode": "sampled", "seed": seed, "source_count": source_count,
            "target_count": target_count, "sampled_source_indices": sorted(indices),
            "pair_count": pair_count, "certifiable": False}


def _point(row):
    geometry = row.get("geometry") or {}
    if geometry.get("type") != "Point":
        raise ValueError("unsupported geometry")
    coordinates = geometry.get("coordinates") or []
    if len(coordinates) < 2 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in coordinates[:2]):
        raise ValueError("invalid coordinates")
    return coordinates[0], coordinates[1]


def validate_distance(check_context):
    try:
        source = check_context["source"]["features"]
        targets = check_context["target"]["features"]
        output = check_context["output"]["features"]
        if not verification_plan(len(source), len(targets))["certifiable"]:
            return Assessment("inconclusive", ("verification_budget_exceeded",))
        k = check_context.get("k", 1)
        if isinstance(k, bool) or not isinstance(k, int) or k < 1:
            return Assessment("rejected", ("invalid_k",))
        threshold = check_context.get("max_distance")
        expected = {}
        for index, row in enumerate(source):
            x, y = _point(row)
            distances = [math.hypot(x - tx, y - ty) for tx, ty in map(_point, targets)]
            ordered = sorted(distance for distance in distances
                             if threshold is None or distance <= threshold)[:k]
            if ordered:
                ident = row.get("properties", {}).get("id", index)
                if ident in expected:
                    return Assessment("inconclusive", ("duplicate_source_identity",))
                expected[ident] = ordered
        actual = {}
        used_targets = {}
        for row in output:
            ident = row["properties"].get("id", row["properties"].get("_source_index"))
            source_row = next((item for index, item in enumerate(source)
                               if item.get("properties", {}).get("id", index) == ident), None)
            if source_row is None or row.get("geometry") != source_row.get("geometry"):
                return Assessment("rejected", ("nearest_source_mismatch",))
            if any(row["properties"].get(key) != original
                   for key, original in (source_row.get("properties") or {}).items()):
                return Assessment("rejected", ("nearest_source_mismatch",))
            value = row["properties"].get(check_context.get("distance_field", "_nearest_distance"))
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                return Assessment("rejected", ("invalid_distance_result",))
            actual.setdefault(ident, []).append(value)
            target_index = row["properties"].get("_target_index")
            if k > 1 and target_index is None:
                return Assessment("inconclusive", ("target_identity_required_for_k",))
            if target_index is not None:
                if isinstance(target_index, bool) or not isinstance(target_index, int) or not 0 <= target_index < len(targets):
                    return Assessment("rejected", ("nearest_target_mismatch",))
                sx, sy = _point(source_row)
                tx, ty = _point(targets[target_index])
                if not math.isclose(value, math.hypot(sx - tx, sy - ty), abs_tol=1e-6):
                    return Assessment("rejected", ("nearest_target_mismatch",))
                used = used_targets.setdefault(ident, set())
                if target_index in used:
                    return Assessment("rejected", ("duplicate_nearest_target",))
                used.add(target_index)
        if set(actual) != set(expected):
            return Assessment("rejected", ("nearest_membership_mismatch",))
        if any(len(actual[key]) != len(expected[key]) or
               any(not math.isclose(left, right, abs_tol=1e-6)
                   for left, right in zip(sorted(actual[key]), expected[key]))
               for key in expected):
            return Assessment("rejected", ("nearest_distance_mismatch",))
        return Assessment("passed")
    except (KeyError, TypeError, ValueError):
        return Assessment("inconclusive", ("distance_unverifiable",))
