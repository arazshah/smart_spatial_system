import os
import uuid

import pytest

from smart_spatial_system.adaptive.storage.sqlite import SnapshotMigrationService, SQLiteRunStore


def test_repository_contract_and_interrupted_migration_preserve_run(tmp_path):
    source = SQLiteRunStore(tmp_path / "source.sqlite", "tenant-a")
    run = source.create_run({"query": "safe"}, run_id="run-1")
    source.append_record(run["run_id"], "manifest", "m1", {"sha256": "abc"})
    before = source.snapshot()

    target = SQLiteRunStore(tmp_path / "target.sqlite", "tenant-a")
    with pytest.raises(RuntimeError, match="injected"):
        target.restore(before, before_commit=lambda: (_ for _ in ()).throw(RuntimeError("injected")))
    assert target.list_runs() == []

    target.restore(before)
    assert target.get_run("run-1") == run
    assert target.records("run-1", "manifest") == [{"sha256": "abc"}]
    assert target.list_events("run-1") == source.list_events("run-1")


def test_snapshot_is_versioned_context_bound_and_integrity_checked(tmp_path):
    store = SQLiteRunStore(tmp_path / "source.sqlite", "tenant-a")
    store.create_run({"query": "safe"}, run_id="run-1")
    snapshot = store.snapshot()
    assert snapshot["format_version"] == 1

    other = SQLiteRunStore(tmp_path / "other.sqlite", "tenant-b")
    with pytest.raises(ValueError, match="context"):
        other.restore(snapshot)
    snapshot["runs"][0][4] = "{}"
    with pytest.raises(ValueError, match="checksum"):
        other_for_tenant = SQLiteRunStore(tmp_path / "same.sqlite", "tenant-a")
        other_for_tenant.restore(snapshot)


def test_versioned_export_import_survives_interrupted_transfer(tmp_path):
    migration = SnapshotMigrationService()
    source = SQLiteRunStore(tmp_path / "source.sqlite", "tenant-a")
    source.create_run({"query": "safe"}, run_id="run-2")
    path = tmp_path / "snapshot.json"
    receipt = migration.export(source, path)
    assert receipt["format_version"] == 1

    target = SQLiteRunStore(tmp_path / "target.sqlite", "tenant-a")
    with pytest.raises(RuntimeError, match="injected"):
        migration.import_snapshot(
            target, path, before_commit=lambda: (_ for _ in ()).throw(RuntimeError("injected"))
        )
    assert target.list_runs() == []
    assert migration.import_snapshot(target, path)["run_count"] == 1


def test_private_object_artifacts_require_scope_prefix_and_checksum():
    from io import BytesIO

    from smart_spatial_system.adaptive.storage.artifacts import ObjectArtifactStore

    class ObjectClient:
        objects = {}

        def put_object(self, **kwargs):
            if (kwargs["Bucket"], kwargs["Key"]) in self.objects:
                raise RuntimeError("precondition failed")
            self.objects[(kwargs["Bucket"], kwargs["Key"])] = kwargs["Body"]

        def head_object(self, **kwargs):
            payload = self.objects[(kwargs["Bucket"], kwargs["Key"])]
            return {"Metadata": {"sha256": __import__("hashlib").sha256(payload).hexdigest()},
                    "ContentLength": len(payload)}

        def get_object(self, **kwargs):
            return {"Body": BytesIO(self.objects[(kwargs["Bucket"], kwargs["Key"])])}

    client = ObjectClient()
    store = ObjectArtifactStore(client, "private-bucket", scope_id="tenant-a")
    manifest = store.put(b"trusted bytes")
    assert store.put(b"trusted bytes") == manifest
    assert store.get(manifest) == b"trusted bytes"
    with pytest.raises(ValueError, match="scope"):
        store.get({**manifest, "key": "tenant-b/elsewhere"})
    with pytest.raises(ValueError, match="scope"):
        store.get({**manifest, "scope_id": "tenant-ab"})
    with pytest.raises(ValueError, match="integrity"):
        store.get({**manifest, "sha256": "0" * 64})


def test_controller_artifact_repository_uses_injected_object_store(tmp_path):
    from io import BytesIO

    from smart_spatial_system.adaptive.execution import PrivateArtifactStore
    from smart_spatial_system.adaptive.storage.artifacts import ObjectArtifactStore

    class Client:
        objects = {}

        def put_object(self, **kwargs):
            self.objects[(kwargs["Bucket"], kwargs["Key"])] = kwargs["Body"]

        def get_object(self, **kwargs):
            return {"Body": BytesIO(self.objects[(kwargs["Bucket"], kwargs["Key"])])}

    backend = ObjectArtifactStore(Client(), "bucket", scope_id="tenant-c")
    artifacts = PrivateArtifactStore(tmp_path, context_id="tenant-c", object_backend=backend)
    manifest = artifacts.put({"value": 10})
    assert manifest["context_id"] == "tenant-c"
    assert artifacts.get(manifest) == {"value": 10}
    assert not (tmp_path / (manifest["sha256"] + ".json")).exists()


@pytest.mark.skipif(not os.environ.get("POSTGRES_TEST_DSN"), reason="POSTGRES_TEST_DSN not configured")
def test_postgres_and_sqlite_repository_contract_parity(tmp_path):
    from smart_spatial_system.adaptive.storage.postgres import PostgreSQLRunStore

    dsn = os.environ["POSTGRES_TEST_DSN"]
    context = "parity-" + uuid.uuid4().hex
    sqlite = SQLiteRunStore(tmp_path / "parity.sqlite", context)
    postgres = PostgreSQLRunStore(dsn, context)
    with postgres._factory.connection() as connection:
        connection.execute("SELECT 1")
    assert connection.closed
    run_sqlite = sqlite.create_run({"query": "safe"}, run_id="run-1")
    run_postgres = postgres.create_run({"query": "safe"}, run_id="run-1")
    assert {key: value for key, value in run_postgres.items() if key != "submitted_at"} == {
        key: value for key, value in run_sqlite.items() if key != "submitted_at"
    }
    updated = postgres.transition("run-1", 0, "running", epoch=0)
    assert updated["revision"] == sqlite.transition("run-1", 0, "running", epoch=0)["revision"]
    postgres.append_record("run-1", "manifest", "m1", {"sha256": "abc"})
    sqlite.append_record("run-1", "manifest", "m1", {"sha256": "abc"})
    assert postgres.records("run-1", "manifest") == sqlite.records("run-1", "manifest")
    postgres_events = postgres.list_events("run-1")
    sqlite_events = sqlite.list_events("run-1")
    assert [{key: value for key, value in event.items() if key != "sequence"}
            for event in postgres_events] == [
        {key: value for key, value in event.items() if key != "sequence"}
        for event in sqlite_events
    ]
    postgres_epoch = postgres.claim("run-1", "worker-old")
    sqlite_epoch = sqlite.claim("run-1", "worker-old")
    assert postgres_epoch == sqlite_epoch
    assert postgres.recover_claim(
        "run-1", "worker-old", "worker-new", owner_confirmed_dead=True
    ) == sqlite.recover_claim(
        "run-1", "worker-old", "worker-new", owner_confirmed_dead=True
    )
    for _ in range(20):
        postgres.list_runs()

    migration_context = "migration-" + uuid.uuid4().hex
    migration_source = SQLiteRunStore(tmp_path / "migration.sqlite", migration_context)
    migration_source.create_run({"query": "preserve"}, run_id="migration-run")
    snapshot_path = tmp_path / "migration.json"
    migration = SnapshotMigrationService()
    migration.export(migration_source, snapshot_path)
    migration_target = PostgreSQLRunStore(dsn, migration_context)
    with pytest.raises(RuntimeError, match="injected"):
        migration.import_snapshot(
            migration_target, snapshot_path,
            before_commit=lambda: (_ for _ in ()).throw(RuntimeError("injected")),
        )
    assert migration_target.list_runs() == []
    migration.import_snapshot(migration_target, snapshot_path)
    assert migration_target.get_run("migration-run")["payload"] == {"query": "preserve"}

    reverse_path = tmp_path / "reverse.json"
    migration.export(migration_target, reverse_path)
    reverse_target = SQLiteRunStore(tmp_path / "reverse.sqlite", migration_context)
    migration.import_snapshot(reverse_target, reverse_path)
    assert reverse_target.get_run("migration-run")["payload"] == {"query": "preserve"}
    assert len(reverse_target.list_events("migration-run")) == 1


@pytest.mark.skipif(not os.environ.get("POSTGRES_TEST_DSN"), reason="POSTGRES_TEST_DSN not configured")
def test_adaptive_controller_executes_complete_run_on_postgres_store(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    from test_adaptive_execution import fc, filter_spec

    from orchestrator.capability_registry import CapabilityRegistry
    from smart_spatial_system.adaptive.controller import AdaptiveRunService
    from smart_spatial_system.adaptive.dispatcher import AdaptiveDispatcher
    from smart_spatial_system.adaptive.scheduler import Scheduler
    from smart_spatial_system.adaptive.storage.postgres import PostgreSQLRunStore

    context = "controller-" + uuid.uuid4().hex
    store = PostgreSQLRunStore(os.environ["POSTGRES_TEST_DSN"], context)
    service = AdaptiveRunService(
        store,
        CapabilityRegistry.from_plugin_modules(["plugins.spatial_query_filter"]),
        tmp_path / "artifacts",
        context,
    )
    second_service = AdaptiveRunService(
        PostgreSQLRunStore(os.environ["POSTGRES_TEST_DSN"], context),
        CapabilityRegistry.from_plugin_modules(["plugins.spatial_query_filter"]),
        tmp_path / "artifacts",
        context,
    )
    scheduler = Scheduler(tmp_path / "postgres-dispatch.sqlite", lease_seconds=2)
    service.scheduler = second_service.scheduler = scheduler
    dispatchers = [AdaptiveDispatcher(service, scheduler=scheduler),
                   AdaptiveDispatcher(second_service, scheduler=scheduler)]
    run = service.submit("filter sites", {"sites": fc([1, 20])}, query_spec=filter_spec())
    for _ in range(10):
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(lambda dispatcher: dispatcher.tick(), dispatchers))
        run = store.get_run(run["run_id"])
        if run["state"] in {"succeeded", "failed", "blocked", "partially_succeeded"}:
            break
    assert run["state"] == "succeeded", run.get("reason")
    assert service.result(run["run_id"])["success"] is True
