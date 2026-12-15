from types import SimpleNamespace

from test_adaptive_execution import fc


def test_factory_uses_private_runtime_enabled_registry_and_existing_upload_resolver(tmp_path):
    from orchestrator.capability_registry import CapabilityRegistry
    from smart_spatial_system.adaptive.bootstrap import create_adaptive_service

    class Host:
        runtime_paths = SimpleNamespace(root=tmp_path)

        def _build_enabled_registry_view(self):
            return CapabilityRegistry.from_plugin_modules(["plugins.spatial_query_filter"])

        def _resolve_input_references(self, refs):
            assert refs == {"vector_ref": "upload-owned"}
            return {"vector": fc([20])}

    service = create_adaptive_service(Host(), context_id="owned")
    run = service.submit("sites value > 10", {"sites": {"upload_ref": "upload-owned"}})
    for _ in range(10):
        run = service.process_next(run["run_id"])
        if run["state"] == "succeeded":
            break
    assert run["state"] == "succeeded"
    assert service.store.path.is_relative_to(tmp_path)
    assert service.result(run["run_id"])["outputs"]["vectors"]
