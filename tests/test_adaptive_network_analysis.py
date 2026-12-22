import math

from orchestrator.planning.dag import DagNode
from plugins.network_routing import find_shortest_path
from smart_spatial_system.adaptive.domain_adapters.network import validate_network_result


def _fc(features, *, graph_version="roads-v7", cost_unit="m"):
    return {
        "type": "FeatureCollection",
        "features": features,
        "metadata": {
            "crs": "EPSG:3857",
            "network": {
                "graph_version": graph_version,
                "cost_unit": cost_unit,
                "directed": False,
                "coverage": "complete",
            },
        },
    }


def _edge(a, b, cost=None):
    properties = {} if cost is None else {"cost": cost}
    return {"type": "Feature", "geometry": {"type": "LineString", "coordinates": [a, b]},
            "properties": properties}


def _node(op="network_distance"):
    return DagNode(id="route", capability_name="find_shortest_path", inputs={}, produces="vector",
                   metadata={"logical_op": op})


def test_directly_near_but_network_far_and_disconnected_are_distinguished():
    # Independent reference graph: Euclidean distance is 200 m; route detour is 400 m.
    network = _fc([_edge((0, 0), (0, 100)), _edge((0, 100), (200, 100)),
                   _edge((200, 100), (200, 0)),
                   _edge((500, 500), (500, 600))])
    origin, destination = [0, 0], [200, 0]
    output = find_shortest_path(network, origin, destination)
    assessment = validate_network_result(
        _node(), {"network": network, "origin": origin, "destination": destination}, output,
        {"measurement": {"method": "network_distance"}},
    )
    assert assessment["status"] == "passed"
    assert math.dist(origin, destination) == 200
    assert math.isclose(output.features[0]["properties"]["cost"], 400)
    assert math.isclose(output.features[0]["properties"]["length"], 400)

    disconnected = _fc([_edge((0, 0), (100, 0)), _edge((0, 10), (0, 20))])
    try:
        find_shortest_path(disconnected, origin, [0, 20])
    except ValueError as exc:
        assert "disconnected network" in str(exc)
        assert exc.structured_error["code"] == "network.no_path"
    else:
        raise AssertionError("disconnected route must not be reported as a successful path")


def test_network_method_requires_complete_versioned_coverage_and_real_time_cost():
    network = _fc([_edge((0, 0), (100, 0))])
    output = find_shortest_path(network, [0, 0], [100, 0])
    missing_coverage = _fc([_edge((0, 0), (100, 0))], graph_version="roads-v7")
    missing_coverage["metadata"]["network"]["coverage"] = "partial"
    result = validate_network_result(
        _node(), {"network": missing_coverage, "origin": [0, 0], "destination": [100, 0]}, output,
        {"measurement": {"method": "network_distance"}},
    )
    assert result["status"] == "inconclusive"
    assert "network_coverage_incomplete" in result["reason_codes"]

    result = validate_network_result(
        _node("travel_time"), {"network": network, "origin": [0, 0], "destination": [100, 0]}, output,
        {"measurement": {"method": "travel_time"}},
    )
    assert result["status"] == "rejected"
    assert "time_cost_unit_required" in result["reason_codes"]


def test_changed_graph_version_or_invalid_route_metrics_are_not_certified():
    network = _fc([_edge((0, 0), (100, 0))])
    output = find_shortest_path(network, [0, 0], [100, 0])
    network["metadata"]["network"]["graph_version"] = "roads-v8"
    output.features[0]["properties"]["cost"] = 1
    result = validate_network_result(
        _node(), {"network": network, "origin": [0, 0], "destination": [100, 0]}, output,
        {"measurement": {"method": "network_distance"}},
    )
    assert result["status"] == "rejected"
    assert {"route_cost_invalid", "graph_version_missing_from_result"} & set(result["reason_codes"])


def test_nonoptimal_route_cost_fails_independent_dijkstra_reference():
    network = _fc([_edge((0, 0), (0, 100)), _edge((0, 100), (200, 100)),
                   _edge((200, 100), (200, 0))])
    output = find_shortest_path(network, [0, 0], [200, 0])
    output.features[0]["properties"]["cost"] = 200
    result = validate_network_result(
        _node(), {"network": network, "origin": [0, 0], "destination": [200, 0]}, output,
        {"measurement": {"method": "network_distance"}},
    )
    assert result["status"] == "rejected"
    assert "route_cost_not_independently_optimal" in result["reason_codes"]


def test_network_plugins_flow_through_shared_adaptive_acceptance():
    from smart_spatial_system.adaptive.evaluation import evaluate_inputs, evaluate_output

    network = _fc([_edge((0, 0), (0, 100)), _edge((0, 100), (200, 100)),
                   _edge((200, 100), (200, 0))])
    kwargs = {"network": network, "origin": [0, 0], "destination": [200, 0]}
    node = _node("shortest_path")
    goal = {"measurement": {"method": "network_distance"}}
    output = find_shortest_path(**kwargs)
    assert evaluate_inputs(node, kwargs, goal)["status"] == "passed"
    assert evaluate_output(node, kwargs, output, goal)["status"] == "passed"
    output.features[0]["properties"]["cost"] = 200
    result = evaluate_output(node, kwargs, output, goal)
    assert result["status"] == "rejected"
    assert "route_cost_not_independently_optimal" in result["reason_codes"]


def test_service_area_requires_complete_groups_and_matching_geometry_types():
    network = _fc([_edge((0, 0), (100, 0))])
    kwargs = {"network": network, "origins": [0, 0], "max_cost": [50, 100],
              "output": "both"}
    goal = {"measurement": {"method": "network_distance"}}
    rows = []
    for band in (50.0, 100.0):
        rows.extend([
            {"geometry": {"type": "Polygon", "coordinates": []}, "properties": {
                "origin_index": 0, "cost": band, "geometry_kind": "polygon",
                "reached_length": band, "origin_snap_distance": 0}},
            {"geometry": {"type": "LineString", "coordinates": []}, "properties": {
                "origin_index": 0, "cost": band, "geometry_kind": "lines",
                "reached_length": band, "origin_snap_distance": 0}},
        ])
    output = {"features": rows, "metadata": {
        "graph_version": "roads-v7", "cost_unit": "m", "cost_bands": [50.0, 100.0],
        "origin_count": 1}}
    node = _node("service_area")
    assert validate_network_result(node, kwargs, output, goal)["status"] == "passed"

    output["features"].pop()
    incomplete = validate_network_result(node, kwargs, output, goal)
    assert incomplete["status"] == "rejected"
    assert "service_area_origin_band_coverage_incomplete" in incomplete["reason_codes"]

    output["features"] = rows
    output["features"][1]["geometry"]["type"] = "Polygon"
    invalid_geometry = validate_network_result(node, kwargs, output, goal)
    assert invalid_geometry["status"] == "rejected"
    assert "service_area_geometry_invalid" in invalid_geometry["reason_codes"]
