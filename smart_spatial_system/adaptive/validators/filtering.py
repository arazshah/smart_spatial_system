"""Independent attribute-filter oracle; unknown predicates are inconclusive."""

from __future__ import annotations

import json
from collections import Counter

from smart_spatial_system.adaptive.contracts import Assessment


def _condition(props, where):
    if not isinstance(where, dict):
        raise ValueError("unsupported predicate")
    if "and" in where:
        return all(_condition(props, item) for item in where["and"])
    if "or" in where:
        return any(_condition(props, item) for item in where["or"])
    if "not" in where:
        return not _condition(props, where["not"])
    if "field" not in where:
        raise ValueError("unsupported predicate")
    field = where["field"]
    value = props.get(field)
    present = field in props
    target = where.get("value")
    op = where.get("op", "eq")
    if op == "is_null":
        return (not present or value is None) is bool(target)
    if op == "exists":
        return present is bool(target)
    if not present:
        return False
    if op == "eq":
        return value == target
    if op == "ne":
        return value != target
    if value is None or target is None:
        return False
    try:
        return {"gt": lambda: value > target, "gte": lambda: value >= target,
                "lt": lambda: value < target, "lte": lambda: value <= target}[op]()
    except (KeyError, TypeError):
        raise ValueError("unsupported comparison") from None


def _key(row, *, source_fields=()):
    props = {key: value for key, value in (row.get("properties") or {}).items()
             if key not in {"_source_index", "_filter_status"} or key in source_fields}
    return json.dumps({"geometry": row.get("geometry"), "properties": props},
                      sort_keys=True, ensure_ascii=False, allow_nan=False)


def validate_filter(check_context):
    try:
        source = check_context["source"]["features"]
        output = check_context["output"]["features"]
        where = check_context["where"]
        source_fields = {key for row in source for key in (row.get("properties") or {})}
        expected = Counter(_key(row, source_fields=source_fields) for row in source
                           if _condition(row.get("properties") or {}, where))
        actual = Counter(_key(row, source_fields=source_fields) for row in output)
    except (KeyError, TypeError, ValueError):
        return Assessment("inconclusive", ("filter_unverifiable",))
    if expected != actual:
        return Assessment("rejected", ("filter_semantic_mismatch",))
    return Assessment("passed")
