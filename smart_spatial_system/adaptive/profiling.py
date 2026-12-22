"""Bounded data quality profiles with explicit sampling certainty."""

from __future__ import annotations

import json
import math
import random
import sqlite3
from collections import Counter
from dataclasses import dataclass

from shapely.geometry import shape


@dataclass(frozen=True)
class DataProfile:
    dataset_id: str
    dataset_version: int
    content_hash: str
    mode: str
    seed: int | None
    total_count: int
    examined_count: int
    scanned_count: int
    full_coverage: bool  # Record coverage only; this does not assert geographic completeness.
    quality_certainty: str
    fields: tuple[str, ...]
    null_counts: dict[str, int]
    missing_counts: dict[str, int]
    numeric_ranges: dict[str, tuple[float, float]]
    invalid_geometry_count: int
    duplicate_identity_count: int
    extent: tuple[float, float, float, float] | None
    coverage_status: str
    valid_geometry_count: int
    coordinate_decimal_places: int | None
    identity_storage: str
    crs: str | None
    geometry_types: tuple[str, ...]


def _decimal_places(value):
    if isinstance(value, (list, tuple)):
        parts = [_decimal_places(item) for item in value]
        return max((part for part in parts if part is not None), default=None)
    if isinstance(value, (int, float)) and math.isfinite(value):
        rendered = format(value, ".12f").rstrip("0").rstrip(".")
        return len(rendered.partition(".")[2])
    return None


def profile_dataset(ref, registry, policy):
    ref = registry.resolve_dataset(ref)
    mode = policy.get("mode", "exact")
    if mode not in {"exact", "sample"}:
        raise ValueError("unsupported profiling mode")
    seed = policy.get("seed", 1729) if mode == "sample" else None
    sample_size = policy.get("sample_size", 256) if mode == "sample" else ref.count
    if mode == "sample" and (type(sample_size) is not int or not 1 <= sample_size <= 10000):
        raise ValueError("invalid sample size")
    rng = random.Random(seed)
    selected = []
    if mode == "sample":
        for index, row in enumerate(registry.iter_features(ref)):
            if len(selected) < sample_size:
                selected.append(row)
            else:
                replacement = rng.randrange(index + 1)
                if replacement < sample_size:
                    selected[replacement] = row
    rows = registry.iter_features(ref) if mode == "exact" else selected
    fields = set()
    nulls = Counter()
    ranges = {}
    identities = set()
    identity_db = sqlite3.connect("") if mode == "exact" else None
    if identity_db is not None:
        identity_db.execute("CREATE TABLE seen (value TEXT PRIMARY KEY)")
    missing = Counter()
    duplicates = 0
    invalid = 0
    extent = None
    precision = None
    geometry_types = set()
    examined = 0
    for row in rows:
        examined += 1
        props = row.get("properties") or {}
        for field in fields - props.keys():
            missing[field] += 1
        for field in props:
            fields.add(field)
            value = props[field]
            if value is None:
                nulls[field] += 1
            if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
                low, high = ranges.get(field, (float(value), float(value)))
                ranges[field] = (min(low, value), max(high, value))
        identity = props.get("id") if props.get("id") is not None else row.get("id")
        if identity is not None:
            token = json.dumps(identity, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            if identity_db is not None:
                try:
                    identity_db.execute("INSERT INTO seen VALUES (?)", (token,))
                except sqlite3.IntegrityError:
                    duplicates += 1
            elif token in identities:
                duplicates += 1
            else:
                identities.add(token)
        geometry = row.get("geometry")
        try:
            geom = shape(geometry) if geometry else None
            if geom is None or geom.is_empty or not geom.is_valid:
                invalid += 1
                continue
            bounds = geom.bounds
            geometry_types.add(geom.geom_type)
            measured = _decimal_places(geometry.get("coordinates"))
            if measured is not None:
                precision = measured if precision is None else max(precision, measured)
            extent = (bounds if extent is None else
                      (min(extent[0], bounds[0]), min(extent[1], bounds[1]),
                       max(extent[2], bounds[2]), max(extent[3], bounds[3])))
        except (AttributeError, KeyError, TypeError, ValueError):
            invalid += 1
    if identity_db is not None:
        identity_db.close()
    # Missing is computed in a second bounded pass so fields discovered late
    # are counted correctly without retaining per-feature state.
    if fields:
        missing = Counter()
        for row in (registry.iter_features(ref) if mode == "exact" else selected):
            props = row.get("properties") or {}
            for field in fields - props.keys():
                missing[field] += 1
    full = mode == "exact" or examined == ref.count
    return DataProfile(ref.id, ref.version, ref.content_hash, mode, seed, ref.count,
                       examined, ref.count, full, "exact" if full else "sampled",
                       tuple(sorted(fields)), dict(nulls), dict(missing), ranges, invalid, duplicates, extent,
                       "unknown_study_area_missing", examined - invalid, precision,
                       "disk" if mode == "exact" else "memory",
                       registry.metadata(ref).get("crs"), tuple(sorted(geometry_types)))
