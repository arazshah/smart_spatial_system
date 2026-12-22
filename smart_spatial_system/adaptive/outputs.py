"""Public projections of accepted adaptive artifacts."""

from orchestrator.kernel_artifacts import artifact_to_public_dict, output_to_artifact
from orchestrator.response_assembler import assemble_response

from .execution import fingerprint


def compose_result(run, outputs, manifests, observations):
    """Build a stable product envelope from accepted results, preserving node access."""
    if set(outputs) - set(run.get("accepted", {})):
        raise ValueError("Only accepted outputs may be projected")
    if run["state"] not in {"succeeded", "partially_succeeded", "failed", "blocked", "cancelled"}:
        raise ValueError("Run has no final result")
    public = {key: [] for key in ("files", "vectors", "tables", "rasters", "documents", "reports")}
    artifacts, layers = [], []
    for node_id, value in outputs.items():
        manifest = manifests.get(node_id, {})
        digest = manifest.get("sha256") or fingerprint(value)
        artifact = artifact_to_public_dict(
            output_to_artifact(
                value,
                source_node=node_id,
                title=node_id,
                produced_by="adaptive",
                metadata={
                    "run_id": run["run_id"],
                    "plan_revision": run.get("plan_revision"),
                    "sha256": digest,
                    "acceptance": "passed",
                },
            )
        )
        artifact["id"] = "art_" + fingerprint([run["run_id"], node_id, digest])[:32]
        artifact["download_url"] = f"/analysis-runs/{run['run_id']}/artifacts/{artifact['id']}"
        artifacts.append(artifact)
        is_vector = isinstance(value, dict) and value.get("type") == "FeatureCollection"
        filename = artifact["id"] + (".geojson" if is_vector else ".json")
        public["files"].append(
            {
                "name": filename,
                "artifact_id": artifact["id"],
                "download_url": artifact["download_url"],
                "media_type": "application/geo+json" if is_vector else "application/json",
            }
        )
        if is_vector:
            layer = {
                "id": node_id,
                "name": node_id,
                "type": "vector",
                "format": "geojson",
                "geojson": value,
                "summary": {"feature_count": len(value.get("features", []))},
                "artifact_id": artifact["id"],
            }
            layers.append(layer)
            public["vectors"].append(layer)
        elif artifact["type"] == "report":
            public["reports"].append(
                {"name": node_id, "data": value, "artifact_id": artifact["id"]}
            )
        elif artifact["type"] == "raster_layer":
            public["rasters"].append({
                "name": node_id,
                "metadata": (value.get("metadata") or {}) if isinstance(value, dict) else {},
                "artifact_id": artifact["id"],
                "download_url": artifact["download_url"],
            })
        elif artifact["type"] == "table":
            public["tables"].append({"name": node_id, "data": value, "artifact_id": artifact["id"]})
        if node_id not in public:
            public[node_id] = value
    coverage = dict(run.get("coverage", {}))
    unmet = [key for key, status in coverage.items() if status != "satisfied"]
    status = {"succeeded": "success", "partially_succeeded": "partial_success"}.get(
        run["state"], "failed"
    )
    steps = [
        {
            "step": item.get("step_id"),
            "status": (item.get("assessment") or {}).get("status", "unknown"),
            "observation_id": item.get("observation_id"),
            "plan_revision": item.get("plan_revision"),
            "reason_codes": (item.get("assessment") or {}).get("reason_codes", []),
            "uncertainty": (item.get("assessment") or {}).get("uncertainty"),
        }
        for item in observations
    ]
    result = {
        "run_id": run["run_id"],
        "run_state": run["state"],
        "status": status,
        "success": status == "success",
        "ok": status == "success",
        "reason": run.get("reason"),
        "coverage": coverage,
        "outputs": public,
        "node_outputs": outputs,
        "artifacts": artifacts,
        "layers": layers,
        "steps": steps,
        "trace": steps,
        "answer": "Analysis completed."
        if status == "success"
        else "See requirement coverage and next actions.",
        "warnings": ([run["reason"]] if run.get("reason") else [])
        + [f"Requirement {key}: {coverage[key]}" for key in unmet],
        "next_actions": ([run["question"]] if run.get("question") else []),
        "metadata": {"execution_mode": "adaptive", "plan_revision": run.get("plan_revision")},
    }
    if public["reports"]:
        result["report"] = public["reports"][0]["data"]
    from .reporting import compose_grounded_result

    claims = []
    for artifact in artifacts:
        value = outputs[artifact["source_node"]]
        accepted_item = run["accepted"][artifact["source_node"]]
        if (isinstance(value, dict) and value.get("type") == "FeatureCollection"
                and accepted_item.get("assessment_ref")):
            claims.append({
                "text": f"{len(value.get('features', []))} accepted features",
                "value": len(value.get("features", [])),
                "unit": "features",
                "evidence_ref": artifact["id"],
                "assessment_ref": accepted_item["assessment_ref"],
                "assessment": "passed",
            })
    grounded = compose_grounded_result(
        run_id=run["run_id"], claims=claims, unknowns=[key for key, state in coverage.items() if state != "satisfied"],
        artifacts=[artifact["id"] for artifact in artifacts],
        assessments=[accepted.get("assessment_ref") for accepted in run.get("accepted", {}).values()
                     if accepted.get("assessment_ref")],
    )
    result["claims"] = grounded["claims"]
    result["unknowns"] = grounded["unknowns"]
    return assemble_response(source="adaptive", raw=result, request_id=run["run_id"])


def load_artifact(service, run_id, artifact_id):
    """Resolve only published accepted node IDs within the authorized run."""
    result = service.result(run_id)
    artifact = next((item for item in result["artifacts"] if item["id"] == artifact_id), None)
    if artifact is None:
        raise KeyError(artifact_id)
    node_id = artifact["source_node"]
    current = service.get(run_id)
    manifest = current["accepted"][node_id]["artifact"]
    raw_service = getattr(service, "_service", service)
    value = raw_service.artifacts.get(manifest)
    is_vector = isinstance(value, dict) and value.get("type") == "FeatureCollection"
    return (
        value,
        artifact_id + (".geojson" if is_vector else ".json"),
        ("application/geo+json" if is_vector else "application/json"),
    )
