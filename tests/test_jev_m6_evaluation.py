"""Split isolation and tuning-only threshold behavior for the M6 Jev runner."""

import json

from scripts.evaluate_jev_m6 import (
    _calibration,
    _wilson,
    action_outcome,
    build_request,
    cases_for,
    choose_threshold,
    operation_preconditions,
    prompt_hash_for,
    split_hash,
)


def test_tuning_cases_never_include_holdout_or_development():
    manifest = json.loads(open("tests/fixtures/backend_intelligence/manifest.json",
                               encoding="utf-8").read())
    tuning = cases_for(manifest, "tuning")
    holdout = cases_for(manifest, "holdout")

    assert sum(map(len, tuning.values())) == 20
    assert sum(map(len, holdout.values())) == 40
    assert not ({row["id"] for rows in tuning.values() for row in rows}
                & {row["id"] for rows in holdout.values() for row in rows})


def test_provider_request_has_query_as_untrusted_data_without_reference_labels():
    manifest = json.loads(open("tests/fixtures/backend_intelligence/manifest.json",
                               encoding="utf-8").read())
    scenario = cases_for(manifest, "tuning")["fa"][0]
    request = build_request(scenario, "fa")

    assert request.state["method"] == scenario["operation"]
    assert request.state["gis_request"]["locale"] == "fa"
    assert request.state["gis_request"]["user_text"] == scenario["query"]
    assert "data" not in request.state["gis_request"]
    assert scenario["query"] not in request.instructions
    assert "expected" not in request.instructions
    assert "kind" not in request.instructions


def test_structured_distance_request_shows_source_target_crs_and_units_without_geometry():
    manifest = json.loads(open("tests/fixtures/backend_intelligence/m6-dev-tuning-v5.json",
                               encoding="utf-8").read())
    scenario = next(row for row in cases_for(manifest, "development")["fa"]
                    if row["operation"] == "distance_to"
                    and row["expected"]["action"] == "answer")
    request = build_request(scenario, "fa")
    gis = request.state["gis_request"]

    assert [row["role"] for row in gis["datasets"]] == ["source", "target"]
    assert all(row["crs"] == "EPSG:32639" for row in gis["datasets"])
    assert gis["parameters"]["distance_unit"] == "metres"
    assert all("features" not in row and "coordinates" not in row for row in gis["datasets"])
    assert gis["preconditions"]["status"] == "ready"
    assert gis["preconditions"]["required_roles"] == ["source", "target"]


def test_operation_preconditions_are_language_neutral_and_fail_closed_across_domains():
    distance = operation_preconditions("distance_to", {
        "source": {"crs": "EPSG:32639", "unit": "metres", "features": [{"id": "s", "coordinates": [0, 0]}]},
        "target": {"crs": "EPSG:32639", "unit": "metres", "features": [{"id": "t", "coordinates": [1, 1]}]},
        "distance_unit": "metres",
    })
    assert distance["status"] == "ready"
    assert distance["missing"] == []

    broken = operation_preconditions("distance_to", {
        "source": {"crs": "EPSG:4326", "features": [{"id": "s", "coordinates": [0, 0]}]},
        "target": {"crs": "EPSG:32639", "features": [{"id": "t", "coordinates": [1, 1]}]},
    })
    assert broken["status"] == "blocked"
    assert {"matching_crs", "source_metric_projected_crs", "distance_unit"} <= set(broken["missing"])

    unsupported = operation_preconditions("not_a_gis_operation", {})
    assert unsupported["status"] == "unsupported"


def test_legacy_and_structured_prompt_variants_can_be_compared_on_development_data():
    manifest = json.loads(open("tests/fixtures/backend_intelligence/manifest.json",
                               encoding="utf-8").read())
    scenario = cases_for(manifest, "tuning")["fa"][0]
    legacy = build_request(scenario, "fa", prompt_version="legacy")
    structured = build_request(scenario, "fa", prompt_version="structured")

    assert legacy.state == {"method": scenario["operation"]}
    assert scenario["query"] in legacy.instructions
    assert structured.state["gis_request"]["user_text"] == scenario["query"]
    assert "data" not in structured.state["gis_request"]
    assert scenario["query"] not in structured.instructions
    assert prompt_hash_for("legacy") == "bcb7643613b5de753172ebeedf89c5088d413eae5ba62b5041da2e66ede92bf4"
    assert prompt_hash_for("structured") != prompt_hash_for("legacy")


def test_threshold_selection_uses_tuning_records_and_zero_false_acceptance():
    records = [
        {"selected": "PROCEED", "probability": 0.9, "expected": "PROCEED"},
        {"selected": "ASK_USER", "probability": 0.8, "expected": "ASK_USER"},
        {"selected": "PROCEED", "probability": 0.6, "expected": "ASK_USER"},
    ]

    threshold, status = choose_threshold(records)

    assert threshold == 0.8
    assert status == "selected_from_tuning_only"
    assert action_outcome("PROCEED", 0.6, "ASK_USER", threshold)["abstained"]


def test_wilson_interval_reports_uncertainty_and_empty_denominator():
    assert _wilson(0, 0) is None
    assert _wilson(0, 20)[0] == 0.0
    assert _wilson(20, 20)[1] == 1.0
    low, high = _wilson(3, 10)
    assert 0 < low < 0.3 < high < 1


def test_calibration_reports_raw_confidence_and_sample_count():
    report = _calibration([{"probabilities": {"PROCEED": 0.8, "ASK_USER": 0.2},
                           "selected": "PROCEED", "expected": "ASK_USER"}])
    assert report["calibration_count"] == 1
    assert report["expected_calibration_error_10_bins"] == 0.8


def test_fresh_holdout_has_independent_families_and_minimum_per_language():
    manifest = json.loads(open("tests/fixtures/backend_intelligence/m6-fresh-holdout-v2.json",
                               encoding="utf-8").read())
    split_by_family = {}
    queries_by_split = {"tuning": set(), "holdout": set()}
    for row in manifest["scenarios"]:
        split_by_family.setdefault(row["source_family"], set()).add(row["split"])
        normalized = " ".join(row["query"].casefold().split())
        queries_by_split[row["split"]].add(normalized)
        assert row["source_family"] not in json.dumps(row["input"], ensure_ascii=False)
    assert all(len(splits) == 1 for splits in split_by_family.values())
    assert not (queries_by_split["tuning"] & queries_by_split["holdout"])
    assert manifest["tuning_split_hash"] == split_hash(manifest, "tuning")
    assert manifest["holdout_split_hash"] == split_hash(manifest, "holdout")
    holdout = cases_for(manifest, "holdout")
    assert len(holdout["fa"]) >= 30
    assert len(holdout["en"]) >= 30
    assert all(row["input"] for rows in holdout.values()
               for row in rows if row["expected"]["action"] == "answer")


def test_fresh_holdout_supported_distance_cases_have_complete_inputs():
    manifest = json.loads(open("tests/fixtures/backend_intelligence/m6-fresh-holdout-v4.json",
                               encoding="utf-8").read())
    holdout = cases_for(manifest, "holdout")
    for row in (item for rows in holdout.values() for item in rows):
        if row["operation"] != "distance" or row["expected"]["action"] != "answer":
            continue
        data = row["input"]
        assert data.get("source"), row["id"]
        assert data.get("target"), row["id"]
        assert data.get("distance_unit"), row["id"]
