"""Run using a wheel-installed Python, from outside the source checkout."""

from __future__ import annotations

import os
import tempfile
from importlib.metadata import version
from pathlib import Path

from fastapi.testclient import TestClient

import smart_spatial_system
from api.main import APIConfig, create_app
from orchestrator.service import OrchestratorService, OrchestratorServiceConfig


def main():
    root = Path(__file__).resolve().parents[1]
    installed = Path(smart_spatial_system.__file__).resolve()
    if installed.is_relative_to(root):
        raise RuntimeError("Smoke test must import the installed wheel outside the checkout.")
    expected_version = os.environ.get("EXPECTED_PACKAGE_VERSION")
    if not expected_version:
        raise RuntimeError("Set EXPECTED_PACKAGE_VERSION to the release tag version.")
    assert version("smart-spatial-system") == expected_version
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        config = OrchestratorServiceConfig(
            runtime_dir=folder,
            weights_path=folder / "w.json",
            plugin_state_path=folder / "state.json",
            history_path=folder / "history.json",
        )
        svc = OrchestratorService(config)
        client = TestClient(create_app(service=svc, api_config=APIConfig(api_key="smoke-only")))
        assert client.get("/health").status_code == 200
        assert client.get("/projects").status_code == 401
        headers = {"X-API-Key": "smoke-only"}
        project = client.post("/projects", headers=headers, json={"name": "Wheel smoke"}).json()
        upload = client.post(
            "/uploads/vector",
            headers=headers,
            files={
                "file": (
                    "points.geojson",
                    b'{"type":"FeatureCollection","features":[]}',
                    "application/geo+json",
                )
            },
            data={"project_id": project["project_id"]},
        )
        assert upload.status_code == 200
        assert (
            client.get(
                f"/data-sources/{upload.json()['upload_id']}/preview", headers=headers
            ).status_code
            == 200
        )
        assert client.get("/plugins/buffer_analysis/config", headers=headers).status_code == 200
        response = client.post(
            "/query",
            headers=headers,
            json={"query": "system status", "inputs": {}, "request_id": "wheel-smoke"},
        )
        assert response.status_code == 200 and response.json()["status"] == "succeeded"
        assert OrchestratorService(config).get_request("wheel-smoke") is not None
        from s3geo import analyze
        from smart_spatial_system.adaptive.bootstrap import create_adaptive_service

        adaptive = create_adaptive_service(svc, context_id="wheel-smoke")
        vector = {"type": "FeatureCollection", "features": [{"type": "Feature",
                  "geometry": {"type": "Point", "coordinates": [0, 0]},
                  "properties": {"value": 20}}]}
        outcome = analyze(adaptive, "sites value > 10", {"sites": vector})
        assert outcome["result"]["success"], outcome
        assert len(outcome["result"]["outputs"]["vectors"][0]["geojson"]["features"]) == 1
    print(
        "Wheel smoke passed: installed imports, auth, project, upload, preview, packaged config, query, restart history and adaptive vector analysis."
    )


if __name__ == "__main__":
    main()
