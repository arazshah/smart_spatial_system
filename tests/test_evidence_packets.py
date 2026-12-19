from smart_spatial_system.adaptive.evidence import build_evidence, provider_projection


def test_repair_sees_relevant_metrics_without_secret_values():
    packet = build_evidence(
        run={"run_id": "r1", "goal_revision": 2, "plan_revision": 3, "context_id": "private"},
        assessments=[{"status": "unknown", "reason_codes": ["crs_unknown"], "metrics": {"missing_count": 4}}],
        profiles=[{"dataset_ref": "ds:v1", "crs": None, "source_url": "postgres://user:password@host/db"}],
        affected_requirements=["distance"],
    )
    projection = provider_projection(packet)
    assert packet.issue_classes == ("crs_unknown",)
    assert packet.unknowns
    assert projection["metrics"]["missing_count"] == 4
    assert "password" not in repr(projection)
    assert "source_url" not in repr(projection)
    assert "context_id" not in repr(projection)


def test_provider_projection_excludes_raw_geometry_and_rejects_unknown_packet_values():
    packet = build_evidence(
        run={"run_id": "r1", "goal_revision": 1, "plan_revision": 1},
        assessments=[{"status": "rejected", "reason_codes": ["geometry_invalid"], "metrics": {"invalid_count": 1}}],
        profiles=[],
        affected_requirements=[],
    )
    projection = provider_projection(packet)
    assert projection["reason_codes"] == ["geometry_invalid"]
    assert "coordinates" not in repr(projection).lower()


def test_provider_projection_keeps_supported_metrics_when_other_metrics_are_internal_only():
    packet = build_evidence(
        run={"run_id": "r2", "goal_revision": 1, "plan_revision": 1},
        assessments=[{"status": "unknown", "reason_codes": ["coverage_unknown"],
                      "metrics": {"missing_count": 2, "internal_debug_value": "private"}}],
        profiles=[],
    )
    projection = provider_projection(packet)
    assert projection["metrics"] == {"missing_count": 2}
    assert "private" not in repr(projection)
