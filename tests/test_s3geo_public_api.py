"""Stable public import surface exposed through the s3geo shortcut."""

import subprocess
import sys

import pytest

import orchestrator
import orchestrator.planning as planning
import s3geo


def test_s3geo_reexports_orchestrator_and_planning_public_names_by_identity():
    expected = (*orchestrator.__all__, *planning.__all__)

    for name in expected:
        assert name in s3geo.__all__
        assert getattr(s3geo, name) is getattr(orchestrator, name, getattr(planning, name, None))


def test_s3geo_exposes_stable_backend_namespaces():
    import smart_spatial_system.adaptive as adaptive_source
    import smart_spatial_system.adaptive.storage as storage_source

    assert s3geo.orchestrator is orchestrator
    assert s3geo.planning is planning
    assert s3geo.adaptive.__name__ == "s3geo.adaptive"
    assert s3geo.storage.__name__ == "s3geo.storage"
    assert s3geo.adaptive.AnalysisApplication is adaptive_source.application.AnalysisApplication
    assert s3geo.adaptive.DecisionRequest is adaptive_source.providers.DecisionRequest
    assert s3geo.storage.SQLiteRunStore is storage_source.SQLiteRunStore
    assert s3geo.storage.ObjectArtifactStore is storage_source.artifacts.ObjectArtifactStore


def test_s3geo_namespaces_support_normal_dotted_imports():
    from s3geo.adaptive import JevDecisionProvider
    from s3geo.orchestrator import CapabilityRegistry
    from s3geo.planning import DeterministicPlanner
    from s3geo.storage import SQLiteRunStore

    assert JevDecisionProvider is s3geo.JevDecisionProvider
    assert CapabilityRegistry is s3geo.CapabilityRegistry
    assert DeterministicPlanner is s3geo.DeterministicPlanner
    assert SQLiteRunStore is s3geo.SQLiteRunStore


def test_s3geo_root_reexports_adaptive_and_storage_public_names():
    for module in (s3geo.adaptive, s3geo.storage):
        for name in module.__all__:
            assert name in s3geo.__all__
            assert getattr(s3geo, name) is getattr(module, name)


def test_s3geo_adaptive_facade_covers_stable_runtime_and_domain_capabilities():
    expected = {
        "acceptance": ("AcceptanceContract", "assess_coverage"),
        "provenance": ("DatasetProvenance", "assess_temporal_compatibility"),
        "datasets": ("DatasetRegistry", "DataContextService"),
        "execution": ("StepExecutionPort", "PrivateArtifactStore"),
        "workers": ("WorkerSupervisor", "TerminationReceipt"),
        "reproducibility": ("create_manifest", "replay_computational"),
        "semantic_binding": ("bind_data", "LayerBinding"),
        "evidence": ("build_evidence", "provider_projection"),
        "network": ("register_network_methods", "validate_network_result"),
        "raster": ("register_raster_methods", "validate_raster_result"),
        "filtering": ("validate_filter",),
        "distance": ("validate_distance",),
        "ranking": ("validate_ranking", "weight_sensitivity"),
        "release_gates": ("verify_release_candidate", "validate_handoff_manifest"),
    }
    for names in expected.values():
        for name in names:
            assert name in s3geo.adaptive.__all__
            assert callable(getattr(s3geo.adaptive, name)) or isinstance(
                getattr(s3geo.adaptive, name), type
            )
            assert getattr(s3geo, name) is getattr(s3geo.adaptive, name)


def test_s3geo_all_is_complete_and_contains_no_private_names():
    assert "derive_input_data_extent" in s3geo.__all__
    assert "query_spec_to_dict" in s3geo.__all__
    assert all(hasattr(s3geo, name) for name in s3geo.__all__)
    assert all(not name.startswith("_") for name in s3geo.__all__)
    assert len(s3geo.__all__) == len(set(s3geo.__all__))


def test_s3geo_star_import_contains_every_declared_public_name():
    namespace = {}
    exec("from s3geo import *", namespace)
    assert all(name in namespace for name in s3geo.__all__)


def test_import_s3geo_does_not_eagerly_import_adaptive_runtime():
    code = """
import sys
import s3geo
assert 'smart_spatial_system.adaptive.controller' not in sys.modules
assert 'smart_spatial_system.adaptive.providers' not in sys.modules
"""
    result = subprocess.run(
        [sys.executable, "-c", code],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_s3geo_registry_remains_the_dynamic_plugin_entry_point():
    registry = s3geo.registry()
    assert callable(registry.resolve("buffer_vector_features").callable)


def test_s3geo_validator_and_store_facades_execute_public_operations(tmp_path):
    from s3geo.adaptive import validate_ranking
    from s3geo.storage import SQLiteRunStore

    assessment = validate_ranking({
        "source": {"features": [
            {"type": "Feature", "geometry": None, "properties": {"score": 1}},
            {"type": "Feature", "geometry": None, "properties": {"score": 3}},
        ]},
        "output": {"features": [
            {"type": "Feature", "geometry": None, "properties": {"score": 3}},
            {"type": "Feature", "geometry": None, "properties": {"score": 1}},
        ]},
        "score_field": "score", "descending": True, "missing_policy": "last",
    })
    assert assessment.outcome == "passed"

    store = SQLiteRunStore(tmp_path / "s3geo.db", "public-api-context")
    run = store.create_run({"query": "public API behavior"})
    assert store.get_run(run["run_id"])["context_id"] == "public-api-context"


def test_s3geo_scoped_cache_default_memory_store_round_trips_public_artifact():
    cache = s3geo.ScopedCache()
    artifact = {"context_id": "ctx", "sha256": "a" * 64}
    cache.put("cache-key", scope_id="ctx", acl_revision=1, data_hash="data-v1",
              artifact_ref=artifact)
    assert cache.get("cache-key", scope_id="ctx", acl_revision=1,
                     data_hash="data-v1", authorized=True) == artifact


@pytest.mark.parametrize("name", ["adaptive", "storage", "orchestrator", "planning"])
def test_s3geo_namespaces_are_in_star_exports(name):
    assert name in s3geo.__all__
