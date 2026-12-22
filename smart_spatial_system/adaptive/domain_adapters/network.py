"""Conservative acceptance checks for the existing network routing plugins."""

from __future__ import annotations

import heapq
import math
from typing import Any

from pyproj import CRS

from ..execution import json_value


def register_network_methods(catalog: dict) -> None:
    """Register supported network logical operations in an application catalog."""
    catalog.update({
        "shortest_path": validate_network_result,
        "network_distance": validate_network_result,
        "travel_time": validate_network_result,
        "service_area": validate_network_result,
    })


def _result(status: str, *reasons: str, metrics: dict | None = None) -> dict:
    return {"status": status, "reason_codes": list(reasons), "metrics": metrics or {}}


def validate_network_inputs(node, kwargs: dict[str, Any], goal: dict) -> dict:
    network = json_value(kwargs.get("network"))
    if not isinstance(network, dict) or not isinstance(network.get("features"), list):
        return _result("inconclusive", "network_input_unverifiable")
    metadata = network.get("metadata") or {}
    contract = metadata.get("network") or {}
    if not contract.get("graph_version"):
        return _result("inconclusive", "graph_version_missing")
    if contract.get("coverage") != "complete":
        return _result("inconclusive", "network_coverage_incomplete")
    if contract.get("directed") is not False:
        return _result("inconclusive", "network_direction_unsupported")
    try:
        crs = CRS.from_user_input(metadata.get("crs") or network.get("crs"))
    except (TypeError, ValueError):
        crs = None
    if crs is None or not crs.is_projected or not crs.axis_info or any(
        not math.isclose(axis.unit_conversion_factor, 1.0, rel_tol=0, abs_tol=1e-9)
        for axis in crs.axis_info[:2]
    ):
        return _result("inconclusive", "projected_metric_crs_required")
    requested = (goal.get("measurement") or {}).get("method")
    cost_unit = contract.get("cost_unit")
    weight_field = kwargs.get("weight_field")
    if requested == "travel_time" and (not weight_field or cost_unit not in {"s", "sec", "seconds"}):
        return _result("rejected", "time_cost_unit_required")
    if requested == "travel_time":
        for feature in network["features"]:
            properties = feature.get("properties") or {}
            weight = properties.get(weight_field)
            if (isinstance(weight, bool) or not isinstance(weight, (int, float))
                    or not math.isfinite(weight) or weight <= 0):
                return _result("rejected", "time_cost_weight_missing_or_invalid")
    if requested == "network_distance" and (weight_field or cost_unit not in {"m", "meter", "meters"}):
        return _result("rejected", "distance_cost_unit_required")
    if requested not in {"network_distance", "travel_time"}:
        return _result("rejected", "network_method_not_bound_to_goal")
    return _result("passed", metrics={"graph_version": contract["graph_version"],
                                       "cost_unit": cost_unit})


def validate_network_result(node, kwargs: dict[str, Any], output: Any, goal: dict) -> dict:
    """Validate provenance and route measurements without inferring missing coverage.

    The routing plugin itself remains the executor. This validator independently
    checks declared graph semantics, output lineage, finite metrics, and the
    route's planar length. It never turns an execution exception into "no path".
    """
    value = json_value(output)
    input_result = validate_network_inputs(node, kwargs, goal)
    if input_result["status"] != "passed":
        return input_result
    network = json_value(kwargs["network"])
    contract = (network.get("metadata") or {}).get("network") or {}
    requested = (goal.get("measurement") or {}).get("method")
    op = node.metadata.get("logical_op")
    if requested not in {"network_distance", "travel_time"} or op not in {
        "network_distance", "travel_time", "service_area", "shortest_path"
    }:
        return _result("rejected", "network_method_not_bound_to_goal")
    cost_unit = contract.get("cost_unit")

    if not isinstance(value, dict):
        return _result("rejected", "network_output_contract")
    out_meta = value.get("metadata") or {}
    if out_meta.get("graph_version") != contract["graph_version"]:
        return _result("rejected", "graph_version_missing_from_result")
    if out_meta.get("cost_unit") != cost_unit:
        return _result("rejected", "cost_unit_missing_from_result")
    rows = value.get("features")
    if not isinstance(rows, list) or not rows:
        # Empty service areas mean a valid zero-reach result only when explicitly
        # distinguished by the executor; current plugin does not give that proof.
        return _result("inconclusive", "network_output_empty_or_unverifiable")
    if op == "service_area":
        bands = kwargs.get("max_cost")
        bands = list(bands) if isinstance(bands, (list, tuple)) else [bands]
        try:
            expected_bands = sorted({float(band) for band in bands})
        except (TypeError, ValueError):
            return _result("rejected", "service_area_cost_bands_invalid")
        if not expected_bands or any(not math.isfinite(band) or band <= 0 for band in expected_bands):
            return _result("rejected", "service_area_cost_bands_invalid")
        if out_meta.get("cost_bands") != expected_bands:
            return _result("rejected", "service_area_cost_band_lineage_mismatch")
        origins = kwargs.get("origins")
        if isinstance(origins, dict) and isinstance(origins.get("features"), list):
            origin_count = len(origins["features"])
        elif isinstance(origins, (list, tuple)) and len(origins) == 2 and all(
            isinstance(value, (int, float)) and not isinstance(value, bool) for value in origins
        ):
            origin_count = 1
        else:
            return _result("inconclusive", "service_area_origins_unverifiable")
        output_kind = kwargs.get("output", "polygon")
        expected_kinds = {"polygon": "polygon", "lines": "lines", "both": "both"}.get(output_kind)
        if expected_kinds is None:
            return _result("rejected", "service_area_output_kind_invalid")
        kinds = {"polygon", "lines"} if expected_kinds == "both" else {expected_kinds}
        if out_meta.get("origin_count") != origin_count:
            return _result("rejected", "service_area_origin_count_mismatch")
        expected_groups = {
            (origin_index, band, kind)
            for origin_index in range(origin_count)
            for band in expected_bands
            for kind in kinds
        }
        actual_groups = []
        for row in rows:
            props = row.get("properties") or {}
            if (isinstance(props.get("origin_index"), bool)
                    or not isinstance(props.get("origin_index"), int)
                    or not 0 <= props["origin_index"] < origin_count
                    or props.get("cost") not in expected_bands
                    or props.get("geometry_kind") not in kinds
                    or not _finite_nonnegative(props.get("reached_length"))
                    or not _finite_nonnegative(props.get("origin_snap_distance"))):
                return _result("rejected", "service_area_feature_invalid")
            actual_groups.append((props["origin_index"], float(props["cost"]), props["geometry_kind"]))
            geometry = row.get("geometry") or {}
            expected_geometry = "Polygon" if props["geometry_kind"] == "polygon" else None
            if expected_geometry and geometry.get("type") not in {"Polygon", "MultiPolygon"}:
                return _result("rejected", "service_area_geometry_invalid")
            if props["geometry_kind"] == "lines" and geometry.get("type") not in {
                "LineString", "MultiLineString"
            }:
                return _result("rejected", "service_area_geometry_invalid")
        if len(actual_groups) != len(set(actual_groups)) or set(actual_groups) != expected_groups:
            return _result("rejected", "service_area_origin_band_coverage_incomplete")
        return _result("passed", metrics={"graph_version": contract["graph_version"],
                                           "cost_unit": cost_unit,
                                           "output_feature_count": len(rows),
                                           "cost_bands": expected_bands})
    if len(rows) != 1:
        return _result("rejected", "route_feature_count_invalid")
    properties = rows[0].get("properties") or {}
    cost, length = properties.get("cost"), properties.get("length")
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0
           for v in (cost, length)):
        return _result("rejected", "route_cost_invalid")
    geometry = rows[0].get("geometry")
    if length > 0:
        if not isinstance(geometry, dict) or geometry.get("type") != "LineString":
            return _result("rejected", "route_geometry_invalid")
        coordinates = geometry.get("coordinates") or []
        measured = 0.0
        for left, right in zip(coordinates, coordinates[1:]):
            measured += math.hypot(right[0] - left[0], right[1] - left[1])
        if not math.isclose(measured, length, rel_tol=1e-8, abs_tol=1e-6):
            return _result("rejected", "route_length_mismatch")
    try:
        reference = _reference_shortest_cost(
            network, kwargs.get("weight_field"), kwargs.get("node_crossings", True),
            kwargs.get("origin"), kwargs.get("destination"),
        )
    except (ImportError, TypeError, ValueError, KeyError):
        return _result("inconclusive", "independent_network_reference_unavailable")
    if reference is None:
        return _result("rejected", "network_no_path")
    expected_cost, snapped_origin, snapped_destination = reference
    if not math.isclose(cost, expected_cost, rel_tol=1e-8, abs_tol=1e-6):
        return _result("rejected", "route_cost_not_independently_optimal",
                       metrics={"reported_cost": cost, "reference_cost": expected_cost})
    coordinates = (geometry or {}).get("coordinates") or []
    if length > 0 and (not coordinates or tuple(coordinates[0][:2]) != snapped_origin
                       or tuple(coordinates[-1][:2]) != snapped_destination):
        return _result("rejected", "route_endpoints_do_not_match_snapped_nodes")
    return _result("passed", metrics={"graph_version": contract["graph_version"],
                                       "cost_unit": cost_unit, "route_cost": cost,
                                       "reference_cost": expected_cost,
                                       "route_length_m": length,
                                       "edge_count": properties.get("edge_count")})


def _reference_shortest_cost(network, weight_field, node_crossings, origin, destination):
    """Independent Dijkstra oracle over input geometry; does not call plugin internals."""
    from shapely.geometry import shape
    from shapely.ops import unary_union

    lines = []
    for feature in network["features"]:
        geometry = feature.get("geometry")
        if not geometry:
            continue
        geom = shape(geometry)
        parts = list(geom.geoms) if geom.geom_type == "MultiLineString" else [geom]
        lines.extend((part, feature.get("properties") or {}) for part in parts
                     if part.geom_type == "LineString" and part.length > 0)
    if not lines:
        raise ValueError("network has no lines")
    if node_crossings:
        pieces = unary_union([line for line, _props in lines])
        pieces = list(pieces.geoms) if hasattr(pieces, "geoms") else [pieces]
        resolved = []
        for piece in pieces:
            if piece.geom_type != "LineString" or piece.length <= 0:
                continue
            midpoint = piece.interpolate(0.5, normalized=True)
            owner = min(lines, key=lambda item: item[0].distance(midpoint))
            resolved.append((piece, owner[1]))
    else:
        resolved = lines
    adjacency = {}
    for line, properties in resolved:
        coords = list(line.coords)
        start = (round(coords[0][0], 9), round(coords[0][1], 9))
        end = (round(coords[-1][0], 9), round(coords[-1][1], 9))
        factor = 1.0
        if weight_field and properties.get(weight_field) is not None:
            raw = properties[weight_field]
            if isinstance(raw, bool):
                continue
            try:
                factor = float(raw)
            except (TypeError, ValueError):
                continue
            if not math.isfinite(factor) or factor <= 0:
                continue
        cost = float(line.length) * factor
        adjacency.setdefault(start, []).append((end, cost))
        adjacency.setdefault(end, []).append((start, cost))
    if not adjacency:
        raise ValueError("network has no passable edges")

    def location(value):
        if isinstance(value, (list, tuple)) and len(value) == 2:
            return float(value[0]), float(value[1])
        if isinstance(value, dict) and isinstance(value.get("features"), list):
            feature = next((item for item in value["features"] if item.get("geometry")), None)
            if feature is None:
                raise ValueError("location unavailable")
            geom = shape(feature["geometry"])
            point = geom if geom.geom_type == "Point" else geom.representative_point()
            return point.x, point.y
        if isinstance(value, dict) and value.get("geometry"):
            geom = shape(value["geometry"])
            point = geom if geom.geom_type == "Point" else geom.representative_point()
            return point.x, point.y
        raise ValueError("location unavailable")

    def snap(point):
        return min(adjacency, key=lambda node: (node[0] - point[0]) ** 2 + (node[1] - point[1]) ** 2)

    start, end = snap(location(origin)), snap(location(destination))
    distances = {start: 0.0}
    pending = [(0.0, start)]
    while pending:
        distance, node = heapq.heappop(pending)
        if distance != distances.get(node):
            continue
        if node == end:
            return distance, start, end
        for neighbor, edge_cost in adjacency.get(node, ()):
            candidate = distance + edge_cost
            if candidate < distances.get(neighbor, math.inf):
                distances[neighbor] = candidate
                heapq.heappush(pending, (candidate, neighbor))
    return None


def _finite_nonnegative(value):
    return (not isinstance(value, bool) and isinstance(value, (int, float))
            and math.isfinite(value) and value >= 0)
