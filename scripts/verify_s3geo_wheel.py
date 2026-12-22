"""Behavioral smoke checks for a freshly installed S3Geo wheel.

Run this file by absolute path from outside the checkout with the target venv's
Python so every import resolves through the installed wheel.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import s3geo

assert importlib.util.find_spec("mcp") is None, "wheel smoke environment must omit optional MCP extra"
assert "mcp" not in sys.modules


def point(x, y, **properties):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [x, y]},
            "properties": properties}


def run():
    checked = []

    # Full legacy query facade with a scripted planner response; no remote model call.
    query_spec = {
        "raw_query": "buffer the sites by 100 meters", "goal": "buffer_sites",
        "entities": [{"ref": "sites", "kind": "vector"}],
        "operations": [{"op": "buffer", "inputs": {"vector": "sites"},
                        "params": {"distance": 100, "engine": "python"},
                        "output": "buffered_sites"}],
        "outputs": [{"kind": "vector_layer", "source": "buffered_sites", "config": {}}],
    }
    factory = s3geo.OpenAICompatibleLLMClient
    s3geo.OpenAICompatibleLLMClient = lambda: s3geo.StaticLLMClient(json.dumps(query_spec))
    try:
        query_result = s3geo.query(query_spec["raw_query"], layers={"sites": {
            "type": "FeatureCollection", "features": [point(500000, 3950000, id="site-1")],
            "metadata": {"crs": "EPSG:32639"}}})
    finally:
        s3geo.OpenAICompatibleLLMClient = factory
    assert query_result.operations == ["buffer"] and len(query_result.output.features) == 1
    checked.append("query-facade-with-scripted-provider")

    # Planning and orchestration.
    spec = s3geo.QuerySpec(
        raw_query="buffer the stops", goal="create stop buffers",
        entities=[s3geo.EntitySpec(ref="stops", kind="vector")],
        operations=[s3geo.OperationSpec(op="buffer", inputs={"vector": "stops"},
                                         params={"distance": 100, "units": "meters"},
                                         output="buffered")],
        outputs=[s3geo.OutputSpec(kind="vector", source="buffered")],
    )
    plan = s3geo.DeterministicPlanner().build(spec)
    assert len(plan.nodes) == 1 and plan.output_nodes
    plan_result = s3geo.DagExecutor(
        s3geo.RegistryCapabilityResolver(s3geo.registry())
    ).execute(plan, initial_inputs={"stops": {
        "type": "FeatureCollection", "features": [point(500000, 3950000)],
        "metadata": {"crs": "EPSG:32639"}}})
    assert plan_result.success and len(plan_result.outputs["buffered"].features) == 1
    checked.append("planning-and-dag-orchestration")

    fc = {"type": "FeatureCollection", "features": [point(500000, 3950000, id="a", score=2),
                                                          point(500100, 3950000, id="b", score=8)],
          "metadata": {"crs": "EPSG:32639"}}
    registry = s3geo.registry()
    buffered = registry.resolve("buffer_vector_features").callable(
        fc, distance=100, units="meters")
    assert len(buffered.features) == 2
    checked.append("vector-plugin-execution")

    # Optional plugins remain discoverable but fail clearly when extras are absent.
    optional_failures = (
        ("aggregate_to_h3", {"points": {"type": "FeatureCollection", "features": [
            point(51.4, 35.7)]}, "resolution": 8}, "h3 package"),
        ("load_local_raster", {"path": "/tmp/not-read-because-rasterio-is-optional.tif"}, "rasterio"),
        ("fetch_postgis_layer", {"table": "roads", "dsn": "postgresql://127.0.0.1/unused"},
         "requires 'psycopg'"),
    )
    for capability, arguments, dependency in optional_failures:
        try:
            registry.resolve(capability).callable(**arguments)
        except Exception as exc:
            assert dependency in str(exc), (capability, type(exc).__name__, str(exc))
        else:
            raise AssertionError(f"{capability} must fail clearly without its optional extra")
    pdf = registry.resolve("render_pdf").callable({
        "meta": {"title": "wheel smoke"},
        "summary": {"total_count": 0, "top_score": 0.0, "avg_score": 0.0, "top_name": ""},
        "table": [], "map_layers": [], "spec": {},
    }, save_to_disk=False)
    assert pdf.success is False and any("weasyprint" in item.lower() for item in pdf.errors)
    checked.append("optional-raster-h3-postgis-pdf-errors")

    source = {"features": [point(0, 0, id="a", score=1), point(10, 0, id="b", score=3)]}
    selected = {"features": [source["features"][1]]}
    assert s3geo.validate_filter({"source": source, "output": selected,
                                  "where": {"field": "score", "op": "gt", "value": 2}}).outcome == "passed"
    checked.append("filter-validation")
    nearest = {"features": [{**source["features"][0], "properties": {
        **source["features"][0]["properties"], "_nearest_distance": 5, "_target_index": 0}}]}
    assert s3geo.validate_distance({"source": {"features": [source["features"][0]]},
                                    "target": {"features": [point(3, 4, id="t")]},
                                    "output": nearest}).outcome == "passed"
    checked.append("distance-validation")
    ranked = {"features": [source["features"][1], source["features"][0]]}
    assert s3geo.validate_ranking({"source": source, "output": ranked,
                                   "score_field": "score", "descending": True,
                                   "missing_policy": "last"}).outcome == "passed"
    checked.append("ranking-validation")

    # Network and raster domain acceptance use public domain adapters.
    network = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "LineString", "coordinates": [[0, 0], [100, 0]]},
         "properties": {}}],
        "metadata": {"crs": "EPSG:3857", "network": {"graph_version": "roads-v1",
        "cost_unit": "m", "directed": False, "coverage": "complete"}}}
    route = registry.resolve("find_shortest_path").callable(network, [0, 0], [100, 0])
    node = s3geo.DagNode(id="route", capability_name="find_shortest_path", inputs={}, produces="vector",
                         metadata={"logical_op": "network_distance"})
    assessment = s3geo.validate_network_result(node, {"network": network, "origin": [0, 0],
        "destination": [100, 0]}, route, {"measurement": {"method": "network_distance"}})
    assert assessment["status"] == "passed"
    checked.append("network-routing-and-validation")
    provenance = {"sensor": "fixture", "product": "surface-reflectance", "radiometry": "surface_reflectance",
        "acquisition_date": "2026-06-01", "crs": "EPSG:32631", "grid_id": "grid-1", "width": 2,
        "height": 2, "sources": ["fixture-v1"], "bands": [
            {"role": "red", "index": 1, "wavelength_nm": 660, "scale": .0001, "offset": 0,
             "nodata": -9999, "grid_id": "grid-1", "units": "reflectance"},
            {"role": "nir", "index": 2, "wavelength_nm": 865, "scale": .0001, "offset": 0,
             "nodata": -9999, "grid_id": "grid-1", "units": "reflectance"}],
        "quality": {"status": "provided", "source": "qa-v1", "cloud_shadow_mask_applied": True}}
    raster_kwargs = {"method_id": "ndvi", "provenance": provenance}
    raster = {"metadata": {"method_id": "ndvi", "method_version": "1.0.0", "provenance": provenance,
        "nodata": -9999, "statistics": {"valid_pixels": 3, "total_pixels": 4}, "crs": "EPSG:32631"},
        "data": [[.1, .2], [.3, -9999]]}
    raster_node = s3geo.DagNode(id="r", capability_name="calculate_scientific_index", inputs={},
        produces="raster", metadata={"logical_op": "calculate_scientific_index"})
    assert s3geo.validate_raster_result(raster_node, raster_kwargs, raster,
        {"measurement": {"method": "ndvi"}})["status"] == "passed"
    checked.append("raster-provenance-and-validation")

    # Acceptance, provenance, datasets, semantic binding, evidence, and replay.
    contract = s3geo.AcceptanceContract(goal_id="goal", revision=1, bindings={})
    assert s3geo.assess_coverage(contract, []) == {}
    checked.append("acceptance-coverage")
    manifest = s3geo.create_manifest({"plugin": "v1"}, seed=9, environment={}, data_hashes=[], config={})
    assert s3geo.replay(manifest, {"plugin": "v1"})["status"] == "replayable"
    checked.append("provenance-and-replay")
    with tempfile.TemporaryDirectory() as temp:
        datasets = s3geo.DatasetRegistry(Path(temp) / "datasets", scope="wheel-test")
        ref = datasets.register("stops", fc["features"], schema_ref="schema-v1", provenance_ref="source-v1")
        assert len(list(datasets.iter_features(ref))) == 2
    checked.append("dataset-registry")
    bound = s3geo.bind_data({"fields": [{"concept": "population", "aliases": ["pop"]}]},
        [{"dataset_id": "places", "fields": ["pop"]}],
        {"fields": [{"layer": "places", "name": "pop", "aliases": ["population"], "unit": "people"}]})
    assert bound.status == "bound"
    checked.append("semantic-binding")
    evidence = s3geo.build_evidence({"run_id": "r1"}, [{"status": "passed", "metrics": {"feature_count": 2}}], [])
    assert evidence.metrics["feature_count"] == 2
    checked.append("evidence-aggregation")

    # Run persistence and object artifact behavior.
    with tempfile.TemporaryDirectory() as temp:
        store = s3geo.SQLiteRunStore(Path(temp) / "runs.db", "ctx")
        run_record = store.create_run({"query": "smoke"})
        assert store.get_run(run_record["run_id"])["context_id"] == "ctx"
    checked.append("sqlite-run-storage")
    cache = s3geo.ScopedCache()
    artifact_ref = {"context_id": "ctx", "sha256": "a" * 64}
    cache.put("k", scope_id="ctx", acl_revision=1, data_hash="d1", artifact_ref=artifact_ref)
    assert cache.get("k", scope_id="ctx", acl_revision=1, data_hash="d1",
                     authorized=True) == artifact_ref
    checked.append("scoped-cache")
    budget = s3geo.BudgetLedger(Path(tempfile.mkdtemp()) / "budget.db")
    budget.reserve("ctx", "r1", 0.1, max_invocations=1, max_cost=1.0)
    checked.append("budget-ledger")

    class MemoryObjects:
        def __init__(self): self.items = {}
        def put_object(self, **kw): self.items[kw["Key"]] = (kw["Body"], kw["Metadata"])
        def get_object(self, **kw):
            body, _ = self.items[kw["Key"]]
            return {"Body": SimpleNamespace(read=lambda: body)}

    client = MemoryObjects()
    artifacts = s3geo.ObjectArtifactStore(client, "bucket", scope_id="ctx")
    artifact = artifacts.put(b"artifact")
    assert artifacts.get(artifact) == b"artifact"
    checked.append("object-artifact-integrity")

    # Worker, scheduler, telemetry, release handoff.
    supervisor = s3geo.WorkerSupervisor(max_workers=1)
    handle = supervisor.start(lambda: 42, attempt_id="wheel-check", limits=s3geo.ResourceLimits())
    assert supervisor.result(handle, timeout=10) == 42
    checked.append("worker-lifecycle")
    scheduler = s3geo.Scheduler(per_context_cap=1)
    assert scheduler.enqueue("ctx", "run-1")["accepted"] is True
    checked.append("durable-scheduler")
    safe_events = []
    telemetry = s3geo.SafeTelemetry(safe_events.append)
    telemetry.record_transition({"run_id": "r1", "stage": "done", "status": "ok"})
    assert safe_events[0]["status"] == "ok"
    checked.append("telemetry-allowlist")
    handoff = {"schema_version": 1, "enabled_domains": {"vector": True}, "verified_domains": ["vector"],
        "limits": ["local-only"], "host_matrix": {"staging": {"release_target": True,
            "status": "pending", "reason": "host not assigned"}}, "feature_flags": {"auto_act": False},
        "kill_switch": "AUTO_ACT=false", "rollback": {"procedure": "restore previous image", "owner": "operator"},
        "docs": {"operator": "operator.md", "s3geo": "S3GEO_PUBLIC_API.md"}}
    assert s3geo.validate_handoff_manifest(handoff)["complete"] is True
    checked.append("release-handoff-validation")

    # Full authorized AnalysisApplication lifecycle using only public APIs.
    with tempfile.TemporaryDirectory() as temp:
        scope, principal = "wheel-context", "wheel-user"
        run_service = s3geo.AdaptiveRunService(
            s3geo.SQLiteRunStore(Path(temp) / "application-runs.db", scope),
            s3geo.registry(), Path(temp) / "artifacts", scope,
        )
        run_service.action_authorizer = s3geo.AdaptiveAuthorizer({
            principal: {scope: {"execute", "read", "export"}}
        })
        application = s3geo.AnalysisApplication(
            run_service, scope=scope, principal=principal, enforce_authorization=True,
        )
        app_spec = {
            "raw_query": "filter sites with score above 2", "goal": "filter_sites",
            "entities": [{"ref": "sites", "kind": "vector"}],
            "operations": [{"op": "filter_attribute", "inputs": {"vector": "sites"},
                "params": {"where": {"field": "score", "op": "gt", "value": 2}},
                "output": "filtered"}],
            "outputs": [{"kind": "vector", "source": "filtered"}],
        }
        app_run = application.submit("filter sites", {"sites": {
            "type": "FeatureCollection", "metadata": {"crs": "EPSG:32639"},
            "features": [point(500000, 3950000, id="low", score=1),
                         point(500010, 3950000, id="high", score=3)]}},
            query_spec=app_spec)
        for _ in range(12):
            app_run = application.process_next(app_run["run_id"])
            if app_run["state"] in {"succeeded", "failed", "blocked", "waiting_for_input"}:
                break
        assert app_run["state"] == "succeeded", app_run
        assert len(application.result(app_run["run_id"])["outputs"]["filtered"]["features"]) == 1
    checked.append("authorized-analysis-application-e2e")

    print(json.dumps({"status": "passed", "groups": checked, "count": len(checked),
                      "s3geo_file": s3geo.__file__}, indent=2))


if __name__ == "__main__":
    run()
