from smart_spatial_system.adaptive.datasets import DatasetRegistry
from smart_spatial_system.adaptive.profiling import profile_dataset


def test_sampled_profile_never_claims_full_coverage(tmp_path):
    registry = DatasetRegistry(tmp_path, scope="tenant-a")
    features = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [i, 0]},
                 "properties": {"id": i, "value": i}} for i in range(100)]
    features[0]["geometry"] = None
    ref = registry.register("sites", features, schema_ref="schema:1", provenance_ref="source:1")
    profile = profile_dataset(ref, registry, {"mode": "sample", "sample_size": 10, "seed": 7})
    assert profile is not None
    assert profile.mode == "sample"
    assert profile.examined_count == 10
    assert profile.scanned_count == 100
    assert profile.total_count == 100
    assert profile.full_coverage is False
    assert profile.invalid_geometry_count >= 0
    assert profile.quality_certainty == "sampled"


def test_exact_profile_reports_invalid_geometry_and_missingness(tmp_path):
    registry = DatasetRegistry(tmp_path, scope="tenant-a")
    rows = [{"type": "Feature", "geometry": None, "properties": {"id": 1, "risk": None}},
            {"type": "Feature", "geometry": {"type": "Point", "coordinates": [1, 2]},
             "properties": {"id": 1, "risk": 5}}]
    ref = registry.register("sites", rows, schema_ref="schema:1", provenance_ref="source:1")
    profile = profile_dataset(ref, registry, {"mode": "exact"})
    assert profile is not None
    assert profile.invalid_geometry_count == 1
    assert profile.duplicate_identity_count == 1
    assert profile.null_counts["risk"] == 1
    assert profile.full_coverage is True


def test_profile_reports_geometry_precision_and_does_not_infer_coverage_from_extent(tmp_path):
    registry = DatasetRegistry(tmp_path, scope="tenant-a")
    rows = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [1.234, 2.5]},
             "properties": {"id": 1}},
            {"type": "Feature", "geometry": None, "properties": {"id": 2}}]
    ref = registry.register("sites", rows, schema_ref="schema:1", provenance_ref="source:1")
    profile = profile_dataset(ref, registry, {"mode": "exact"})
    assert hasattr(profile, "coordinate_decimal_places")
    assert profile.coordinate_decimal_places == 3
    assert profile.valid_geometry_count == 1
    assert profile.extent == (1.234, 2.5, 1.234, 2.5)
    assert profile.coverage_status == "unknown_study_area_missing"


def test_malformed_geometry_is_counted_without_stopping_profile(tmp_path):
    registry = DatasetRegistry(tmp_path, scope="tenant-a")
    ref = registry.register("sites", [{"type": "Feature", "geometry": {"coordinates": [1, 2]},
                                       "properties": {"id": 1}}],
                            schema_ref="schema:1", provenance_ref="source:1")
    profile = profile_dataset(ref, registry, {"mode": "exact"})
    assert profile.invalid_geometry_count == 1
    assert profile.valid_geometry_count == 0


def test_empty_dataset_can_be_profiled_exactly(tmp_path):
    registry = DatasetRegistry(tmp_path, scope="tenant-a")
    ref = registry.register("empty", [], schema_ref="s", provenance_ref="p")
    profile = profile_dataset(ref, registry, {"mode": "exact"})
    assert profile.total_count == profile.examined_count == 0
    assert profile.full_coverage is True
    assert profile.coverage_status == "unknown_study_area_missing"


def test_exact_profile_distinguishes_absent_fields_from_explicit_null(tmp_path):
    registry = DatasetRegistry(tmp_path, scope="tenant-a")
    rows = [
        {"type": "Feature", "geometry": None, "properties": {"id": 1, "risk": None}},
        {"type": "Feature", "geometry": None, "properties": {"id": 2}},
    ]
    ref = registry.register("sites", rows, schema_ref="schema:1", provenance_ref="source:1")
    profile = profile_dataset(ref, registry, {"mode": "exact"})
    assert profile.null_counts["risk"] == 1
    assert profile.missing_counts["risk"] == 1


def test_exact_profile_uses_disk_backed_identity_deduplication(tmp_path):
    registry = DatasetRegistry(tmp_path, scope="tenant-a")
    rows = [{"type": "Feature", "geometry": None, "properties": {"id": i}}
            for i in range(40)]
    ref = registry.register("sites", rows, schema_ref="schema:1", provenance_ref="source:1")
    profile = profile_dataset(ref, registry, {"mode": "exact", "identity_memory_limit": 8})
    assert profile.duplicate_identity_count == 0
    assert profile.identity_storage == "disk"
