import pytest

from smart_spatial_system.adaptive.datasets import DatasetRegistry, DatasetSource


def test_large_reference_is_not_materialized_in_run_payload(tmp_path):
    registry = DatasetRegistry(tmp_path, scope="tenant-a")
    rows = [{"type": "Feature", "geometry": None, "properties": {"id": i}}
            for i in range(5000)]
    ref = registry.register("large", rows, schema_ref="schema:1", provenance_ref="source:1")
    payload = {"dataset": ref.to_wire()}
    assert len(str(payload)) < 500
    assert ref.version == 1
    first = registry.read_batch(ref, cursor=0, limit=128)
    assert len(first.features) == 128
    assert first.next_cursor == 128
    with pytest.raises(ValueError, match="scope"):
        DatasetRegistry(tmp_path, scope="tenant-b").resolve_dataset(ref.to_wire())


def test_batch_cursor_cannot_claim_a_position_beyond_snapshot(tmp_path):
    registry = DatasetRegistry(tmp_path, scope="tenant-a")
    ref = registry.register("small", [{"type": "Feature", "geometry": None,
                                       "properties": {"id": 1}}],
                            schema_ref="schema:1", provenance_ref="source:1")
    with pytest.raises(ValueError, match="cursor"):
        registry.read_batch(ref, cursor=2)


def test_service_keeps_large_dataset_reference_out_of_run_payload(tmp_path):
    from orchestrator.capability_registry import CapabilityRegistry
    from smart_spatial_system.adaptive.context import DataContextService
    from smart_spatial_system.adaptive.controller import AdaptiveRunService
    from smart_spatial_system.adaptive.store import SQLiteRunStore

    registry = DatasetRegistry(tmp_path / "datasets", scope="tenant-a")
    ref = registry.register("sites", ({"type": "Feature", "geometry": None,
                                       "properties": {"value": i}} for i in range(10000)),
                            schema_ref="schema:1", provenance_ref="source:1")
    assert hasattr(DataContextService, "prepare")
    context = DataContextService(dataset_registry=registry)
    service = AdaptiveRunService(SQLiteRunStore(tmp_path / "runs.db", "tenant-a"),
                                 CapabilityRegistry.from_plugin_modules(["plugins.spatial_query_filter"]),
                                 tmp_path / "artifacts", "tenant-a", data_context=context)
    run = service.submit("filter sites", {"sites": {"dataset_ref": ref.to_wire()}},
                         query_spec={"raw_query": "filter sites", "goal": "filter_sites",
                                     "entities": [{"ref": "sites", "kind": "vector"}],
                                     "operations": [{"op": "filter_attribute", "inputs": {"vector": "sites"},
                                                     "params": {"where": {"field": "value", "op": "gt", "value": 10}},
                                                     "output": "filtered"}],
                                     "outputs": [{"kind": "vector", "source": "filtered"}]})
    assert len(str(run["payload"])) < 2000
    assert "features" not in str(run["payload"])
    run = service.process_next(run["run_id"])
    run = service.process_next(run["run_id"])
    run = service.process_next(run["run_id"])
    assert run["state"] == "succeeded"
    result = service.result(run["run_id"])
    assert result["success"] is True
    uncertainty = result["steps"][0]["uncertainty"]
    assert set(uncertainty["dimensions"]) == {"understanding", "data", "method", "computation"}
    assert uncertainty["dimensions"]["data"]["status"] == "quantified"
    assert uncertainty["provider_confidence"] is None
    assert result["node_outputs"]["filtered"]["features"]
    assert all(feature["properties"]["value"] > 10
               for feature in result["node_outputs"]["filtered"]["features"])


def test_service_rejects_registry_for_another_context(tmp_path):
    from orchestrator.capability_registry import CapabilityRegistry
    from smart_spatial_system.adaptive.context import DataContextService
    from smart_spatial_system.adaptive.controller import AdaptiveRunService
    from smart_spatial_system.adaptive.store import SQLiteRunStore

    registry = DatasetRegistry(tmp_path / "datasets", scope="tenant-a")
    with pytest.raises(ValueError, match="scope"):
        AdaptiveRunService(SQLiteRunStore(tmp_path / "runs.db", "tenant-b"),
                           CapabilityRegistry.from_plugin_modules(["plugins.spatial_query_filter"]),
                           tmp_path / "artifacts", "tenant-b",
                           data_context=DataContextService(dataset_registry=registry))


def test_small_inline_and_trusted_source_are_registered(tmp_path):
    from smart_spatial_system.adaptive.context import DataContextService

    registry = DatasetRegistry(tmp_path / "datasets", scope="tenant-a")
    feature_collection = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": None, "properties": {"id": 1}}]}
    calls = []
    def trusted_resolver(name, reference):
        calls.append((name, reference))
        return feature_collection
    context = DataContextService(trusted_resolver, dataset_registry=registry)
    prepared = context.prepare({"inline": feature_collection,
                                "external": {"source_ref": "opaque"}})
    assert prepared["inline"]["type"] == "FeatureCollection"
    assert prepared["external"]["type"] == "FeatureCollection"
    assert calls == [("external", {"source_ref": "opaque"})]
    assert registry.latest("inline").count == 1
    assert registry.latest("external").count == 1
    assert registry.latest("external").provenance_ref == "source:resolved"


def test_registry_enforces_dataset_resource_limits_and_cleans_temporary_file(tmp_path):
    registry = DatasetRegistry(tmp_path, scope="tenant-a", max_features=1, max_bytes=1024)
    rows = [{"type": "Feature", "geometry": None, "properties": {"id": i}}
            for i in range(2)]
    with pytest.raises(ValueError, match="feature limit"):
        registry.register("too-many", rows, schema_ref="schema:1", provenance_ref="source:1")
    assert not list(tmp_path.glob(".dataset-*"))


def test_registry_enforces_aggregate_snapshot_storage_budget(tmp_path):
    registry = DatasetRegistry(tmp_path, scope="tenant-a", max_bytes=250,
                               max_storage_bytes=250)
    registry.register("one", [{"type": "Feature", "geometry": None,
                                "properties": {"id": "x" * 80}}],
                      schema_ref="s", provenance_ref="p")
    with pytest.raises(ValueError, match="storage budget"):
        registry.register("two", [{"type": "Feature", "geometry": None,
                                  "properties": {"id": "y" * 80}}],
                          schema_ref="s", provenance_ref="p")


def test_batch_validates_only_its_integrity_chunk_before_returning(tmp_path, monkeypatch):
    registry = DatasetRegistry(tmp_path, scope="tenant-a", integrity_chunk_bytes=1800)
    rows = [{"type": "Feature", "geometry": None, "properties": {"id": i, "padding": "x" * 400}}
            for i in range(12)]
    ref = registry.register("large", rows, schema_ref="s", provenance_ref="p")
    chunks = registry._chunks(ref)
    assert len(chunks) > 1
    reads = []
    original = registry._read_chunk
    def counted(*args):
        reads.append(args[1])
        return original(*args)
    monkeypatch.setattr(registry, "_read_chunk", counted)
    assert len(registry.read_batch(ref, cursor=0, limit=1).features) == 1
    assert reads == [chunks[0][2]]


def test_iterator_rejects_modified_chunk_before_yielding_its_features(tmp_path):
    registry = DatasetRegistry(tmp_path, scope="tenant-a", integrity_chunk_bytes=900)
    rows = [{"type": "Feature", "geometry": None, "properties": {"id": i, "padding": "x" * 200}}
            for i in range(10)]
    ref = registry.register("large", rows, schema_ref="s", provenance_ref="p")
    chunk = registry._chunks(ref)[0]
    path = registry._path(ref.content_hash)
    with path.open("r+b") as stream:
        stream.seek(chunk[2])
        original = stream.read(1)
        stream.seek(chunk[2])
        stream.write(b"z" if original != b"z" else b"y")
    iterator = registry.iter_features(ref)
    with pytest.raises(ValueError, match="chunk integrity"):
        next(iterator)


def test_execution_port_consumes_dataset_through_bounded_batches(tmp_path):
    from smart_spatial_system.adaptive.execution import StepExecutionPort

    registry = DatasetRegistry(tmp_path, scope="tenant-a")
    ref = registry.register("large", ({"type": "Feature", "geometry": None,
                                        "properties": {"id": i}} for i in range(5)),
                            schema_ref="s", provenance_ref="p")
    batches = list(StepExecutionPort.iter_dataset_batches(ref, dataset_registry=registry, batch_size=2))
    assert [len(batch["features"]) for batch in batches] == [2, 2, 1]
    assert [feature["properties"]["id"] for batch in batches for feature in batch["features"]] == list(range(5))


def test_registry_rolls_back_new_snapshot_when_metadata_commit_fails(tmp_path, monkeypatch):
    registry = DatasetRegistry(tmp_path, scope="tenant-a")
    def fail(_value):
        raise RuntimeError("injected metadata failure")
    monkeypatch.setattr(registry, "_safe_provenance", fail)
    feature = {"type": "Feature", "geometry": None, "properties": {"id": 1}}
    with pytest.raises(RuntimeError, match="metadata failure"):
        registry.register("atomic", [feature], schema_ref="s", provenance_ref="p")
    assert not list(tmp_path.glob("*.jsonl"))
    assert not list(tmp_path.glob(".dataset-*"))


def test_registry_rejects_secret_bearing_provenance_references_and_redacts_urls(tmp_path):
    registry = DatasetRegistry(tmp_path, scope="tenant-a")
    feature = {"type": "Feature", "geometry": None, "properties": {"id": 1}}
    with pytest.raises(ValueError, match="provenance reference"):
        registry.register("unsafe", [feature], schema_ref="s", provenance_ref="source?token=abc")
    ref = registry.register("safe", [feature], schema_ref="s", provenance_ref="source:v1",
                            provenance={"source": "https://example.test/data?api_key=abc",
                                        "version": "v1"})
    assert registry.provenance(ref)["source"] is None
    ref = registry.register("query-token", [feature], schema_ref="s", provenance_ref="source:v2",
                            provenance={"source": "https://example.test/data?client_secret=abc"})
    assert registry.provenance(ref)["source"] is None
    ref = registry.register("dsn", [feature], schema_ref="s", provenance_ref="source:v3",
                            provenance={"source": "host=db password=secret"})
    assert registry.provenance(ref)["source"] is None


def test_legacy_batch_fallback_obeys_byte_limit(tmp_path):
    import sqlite3

    registry = DatasetRegistry(tmp_path, scope="tenant-a")
    ref = registry.register("legacy", [{"type": "Feature", "geometry": None,
                                         "properties": {"id": "x" * 100}}],
                            schema_ref="s", provenance_ref="p")
    with sqlite3.connect(registry.db_path) as db:
        db.execute("DELETE FROM dataset_chunks WHERE id=?", (ref.id,))
    registry.max_batch_bytes = 16
    with pytest.raises(ValueError, match="batch byte limit"):
        registry.read_batch(ref, cursor=0, limit=1)


def test_trusted_stream_source_is_registered_without_feature_collection_materialization(tmp_path):
    from smart_spatial_system.adaptive.context import DataContextService

    registry = DatasetRegistry(tmp_path, scope="tenant-a")
    rows = ({"type": "Feature", "geometry": None, "properties": {"id": i}}
            for i in range(1200))
    source = DatasetSource(rows, "source-schema:v2", "city-network:v2",
                           {"crs": "EPSG:4326", "geometry_type": "Point"},
                           {"source": "city network", "version": "v2", "license": "open data",
                            "observed_at": "2026-01-01T00:00:00+00:00", "valid_from": None,
                            "valid_to": None, "method": "municipal survey"})
    context = DataContextService(lambda _name, _ref: source, dataset_registry=registry)
    prepared = context.prepare({"network": {"source_ref": "opaque"}})
    ref = registry.resolve_dataset(prepared["network"]["dataset_ref"])
    assert ref.count == 1200
    assert ref.schema_ref == "source-schema:v2"
    assert registry.provenance(ref)["version"] == "v2"
    assert registry.metadata(ref)["crs"] == "EPSG:4326"


def test_context_profile_uses_quality_profile_for_dataset_reference(tmp_path):
    from smart_spatial_system.adaptive.context import DataContextService

    registry = DatasetRegistry(tmp_path, scope="tenant-a")
    ref = registry.register("sites", [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [1, 2]},
         "properties": {"risk": None}},
        {"type": "Feature", "geometry": None, "properties": {}},
    ], schema_ref="schema:1", provenance_ref="source:1")
    context = DataContextService(dataset_registry=registry, profile_policy={"mode": "exact"})
    profile = context.profile({"sites": {"dataset_ref": ref.to_wire()}})
    layer = profile["layers"][0]
    assert layer["fields"] == ["risk"]
    assert layer["quality"]["null_counts"]["risk"] == 1
    assert layer["quality"]["missing_counts"]["risk"] == 1
    assert layer["quality"]["geometry_types"] == ["Point"]
