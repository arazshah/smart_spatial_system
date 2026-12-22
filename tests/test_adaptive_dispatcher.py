from smart_spatial_system.adaptive.dispatcher import AdaptiveDispatcher
from smart_spatial_system.adaptive.scheduler import Scheduler


def test_dispatcher_recovers_persisted_queue_without_resubmission(tmp_path):
    from smart_spatial_system.adaptive.scheduler import Scheduler

    class Store:
        path = tmp_path / "runs.sqlite"

        def list_runs(self, states=None):
            return [{"run_id": "persisted", "state": "queued"}]

    class Service:
        store = Store()
        context_id = "tenant-a"

        def __init__(self):
            self.called = []

        def process_next(self, run_id):
            self.called.append(run_id)
            return {"state": "running"}

    service = Service()
    scheduler = Scheduler(tmp_path / "shared-queue.sqlite")
    AdaptiveDispatcher(service, scheduler=scheduler).tick()
    assert service.called == ["persisted"]


def test_dispatcher_uses_shared_scheduler_for_fair_multi_context_claims(tmp_path):
    class Store:
        path = tmp_path / "unused.sqlite"

        def __init__(self, run_id):
            self.run_id = run_id

        def list_runs(self, states=None):
            return [{"run_id": self.run_id, "state": "queued"}]

    class Service:
        def __init__(self, context_id, run_id):
            self.context_id = context_id
            self.store = Store(run_id)
            self.called = []

        def process_next(self, run_id):
            self.called.append(run_id)
            return {"state": "running"}

    a = Service("tenant-a", "run-a")
    b = Service("tenant-b", "run-b")
    scheduler = Scheduler(tmp_path / "fair.sqlite", per_context_cap=1)
    dispatcher = AdaptiveDispatcher(None, scheduler=scheduler,
                                     services={"tenant-a": a, "tenant-b": b})
    dispatcher.tick()
    dispatcher.tick()
    assert a.called == ["run-a"]
    assert b.called == ["run-b"]


def test_dispatchers_have_distinct_lease_owners_and_heartbeat_long_runs(tmp_path):
    import time
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    entered, finish = Event(), Event()

    class Store:
        path = tmp_path / "runs.sqlite"

        def list_runs(self, states=None):
            return [{"run_id": "slow", "state": "queued"}]

    class Service:
        context_id = "tenant-a"
        store = Store()

        def __init__(self):
            self.calls = 0

        def process_next(self, run_id):
            self.calls += 1
            entered.set()
            assert finish.wait(6)
            return {"state": "running"}

    scheduler = Scheduler(tmp_path / "heartbeat.sqlite", lease_seconds=1.5)
    service = Service()
    first = AdaptiveDispatcher(service, scheduler=scheduler)
    second = AdaptiveDispatcher(service, scheduler=scheduler)
    assert first.worker_id != second.worker_id
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(first.tick)
        assert entered.wait(1)
        time.sleep(2.0)
        second.tick()
        finish.set()
        future.result(2)
    assert service.calls == 1


def test_dispatcher_acknowledges_latest_renewed_lease(tmp_path):
    import time
    from threading import Event

    class RenewalAwareScheduler(Scheduler):
        latest = None

        def renew(self, lease, *, now=None):
            self.latest = super().renew(lease, now=now)
            return self.latest

        def ack(self, lease, *, now=None, terminal=True):
            assert self.latest is not None
            assert lease.expires_at == self.latest.expires_at
            return super().ack(lease, now=now, terminal=terminal)

    entered, finish = Event(), Event()

    class Store:
        path = tmp_path / "runs.sqlite"

        def list_runs(self, states=None):
            return [{"run_id": "slow", "state": "queued"}]

    class Service:
        context_id = "tenant-a"
        store = Store()

        def process_next(self, run_id):
            entered.set()
            assert finish.wait(2)
            return {"state": "running"}

    scheduler = RenewalAwareScheduler(tmp_path / "renewed-lease.sqlite", lease_seconds=0.3)
    dispatcher = AdaptiveDispatcher(Service(), scheduler=scheduler)
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(dispatcher.tick)
        assert entered.wait(1)
        time.sleep(0.45)
        finish.set()
        future.result(2)
    assert scheduler.latest is not None
