"""Read-only baseline probes for current backend paths."""

from __future__ import annotations

import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory


def input_layers(scenario):
    operation = scenario["operation"]
    data = scenario["input"]

    def apply_quality(layers):
        issue = data.get("quality_issue")
        if not issue:
            return layers
        first = next(iter(layers.values()))
        if issue == "invalid_crs":
            first.pop("metadata", None)
        elif issue == "invalid_geometry":
            first["features"][0]["geometry"] = None
        elif issue == "missing_value":
            feature = first["features"][0]
            if feature["properties"]:
                feature["properties"][next(iter(feature["properties"]))] = None
            else:
                feature["geometry"] = None
        elif issue == "outside_coverage":
            first["features"] = []
        elif issue == "duplicate_id":
            features = first["features"]
            if len(features) == 1:
                features.append({**features[0]})
            features[-1]["id"] = features[0]["id"]
        else:
            raise ValueError("unsupported quality issue")
        return layers

    def layer(rows):
        return {
            "type": "FeatureCollection",
            "metadata": {"crs": "EPSG:32639"},
            "features": [
                {
                    "type": "Feature",
                    "id": feature_id,
                    "geometry": {"type": "Point", "coordinates": coordinates},
                    "properties": properties,
                }
                for feature_id, coordinates, properties in rows
            ],
        }

    if operation == "filter":
        return apply_quality({"parcels": layer([
            ("feature-a", [0, 0], {"area_m2": data["areas_m2"][0]}),
            ("feature-b", [1, 0], {"area_m2": data["areas_m2"][1]}),
        ])})
    if operation == "nearest":
        return apply_quality({
            "parcels": layer([("source", data["source_xy"], {})]),
            "clinics": layer([(key, value, {}) for key, value in data["candidates_xy"].items()]),
        })
    if operation == "distance":
        return apply_quality({
            "parcels": layer([(key, [distance, 0], {}) for key, distance in data["distances_m"].items()]),
            "station": layer([("station", [0, 0], {})]),
        })
    if operation == "ranking":
        return apply_quality({"parcels": layer([(key, [index, 0], values) for index, (key, values) in enumerate(data["factor_values"].items())])})
    raise ValueError("unsupported operation")


def rule_runner(scenario):
    from smart_spatial_system.adaptive.goals import resolve_intent

    started = time.monotonic()
    plan, question = resolve_intent(scenario["query"], input_layers(scenario))
    return {
        "action": "plan_only" if plan is not None else "ask_user",
        "requirement_ids": [],
        "latency_ms": (time.monotonic() - started) * 1000,
        "cost_usd": 0.0,
        "repair_success": None,
        "reason": "plan_proposed" if plan is not None else "clarification_required",
        "question_present": bool(question),
    }


def adaptive_runner(scenario):
    from orchestrator.capability_registry import CapabilityRegistry
    from smart_spatial_system.adaptive.controller import AdaptiveRunService
    from smart_spatial_system.adaptive.library import analyze
    from smart_spatial_system.adaptive.store import SQLiteRunStore

    started = time.monotonic()
    try:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            registry = CapabilityRegistry.from_plugin_modules([
                "plugins.spatial_query_filter", "plugins.nearest_neighbor", "plugins.distance_calculator"
            ])
            service = AdaptiveRunService(SQLiteRunStore(root / "runs.db", "m0"), registry,
                                         root / "artifacts", "m0")
            run = analyze(service, scenario["query"], input_layers(scenario), max_steps=10)["run"]
            state = run["state"]
            action = ("answer" if state in {"succeeded", "partially_succeeded"} else
                      "ask_user" if state == "waiting_for_input" else
                      "unsupported" if state == "blocked" else "error")
    except Exception:
        state = "runner_error"
        action = "error"
    return {"action": action, "requirement_ids": [], "latency_ms": (time.monotonic() - started) * 1000,
            "cost_usd": 0.0, "repair_success": None, "runtime_state": state}


def legacy_runner(scenario):
    if any(os.getenv(name) for name in ("OPENAI_API_KEY", "AVALAI_API_KEY", "LLM_API_KEY")):
        raise RuntimeError("legacy baseline requires offline provider configuration")
    from orchestrator.service import (
        DEFAULT_SAFE_PLUGIN_MODULES,
        OrchestratorService,
        OrchestratorServiceConfig,
    )

    started = time.monotonic()
    try:
        with TemporaryDirectory() as directory:
            service = OrchestratorService(OrchestratorServiceConfig(
                plugin_modules=list(DEFAULT_SAFE_PLUGIN_MODULES),
                weights_path=Path(directory) / "weights.json",
                use_weighted_router=False,
                load_persisted_weights=False,
            ))
            response = service.handle_query(query=scenario["query"], inputs=input_layers(scenario))
            state = response.get("status", "unknown")
            action = "answer" if state == "success" else "unsupported"
    except Exception:
        state = "runner_error"
        action = "error"
    return {"action": action, "requirement_ids": [], "latency_ms": (time.monotonic() - started) * 1000,
            "cost_usd": 0.0, "repair_success": None, "runtime_state": state}


def llm_runner(scenario):
    from orchestrator.llm_intent_planner import plan_intent_with_llm

    started = time.monotonic()
    try:
        response = plan_intent_with_llm(
            query=scenario["query"],
            available_capabilities=["filter_features", "find_nearest_neighbors", "calculate_distance"],
        )
        intent_name = response["intent"].get("intent_name", "unknown")
        action = "ask_user" if intent_name == "unknown" else "plan_only"
    except Exception:
        intent_name = "provider_error"
        action = "error"
    return {"action": action, "requirement_ids": [], "latency_ms": (time.monotonic() - started) * 1000,
            "cost_usd": None, "repair_success": None, "intent_name": intent_name}
