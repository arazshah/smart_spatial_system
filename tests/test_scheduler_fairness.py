
import pytest

from smart_spatial_system.adaptive.scheduler import Scheduler


def test_slow_context_does_not_starve_others_or_exceed_shared_cap():
    scheduler = Scheduler(per_context_cap=5)
    for i in range(5):
        scheduler.enqueue("slow", f"s{i}")
    with pytest.raises(RuntimeError, match="resource_busy"):
        scheduler.enqueue("slow", "s5")
    scheduler.enqueue("fast", "f1")
    lease = scheduler.claim_ready("worker-1", now=10)
    assert lease.run_id == "s0"
    scheduler.ack(lease, now=11)
    lease = scheduler.claim_ready("worker-1", now=12)
    assert lease.run_id == "f1"


def test_lease_expiry_allows_restart_to_reclaim_run():
    scheduler = Scheduler(lease_seconds=5)
    scheduler.enqueue("ctx", "r1")
    first = scheduler.claim_ready("worker-old", now=0)
    second = scheduler.claim_ready("worker-new", now=6)
    assert first.run_id == second.run_id == "r1"
    assert second.fencing_token > first.fencing_token


def test_twenty_contexts_are_served_fairly_and_queue_survives_reopen(tmp_path):
    db = tmp_path / "queue.sqlite"
    scheduler = Scheduler(db, per_context_cap=5)
    for index in range(20):
        scheduler.enqueue(f"ctx-{index}", f"run-{index}")
    first = scheduler.claim_ready("worker-1", now=100)
    assert first.context_id == "ctx-0"
    reopened = Scheduler(db, per_context_cap=5)
    seen = {first.context_id}
    for tick in range(1, 20):
        reopened.ack(first, now=100 + tick)
        first = reopened.claim_ready("worker-1", now=100 + tick)
        seen.add(first.context_id)
    assert len(seen) == 20


def test_submission_admission_is_atomic_and_idempotency_does_not_consume_extra_slot(tmp_path):
    from test_adaptive_execution import fc, filter_spec, make_service

    from smart_spatial_system.adaptive.scheduler import ResourceBusyError

    service = make_service(tmp_path)
    scheduler = Scheduler(tmp_path / "admission.sqlite", per_context_cap=1)
    service.scheduler = scheduler
    first = service.submit(
        "filter sites", {"sites": fc([20])}, query_spec=filter_spec(), idempotency_key="same"
    )
    duplicate = service.submit(
        "filter sites", {"sites": fc([20])}, query_spec=filter_spec(), idempotency_key="same"
    )
    assert duplicate["run_id"] == first["run_id"]
    with pytest.raises(ResourceBusyError):
        service.submit("filter sites", {"sites": fc([30])}, query_spec=filter_spec())


def test_legacy_and_adaptive_work_share_queue_cap_and_execution_lease(tmp_path):
    import threading

    from smart_spatial_system.adaptive.scheduler import ResourceBusyError

    scheduler = Scheduler(tmp_path / "mixed-admission.sqlite", per_context_cap=2,
                          lease_seconds=1)
    scheduler.enqueue("tenant-a", "adaptive-1")
    adaptive_lease = scheduler.claim_ready("adaptive-worker", contexts={"tenant-a"})
    assert adaptive_lease is not None
    with pytest.raises(ResourceBusyError):
        scheduler.run_inline("tenant-a", "legacy-denied", lambda: None)
    scheduler.ack(adaptive_lease)

    entered, finish = threading.Event(), threading.Event()
    result = []

    def legacy_operation():
        entered.set()
        assert finish.wait(2)
        result.append("legacy-done")

    thread = threading.Thread(target=lambda: scheduler.run_inline(
        "tenant-a", "legacy-running", legacy_operation
    ))
    thread.start()
    assert entered.wait(1)
    scheduler.enqueue("tenant-a", "adaptive-2")
    assert scheduler.claim_ready("adaptive-worker-2", contexts={"tenant-a"}) is None
    with pytest.raises(ResourceBusyError):
        scheduler.run_inline("tenant-a", "legacy-queued", lambda: None)
    finish.set()
    thread.join(2)
    assert not thread.is_alive()
    assert result == ["legacy-done"]
    assert scheduler.claim_ready("adaptive-worker-2", contexts={"tenant-a"}) is not None


def test_expired_legacy_lease_requires_reconciliation_before_adaptive_resume():
    scheduler = Scheduler(lease_seconds=5)
    scheduler.enqueue("tenant-a", "legacy:lost", kind="legacy")
    lost = scheduler.claim_ready("legacy-owner", contexts={"tenant-a"}, kind="legacy",
                                 run_id="legacy:lost", now=10)
    assert lost is not None
    scheduler.enqueue("tenant-a", "adaptive-waiting")
    assert scheduler.claim_ready("adaptive-worker", contexts={"tenant-a"}, now=16) is None
    with pytest.raises(ValueError, match="confirmed-dead"):
        scheduler.resolve_legacy_reconciliation(
            "tenant-a", "lost", outcome="abandoned", owner_confirmed_dead=False
        )
    scheduler.resolve_legacy_reconciliation(
        "tenant-a", "lost", outcome="abandoned", owner_confirmed_dead=True
    )
    assert scheduler.claim_ready("adaptive-worker", contexts={"tenant-a"}, now=17).run_id == "adaptive-waiting"
