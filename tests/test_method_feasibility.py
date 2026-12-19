from smart_spatial_system.adaptive.feasibility import assess_feasibility
from smart_spatial_system.adaptive.methods import MethodContract


def test_metric_crs_outside_valid_region_is_not_certified():
    method = MethodContract("planar_distance", "distance", "Point", "m", "projected",
                            (-10, -10, 10, 10), False, 100000, "distance", "low")
    result = assess_feasibility({"operation": "distance", "extent": (30, 30, 31, 31), "crs": "EPSG:3857"},
                                [{"geometry_type": "Point", "crs": "EPSG:3857"}], [method])
    assert result.status == "infeasible"
    assert "outside_area_of_use" in result.reasons


def test_network_method_without_network_is_not_executable():
    method = MethodContract("network_distance", "network_distance", "Point", "m", "network",
                            None, False, 100000, "network", "medium")
    result = assess_feasibility({"operation": "network_distance", "extent": (0, 0, 1, 1)},
                                [{"geometry_type": "Point"}], [method])
    assert result.status == "infeasible"
    assert "required_network_missing" in result.reasons


def test_network_method_accepts_point_origins_and_line_network_when_present():
    method = MethodContract("network_distance", "network_distance", "Point", "m", "network",
                            None, False, 100000, "network", "high")
    result = assess_feasibility({"operation": "network_distance", "network_available": True,
                                 "crs": "EPSG:32639"},
                                [{"geometry_types": ["Point"]},
                                 {"geometry_types": ["LineString"]}], [method])
    assert result.status == "feasible"


def test_distance_methods_are_not_interchangeable_by_name_or_units():
    from smart_spatial_system.adaptive.methods import distance_method_catalog

    catalog = distance_method_catalog()
    assert {method.operation for method in catalog} == {
        "direct_distance", "geodesic_distance", "network_distance", "travel_time"}
    assert catalog[0].id != catalog[1].id


def test_planar_method_requires_known_projected_crs():
    method = MethodContract("planar", "distance", "Point", "m", "projected",
                            None, False, 100, "distance", "low")
    result = assess_feasibility({"operation": "distance", "extent": (0, 0, 1, 1), "crs": "EPSG:4326"},
                                [{"geometry_type": "Point"}], [method])
    assert result.status == "infeasible"
    assert "projected_crs_required" in result.reasons


def test_invalid_crs_and_incompatible_profile_geometry_fail_closed():
    method = MethodContract("planar", "distance", "Point", "m", "projected",
                            None, False, 100, "distance", "low")
    result = assess_feasibility({"operation": "distance", "crs": "EPSG:999999"},
                                [{"geometry_types": ["Polygon"]}], [method])
    assert result.status == "infeasible"
    assert "crs_invalid" in result.reasons
    assert "geometry_type_incompatible" in result.reasons


def test_metric_distance_requires_meter_units_and_acceptable_projection_scale():
    from smart_spatial_system.adaptive.methods import distance_method_catalog

    method = distance_method_catalog()[0]
    feet = assess_feasibility({"operation": "direct_distance", "crs": "EPSG:2263",
                               "extent": (980000, 190000, 980010, 190010)},
                              [{"geometry_types": ["Point"]}], [method])
    assert "metric_crs_unit_incompatible" in feet.reasons
    utm = assess_feasibility({"operation": "direct_distance", "crs": "EPSG:32639",
                              "extent": (500000, 3800000, 500010, 3800010)},
                             [{"geometry_types": ["Point"]}], [method])
    assert utm.status == "feasible"
    web_mercator = assess_feasibility({"operation": "direct_distance", "crs": "EPSG:3857",
                                       "extent": (0, 10000000, 10, 10000010)},
                                      [{"geometry_types": ["Point"]}], [method])
    assert "projection_distortion_exceeded" in web_mercator.reasons


def test_adaptive_preflight_rejects_declared_planar_distance_on_geographic_data(tmp_path):
    from types import SimpleNamespace

    from orchestrator.capability_registry import CapabilityRegistry
    from smart_spatial_system.adaptive.context import DataContextService
    from smart_spatial_system.adaptive.controller import AdaptiveRunService
    from smart_spatial_system.adaptive.datasets import DatasetRegistry
    from smart_spatial_system.adaptive.store import SQLiteRunStore

    registry = DatasetRegistry(tmp_path / "datasets", scope="tenant-a")
    ref = registry.register("sites", [{"type": "Feature", "geometry": {
        "type": "Point", "coordinates": [1, 2]}, "properties": {}}],
        schema_ref="s", provenance_ref="p", metadata={"crs": "EPSG:4326"})
    service = AdaptiveRunService(SQLiteRunStore(tmp_path / "runs.db", "tenant-a"),
                                 CapabilityRegistry.from_plugin_modules([]),
                                 tmp_path / "artifacts", "tenant-a",
                                 data_context=DataContextService(dataset_registry=registry))
    run = {"query_spec": {"raw_query": "nearest", "goal": "nearest",
                           "entities": [{"ref": "sites", "kind": "vector"}],
                           "operations": [{"op": "spatial_nearest", "inputs": {
                               "source": "sites", "target": "sites"},
                               "params": {"method": "direct_distance"}, "output": "out"}],
                           "outputs": [{"kind": "vector", "source": "out"}]},
           "goal": {"goal_id": "g", "revision": 1, "original_query": "nearest",
                    "requirements": [{"requirement_id": "r", "text": "nearest"}],
                    "measurement": {"method": "direct_distance"}}}
    node = SimpleNamespace(id="nearest", metadata={"logical_output": "out"})
    result = service._assess_requested_method(run, node, {"sites": {"dataset_ref": ref.to_wire()}})
    assert result["status"] == "infeasible"
    assert "projected_crs_required" in result["reason_codes"]
    run["query_spec"]["operations"][0]["params"]["source_crs"] = "EPSG:3857"
    result = service._assess_requested_method(run, node, {"sites": {"dataset_ref": ref.to_wire()}})
    assert result["status"] == "unknown"
    assert "execution_crs_mismatch" in result["reason_codes"]
    run["query_spec"]["operations"][0]["params"].pop("source_crs")
    run["query_spec"]["operations"][0]["inputs"]["target"] = "target"
    target = registry.register("target", [{"type": "Feature", "geometry": {
        "type": "Point", "coordinates": [500001, 3800001]}, "properties": {}}],
        schema_ref="s", provenance_ref="p")
    result = service._assess_requested_method(
        run, node, {"sites": {"dataset_ref": ref.to_wire()}, "target": {"dataset_ref": target.to_wire()}})
    assert result["status"] == "unknown"
    assert "input_crs_unknown" in result["reason_codes"]
    run["query_spec"]["operations"][0]["params"]["method"] = "geodesic_distance"
    result = service._assess_requested_method(
        run, node, {"sites": {"dataset_ref": ref.to_wire()}, "target": {"dataset_ref": target.to_wire()}})
    assert result["status"] == "unknown"
    assert "method_spec_conflict" in result["reason_codes"]
    run["query_spec"]["operations"][0]["params"]["method"] = "direct_distance"
    run["goal"]["measurement"].pop("method")
    result = service._assess_requested_method(
        run, node, {"sites": {"dataset_ref": ref.to_wire()}, "target": {"dataset_ref": target.to_wire()}})
    assert result["status"] == "unknown"
    assert "method_not_bound_to_goal" in result["reason_codes"]
    run["query_spec"]["operations"][0]["params"].pop("method")
    result = service._assess_requested_method(
        run, node, {"sites": {"dataset_ref": ref.to_wire()}, "target": {"dataset_ref": target.to_wire()}})
    assert result["status"] == "unknown"
    assert "method_selection_required" in result["reason_codes"]
