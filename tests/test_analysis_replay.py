from smart_spatial_system.adaptive.reproducibility import create_manifest, replay


def test_changed_model_or_plugin_never_silently_resumes_old_run():
    manifest = create_manifest(
        {"model": "model-v1", "plugin": "buffer-v2", "schema": "3"},
        seed=7,
        environment={"python": "3.12"},
        data_hashes=["a" * 64],
        config={"provider": "remote", "api_key": "do-not-store"},
    )
    assert manifest["config"]["api_key"] == "[REDACTED]"
    outcome = replay(manifest, {"model": "model-v2", "plugin": "buffer-v2", "schema": "3"})
    assert outcome["status"] == "incompatible"
    assert outcome["output_immutable"]
    assert replay(manifest, {"model": "model-v2"}, mode="model_fresh")["status"] == "new_model_execution"


def test_computational_replay_uses_pinned_run_without_mutating_it(tmp_path):
    from test_adaptive_execution import fc, filter_spec, make_service

    from smart_spatial_system.adaptive.reproducibility import replay_computational

    service = make_service(tmp_path)
    run = service.submit("filter sites", {"sites": fc([5, 20])}, query_spec=filter_spec())
    run = service.process_next(run["run_id"])
    original_revision = run["revision"]
    outcome = replay_computational(service, run["run_id"])
    assert outcome["status"] == "replayed"
    assert len(outcome["outputs"]["filtered"]["features"]) == 1
    assert outcome["output_immutable"]
    assert service.get(run["run_id"])["revision"] == original_revision
