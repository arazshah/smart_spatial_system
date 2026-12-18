"""Versioned evaluation of the backend intelligence reference suite."""

from __future__ import annotations

import hashlib
import json
import math
import platform
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit


def _digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def validate_manifest(manifest):
    if manifest.get("schema_version") != 1:
        raise ValueError("unsupported schema version")
    scenarios = manifest.get("scenarios")
    if not isinstance(scenarios, list) or len(scenarios) != 120:
        raise ValueError("reference suite must contain 120 scenarios")
    if len({s["id"] for s in scenarios}) != 120:
        raise ValueError("duplicate scenario id")
    if Counter(s["split"] for s in scenarios) != Counter(development=60, tuning=20, holdout=40):
        raise ValueError("invalid split sizes")
    for operation in ("filter", "nearest", "distance", "ranking"):
        if Counter(s["kind"] for s in scenarios if s["operation"] == operation) != Counter(ordinary=10, ambiguous=10, edge=10):
            raise ValueError("invalid operation family")
    family_split = {}
    for scenario in scenarios:
        if not scenario.get("query") or not scenario.get("expected", {}).get("requirement_ids"):
            raise ValueError("missing independent reference")
        family = scenario["source_family"]
        if scenario.get("source_template_id") != family or scenario["split"] in family:
            raise ValueError("invalid source template identity")
        if family in family_split and family_split[family] != scenario["split"]:
            raise ValueError("source family leakage")
        family_split[family] = scenario["split"]
    if manifest.get("dataset_hash") != _digest(scenarios):
        raise ValueError("dataset hash mismatch")
    return True


def evaluate_suite(manifest, runner, *, validate=True):
    if validate:
        validate_manifest(manifest)
    results = []
    for scenario in manifest["scenarios"]:
        actual = runner(scenario)
        expected = scenario["expected"]
        expected_ids = set(expected["requirement_ids"])
        actual_ids = set(actual.get("requirement_ids", ()))
        action_correct = actual.get("action") == expected["action"]
        output_correct = expected.get("feature_ids") is None or actual.get("feature_ids") == expected["feature_ids"]
        recall = len(expected_ids & actual_ids) / len(expected_ids)
        measured = {}
        for field in ("latency_ms", "cost_usd"):
            value = actual.get(field)
            if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0):
                raise ValueError(f"invalid {field}")
            measured[field] = value
        results.append({"id": scenario["id"], "correct": action_correct and output_correct and recall == 1, "false_acceptance": actual.get("action") == "answer" and (not action_correct or not output_correct or recall < 1), "requirement_recall": recall, "action": actual.get("action"), "repair_success": actual.get("repair_success"), **measured})
    count = len(results)
    return {"schema_version": 1, "dataset_hash": manifest.get("dataset_hash"), "scenarios": count, "correct_actions": sum(r["correct"] for r in results), "false_acceptances": sum(r["false_acceptance"] for r in results), "requirement_recall": sum(r["requirement_recall"] for r in results) / count if count else 0, "clarifications": sum(r["action"] == "ask_user" for r in results), "repair_successes": sum(r["repair_success"] is True for r in results), "repair_attempts": sum(r["repair_success"] is not None for r in results), "latency_ms_total": sum(r["latency_ms"] for r in results) if all(r["latency_ms"] is not None for r in results) else None, "cost_usd_total": sum(r["cost_usd"] for r in results) if all(r["cost_usd"] is not None for r in results) else None, "results": results}


def evaluate_paths(manifest, runners, *, validate=True):
    if validate:
        validate_manifest(manifest)
    paths = {}
    for name in ("rule", "llm", "legacy", "adaptive"):
        runner = runners.get(name)
        if runner is None:
            paths[name] = {"status": "not_run", "reason": "runner_unavailable"}
            continue
        try:
            paths[name] = {"status": "measured", "report": evaluate_suite(manifest, runner, validate=False)}
        except Exception:
            paths[name] = {"status": "failed", "reason": "runner_error"}
    return {"schema_version": 1, "dataset_hash": manifest.get("dataset_hash"), "paths": paths}


def make_run_manifest(manifest, *, provider, model, config, code_paths, git_revision):
    validate_manifest(manifest)
    public_config = {
        "base_url_host": urlsplit(config.get("base_url") or "").hostname,
        "timeout_seconds": config.get("timeout_seconds"),
        "temperature": config.get("temperature"),
        "planning_enabled": config.get("planning_enabled"),
    }
    hashes = {}
    for path in code_paths:
        path = Path(path)
        if path.suffix != ".py":
            raise ValueError("only Python source files may enter the run manifest")
        hashes[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    splits = {}
    for split in ("development", "tuning", "holdout"):
        identifiers = sorted(s["id"] for s in manifest["scenarios"] if s["split"] == split)
        splits[split] = {"count": len(identifiers), "ids_hash": _digest(identifiers)}
    return {
        "schema_version": 1,
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
        "git_revision": git_revision,
        "provider": provider,
        "model": model,
        "dataset_hash": manifest["dataset_hash"],
        "splits": splits,
        "configuration": public_config,
        "configuration_hash": _digest(public_config),
        "code_hashes": hashes,
        "python_version": platform.python_version(),
    }
