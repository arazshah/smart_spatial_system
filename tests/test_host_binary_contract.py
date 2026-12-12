import hashlib
import json

from fastapi.testclient import TestClient

from api.main import APIConfig, create_app
from orchestrator.service import OrchestratorService, OrchestratorServiceConfig


def test_large_binary_download_range_auth_and_missing_file(tmp_path):
    service = OrchestratorService(
        OrchestratorServiceConfig(
            plugin_modules=["plugins.buffer_analysis"],
            runtime_dir=tmp_path,
            weights_path=tmp_path / "w",
        )
    )
    client = TestClient(create_app(service=service, api_config=APIConfig(api_key="server-only")))
    directory = service.output_storage.request_dir("r")
    directory.mkdir(parents=True)
    data = bytes(range(256)) * 32768  # 8 MiB, includes NUL and non-UTF8 bytes
    (directory / "binary.tif").write_bytes(data)
    path = "/requests/r/outputs/files/binary.tif"
    assert client.get(path).status_code == 401
    headers = {"X-API-Key": "server-only"}
    response = client.get(path, headers=headers)
    assert hashlib.sha256(response.content).digest() == hashlib.sha256(data).digest()
    assert response.headers["content-disposition"].startswith("attachment")
    part = client.get(path, headers={**headers, "Range": "bytes=257-1024"})
    assert part.status_code == 206 and part.content == data[257:1025]
    assert client.get(path, headers={**headers, "Range": "bytes=999999999-"}).status_code == 416
    assert client.get("/requests/r/outputs/files/missing", headers=headers).status_code == 404
    assert client.get("/requests/r/outputs/files/%2e%2e%2fw", headers=headers).status_code == 404


def test_large_vector_preview_is_sampled_and_authenticates(tmp_path):
    service = OrchestratorService(
        OrchestratorServiceConfig(
            plugin_modules=["plugins.local_vector_loader"],
            runtime_dir=tmp_path,
            weights_path=tmp_path / "w",
        )
    )
    client = TestClient(create_app(service=service, api_config=APIConfig(api_key="server-only")))
    features = [
        {
            "type": "Feature",
            "properties": {"id": i, "note": "x" * 256},
            "geometry": {"type": "Point", "coordinates": [i / 1000, 0]},
        }
        for i in range(12000)
    ]
    content = json.dumps({"type": "FeatureCollection", "features": features}).encode()
    headers = {"X-API-Key": "server-only"}
    response = client.post(
        "/uploads/vector",
        headers=headers,
        files={"file": ("large.geojson", content, "application/geo+json")},
    )
    assert response.status_code == 200
    uid = response.json()["upload_id"]
    path = f"/data-sources/{uid}/preview"
    assert client.get(path).status_code == 401
    preview = client.get(path, headers=headers)
    assert preview.status_code == 200
    assert len(preview.json()["preview"]["sample_geojson"]["features"]) == 100
    download = client.get(f"/uploads/{uid}/file", headers=headers)
    assert hashlib.sha256(download.content).digest() == hashlib.sha256(content).digest()
