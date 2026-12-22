from datetime import datetime, timezone

from smart_spatial_system.adaptive.provenance import (
    DatasetProvenance,
    assess_temporal_compatibility,
)


def test_old_network_cannot_silently_support_current_access_claim():
    provenance = DatasetProvenance(source="city network", version="2020", license="open",
                                   observed_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
                                   valid_from=datetime(2020, 1, 1, tzinfo=timezone.utc),
                                   valid_to=datetime(2021, 1, 1, tzinfo=timezone.utc),
                                   method="survey")
    result = assess_temporal_compatibility({"as_of": datetime(2026, 1, 1, tzinfo=timezone.utc),
                                            "requires_current": True}, provenance)
    assert result.status == "infeasible"
    assert "source_expired" in result.reasons


def test_unknown_observation_time_is_explicit_not_inferred_from_version():
    provenance = DatasetProvenance(source="network", version="2026", license=None,
                                   observed_at=None, valid_from=None, valid_to=None, method=None)
    result = assess_temporal_compatibility({"as_of": datetime(2026, 1, 1, tzinfo=timezone.utc),
                                            "requires_current": True}, provenance)
    assert result.status == "unknown"
    assert "observation_time_unknown" in result.reasons


def test_incomparable_validity_timezone_is_unknown_not_an_exception():
    provenance = DatasetProvenance(source="network", version="v1", license="open",
                                   observed_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
                                   valid_from=None, valid_to=datetime(2027, 1, 1), method="survey")
    result = assess_temporal_compatibility({"as_of": datetime(2026, 6, 1, tzinfo=timezone.utc),
                                            "requires_current": True}, provenance)
    assert result.status == "unknown"
    assert "validity_timezone_incomparable" in result.reasons


def test_provenance_wire_round_trip_preserves_observed_and_validity_times():
    from smart_spatial_system.adaptive.provenance import provenance_from_wire

    original = DatasetProvenance("roads", "v4", "open", datetime(2026, 1, 1, tzinfo=timezone.utc),
                                 datetime(2026, 1, 1, tzinfo=timezone.utc),
                                 datetime(2027, 1, 1, tzinfo=timezone.utc), "survey")
    restored = provenance_from_wire(original.to_wire())
    assert restored == original


def test_adaptive_preflight_blocks_current_claim_without_source_timestamps(tmp_path):
    from orchestrator.capability_registry import CapabilityRegistry
    from smart_spatial_system.adaptive.context import DataContextService
    from smart_spatial_system.adaptive.controller import AdaptiveRunService
    from smart_spatial_system.adaptive.datasets import DatasetRegistry
    from smart_spatial_system.adaptive.store import SQLiteRunStore

    registry = DatasetRegistry(tmp_path / "datasets", scope="tenant-a")
    ref = registry.register("roads", [], schema_ref="s", provenance_ref="roads:v1",
                            provenance={"source": "municipal roads", "version": "v1"})
    service = AdaptiveRunService(SQLiteRunStore(tmp_path / "runs.db", "tenant-a"),
                                 CapabilityRegistry.from_plugin_modules([]),
                                 tmp_path / "artifacts", "tenant-a",
                                 data_context=DataContextService(dataset_registry=registry))
    run = {"goal": {"measurement": {"requires_current": True, "as_of": "2026-01-01T00:00:00+00:00"}}}
    result = service._assess_requested_time(run, {"roads": {"dataset_ref": ref.to_wire()}})
    assert result["status"] == "unknown"
    assert "observation_time_unknown" in result["reason_codes"]
