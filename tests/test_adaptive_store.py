import pytest

from smart_spatial_system.adaptive.store import ConflictError, SQLiteRunStore


def test_store_restart_idempotency_scope_and_conflict(tmp_path):
    path = tmp_path / "runs.db"
    store = SQLiteRunStore(path, "a")
    run = store.create_run({"query": "x"}, idempotency_key="key")
    assert store.create_run({"query": "x"}, idempotency_key="key")["run_id"] == run["run_id"]
    with pytest.raises(ConflictError):
        store.create_run({"query": "y"}, idempotency_key="key")
    updated = store.transition(run["run_id"], 0, "profiling")
    assert updated["revision"] == 1
    with pytest.raises(ConflictError):
        store.transition(run["run_id"], 0, "running")
    assert SQLiteRunStore(path, "a").get_run(run["run_id"])["state"] == "profiling"
    with pytest.raises(KeyError):
        SQLiteRunStore(path, "b").get_run(run["run_id"])
    assert len(store.list_events(run["run_id"])) == 2


def test_fencing_and_records(tmp_path):
    store = SQLiteRunStore(tmp_path / "runs.db", "a")
    run = store.create_run({})
    epoch = store.claim(run["run_id"], "worker")
    with pytest.raises(ConflictError):
        store.transition(run["run_id"], 0, "running", epoch=epoch - 1)
    store.append_record(run["run_id"], "artifacts", "a", {"hash": "abc"})
    assert store.records(run["run_id"], "artifacts")[0]["hash"] == "abc"
    with pytest.raises(ConflictError):
        store.append_record(run["run_id"], "artifacts", "a", {"hash": "different"})


def test_list_runs_scoped_and_filtered(tmp_path):
    path = tmp_path / "runs.db"
    store = SQLiteRunStore(path, "a")
    first = store.create_run({})
    SQLiteRunStore(path, "b").create_run({})
    assert [r["run_id"] for r in store.list_runs(("queued",))] == [first["run_id"]]
    assert store.list_runs(("running",)) == []


def test_atomic_step_rollback_and_reopen(tmp_path):
    store = SQLiteRunStore(tmp_path / "runs.db", "a")
    run = store.create_run({})
    epoch = store.claim(run["run_id"], "w")
    with pytest.raises(ValueError):
        store.commit_step(
            run["run_id"],
            0,
            "evaluating",
            epoch=epoch,
            records=[
                ("artifacts", "one", {"hash": "a"}),
                ("attempts", "bad", {"value": float("nan")}),
            ],
        )
    assert store.records(run["run_id"], "artifacts") == []
    assert store.get_run(run["run_id"])["revision"] == 0
    store.commit_step(
        run["run_id"],
        0,
        "evaluating",
        epoch=epoch,
        records=[("artifacts", "one", {"hash": "a"}), ("attempts", "step", {"outcome": "passed"})],
    )
    reopened = SQLiteRunStore(tmp_path / "runs.db", "a")
    assert reopened.get_run(run["run_id"])["state"] == "evaluating"
    assert reopened.records(run["run_id"], "artifacts") == [{"hash": "a"}]
    assert reopened.list_events(run["run_id"])[-1]["record_ids"] == ["one", "step"]


def test_claim_requires_explicit_death_and_fences_old_owner(tmp_path):
    store = SQLiteRunStore(tmp_path / "runs.db", "a")
    run = store.create_run({})
    epoch = store.claim(run["run_id"], "old")
    with pytest.raises(ConflictError):
        store.recover_claim(run["run_id"], "old", "new")
    with pytest.raises(ConflictError):
        store.recover_claim(run["run_id"], "wrong", "new", owner_confirmed_dead=True)
    fresh = store.recover_claim(run["run_id"], "old", "new", owner_confirmed_dead=True)
    assert fresh > epoch
    with pytest.raises(ConflictError):
        store.commit_step(run["run_id"], 0, "evaluating", epoch=epoch, records=[])
    assert store.get_run(run["run_id"])["revision"] == 0
    store.commit_step(run["run_id"], 0, "evaluating", epoch=fresh, records=[])


def test_corrupt_storage_is_not_reset(tmp_path):
    path = tmp_path / "bad.db"
    original = b"not a sqlite database"
    path.write_bytes(original)
    import sqlite3

    with pytest.raises(sqlite3.DatabaseError):
        SQLiteRunStore(path, "a")
    assert path.read_bytes() == original


def test_event_commit_fault_rolls_back_state_and_manifest(tmp_path, monkeypatch):
    store = SQLiteRunStore(tmp_path / "runs.db", "a")
    run = store.create_run({})
    before = store.list_events(run["run_id"])

    def fail_event(*args):
        raise OSError("injected event failure")

    monkeypatch.setattr(store, "_event", fail_event)
    with pytest.raises(OSError):
        store.commit_step(
            run["run_id"], 0, "evaluating", records=[("artifacts", "out", {"hash": "a"})]
        )
    assert store.get_run(run["run_id"])["revision"] == 0
    assert store.records(run["run_id"], "artifacts") == []
    assert store.list_events(run["run_id"]) == before


def test_immutable_record_conflict_rolls_back_entire_commit(tmp_path):
    store = SQLiteRunStore(tmp_path / "runs.db", "a")
    run = store.create_run({})
    store.append_record(run["run_id"], "attempts", "same", {"outcome": "old"})
    with pytest.raises(ConflictError):
        store.commit_step(
            run["run_id"],
            0,
            "evaluating",
            records=[("artifacts", "out", {"hash": "a"}), ("attempts", "same", {"outcome": "new"})],
        )
    assert store.get_run(run["run_id"])["state"] == "queued"
    assert store.records(run["run_id"], "artifacts") == []


def test_connections_closed_after_success_and_rollback(tmp_path, monkeypatch):
    import sqlite3

    from smart_spatial_system.adaptive import store as module

    opened, closed = [], []
    original_connect = sqlite3.connect

    class Tracked(sqlite3.Connection):
        def close(self):
            closed.append(id(self))
            super().close()

    def connect(*args, **kwargs):
        connection = original_connect(*args, **kwargs, factory=Tracked)
        opened.append(id(connection))
        return connection

    monkeypatch.setattr(module.sqlite3, "connect", connect)
    store = SQLiteRunStore(tmp_path / "runs.db", "a")
    run = store.create_run({})
    with pytest.raises(ConflictError):
        store.transition(run["run_id"], -1, "running")
    assert len(opened) == len(closed)
