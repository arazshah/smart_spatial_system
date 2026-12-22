from types import SimpleNamespace

from smart_spatial_system.adaptive.domain_adapters.raster import (
    validate_raster_inputs,
    validate_raster_result,
)


def _provenance(*, wrong_band=False, masked=True):
    return {
        "sensor": "fixture", "product": "surface-reflectance", "radiometry": "surface_reflectance",
        "acquisition_date": "2026-06-01",
        "crs": "EPSG:32631", "grid_id": "grid-1", "width": 2, "height": 2,
        "sources": ["fixture-product-v1"],
        "bands": [
            {"role": "red", "index": 1, "wavelength_nm": 850 if wrong_band else 660,
             "scale": 0.0001, "offset": 0, "nodata": -9999, "grid_id": "grid-1",
             "units": "reflectance"},
            {"role": "nir", "index": 2, "wavelength_nm": 865,
             "scale": 0.0001, "offset": 0, "nodata": -9999, "grid_id": "grid-1",
             "units": "reflectance"},
        ],
        "quality": {"status": "provided", "source": "qa-v1",
                    "cloud_shadow_mask_applied": masked},
    }


def _node(op="calculate_scientific_index"):
    return SimpleNamespace(metadata={"logical_op": op})


def test_wrong_band_mapping_cannot_be_certified_as_ndvi():
    kwargs = {"method_id": "ndvi", "provenance": _provenance(wrong_band=True)}
    goal = {"measurement": {"method": "ndvi"}}
    result = validate_raster_inputs(_node(), kwargs, goal)
    assert result["status"] == "inconclusive"
    assert "raster_method_not_feasible" in result["reason_codes"]


def test_nodata_cloud_and_wrong_band_mapping_cannot_produce_certified_index():
    goal = {"measurement": {"method": "ndvi"}}
    wrong_band = validate_raster_inputs(
        _node(), {"method_id": "ndvi", "provenance": _provenance(wrong_band=True)}, goal
    )
    masked_unknown = validate_raster_inputs(
        _node(), {"method_id": "ndvi", "provenance": _provenance(masked=False)}, goal
    )
    assert wrong_band["status"] == "inconclusive"
    assert masked_unknown["status"] == "inconclusive"


def test_nodata_and_cloud_quality_must_be_proven_before_index_acceptance():
    provenance = _provenance(masked=False)
    kwargs = {"method_id": "ndvi", "provenance": provenance}
    goal = {"measurement": {"method": "ndvi"}}
    input_result = validate_raster_inputs(_node(), kwargs, goal)
    assert input_result["status"] == "inconclusive"
    assert "raster_method_not_feasible" in input_result["reason_codes"]
    output = {"metadata": {
        "method_id": "ndvi", "method_version": "1.0.0", "provenance": provenance,
        "nodata": -9999, "statistics": {"valid_pixels": 3, "total_pixels": 4},
    }, "width": 2, "height": 2, "bands": [[[0.2, 0.3], [0.4, -9999]]]}
    result = validate_raster_result(_node(), kwargs, output, goal)
    assert result["status"] == "inconclusive"
    assert "raster_method_not_feasible" in result["reason_codes"]


def test_scientific_index_requires_lineage_and_positive_valid_pixel_count():
    provenance = _provenance()
    kwargs = {"method_id": "ndvi", "provenance": provenance}
    goal = {"measurement": {"method": "ndvi"}}
    output = {"metadata": {
        "method_id": "ndvi", "method_version": "1.0.0", "provenance": provenance,
        "nodata": -9999, "statistics": {"valid_pixels": 0, "total_pixels": 4},
        "crs": "EPSG:32631",
    }, "data": [[-9999, -9999], [-9999, -9999]]}
    result = validate_raster_result(_node(), kwargs, output, goal)
    assert result["status"] == "rejected"
    assert "raster_valid_pixel_count_missing" in result["reason_codes"]


def test_valid_scientific_result_preserves_raster_provenance():
    provenance = _provenance()
    kwargs = {"method_id": "ndvi", "provenance": provenance}
    goal = {"measurement": {"method": "ndvi"}}
    output = {"metadata": {
        "method_id": "ndvi", "method_version": "1.0.0", "provenance": provenance,
        "nodata": -9999, "statistics": {"valid_pixels": 3, "total_pixels": 4},
        "crs": "EPSG:32631",
    }, "data": [[0.1, 0.2], [0.3, -9999]]}
    result = validate_raster_result(_node(), kwargs, output, goal)
    assert result["status"] == "passed"
    assert result["metrics"]["grid_id"] == "grid-1"


def test_vector_and_raster_outputs_share_goal_coverage_and_result_envelope():
    from smart_spatial_system.adaptive.evaluation import goal_coverage
    from smart_spatial_system.adaptive.outputs import compose_result

    raster = {"data": [[0.1, 0.2]], "metadata": {
        "transform": [10, 0, 0, 0, -10, 10], "crs": "EPSG:32631", "nodata": -9999,
        "method_id": "ndvi", "method_version": "1.0.0", "interpretation": "spectral_index",
    }}
    vector = {"type": "FeatureCollection", "features": [{
        "type": "Feature", "geometry": None, "properties": {"name": "accepted"},
    }]}
    goal = {"requirements": [
        {"requirement_id": "vector", "constraints": {"output_source": "v", "output_kind": "vector",
                                                        "fields": ["name"]}},
        {"requirement_id": "raster", "constraints": {"output_source": "r", "output_kind": "raster",
                                                        "method": "ndvi"}},
    ]}
    outputs = {"v": vector, "r": raster}
    assert goal_coverage(goal, None, outputs) == {"vector": "satisfied", "raster": "satisfied"}

    run = {"run_id": "run-1", "state": "succeeded", "accepted": {"r": {"assessment_ref": "a1"}},
           "coverage": {"raster": "satisfied"}, "plan_revision": 1}
    result = compose_result(run, {"r": raster}, {}, [])
    assert result["outputs"]["rasters"][0]["metadata"]["method_id"] == "ndvi"


def test_raster_plugin_flows_through_shared_adaptive_acceptance():
    from smart_spatial_system.adaptive.evaluation import evaluate_inputs, evaluate_output

    provenance = _provenance()
    kwargs = {"method_id": "ndvi", "provenance": provenance}
    output = {"metadata": {
        "transform": [10, 0, 0, 0, -10, 10], "crs": "EPSG:32631", "nodata": -9999,
        "method_id": "ndvi", "method_version": "1.0.0", "interpretation": "spectral_index",
        "provenance": provenance, "statistics": {"valid_pixels": 3, "total_pixels": 4},
    }, "data": [[0.1, 0.2], [0.3, -9999]]}
    node = _node()
    goal = {"measurement": {"method": "ndvi"}}
    assert evaluate_inputs(node, kwargs, goal)["status"] == "passed"
    assert evaluate_output(node, kwargs, output, goal)["status"] == "passed"


def test_statistics_result_reconciles_nodata_counts_including_zero_sentinel():
    from smart_spatial_system.adaptive.domain_adapters.raster import validate_raster_result

    provenance = _provenance()
    node = _node("raster_stats")
    kwargs = {"raster": {"data": [[0, 0.5], [1.0, 0]], "metadata": {"nodata": 0}},
              "provenance": provenance, "nodata": 0}
    goal = {"measurement": {"method": "statistics"}}
    output = {"statistics": [{"band_index": 1, "count": 4, "valid_count": 2,
                               "nodata_count": 2, "numeric_count": 2}],
              "metadata": {"selected_bands": [1], "nodata": 0}}
    assert validate_raster_result(node, kwargs, output, goal)["status"] == "passed"
    output["statistics"][0]["valid_count"] = 4
    result = validate_raster_result(node, kwargs, output, goal)
    assert result["status"] == "rejected"
    assert "raster_statistics_count_mismatch" in result["reason_codes"]
