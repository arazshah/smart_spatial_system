"""Secret-free run manifests and explicit replay compatibility checks."""

import hashlib
import json

_SECRET_KEYS = {"api_key", "authorization", "token", "password", "secret", "credential"}


def _redact(value):
    if isinstance(value, dict):
        return {key: "[REDACTED]" if key.lower() in _SECRET_KEYS else _redact(item)
                for key, item in value.items()}
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


def create_manifest(versions, *, seed, environment, data_hashes, config):
    body = {
        "format_version": 1,
        "versions": _redact(versions),
        "seed": seed,
        "environment": _redact(environment),
        "data_hashes": sorted(data_hashes),
        "config": _redact(config),
    }
    encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return {**body, "sha256": hashlib.sha256(encoded).hexdigest()}


def replay(manifest, current_versions, *, mode="computational"):
    if mode not in {"computational", "model_fresh"}:
        raise ValueError("unsupported replay mode")
    signed = {key: value for key, value in manifest.items() if key != "sha256"}
    expected = hashlib.sha256(
        json.dumps(signed, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()
    if manifest.get("sha256") != expected:
        raise ValueError("manifest integrity failure")
    recorded = manifest.get("versions", {})
    mismatches = {
        key: {"recorded": recorded.get(key), "current": current_versions.get(key)}
        for key in recorded.keys() | current_versions.keys()
        if recorded.get(key) != current_versions.get(key)
    }
    if mismatches and mode == "computational":
        return {"status": "incompatible", "mismatches": mismatches, "output_immutable": True}
    return {
        "status": "new_model_execution" if mode == "model_fresh" else "replayable",
        "mismatches": mismatches,
        "output_immutable": True,
    }


def replay_computational(service, run_id):
    """Re-execute a recorded deterministic plan with pinned inputs, never a provider."""
    run = service.get(run_id)
    manifests = service.store.records(run_id, "manifests")
    plans = service.store.records(run_id, "plans")
    if not manifests or not plans or run.get("query_spec") is None:
        return {"status": "unavailable", "reason": "run_manifest_or_plan_missing"}
    manifest = manifests[-1]
    _, plan = service._compile(run["query_spec"])
    current_versions = service._runtime_versions(plan)
    for label, provider in (("planning_provider", service.planning_provider),
                            ("decision_provider", service.decision_provider)):
        if provider is not None:
            current_versions[label] = str(getattr(provider, "model", type(provider).__name__))
    compatibility = replay(manifest, current_versions)
    if compatibility["status"] != "replayable":
        return {"status": "incompatible", "mismatches": compatibility["mismatches"]}
    inputs = service.artifacts.get(run["payload"]["inputs"])
    state = {}
    for node in plan.nodes:
        attempt = f"replay:{run_id}:{manifest['sha256']}:{node.id}"
        outcome = service._execute_isolated(node, inputs, state, attempt)
        if not outcome.success:
            return {"status": "failed", "step_id": node.id,
                    "reason": "replay_step_failed", "output_immutable": True}
        state[node.id] = outcome.output
    from .execution import json_value

    return {"status": "replayed", "outputs": json_value(state), "output_immutable": True}
