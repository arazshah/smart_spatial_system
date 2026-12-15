import pytest

from smart_spatial_system.adaptive.outputs import compose_result


def run(state="succeeded"):
    return {
        "run_id": "r1",
        "state": state,
        "plan_revision": 1,
        "coverage": {"sites": "satisfied"},
        "accepted": {"ranked": {}},
        "payload": {"goal": {"requirements": [{"requirement_id": "sites", "mandatory": True}]}},
    }


def test_result_uses_kernel_artifacts_and_map_projection_with_stable_identity():
    vector = {"type": "FeatureCollection", "features": []}
    result = compose_result(run(), {"ranked": vector}, {"ranked": {"sha256": "a" * 64}}, [])
    assert result["success"]
    assert result["outputs"]["ranked"] == vector
    assert result["outputs"]["vectors"][0]["geojson"] == vector
    assert result["layers"][0]["summary"]["feature_count"] == 0
    assert result["artifacts"][0]["kind"] == "features"
    assert result["artifacts"][0]["metadata"]["sha256"] == "a" * 64
    assert (
        result["artifacts"][0]["id"]
        == compose_result(run(), {"ranked": vector}, {"ranked": {"sha256": "a" * 64}}, [])[
            "artifacts"
        ][0]["id"]
    )


def test_partial_results_report_unmet_requirements_without_claiming_success():
    record = run("partially_succeeded")
    record["coverage"]["report"] = "unmet"
    result = compose_result(
        record, {"ranked": {"type": "FeatureCollection", "features": []}}, {}, []
    )
    assert result["status"] == "partial_success"
    assert result["success"] is False
    assert result["layers"]
    assert result["coverage"]["report"] == "unmet"


def test_result_rejects_projection_of_unaccepted_outputs():
    with pytest.raises(ValueError):
        compose_result(run(), {"rejected": {}}, {}, [])
