"""Run a bounded SQLite tenant/run persistence load probe for M6."""

from __future__ import annotations

import argparse
import json
import math
import resource
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import Request

from plugins.nearest_neighbor import find_nearest_neighbors
from plugins.raster_threshold import threshold_raster
from plugins.spatial_join import spatial_join_features
from smart_spatial_system.adaptive.store import SQLiteRunStore


def _percentile(samples, percentile):
    ordered = sorted(samples)
    if not ordered:
        return None
    index = min(len(ordered) - 1, max(0, math.ceil(len(ordered) * percentile) - 1))
    return ordered[index]


def benchmark(contexts: int = 20, runs_per_context: int = 5) -> dict:
    if not 1 <= contexts <= 20 or not 1 <= runs_per_context <= 5:
        raise ValueError("probe is bounded to at most 20 contexts × 5 runs")
    samples = []
    completed = 0
    isolation_checks = 0
    started = time.perf_counter()
    cpu_started = time.process_time()
    result_lock = threading.Lock()
    with tempfile.TemporaryDirectory(prefix="m6-runtime-probe-") as temp_dir:
        root = Path(temp_dir)

        def one_context(context_index):
            nonlocal completed, isolation_checks
            context_id = f"context-{context_index:02d}"
            store = SQLiteRunStore(root / f"{context_id}.db", context_id)
            local = []
            ids = []
            for run_index in range(runs_per_context):
                before = time.perf_counter()
                run = store.create_run({"query": "m6 persistence probe", "probe": True})
                run = store.transition(run["run_id"], run["revision"], "running")
                run = store.transition(run["run_id"], run["revision"], "succeeded")
                local.append((time.perf_counter() - before) * 1000)
                ids.append(run["run_id"])
                if store.get_run(run["run_id"])["context_id"] != context_id:
                    raise AssertionError("run context mismatch")
            try:
                other = SQLiteRunStore(root / "foreign.db", "foreign-context")
                other.get_run(ids[0])
            except KeyError:
                with result_lock:
                    isolation_checks += 1
            else:
                raise AssertionError("cross-context run access succeeded")
            with result_lock:
                completed += len(ids)
                samples.extend(local)

        with ThreadPoolExecutor(max_workers=contexts) as pool:
            list(pool.map(one_context, range(contexts)))
    total_ms = (time.perf_counter() - started) * 1000
    return {
        "schema_version": 1,
        "probe": "sqlite_context_run_persistence",
        "contexts": contexts,
        "runs_per_context": runs_per_context,
        "completed_runs": completed,
        "isolation_checks": isolation_checks,
        "elapsed_ms": total_ms,
        "cpu_time_ms": (time.process_time() - cpu_started) * 1000,
        "throughput_runs_per_second": completed / (total_ms / 1000) if total_ms else None,
        "mean_run_transition_ms": sum(samples) / len(samples),
        "p50_run_transition_ms": _percentile(samples, 0.50),
        "p95_run_transition_ms": _percentile(samples, 0.95),
        "p99_run_transition_ms": _percentile(samples, 0.99),
        "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }


def _feature_collection(features):
    return {"type": "FeatureCollection", "features": features}


def benchmark_large_gis(contexts: int = 20, features_per_context: int = 3000,
                        target_count: int = 400, raster_size: int = 384) -> dict:
    """Run indexed nearest, spatial join, and raster threshold work concurrently."""
    if not 1 <= contexts <= 20 or not 1 <= features_per_context <= 10000:
        raise ValueError("GIS probe is bounded to 20 contexts × 10,000 source features")
    if not 4 <= target_count <= 1600 or not 16 <= raster_size <= 1024:
        raise ValueError("GIS target or raster size is outside the safe local bounds")

    import random

    side = max(1, int(target_count**0.5))
    cell = 10000 / side
    target_points = []
    target_polygons = []
    for index in range(target_count):
        col, row = index % side, index // side
        x, y = (col + 0.5) * cell, (row + 0.5) * cell
        target_points.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [x, y]},
                              "properties": {"target_id": f"target-{index}"}})
        target_polygons.append({"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[
            [col * cell, row * cell], [(col + 1) * cell, row * cell],
            [(col + 1) * cell, (row + 1) * cell], [col * cell, (row + 1) * cell],
            [col * cell, row * cell],
        ]]}, "properties": {"zone_id": f"zone-{index}"}})

    raster = {"data": [[(row + col) / (2 * raster_size)
                        for col in range(raster_size)] for row in range(raster_size)],
              "metadata": {"transform": [1, 0, 0, 0, -1, raster_size],
                           "crs": "EPSG:3857", "nodata": -9999}}
    started = time.perf_counter()
    cpu_started = time.process_time()
    samples = []
    total_outputs = 0
    sample_lock = threading.Lock()

    def run_context(context_index):
        rng = random.Random(20261220 + context_index)
        sources = _feature_collection([
            {"type": "Feature", "geometry": {"type": "Point",
             "coordinates": [rng.random() * 10000, rng.random() * 10000]},
             "properties": {"source_id": f"c{context_index}-{index}"}}
            for index in range(features_per_context)
        ])
        before = time.perf_counter()
        nearest = find_nearest_neighbors(sources, _feature_collection(target_points), k=1,
                                         engine="shapely", source_crs="EPSG:3857",
                                         target_crs="EPSG:3857")
        joined = spatial_join_features(sources, _feature_collection(target_polygons),
                                       predicate="within", join_type="left", cardinality="first",
                                       engine="shapely", source_crs="EPSG:3857")
        raster_result = threshold_raster(raster, operator="gt", threshold=0.5,
                                         true_value=1, false_value=0,
                                         output_nodata=-9999, engine="python")
        if raster_result is None:
            raise AssertionError("raster threshold returned no result")
        if len(nearest.features) != features_per_context or len(joined.features) != features_per_context:
            raise AssertionError("large GIS workload dropped source features")
        elapsed = (time.perf_counter() - before) * 1000
        with sample_lock:
            samples.append(elapsed)
            return len(nearest.features) + len(joined.features) + raster_size * raster_size

    with ThreadPoolExecutor(max_workers=contexts) as pool:
        total_outputs = sum(pool.map(run_context, range(contexts)))
    elapsed_ms = (time.perf_counter() - started) * 1000
    return {
        "schema_version": 1,
        "probe": "concurrent_large_gis_plugin_workload",
        "contexts": contexts,
        "features_per_context": features_per_context,
        "target_points": target_count,
        "target_polygons": target_count,
        "raster_dimensions": [raster_size, raster_size],
        "nearest_sources": contexts * features_per_context,
        "spatial_join_sources": contexts * features_per_context,
        "raster_cells_processed": contexts * raster_size * raster_size,
        "output_items": total_outputs,
        "elapsed_ms": elapsed_ms,
        "cpu_time_ms": (time.process_time() - cpu_started) * 1000,
        "throughput_contexts_per_second": contexts / (elapsed_ms / 1000) if elapsed_ms else None,
        "mean_context_ms": sum(samples) / len(samples),
        "p50_context_ms": _percentile(samples, 0.50),
        "p95_context_ms": _percentile(samples, 0.95),
        "p99_context_ms": _percentile(samples, 0.99),
        "error_count": 0,
        "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "scope_limit": "local plugin-level GIS workload; not a hosted API/worker end-to-end capacity claim",
    }


def benchmark_adaptive_api(contexts: int = 20) -> dict:
    """Exercise API -> dispatcher -> AdaptiveRunService -> real filter plugin."""
    if not 1 <= contexts <= 20:
        raise ValueError("API probe is bounded to at most 20 contexts")
    from fastapi.testclient import TestClient

    from api.main import create_app
    from orchestrator.capability_registry import CapabilityRegistry
    from smart_spatial_system.adaptive.authorization import AdaptiveAuthorizer
    from smart_spatial_system.adaptive.contracts import RunPolicy
    from smart_spatial_system.adaptive.controller import AdaptiveRunService
    from smart_spatial_system.adaptive.store import SQLiteRunStore

    actions = {"read", "execute", "resume", "probe", "cancel", "export", "provider"}
    started = time.perf_counter()
    cpu_started = time.process_time()
    samples = []
    failures = []
    seen = set()
    lock = threading.Lock()
    with tempfile.TemporaryDirectory(prefix="m6-api-e2e-") as temp_dir:
        root = Path(temp_dir)

        def run_context(index):
            context_id = f"load-context-{index:02d}"

            class Planner:
                def propose(self, goal, context, evidence=None):
                    return {
                        "raw_query": "filter sites", "goal": "filter sites",
                        "entities": [{"ref": "sites", "kind": "vector"}],
                        "operations": [{"op": "filter_attribute", "inputs": {"vector": "sites"},
                                        "params": {"where": {"field": "value", "op": "gt", "value": 10}},
                                        "output": "filtered"}],
                        "outputs": [{"kind": "vector", "source": "filtered"}],
                    }

            service = AdaptiveRunService(
                SQLiteRunStore(root / f"{context_id}.db", context_id),
                CapabilityRegistry.from_plugin_modules(["plugins.spatial_query_filter"]),
                root / f"artifacts-{context_id}", context_id,
                policy=RunPolicy(provider_data_policy={
                    "enabled": True,
                    "field_allowlist": ["available_inputs", "input_layers", "input_extent",
                                        "allowed_capabilities", "plan_revision", "goal_revision",
                                        "current_plan", "preferences", "observation_id",
                                        "reason_codes", "metrics", "affected_requirements", "step_id"],
                    "regions": ["test"], "destination_region": "test",
                }),
                planning_provider=Planner(),
            )
            authorizer = AdaptiveAuthorizer({"load-user": {context_id: actions}})
            access_calls = []

            async def access(request: Request):
                access_calls.append("called")
                request.state.adaptive_context_id = context_id
                request.state.principal_id = "load-user"

            app = create_app(service=object(), adaptive_service=service,
                             adaptive_access_dependency=access, adaptive_authorizer=authorizer)
            value = 20 + index
            goal = {"original_query": "filter sites", "requirements": [{
                "requirement_id": "filtered_sites", "text": "filtered vector",
                "constraints": {"output_source": "filtered", "output_kind": "vector",
                                "where": {"field": "value", "op": "gt", "value": 10}},
            }]}
            vector = {"type": "FeatureCollection", "metadata": {"crs": "EPSG:32639"},
                      "features": [{"type": "Feature", "geometry": {
                          "type": "Point", "coordinates": [index, 0]},
                          "properties": {"value": value, "context_marker": context_id}}]}
            before = time.perf_counter()
            with TestClient(app) as client:
                response = client.post("/analysis-runs", json={
                    "query": "filter sites", "inputs": {"sites": vector}, "goal": goal,
                })
                if response.status_code != 202:
                    raise AssertionError(
                        f"context submission returned {response.status_code}: {response.json()}; "
                        f"access_dependency_calls={len(access_calls)}; service_context={service.context_id}"
                    )
                run_id = response.json()["run_id"]
                deadline = time.monotonic() + 60
                while time.monotonic() < deadline:
                    result = client.get(f"/analysis-runs/{run_id}/result")
                    if result.status_code == 200:
                        break
                    time.sleep(0.01)
                if result.status_code != 200 or result.json().get("success") is not True:
                    result_body = result.json()
                    raise AssertionError(
                        f"API worker failed with {result.status_code}: "
                        f"state={result_body.get('run_state')} "
                        f"reason={result_body.get('reason')} errors={result_body.get('errors')}"
                    )
                rows = result.json()["outputs"]["filtered"]["features"]
                if len(rows) != 1 or rows[0]["properties"].get("context_marker") != context_id:
                    raise AssertionError("API result crossed context or failed GIS validation")
            elapsed = (time.perf_counter() - before) * 1000
            with lock:
                samples.append(elapsed)
                seen.add(context_id)

        def guarded(index):
            try:
                run_context(index)
            except Exception as exc:
                with lock:
                    failures.append(f"{type(exc).__name__}: {str(exc)[:160]}")

        list(ThreadPoolExecutor(max_workers=contexts).map(guarded, range(contexts)))
    elapsed_ms = (time.perf_counter() - started) * 1000
    return {
        "schema_version": 1,
        "probe": "adaptive_http_dispatcher_plugin_end_to_end",
        "contexts": contexts,
        "completed_contexts": len(seen),
        "error_count": len(failures),
        "error_types": failures,
        "context_isolation_checks": len(seen),
        "elapsed_ms": elapsed_ms,
        "cpu_time_ms": (time.process_time() - cpu_started) * 1000,
        "throughput_contexts_per_second": len(seen) / (elapsed_ms / 1000) if elapsed_ms else None,
        "p50_latency_ms": _percentile(samples, 0.50),
        "p95_latency_ms": _percentile(samples, 0.95),
        "p99_latency_ms": _percentile(samples, 0.99),
        "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "scope_limit": "local API + dispatcher + SQLite + real filter plugin; not hosted capacity",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--contexts", type=int, default=20)
    parser.add_argument("--runs-per-context", type=int, default=5)
    parser.add_argument("--gis-features-per-context", type=int, default=3000)
    parser.add_argument("--gis-target-count", type=int, default=400)
    parser.add_argument("--raster-size", type=int, default=384)
    parser.add_argument("--api-contexts", type=int, default=20)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = benchmark(args.contexts, args.runs_per_context)
    report["gis_workload"] = benchmark_large_gis(
        args.contexts, args.gis_features_per_context, args.gis_target_count, args.raster_size
    )
    report["api_end_to_end"] = benchmark_adaptive_api(args.api_contexts)
    payload = json.dumps(report, indent=2, sort_keys=True)
    if args.output:
        args.output.write_text(payload + "\n", encoding="utf-8")
    print(payload)


if __name__ == "__main__":
    main()
