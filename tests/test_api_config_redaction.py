import json

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from orchestrator import plugin_config_store


class ConfigService:
    def get_plugin(self, plugin_id):
        return {"plugin_id": plugin_id}

    def run_llm_smoke_test(self):
        return {
            "ok": True,
            "base_url": "https://user:sentinel-secret@example.com?token=sentinel-secret",
            "content_preview": "sentinel-secret",
        }

    def get_runtime_settings(self):
        return {
            "llm": {
                "base_url": "https://user:sentinel-secret@example.com/v1?token=sentinel-secret#sentinel-secret",
                "api_key_configured": True,
            },
            "plugins": {
                "skipped_plugins": [
                    {
                        "module": "plugins.x",
                        "error": "sentinel-secret",
                        "structured_error": {"message": "sentinel-secret"},
                    }
                ]
            },
            "runtime": {},
            "runtime_paths": {},
        }


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(plugin_config_store, "find_config_dir", lambda: tmp_path)
    client = TestClient(create_app(service=ConfigService()))
    return client, tmp_path


def test_unknown_config_has_no_raw_yaml_or_unclassified_values(setup):
    client, folder = setup
    (folder / "unknown.yaml").write_text("ordinary_note: sentinel-secret\n")
    (folder / "unknown.example.yaml").write_text("# sentinel-secret\n")
    response = client.get("/plugins/unknown/config")
    assert response.status_code == 200
    assert "sentinel-secret" not in response.text
    assert response.json()["editable"] is False
    assert (
        client.put(
            "/plugins/unknown/config", json={"parsed": {"ordinary_note": "changed"}}
        ).status_code
        == 403
    )


def test_public_edit_preserves_private_config_and_omits_raw_comments(setup):
    client, folder = setup
    path = folder / "buffer_analysis.yaml"
    path.write_text(
        "# sentinel-secret\ndefault_distance: 100\ndefault_engine: auto\nprivate: {unusual: sentinel-secret}\n"
    )
    response = client.get("/plugins/buffer_analysis/config")
    assert "sentinel-secret" not in response.text
    assert response.json()["parsed"]["default_distance"] == 100
    result = client.put(
        "/plugins/buffer_analysis/config", json={"raw_yaml": "default_distance: 200\n"}
    )
    assert result.status_code == 200
    assert "sentinel-secret" in path.read_text()
    assert "default_distance: 200" in path.read_text()
    assert (
        client.put(
            "/plugins/buffer_analysis/config",
            json={"parsed": {"private": {"unusual": "overwrite"}}},
        ).status_code
        == 400
    )


def test_invalid_yaml_does_not_echo_secret(setup):
    client, folder = setup
    (folder / "buffer_analysis.yaml").write_text("default_distance: 100\n")
    response = client.put(
        "/plugins/buffer_analysis/config", json={"raw_yaml": "x: [sentinel-secret"}
    )
    assert response.status_code == 400
    assert "sentinel-secret" not in response.text
    assert "sentinel-secret" not in client.get("/settings/runtime").text


def test_invalid_public_type_is_not_used_to_smuggle_secret(setup):
    client, folder = setup
    (folder / "buffer_analysis.yaml").write_text("default_distance: sentinel-secret\n")
    response = client.get("/plugins/buffer_analysis/config")
    assert "sentinel-secret" not in response.text
    assert (
        client.put(
            "/plugins/buffer_analysis/config",
            json={"parsed": {"default_engine": "sentinel-secret"}},
        ).status_code
        == 400
    )


def test_smoke_result_and_skipped_diagnostics_do_not_leak_secrets(setup):
    client, _ = setup
    for method, path in [("get", "/settings/runtime"), ("post", "/settings/llm/smoke-test")]:
        response = getattr(client, method)(path)
        assert response.status_code == 200
        assert "sentinel-secret" not in response.text


def test_system_status_query_and_new_history_use_safe_runtime(tmp_path, monkeypatch):
    from orchestrator.service import OrchestratorService, OrchestratorServiceConfig

    monkeypatch.setenv(
        "LLM_BASE_URL", "https://user:sentinel-secret@example.com/v1?token=sentinel-secret"
    )
    service = OrchestratorService(
        OrchestratorServiceConfig(
            plugin_modules=["plugins.buffer_analysis"],
            runtime_dir=tmp_path,
            weights_path=tmp_path / "w.json",
        )
    )
    client = TestClient(create_app(service=service))
    response = client.post(
        "/query", json={"query": "system status", "inputs": {}, "request_id": "safe-status"}
    )
    assert response.status_code == 200
    assert "sentinel-secret" not in response.text
    assert "sentinel-secret" not in json.dumps(service.get_request("safe-status"))
