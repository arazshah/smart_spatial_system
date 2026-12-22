"""Local injected storage outage cases for the M6 fault campaign."""

import sqlite3

import pytest

from smart_spatial_system.adaptive.storage.artifacts import ObjectArtifactStore
from smart_spatial_system.adaptive.store import SQLiteRunStore


def test_sqlite_database_outage_fails_closed_and_recovers_after_restore(tmp_path):
    database = tmp_path / "runs.sqlite"
    store = SQLiteRunStore(database, "ctx-fault")
    created = store.create_run({"query": "keep this run"}, run_id="run-fault")
    unavailable = tmp_path / "runs.sqlite.saved"
    database.replace(unavailable)
    database.mkdir()
    try:
        with pytest.raises(sqlite3.OperationalError):
            store.get_run(created["run_id"])
    finally:
        database.rmdir()
        unavailable.replace(database)

    assert store.get_run(created["run_id"])["payload"] == {"query": "keep this run"}


def test_object_store_timeout_never_returns_an_artifact_manifest():
    class UnavailableObjectStore:
        def put_object(self, **kwargs):
            raise TimeoutError("injected object store timeout")

        def head_object(self, **kwargs):
            raise TimeoutError("injected object store timeout")

    store = ObjectArtifactStore(UnavailableObjectStore(), "private", scope_id="ctx-fault")

    with pytest.raises(TimeoutError):
        store.put(b"private result")
