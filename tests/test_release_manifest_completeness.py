import pytest

from smart_spatial_system.adaptive.release_gates import validate_handoff_manifest


def manifest():
    return {"schema_version": 1,
            "enabled_domains": {"vector": True, "network": True, "raster": True},
            "verified_domains": ["vector", "network", "raster"],
            "limits": ["M6 evaluation pending", "auto-act disabled without admitted profile"],
            "feature_flags": {"adaptive_enabled": True}, "kill_switch": "adaptive_enabled=false",
            "rollback": {"procedure": "disable flag and revert deployment", "owner": "operator"},
            "host_matrix": {
                "local-validation": {"status": "verified", "release_target": False,
                                     "evidence_ref": "M6-runtime-evidence.json"},
                "production-target": {"status": "blocked", "release_target": True,
                                      "reason": "deployment host not selected"},
            },
            "docs": {"operator": "operator-guide.fa.md", "s3geo": "s3geo-integration.fa.md"}}


def test_handoff_lists_enabled_domains_limits_and_rollback():
    assert validate_handoff_manifest(manifest())["complete"] is True
    candidate = manifest()
    candidate["enabled_domains"]["raster"] = False
    candidate["verified_domains"].remove("raster")
    assert validate_handoff_manifest(candidate)["complete"] is True

    candidate = manifest()
    candidate["enabled_domains"]["experimental"] = True
    with pytest.raises(ValueError, match="unverified domain"):
        validate_handoff_manifest(candidate)
    candidate = manifest()
    candidate["rollback"] = {}
    with pytest.raises(ValueError, match="rollback"):
        validate_handoff_manifest(candidate)


def test_handoff_requires_explicit_host_acceptance_rows():
    candidate = manifest()
    del candidate["host_matrix"]
    with pytest.raises(ValueError, match="host matrix"):
        validate_handoff_manifest(candidate)

    candidate = manifest()
    candidate["host_matrix"]["production-target"] = {
        "status": "verified", "release_target": True,
    }
    with pytest.raises(ValueError, match="evidence"):
        validate_handoff_manifest(candidate)


def test_handoff_reports_release_target_verification_separately():
    result = validate_handoff_manifest(manifest())
    assert result["complete"] is True
    assert result["release_targets_verified"] is False
